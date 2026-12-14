"""A shared catalogue for the runtime and protocol adapters."""

import html
import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from jsonschema import Draft202012Validator

from .. import engine
from ..report import report
from .model import obj
from .knowledge import chunk, excluded_path, tokens


@dataclass(frozen=True)
class Tool:
    description: str
    parameters: dict
    handler: Callable
    requires_web: bool = False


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
                "description": tool.description,
                "parameters": tool.parameters,
                "strict": True,
            }
            for name, tool in CATALOG.items()
            if web or not tool.requires_web
        ]

    def call(self, name, args, *, head, scope, web=False, repository_id=None, branch=None):
        tool = CATALOG.get(name)
        if tool is None or (tool.requires_web and not web):
            raise ValueError("工具不在本次运行的目录中")
        if not Draft202012Validator(tool.parameters).is_valid(args):
            raise ValueError("工具参数与公开 schema 不匹配")
        return tool.handler(self, args, head=head, scope=scope, repository_id=repository_id,
                            branch=branch)

    def search_sources(self, args, *, head, **_):
        return self.kb.search(args["query"], 4, head=head)

    def commit_history(self, args, *, head, **_):
        commits, bounded = self.repo.history(head, 12)
        return [
            chunk(
                f"Git 第一父链 · {commits[-1]['sha'][:12]} · {commits[-1]['date']}",
                f"git:{head}",
                json.dumps(commits, ensure_ascii=False)[:7000]
                + ("\n仅显示最近 12 次提交" if bounded else ""),
                "git",
            )
        ]

    def changed_documents(self, args, *, head, **_):
        count = args["count"]
        # Git treats a shallow boundary as a root, making unchanged files look new.
        if self.repo.git("rev-parse", "--is-shallow-repository").strip() == b"true":
            raise ValueError("请先补齐浅克隆历史，再核对文档变更")
        raw = self.repo.git(
            "log", "--first-parent", "--diff-merges=first-parent", "--root", "--no-renames",
            "--format=", "--name-only", "-z", f"--max-count={count}", head, "--",
        )
        paths = sorted({
            path for path in raw.decode(errors="replace").split("\0")
            if path.lower().endswith((".md", ".rst", ".txt", ".adoc")) and not excluded_path(path)
        })
        title = f"主线最近 {count} 次提交以内 · 变更文档（{len(paths)}）"
        lines = [p if p.isprintable() else json.dumps(p, ensure_ascii=False) for p in paths]
        body = "\n".join(lines) or "未发现变更的 Markdown、RST、TXT 或 AsciiDoc 文档。"
        return [chunk(title, f"git:{head}", body, "git-documents")]

    def trace_target(self, args, *, head, repository_id, branch, **_):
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

    def search_papers(self, args, **_):
        return papers(args["query"])

    def recall_memory(self, args, *, scope, **_):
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


TOOL_TEXT = {"type": "string", "minLength": 1, "maxLength": 512}
CATALOG = {
    "search_sources": Tool("检索本工作区知识库与已索引仓库。返回可引用的原文片段。",
                           obj(query=TOOL_TEXT), Registry.search_sources),
    "commit_history": Tool("读取当前固定 Git HEAD 的第一父链提交，核对主线历史。",
                           obj(), Registry.commit_history),
    "changed_documents": Tool("列出固定 HEAD 起最近 count 次主线提交变更的文档路径（md、rst、txt、adoc）。",
                              obj(count={"type": "integer", "minimum": 1, "maximum": 12}),
                              Registry.changed_documents),
    "trace_target": Tool("追踪指定 Git 路径的历史值。使用 path#/JSON指针 或 path::文本。",
                         obj(target=TOOL_TEXT), Registry.trace_target),
    "recall_memory": Tool("按关键词召回该工作区以往的记忆。",
                          obj(query=TOOL_TEXT), Registry.recall_memory),
    "search_papers": Tool("实时检索 Crossref 学术来源，返回标题、DOI 和出版元数据。",
                          obj(query=TOOL_TEXT), Registry.search_papers, requires_web=True),
}
