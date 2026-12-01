"""SDK subprocess; receives only the question and explicitly returned artifacts."""

import asyncio
import json
import sys
import time
from uuid import uuid4

count = 0


def call(op, role, **payload):
    global count
    count += 1
    print("STRATA_RPC " + json.dumps({"op": op, "role": role, **payload}), flush=True)
    return json.loads(sys.stdin.readline())


def agentscope(question):
    from agentscope.agent import AgentBase
    from agentscope.message import Msg
    from agentscope.pipeline import MsgHub

    class Member(AgentBase):
        def __init__(self, name, op):
            super().__init__()
            self.name = name
            self.op = op
            self.inbox = []

        async def observe(self, msg):
            self.inbox.extend(msg if isinstance(msg, list) else [msg])

        async def reply(self, msg=None):
            received = [m.name for m in self.inbox]
            task = question
            for m in self.inbox:
                if m.name == "Planner":
                    task = json.loads(m.content)[0]
            result = call(self.op, self.name, task=task, received=received)
            return Msg(self.name, json.dumps(result, ensure_ascii=False), "assistant")

    async def run():
        members = [
            Member("Planner", "plan"),
            Member("Researcher", "investigate"),
            Member("Reviewer", "review"),
            Member("Editor", "revise"),
        ]
        async with MsgHub(participants=members):
            for member in members:
                await member()

    asyncio.run(run())


def camel(question):
    from camel.models import BaseModelBackend
    from camel.societies import RolePlaying
    from camel.utils.token_counting import BaseTokenCounter
    from openai.types.chat import ChatCompletion

    class Counter(BaseTokenCounter):
        def count_tokens_from_messages(self, messages):
            return sum(len(str(m.get("content", ""))) for m in messages)

        def encode(self, text):
            return list(map(ord, text))

        def decode(self, token_ids):
            return "".join(map(chr, token_ids))

    class Model(BaseModelBackend):
        def __init__(self, role):
            super().__init__(
                "strata-host", model_config_dict={}, token_counter=Counter()
            )
            self.role = role
            self.turn = 0

        @property
        def token_counter(self):
            return self._token_counter

        def _run(self, messages, response_format=None, tools=None):
            op = (
                ("plan", "review")
                if self.role == "Director"
                else ("investigate", "revise")
            )[min(1, self.turn)]
            self.turn += 1
            previous = messages[-1].get("content", "") if messages else question
            try:
                directive = json.loads(previous)
                task = (
                    directive[0]
                    if isinstance(directive, list) and directive
                    else question
                )
            except (ValueError, TypeError):
                task = question
            value = call(
                op, self.role, task=task, received=[m.get("role", "") for m in messages]
            )
            return ChatCompletion(
                id=uuid4().hex,
                model="strata-host",
                created=int(time.time()),
                object="chat.completion",
                choices=[
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(value, ensure_ascii=False),
                        },
                    }
                ],
            )

        async def _arun(self, messages, response_format=None, tools=None):
            return self._run(messages, response_format, tools)

    society = RolePlaying(
        assistant_role_name="Evidence writer",
        user_role_name="Research director",
        task_prompt=question,
        with_task_specify=False,
        assistant_agent_kwargs={"model": Model("Writer"), "token_limit": 32000},
        user_agent_kwargs={"model": Model("Director"), "token_limit": 32000},
    )
    msg = society.init_chat()
    for _ in range(2):
        assistant, user = society.step(msg)
        if assistant.terminated or user.terminated:
            raise ValueError("CAMEL 对话提前终止")
        msg = assistant.msg


RUNNERS = {"camel": camel, "agentscope": agentscope}

if __name__ == "__main__":
    q = json.loads(sys.stdin.readline())["question"]
    RUNNERS[sys.argv[1]](q)
    print("STRATA_RPC " + json.dumps({"op": "done", "count": count}), flush=True)
