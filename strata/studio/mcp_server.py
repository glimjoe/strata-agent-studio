"""Run with python -m strata.studio.mcp_server --repo PATH --state DIRECTORY."""

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from ..repository import Repository
from .db import Database
from .knowledge import Knowledge
from .tools import Registry
from .travel import TravelService


def create(repo_path, state, *, head=None, repository_id=None, branch=None):
    server = FastMCP("Strata Studio")
    repo = Repository(repo_path)
    if head is not None and (
        not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head)
        or repo.git("rev-parse", "--verify", head + "^{commit}").decode().strip() != head
    ):
        raise ValueError("MCP 所需的固定提交不可用")
    db = Database(state)
    kb = Knowledge(db)
    registry = Registry(db, kb, repo)

    def call(name, args):
        return json.dumps(
            registry.call(
                name, args, head=head or repo.head(), scope="workspace",
                repository_id=repository_id, branch=branch,
            ),
            ensure_ascii=False,
        )

    @server.tool()
    def search_sources(query: str) -> str:
        """Search citable chunks of indexed project documents."""
        return call("search_sources", {"query": query})

    @server.tool()
    def commit_history() -> str:
        """Read first-parent Git commits."""
        return call("commit_history", {})

    @server.tool()
    def trace_target(target: str) -> str:
        """Trace a file#/pointer or file::text through Git history."""
        return call("trace_target", {"target": target})

    @lru_cache(maxsize=8)
    def travel(city, live):
        return TravelService(city, live)

    @server.tool()
    def travel_places(city: str, live: bool = False) -> str:
        """Discover places and geographic coordinates."""
        provider = travel(city, live)
        return json.dumps(
            {"places": provider.places(), "center": provider.center}, ensure_ascii=False
        )

    @server.tool()
    def travel_weather(city: str, live: bool = False) -> str:
        """Retrieve destination weather with source information."""
        return json.dumps(travel(city, live).weather(), ensure_ascii=False)

    @server.tool()
    def travel_lodging(city: str, live: bool = False) -> str:
        """Retrieve accommodation options or explicit fixture estimates."""
        return json.dumps(travel(city, live).lodging(), ensure_ascii=False)

    @server.resource("strata://workspace")
    def workspace() -> str:
        return json.dumps({"repo": repo.path.name, "head": head or repo.head()})

    @server.prompt()
    def research(topic: str) -> str:
        return "检索可引用来源，核对原文后回答：" + topic

    return server


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--head")
    p.add_argument("--repository-id")
    p.add_argument("--branch")
    args = p.parse_args()
    create(
        args.repo, args.state, head=args.head, repository_id=args.repository_id, branch=args.branch
    ).run(transport="stdio")
