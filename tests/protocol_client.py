"""Independent A2A SDK 0.3 interoperability check against a running Studio."""

import argparse
import asyncio
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, A2AClient
from a2a.types import SendMessageRequest, GetTaskRequest


async def verify(url):
    async with httpx.AsyncClient(trust_env=False, timeout=35) as http:
        card = await A2ACardResolver(http, url).get_agent_card()
        client = A2AClient(http, agent_card=card)
        req = SendMessageRequest.model_validate(
            {
                "id": uuid4().hex,
                "jsonrpc": "2.0",
                "params": {
                    "message": {
                        "kind": "message",
                        "role": "user",
                        "messageId": uuid4().hex,
                        "parts": [{"kind": "text", "text": "ReAct 与证据"}],
                    },
                    "configuration": {"blocking": True},
                },
            }
        )
        response = await client.send_message(req)
        task = response.root.result
        assert task.status.state.value == "completed" and task.artifacts
        again = await client.get_task(
            GetTaskRequest.model_validate(
                {"id": uuid4().hex, "jsonrpc": "2.0", "params": {"id": task.id}}
            )
        )
        assert again.root.result.id == task.id
        print(
            "A2A SDK",
            card.protocol_version,
            "discovery, task and artifact verified",
            task.id,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("url")
    asyncio.run(verify(p.parse_args().url))
