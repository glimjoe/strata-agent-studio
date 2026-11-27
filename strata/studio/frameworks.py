"""Adapters that actually execute the same research tools inside external runtimes."""

import asyncio
import json
from typing import TypedDict


def langgraph_run(r):
    from langgraph.graph import StateGraph, START, END

    class State(TypedDict, total=False):
        question: str
        draft: dict
        critique: dict
        report: dict

    g = StateGraph(State)

    def collect(s):
        r.trace("LangGraph", "node.started", {"id": "retrieve"})
        r.collect(s["question"], "图检索员", adaptive=r.live)
        return {"question": s["question"]}

    def write(s):
        return {"draft": r.write()}

    def check(s):
        return {"critique": r.review(s["draft"])}

    def improve(s):
        return {"report": r.write(s["draft"], s["critique"])}

    def finish(s):
        return {"report": s.get("report") or s["draft"]}

    for name, fn in (
        ("collect", collect),
        ("write", write),
        ("check", check),
        ("revise", improve),
        ("finish", finish),
    ):
        g.add_node(name, fn)
    g.add_edge(START, "collect")
    g.add_edge("collect", "write")
    g.add_edge("write", "check")
    g.add_conditional_edges(
        "check", lambda s: "finish" if s["critique"]["approved"] else "revise"
    )
    g.add_edge("revise", "finish")
    g.add_edge("finish", END)
    result = g.compile().invoke({"question": r.question})
    r.trace(
        "LangGraph",
        "framework.completed",
        {"runtime": "StateGraph", "approved": result["critique"]["approved"]},
    )
    return result["report"]


def autogen_run(r):
    from autogen_agentchat.agents import BaseChatAgent
    from autogen_agentchat.base import Response
    from autogen_agentchat.messages import TextMessage
    from autogen_agentchat.teams import RoundRobinGroupChat

    class Specialist(BaseChatAgent):
        def __init__(self, name, fn):
            super().__init__(name, name + " research stage")
            self.fn = fn

        @property
        def produced_message_types(self):
            return (TextMessage,)

        async def on_messages(self, messages, cancellation_token):
            previous = [m for m in messages if isinstance(m, TextMessage)]
            output = await asyncio.to_thread(self.fn, previous)
            r.trace(
                self.name,
                "framework.message",
                {"received": [m.source for m in previous], "type": "TextMessage"},
            )
            return Response(
                chat_message=TextMessage(
                    content=json.dumps(output, ensure_ascii=False), source=self.name
                )
            )

        async def on_reset(self, cancellation_token):
            pass

    def latest(messages, role):
        return json.loads(
            next(m.content for m in reversed(messages) if m.source == role)
        )

    agents = [
        Specialist("Scout", lambda _: r.collect(r.question, "Scout", adaptive=r.live)),
        Specialist("Writer", lambda _: r.write()),
        Specialist("Reviewer", lambda m: r.review(latest(m, "Writer"))),
        Specialist(
            "Editor", lambda m: r.write(latest(m, "Writer"), latest(m, "Reviewer"))
        ),
    ]
    team = RoundRobinGroupChat(agents, max_turns=4)
    result = asyncio.run(team.run(task=r.question))
    r.trace(
        "AutoGen",
        "framework.completed",
        {"runtime": "RoundRobinGroupChat", "turns": 4, "reason": result.stop_reason},
    )
    return latest(result.messages, "Editor")
