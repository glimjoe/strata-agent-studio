"""One negotiated MCP connection shared by three travel specialists."""

import asyncio
import json
import sys
from pathlib import Path


async def travel_bundle(repo, state, city, live, trace):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    root = Path(__file__).resolve().parents[2]
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-B",
            "-m",
            "strata.studio.mcp_server",
            "--repo",
            str(repo),
            "--state",
            str(state),
        ],
        cwd=str(root),
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        hello = await session.initialize()
        catalog = await session.list_tools()
        tools = {t.name for t in catalog.tools}
        trace(
            "MCP 客户端",
            "mcp.initialize",
            {
                "protocol": hello.protocolVersion,
                "tools": sorted(tools),
                "transport": "stdio",
            },
        )

        async def one(role, name):
            if name not in tools:
                raise ValueError("MCP 服务缺少 " + name)
            args = {"city": city, "live": live}
            trace(role, "tool.call", {"name": name, "arguments": args})
            answer = await session.call_tool(name, args)
            if answer.isError:
                if name == "travel_places":
                    raise ValueError(
                        "MCP 景点查询失败：" + answer.content[0].text[:180]
                    )
                result = {"unavailable": True, "reason": answer.content[0].text[:180]}
            else:
                result = json.loads(answer.content[0].text)
            trace(role, "tool.result", {"name": name, "result": result})
            return result

        return await asyncio.gather(
            one("景点研究员", "travel_places"),
            one("天气研究员", "travel_weather"),
            one("住宿研究员", "travel_lodging"),
        )
