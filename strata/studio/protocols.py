"""A2A v0.3 JSON-RPC task binding and ANP local discovery profile."""

import json
import time
from uuid import uuid4

CONTEXT = {
    "@vocab": "https://schema.org/",
    "ad": "https://agent-network-protocol.com/ad#",
}
AGENTS = {"research": "证据研究员", "travel": "旅行规划师"}


def card(base, agent="research"):
    travel = agent == "travel"
    return {
        "name": AGENTS[agent],
        "description": "查询地方行程" if travel else "检索资料并产出可复核报告",
        "url": base + "/a2a/" + agent,
        "version": "2.0.0",
        "protocolVersion": "0.3.0",
        "preferredTransport": "JSONRPC",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "skills": [
            {
                "id": agent,
                "name": AGENTS[agent],
                "description": "本地工作区任务",
                "tags": [agent],
                "examples": ["成都" if travel else "解释 ReAct 的证据循环"],
            }
        ],
    }


def discovery(base, additional=()):
    return {
        "@context": CONTEXT,
        "@type": "CollectionPage",
        "url": base + "/.well-known/agent-descriptions",
        "items": [
            {
                "@type": "ad:AgentDescription",
                "name": name,
                "@id": base + f"/agents/{slug}/ad.json",
            }
            for slug, name in AGENTS.items()
        ]
        + [
            {
                "@type": "ad:AgentDescription",
                "name": r["value"]["name"],
                "@id": base + "/agents/" + r["id"] + "/ad.json",
            }
            for r in additional
        ],
    }


def description(base, slug):
    if slug not in AGENTS:
        raise KeyError(slug)
    return {
        "@context": CONTEXT,
        "@type": "ad:AgentDescription",
        "@id": base + f"/agents/{slug}/ad.json",
        "name": AGENTS[slug],
        "description": card(base, slug)["description"],
        "interfaces": [
            {
                "@type": "ad:StructuredInterface",
                "protocol": "JSON-RPC 2.0",
                "url": base + "/a2a/" + slug,
                "description": "A2A v0.3 task endpoint",
            }
        ],
    }


def task(run):
    state = {
        "queued": "submitted",
        "running": "working",
        "cancelling": "working",
        "cancelled": "canceled",
        "completed": "completed",
        "interrupted": "input-required",
        "failed": "failed",
    }[run["status"]]
    t = {
        "kind": "task",
        "id": run["id"],
        "contextId": run["request"].get("context_id") or run["id"],
        "status": {"state": state},
    }
    if run["result"] is not None:
        data = run["result"]
        t["artifacts"] = [
            {
                "artifactId": run["id"],
                "name": "任务结果",
                "parts": [
                    {
                        "kind": "text",
                        "text": data.get("answer")
                        or json.dumps(data, ensure_ascii=False),
                    }
                ],
            }
        ]
    return t


def rpc(service, agent, body):
    ident = body.get("id")

    def error(code, msg):
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": msg}}

    if body.get("jsonrpc") != "2.0" or agent not in AGENTS:
        return error(-32600, "Invalid Request")
    method = body.get("method")
    p = body.get("params", {})
    try:
        if method == "message/send":
            m = p["message"]
            if m["role"] != "user" or not m.get("messageId"):
                return error(-32602, "Expected user Message and messageId")
            question = "\n".join(
                part["text"] for part in m["parts"] if part.get("kind") == "text"
            ).strip()
            if not question:
                return error(-32602, "A text part is required")
            key = agent + ":" + str(m["messageId"])[:160]
            with service.protocol_lock:
                previous = service.db.get("a2a-message", key)
                if previous:
                    rid = previous["id"]
                else:
                    req = {
                        "question": question,
                        "kind": agent,
                        "mode": "plan",
                        "backend": "local",
                        "city": question,
                        "context_id": m.get("contextId") or uuid4().hex,
                        "a2a_agent": agent,
                    }
                    rid = service.submit(req)
                    service.db.put("a2a-message", key, {"id": rid})
            if p.get("configuration", {}).get("blocking", True):
                limit = time.monotonic() + 75
                while (
                    service.db.run(rid)["status"] in ("queued", "running")
                    and time.monotonic() < limit
                ):
                    time.sleep(0.05)
        elif method in ("tasks/get", "tasks/cancel"):
            rid = p["id"]
            if service.db.run(rid)["request"].get("a2a_agent") != agent:
                return error(-32001, "Task not found")
            if method == "tasks/cancel":
                if service.db.run(rid)["status"] not in ("queued", "running"):
                    return error(-32002, "Task cannot be canceled")
                service.cancel(rid)
        else:
            return error(-32601, "Method not found")
        return {"jsonrpc": "2.0", "id": ident, "result": task(service.db.run(rid))}
    except KeyError:
        return error(
            -32001 if method in ("tasks/get", "tasks/cancel") else -32602,
            "Missing task or argument",
        )
    except (ValueError, TypeError, AttributeError):
        return error(-32602, "Invalid params")


def register(db, data):
    import re
    from urllib.parse import urlsplit

    slug = data.get("id", "")
    name = data.get("name", "")
    url = data.get("url", "")
    if (
        not isinstance(slug, str)
        or not re.fullmatch("[a-z][a-z0-9-]{1,35}", slug)
        or slug in AGENTS
    ):
        raise ValueError("服务 ID 需为唯一的小写英文标识，内置服务不能覆盖")
    if (
        not isinstance(name, str)
        or not 1 <= len(name) <= 80
        or not isinstance(url, str)
        or len(url) > 500
    ):
        raise ValueError("名称或接口地址无效")
    parts = urlsplit(url)
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.username
        or parts.password
    ):
        raise ValueError("请输入不含凭据的 HTTP(S) 服务地址")
    return db.put("agent", slug, {"name": name, "url": url})


def registered_description(base, slug, record):
    return {
        "@context": CONTEXT,
        "@type": "ad:AgentDescription",
        "@id": base + "/agents/" + slug + "/ad.json",
        "name": record["name"],
        "interfaces": [
            {
                "@type": "ad:StructuredInterface",
                "protocol": "JSON-RPC 2.0",
                "url": record["url"],
            }
        ],
    }
