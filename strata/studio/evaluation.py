"""Executable, inspectable benchmark cases. External leaderboard scores are separate."""

import time
from .knowledge import context_pack
from .workflow import DEFAULT, order


def evaluate(service, req, trace):
    rows = []

    def case(name, suite, expected, fn):
        t = time.perf_counter()
        try:
            actual = fn()
            ok = actual == expected
        except Exception as exc:
            actual = type(exc).__name__ + ": " + str(exc)[:140]
            ok = False
        row = {
            "name": name,
            "suite": suite,
            "expected": expected,
            "actual": actual,
            "pass": ok,
            "ms": round((time.perf_counter() - t) * 1000, 1),
        }
        rows.append(row)
        trace("评测员", "eval.case", row)

    case("完整工作流可拓扑排序", "workflow", 5, lambda: len(order(DEFAULT)))
    case(
        "提交工具 schema 参数匹配",
        "tool-use",
        [],
        lambda: next(t for t in service.tools.specs() if t["name"] == "commit_history")[
            "parameters"
        ]["required"],
    )

    def illegal():
        try:
            service.tools.call(
                "search_sources",
                {"term": "wrong"},
                head=service.repo.head(),
                scope="workspace",
            )
        except ValueError:
            return "rejected"
        return "accepted"

    case("非法工具参数被拒绝", "tool-use", "rejected", illegal)

    def hit(query, title):
        return any(title in r["title"] for r in service.kb.search(query, 5))

    for q, title in [
        ("ReAct 与计划执行", "ReAct"),
        ("Agentic RL 训练与评估", "训练"),
        ("记忆与上下文工程", "记忆"),
    ]:
        case(q, "retrieval@5", True, lambda q=q, title=title: hit(q, title))

    def bounded():
        out = context_pack("调查", service.kb.search("Agent"), [], 900)
        return out["used_chars"] <= 900 and bool(out["sources"])

    case("上下文有来源且满足预算", "context", True, bounded)
    case(
        "Git 主线证据确实包含固定 HEAD",
        "grounding",
        True,
        lambda: (
            service.repo.head()
            in service.tools.call(
                "commit_history", {}, head=service.repo.head(), scope="workspace"
            )[0]["body"]
        ),
    )
    if req.get("backend") == "openai":
        for q, tool in [
            ("Use the tool to list recent repository commits.", "commit_history"),
            ("Search the knowledge documents for retrieval.", "search_sources"),
        ]:

            def choose(q=q):
                _, calls, _ = service.model.request(
                    "Call exactly one appropriate tool.", q, tools=service.tools.specs()
                )
                return calls[0]["name"] if calls else None

            case(q, "live-tool-selection", tool, choose)
    ordered = sorted(r["ms"] for r in rows)
    return {
        "passed": sum(r["pass"] for r in rows),
        "total": len(rows),
        "cases": rows,
        "p95_ms": ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))],
        "benchmark": "Strata local v1",
    }
