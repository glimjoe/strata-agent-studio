"""Citable chunks, BM25 + latent semantic retrieval, and budgeted context."""

import hashlib
import json
import math
import re
import threading
from collections import Counter
from pathlib import PurePosixPath

from .db import stamp

try:
    import numpy as np
except ImportError:
    np = None

INDEX_FORMAT = 4
COURSE = "https://github.com/datawhalechina/hello-agents/tree/main/docs/chapter"
PRIMERS = [
    (
        "Agent 决策与反馈",
        "一个 Agent 在环境中感知信息，选择行动，观察反馈并修正下一步。规则代理可离线重现，模型代理可根据自然语言调整目标。环境的可观察性、动作预算和结束条件影响策略。",
    ),
    (
        "ReAct 与计划执行",
        "ReAct 每一轮基于工具观察选择下一步行动。Plan-and-Solve 先拆分可验证子任务，执行阶段分别收集证据，汇总时标注各子任务的来源。",
    ),
    (
        "Reflection 与角色协作",
        "Reflection 先产出草稿，再按证据覆盖和引用准确性提出批评，最后修订。团队模式由规划者、研究员、审稿人和撰稿人传递结构化任务与产物。",
    ),
    (
        "记忆与上下文工程",
        "工作记忆保存本轮观察；情景记忆保存过去任务的结果；语义记忆保存用户确认的事实；程序记忆保存可复用的方法。组装上下文时按优先级和长度预算选择证据。",
    ),
    (
        "混合检索与 RAG",
        "BM25 以词频、文档长度和逆文档频率衡量匹配，LSA 在语料的词项矩阵上做低秩分解。倒数排名融合两种检索结果，在写作阶段用文档 ID 将答案连接到原文。",
    ),
    (
        "Agentic RL 训练与评估",
        "监督微调学习示范动作；GRPO 针对同一输入采样一组轨迹，用组内相对奖励更新策略。固定留出任务用于衡量训练前后成功率，也要保留失败样例和采样种子。",
    ),
    (
        "协议与工作流",
        "MCP 使客户端能发现和调用工具；A2A 定义任务和产物的跨代理交换；ANP 关注身份与服务发现。低代码图将任务、数据流和依赖关系公开，便于运行前验证。",
    ),
    (
        "Git 快照调查",
        "第一父链追踪变化何时进入主线。配置曾改动后回滚时，两端快照可能相同。Strata 逐个补齐观察窗口，用变化前后两个相邻提交作为证据。",
    ),
]


def tokens(text):
    words = re.findall(r"[a-z][a-z0-9_]+|[0-9]+|[\u3400-\u9fff]+", text.lower())
    result = []
    for word in words:
        if "\u3400" <= word[0] <= "\u9fff":
            result.extend(word[i : i + 2] for i in range(max(1, len(word) - 1)))
        else:
            result.append(word)
            result.extend(p for p in word.split("_") if "_" in word and len(p) > 1)
    return result


def excluded_path(path):
    return any(part.startswith(".") for part in PurePosixPath(path).parts) or bool(
        re.search(r"secret|credential|password|key\.property", path, re.I)
    )


def chunk(title, source, body, origin, *, offset=0):
    key = source + "\0" + body
    if offset:
        key = f"{offset}\0{key}"
    did = "D" + hashlib.sha256(key.encode()).hexdigest()[:15]
    return {
        "id": did,
        "title": title[:250],
        "source": source,
        "body": body,
        "origin": origin,
    }


def split_text(text, limit=1800):
    lines = text.splitlines()
    group = []
    start = 1
    size = 0
    for i, line in enumerate(lines, 1):
        if group and size + len(line) > limit:
            yield start, i - 1, "\n".join(group), 0
            group = []
            size = 0
        if len(line) > limit:
            offset = 0
            while offset + limit < len(line):
                end = offset + limit
                # Keep words whole at a nearby boundary when one exists.
                if re.fullmatch(r"\w\w", line[end - 1 : end + 1]):
                    boundary = re.search(r"\W\w*$", line[offset:end])
                    if boundary:
                        end = offset + boundary.start() + 1
                yield i, i, line[offset:end], offset
                offset = end
            yield i, i, line[offset:], offset
            continue
        if not group:
            start = i
        group.append(line)
        size += len(line) + 1
    if group:
        yield start, len(lines), "\n".join(group), 0


class Knowledge:
    def __init__(self, db):
        self.db = db
        self.lock = threading.RLock()
        self.cache = {}
        self.replace(
            "guide",
            [
                chunk(
                    t,
                    COURSE + str(chapter)
                    if chapter
                    else "https://github.com/glimjoe/strata-agent-studio",
                    b,
                    "guide",
                )
                for (t, b), chapter in zip(PRIMERS, (1, 4, 6, 9, 8, 11, 10, 0))
            ],
        )

    def replace(self, origin, rows):
        with self.lock, self.db.connect() as db:
            if origin == "guide":
                # Opening an MCP session seeds the same guides as the host.
                saved = db.execute("SELECT * FROM documents WHERE origin='guide' ORDER BY id")
                if sorted(rows, key=lambda row: row["id"]) == [dict(row) for row in saved]:
                    return
            db.execute("DELETE FROM documents WHERE origin=?", (origin,))
            db.executemany(
                "INSERT OR REPLACE INTO documents VALUES(:id,:title,:source,:body,:origin)",
                rows,
            )
            db.execute("""
                INSERT INTO studio_objects(kind,id,value,updated)
                VALUES('workspace','corpus_revision','1',?)
                ON CONFLICT(kind,id) DO UPDATE SET value=CAST(value AS INTEGER)+1,
                                                   updated=excluded.updated
            """, (stamp(),))
            self.cache.clear()

    def upload(self, title, body):
        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title) > 160
            or not isinstance(body, str)
            or not 1 <= len(body.strip()) <= 12000
        ):
            raise ValueError("资料需包含标题与 1 到 12000 字正文")
        origin = "note:" + hashlib.sha256(title.strip().encode()).hexdigest()[:12]
        rows = [
            chunk(title, "note:" + title + f"#L{a}-{b}", text, origin, offset=offset)
            for a, b, text, offset in split_text(body)
        ]
        self.replace(origin, rows)
        return rows

    def index_repo(self, repo, sha=None):
        sha = sha or repo.head()
        rows = []
        paths = []
        for path in repo.paths(sha):
            p = PurePosixPath(path)
            if (
                p.suffix.lower()
                not in (
                    ".py",
                    ".md",
                    ".js",
                    ".mjs",
                    ".html",
                    ".css",
                    ".toml",
                    ".json",
                    ".yml",
                    ".yaml",
                )
                or excluded_path(path)
            ):
                continue
            entry = repo.entry(sha, path)
            if not entry or not entry["regular"] or entry["size"] > 96000:
                continue
            try:
                body = repo.blob(entry["oid"]).decode()
            except UnicodeError:
                continue
            if re.search(
                r"sk-(?:proj-)?[A-Za-z0-9_-]{25,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{24,}",
                body,
            ):
                continue
            for a, b, text, offset in split_text(body):
                rows.append(
                    chunk(
                        f"{path} · L{a}–{b}",
                        f"git:{sha}:{path}#L{a}-L{b}",
                        text,
                        "repo:" + sha,
                        offset=offset,
                    )
                )
            paths.append(path)
            if len(paths) >= 100:
                break
        self.replace("repo:" + sha, rows)
        return {"format": INDEX_FORMAT, "sha": sha, "files": len(paths), "paths": paths, "chunks": len(rows)}

    def docs(self, head=None, *, metadata_only=False):
        head = head or (self.db.get("workspace", "index") or {}).get("sha", "")
        with self.db.connect() as db:
            return self._documents(db, head, metadata_only=metadata_only)

    @staticmethod
    def _documents(db, head, *, metadata_only=False):
        fields = "id, title, source, origin" if metadata_only else "*"
        return [dict(r) for r in db.execute(
            f"SELECT {fields} FROM documents WHERE (origin NOT LIKE 'repo:%' AND origin != 'repo') OR origin=? ORDER BY id",
            ("repo:" + head,),
        )]

    def _build(self, docs):
        counts = [
            Counter(tokens(d["title"] + " " + d["title"] + " " + d["body"]))
            for d in docs
        ]
        df = Counter(t for c in counts for t in c)
        n = len(docs)
        idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        lsa = None
        if np is not None and n >= 3:
            vocab = sorted(df, key=lambda t: (-df[t], t))[:2048]
            vi = {t: i for i, t in enumerate(vocab)}
            matrix = np.zeros((n, len(vocab)), dtype=np.float32)
            for i, c in enumerate(counts):
                for t, f in c.items():
                    if t in vi:
                        matrix[i, vi[t]] = (1 + math.log(f)) * idf[t]
            matrix /= np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9)
            # Eigenvectors of the document Gram matrix give the truncated SVD.
            vals, u = np.linalg.eigh(matrix @ matrix.T)
            idx = np.argsort(vals)[::-1][: min(32, n - 1)]
            basis = (u[:, idx].T @ matrix) / np.sqrt(np.maximum(vals[idx, None], 1e-8))
            coords = matrix @ basis.T
            coords /= np.maximum(np.linalg.norm(coords, axis=1, keepdims=True), 1e-9)
            lsa = (vi, basis, coords)
        return docs, counts, idf, lsa

    def search(self, query, limit=5, head=None):
        if not isinstance(query, str) or not query.strip():
            return []
        with self.lock:
            head = head or (self.db.get("workspace", "index") or {}).get("sha", "")
            with self.db.connect() as db:
                # Read the revision and its rows from the same SQLite snapshot.
                db.execute("BEGIN")
                version = db.execute(
                    "SELECT value FROM studio_objects WHERE kind='workspace' AND id='corpus_revision'"
                ).fetchone()
                key = (head, version[0] if version else "0")
                if key not in self.cache:
                    rows = self._documents(db, head)
            if key not in self.cache:
                if len(self.cache) >= 3:
                    self.cache.clear()
                self.cache[key] = self._build(rows)
            docs, counts, idf, lsa = self.cache[key]
        if not docs:
            return []
        q = Counter(tokens(query[:1500]))
        avg = max(1, sum(c.total() for c in counts) / len(counts))
        lexical = [
            sum(
                idf.get(t, 0)
                * c[t]
                * 2.2
                / (c[t] + 1.2 * (0.25 + 0.75 * c.total() / avg))
                for t in q
                if c[t]
            )
            for c in counts
        ]
        rankings = [
            [
                i
                for i in sorted(range(len(docs)), key=lambda i: -lexical[i])
                if lexical[i] > 0
            ]
        ]
        if lsa:
            vi, basis, coords = lsa
            vec = np.zeros(len(vi), dtype=np.float32)
            for t, f in q.items():
                if t in vi:
                    vec[vi[t]] = (1 + math.log(f)) * idf[t]
            projected = basis @ vec
            sims = coords @ projected / max(1e-8, float(np.linalg.norm(projected)))
            rankings.append([i for i in np.argsort(-sims) if sims[i] > 0.12])
        scores = Counter()
        for ranking in rankings:
            for rank, i in enumerate(ranking[:40], 1):
                scores[int(i)] += 1 / (40 + rank)
        return [
            dict(docs[i], score=round(score, 5))
            for i, score in scores.most_common(min(12, limit))
        ]


def evidence_start(question, doc, limit, latest_git=False):
    """Locate a verbatim window without changing the stored source."""
    body = doc["body"]
    if len(body) <= limit or not limit:
        return 0
    if doc.get("origin") == "git-documents":
        return 0
    if doc.get("origin") == "git":
        return len(body) - limit if latest_git and doc["source"].startswith("git:") else 0
    terms = set(tokens(question))
    best = start = 0
    for match in re.finditer(r"[^。！？!?\n]{1,200}", body):
        score = len(terms.intersection(tokens(match[0])))
        if score > best:
            best = score
            center = (match.start() + match.end()) // 2
            start = min(len(body) - limit, max(0, center - limit // 2))
    return start


def context_pack(question, docs, memories, budget=9000, *, latest_git=False):
    """Measure serialized characters and retain only actually supplied source IDs."""
    selected = []
    memory = []
    size = 0
    evidence_budget = budget - (min(budget // 4, 1200) if memories else 0)
    for doc in docs:
        row = {k: doc[k] for k in ("id", "title", "source", "body")}
        limit = min(1500, max(0, evidence_budget - size - 200))
        start = evidence_start(question, doc, limit, latest_git)
        if start:
            row["body_start"] = start
        row["body"] = row["body"][start:start + limit]
        cost = len(json.dumps(row, ensure_ascii=False))
        if size + cost > evidence_budget or not row["body"]:
            continue
        selected.append(row)
        size += cost
    for m in memories:
        row = {"id": m["id"], "kind": m["kind"], "body": m["body"][:500]}
        cost = len(json.dumps(row, ensure_ascii=False))
        if m["kind"] == "previous_answer":
            while size + cost > budget and row["body"]:
                row["body"] = row["body"][:len(row["body"]) // 2]
                cost = len(json.dumps(row, ensure_ascii=False))
            if not row["body"]:
                continue
        if size + cost <= budget:
            memory.append(row)
            size += cost
    return {
        "question": question,
        "sources": selected,
        "memory": memory,
        "used_chars": size,
        "budget_chars": budget,
    }
