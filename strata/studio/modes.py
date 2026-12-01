"""Built-in research strategies and the menu served to the workbench."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

from .bridge import external_run, python_for
from .frameworks import autogen_run, langgraph_run


def classic(research, *, planned=False, adaptive=False, review=False):
    if planned:
        tasks = research.plan()

        def investigate(pair):
            index, task = pair
            role = "研究员 " + str(index + 1)
            research.trace("规划者", "message.sent", {"to": role, "task": task})
            findings = research.collect(task, role, adaptive=adaptive)
            research.trace(role, "message.sent", {
                "to": "撰稿人", "sources": [item["id"] for item in findings],
            })

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(investigate, enumerate(tasks)))
    else:
        research.collect(research.question, adaptive=adaptive)
    draft = research.write()
    if review:
        critique = research.review(draft)
        if not critique["approved"]:
            research.collect(research.question + " " + critique["feedback"][:150], "复核研究员")
        draft = research.write(draft, critique)
    return draft


@dataclass(frozen=True)
class Mode:
    label: str
    run: Callable
    available: Callable[[], bool] = lambda: True


def isolated(label, name):
    return Mode(label, partial(external_run, name=name), lambda: python_for(name).is_file())


MODES = {
    "simple": Mode("直接回答", classic),
    "react": Mode("ReAct", partial(classic, adaptive=True)),
    "plan": Mode("Plan-and-Solve", partial(classic, planned=True)),
    "reflection": Mode("Reflection", partial(classic, review=True)),
    "team": Mode("多角色研究", partial(classic, planned=True, adaptive=True, review=True)),
    "workflow": Mode("工作流", lambda research: research.graph()),
    "langgraph": Mode("LangGraph 状态图", langgraph_run),
    "autogen": Mode("AutoGen 圆桌", autogen_run),
    "agentscope": isolated("AgentScope 消息中心", "agentscope"),
    "camel": isolated("CAMEL 角色扮演", "camel"),
}
