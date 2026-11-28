"""A shared catalogue for the runtime and protocol adapters."""

import html
import json
import re
import urllib.parse
import urllib.request

from .. import engine
from ..report import report
from .model import obj, STRING
from .knowledge import chunk, tokens

CATALOG = {
    "search_sources": (
        "检索本工作区知识库与已索引仓库。返回可引用的原文片段。",
        obj(query=STRING),
    ),
    "commit_history": ("读取当前固定 Git HEAD 的第一父链提交，核对主线历史。", obj()),
    "trace_target": (
        "追踪指定 Git 路径的历史值。使用 path#/JSON指针 或 path::文本。",
        obj(target=STRING),
    ),
    "recall_memory": ("按关键词召回该工作区以往的记忆。", obj(query=STRING)),
    "search_papers": (
        "实时检索 Crossref 学术来源，返回标题、DOI 和出版元数据。",
        obj(query=STRING),
    ),
}


def remote_json(url, params, timeout=12):
    req = urllib.request.Request(
        url + "?" + urllib.parse.urlencode(params, doseq=True),
        headers={
            "User-Agent": "StrataStudio/2.0 (research portfolio; github.com/glimjoe/strata-agent-studio)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as res:
        raw = res.read(3_000_001)
    if len(raw) > 3_000_000:
        raise ValueError("外部数据超过读取限制")
    return json.loads(raw)


def papers(query):
    data = remote_json(
        "https://api.crossref.org/works",
        {
            "query.bibliographic": query[:300],
            "rows": 4,
            "select": "DOI,title,published,abstract,publisher",
        },
    )
    result = []
    for item in data["message"]["items"]:
        if not item.get("title") or not item.get("DOI"):
            continue
        title = html.unescape(item["title"][0])[:240]
        body = re.sub(r"<[^>]+>", " ", html.unescape(item.get("abstract", "")))[:1100]
        metadata = {
            "published": item.get("published"),
            "publisher": item.get("publisher"),
        }
        result.append(
            chunk(
                title,
                "https://doi.org/" + item["DOI"],
                title + "\n" + json.dumps(metadata, ensure_ascii=False) + "\n" + body,
                "crossref",
            )
        )
    return result


class Registry:
    def __init__(self, db, kb, repo):
        self.db, self.kb, self.repo = db, kb, repo

    def specs(self, web=False):
        return [
            {
                "type": "function",
                "name": name,
                "description": desc,
                "parameters": schema,
                "strict": True,
            }
            for name, (desc, schema) in CATALOG.items()
            if web or name != "search_papers"
        ]

    def call(self, name, args, *, head, scope, web=False, repository_id=None, branch=None):
        if name not in CATALOG or (name == "search_papers" and not web):
            raise ValueError("工具不在本次运行的目录中")
        keys = CATALOG[name][1]["required"]
        if (
            not isinstance(args, dict)
            or set(args) != set(keys)
            or any(
                not isinstance(v, str) or not 0 < len(v) <= 512 for v in args.values()
            )
        ):
            raise ValueError("工具参数与公开 schema 不匹配")
        if name == "search_sources":
            return self.kb.search(args["query"], 4, head=head)
        if name == "commit_history":
            commits, bounded = self.repo.history(head, 12)
            return [
                chunk(
                    "Git 第一父链",
                    f"git:{head}",
                    json.dumps(commits, ensure_ascii=False)[:7000]
                    + ("\n仅显示最近 12 次提交" if bounded else ""),
                    "git",
                )
            ]
        if name == "trace_target":
            s = engine.start(
                self.db,
                self.repo,
                "追踪 " + args["target"],
                target=args["target"],
                head=head,
                repository_id=repository_id,
                branch=branch,
            )
            s = engine.advance(self.db, s, 132)
            r = report(s)
            text = json.dumps(
                {
                    "summary": r["summary"],
                    "changes": r["changes"],
                    "window": r["total"],
                    "truncated": s["truncated"],
                },
                ensure_ascii=False,
            )
            return [chunk(args["target"], "run:" + s["id"], text, "git")]
        if name == "search_papers":
            return papers(args["query"])
        query = set(tokens(args["query"]))
        matches = sorted(
            self.db.memories(scope),
            key=lambda m: len(query.intersection(tokens(m["body"]))),
            reverse=True,
        )
        return [
            chunk(m["kind"], "memory:" + m["id"], m["body"], "memory")
            for m in matches[:4]
            if query.intersection(tokens(m["body"]))
        ]
