"""HTTP boundary, replayable SSE and the local studio UI."""

import asyncio
import json
import re
import sys
import time
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import protocols
from .model import MODEL, EFFORT
from .knowledge import np
from .providers import PRESETS, endpoints
from .modes import MODES
from .workflow import DEFAULT, KINDS, order

WEB = Path(__file__).with_name("web")
STATIC = {
    "/": ("index.html", "text/html"),
    "/studio": ("index.html", "text/html"),
    "/studio.css": ("studio.css", "text/css"),
    "/studio.js": ("studio.js", "text/javascript"),
    "/model-picker.js": ("model-picker.js", "text/javascript"),
    "/model-settings.js": ("model-settings.js", "text/javascript"),
    "/library-inventory.js": ("library-inventory.js", "text/javascript"),
    "/research-report.js": ("research-report.js", "text/javascript"),
}
TERMINAL = {"failed", "completed", "interrupted", "cancelled"}
MCP_PROBE_TIMEOUT_SECONDS = 20


def catalog(h, workspaces, path, post, data):
    if path == "/studio/api/model-services" and not post:
        h.reply(200, {"presets": PRESETS, "connections": workspaces.providers.list()})
        return True
    if post and path.startswith("/studio/api/model-services/"):
        action = path.removeprefix("/studio/api/model-services/")
        if action == "endpoints":
            result = endpoints(data)
        elif action == "discover":
            result = workspaces.providers.discover(data)
        elif action == "save":
            result = workspaces.providers.save(data)
        elif action == "refresh":
            result = workspaces.providers.refresh(data.get("id"), data.get("version"))
        else:
            raise KeyError()
        h.reply(200, result)
        return True
    if path == "/studio/api/repositories":
        if post:
            h.reply(201, workspaces.add(
                data.get("provider"), data.get("url"), data.get("pat"), data.get("allow_http")
            ))
        else:
            h.reply(200, workspaces.list())
        return True
    match = re.fullmatch(r"/studio/api/repositories/([0-9a-f]{32})/(branches|checkout|pat)", path)
    if match:
        identity, action = match.groups()
        if action == "branches" and not post:
            h.reply(200, workspaces.branches(identity))
        elif action == "checkout" and post:
            h.reply(202, workspaces.checkout(identity, data.get("branch")))
        elif action == "pat" and post:
            h.reply(200, workspaces.replace_pat(identity, data.get("pat")))
        else:
            raise KeyError()
        return True
    return False


def sse(handler, db, rid, after):
    db.run(rid)
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Connection", "close")
    handler.end_headers()
    for _ in range(240):
        state = db.run(rid)
        for event in db.events_after(rid, after):
            after = event["seq"]
            handler.wfile.write(
                f"id: {after}\nevent: trace\ndata: {json.dumps(event)}\n\n".encode()
            )
        if state["status"] in TERMINAL:
            handler.wfile.write(
                (
                    "event: done\ndata: "
                    + json.dumps({"status": state["status"]})
                    + "\n\n"
                ).encode()
            )
            handler.wfile.flush()
            break
        handler.wfile.write(b": heartbeat\n\n")
        handler.wfile.flush()
        with db.wake:
            db.wake.wait(1)
    handler.close_connection = True


async def probe(service):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-B",
            "-m",
            "strata.studio.mcp_server",
            "--repo",
            str(service.repo.path),
            "--state",
            str(service.directory),
            "--head",
            service.repo.head(),
        ],
        cwd=str(WEB.parents[2]),
    )
    async with AsyncExitStack() as stack:
        # End the deadline before closing the session and reaping its child.
        with suppress(TimeoutError):
            async with asyncio.timeout(MCP_PROBE_TIMEOUT_SECONDS):
                r, w = await stack.enter_async_context(stdio_client(params))
                client = await stack.enter_async_context(ClientSession(r, w))
                hi = await client.initialize()
                tools = await client.list_tools()
                resources = await client.list_resources()
                prompts = await client.list_prompts()
                result = await client.call_tool("commit_history", {})
                return {
                    "protocol": hi.protocolVersion,
                    "tools": [t.name for t in tools.tools],
                    "resources": [str(x.uri) for x in resources.resources],
                    "prompts": [p.name for p in prompts.prompts],
                    "result": json.loads(result.content[0].text),
                }
    raise TimeoutError


def handle(h, service, path, post, data, *, scope=""):
    db = service.db
    base = "http://" + h.headers["Host"] + scope
    if not post and path in ("/integrations/openapi.json", "/integrations/n8n.json"):
        from .integrations import api_schema, n8n_workflow

        payload = (api_schema if path.endswith("openapi.json") else n8n_workflow)(base)
        h.reply(200, payload, filename=path.split("/")[-1])
        return True
    if post and path == "/integrations/research":
        rid = service.submit(
            {
                "question": data.get("question"),
                "mode": "react",
                "backend": data.get("backend", "local"),
            }
        )
        deadline = time.monotonic() + 90
        while (row := db.run(rid))[
            "status"
        ] not in TERMINAL and time.monotonic() < deadline:
            with db.wake:
                db.wake.wait(0.2)
        artifact = row["result"] or {}
        h.reply(
            200,
            {
                "id": rid,
                "status": row["status"],
                "answer": artifact.get("answer", ""),
                "citations": artifact.get("citations", []),
                "error": row["error"],
                "result_url": base + "/studio/api/runs/" + rid,
            },
        )
        return True
    if not post and path in STATIC:
        name, media = STATIC[path]
        h.reply(200, (WEB / name).read_bytes(), media)
        return True
    if not post and path == "/git":
        h.reply(200, (WEB.parents[1] / "static/index.html").read_bytes(), "text/html")
        return True
    if not post and path == "/.well-known/agent-card.json":
        h.reply(200, protocols.card(base))
        return True
    if not post and path == "/.well-known/agent-descriptions":
        h.reply(200, protocols.discovery(base, db.objects("agent")))
        return True
    match = re.fullmatch(r"/agents/(research|travel)/(ad|card)\.json", path)
    if not post and match:
        agent, kind = match.groups()
        h.reply(
            200,
            (protocols.description if kind == "ad" else protocols.card)(base, agent),
        )
        return True
    custom = re.fullmatch(r"/agents/([a-z][a-z0-9-]{1,35})/ad.json", path)
    if not post and custom:
        registered = db.get("agent", custom[1])
        if not registered:
            raise KeyError()
        h.reply(200, protocols.registered_description(base, custom[1], registered))
        return True
    match = re.fullmatch(r"/a2a/(research|travel)", path)
    if post and match:
        h.reply(200, protocols.rpc(service, match[1], data))
        return True
    if not path.startswith("/studio/api/"):
        return False
    route = path[len("/studio/api/") :]
    q = parse_qs(urlsplit(h.path).query)

    def arg(name, fallback=""):
        return q.get(name, [fallback])[0]

    if route == "overview" and not post:
        with service.indexed() as snapshot:
            index = db.get("workspace", "index")
        mode_labels = {key: mode.label for key, mode in MODES.items() if mode.available()}
        result = {
            "repo": service.binding.name,
            "repository_id": snapshot.repository_id,
            "repository_provider": service.binding.provider,
            "repository_url": service.repository_url,
            "branch": snapshot.branch,
            "head": snapshot.head,
            "index": index,
            "modes": list(mode_labels),
            "mode_labels": mode_labels,
            "model": MODEL,
            "effort": EFFORT,
            "configured": bool(service.model.key),
            "model_services": service.providers.menu() if service.providers else [],
            "retrieval": "BM25 + LSA / RRF" if np is not None else "BM25",
            "runs": db.list_runs(),
            "memory_count": len(db.memories("workspace")),
            "tools": service.tools.specs(True),
            "default_graph": DEFAULT,
            "operators": KINDS,
        }
    elif route == "runs" and post:
        rid = service.submit(data)
        h.reply(202, db.run(rid))
        return True
    elif match := re.fullmatch(
        r"runs/([0-9a-f]{32})(?:/(events|stream|cancel|resume|export|predict))?", route
    ):
        rid, action = match.groups()
        if not post and action == "stream":
            sse(
                h,
                db,
                rid,
                max(int(arg("after", "0")), int(h.headers.get("Last-Event-ID", "0"))),
            )
            return True
        if not post and action is None:
            result = db.run(rid)
        elif not post and action == "events":
            db.run(rid)
            result = db.events_after(rid, int(arg("after", "0")))
        elif not post and action == "export":
            row = db.run(rid)
            value = row["result"] or {}
            body = value.get("answer") or json.dumps(
                value, indent=2, ensure_ascii=False
            )
            sources = "\n".join(
                "- [" + r["id"] + "] " + r["title"] + " · " + r["source"]
                for r in value.get("sources", [])
            )
            selection = row["request"].get("selection")
            model_line = ""
            if selection:
                model_line = (f"\n- 模型服务 {selection['name']} · {selection['protocol']} · {selection['model']}"
                              f" · {selection['effort'] or '服务默认'}")
                if value.get("models"):
                    model_line += "\n- 实际模型 " + "、".join(value["models"])
                if usage := value.get("usage"):
                    model_line += f"\n- 用量 输入 {usage['input']} / 输出 {usage['output']} tokens"
            h.reply(
                200,
                "# "
                + row["request"]["question"]
                + "\n\n"
                + "- 分支 " + (row["request"].get("branch") or "未知")
                + "\n- 固定 HEAD " + row["request"]["head"] + model_line
                + "\n\n"
                + body
                + "\n\n"
                + sources
                + "\n",
                "text/markdown",
                "strata-" + rid[:8] + ".md",
            )
            return True
        elif post and action == "cancel":
            result = service.cancel(rid)
        elif post and action == "resume":
            result = service.resume(rid)
        elif post and action == "predict":
            from .training import predict

            row = db.run(rid)
            if row["kind"] != "training" or row["status"] != "completed":
                raise ValueError("缺少已完成的策略检查点")
            # Initializing the checkpoint model also consumes the CPU RNG.
            with service.train_lock:
                result = predict(service.directory, rid, data["text"][:200])
        else:
            raise KeyError()
    elif route == "search" and not post:
        with service.indexed() as snapshot:
            result = service.kb.search(arg("q"), 8, head=snapshot.head)
    elif route == "documents" and not post:
        with service.indexed() as snapshot:
            result = service.kb.docs(snapshot.head, metadata_only=True)
            if arg("inventory") == "1":
                result = {"repo": service.binding.name, "branch": snapshot.branch,
                          "index": db.get("workspace", "index"), "documents": result}
    elif route == "documents" and post:
        result = service.kb.upload(data.get("title"), data.get("body"))
    elif route == "reindex" and post:
        result = service.reindex()
    elif route == "memories" and not post:
        result = db.memories("workspace")
    elif route == "memories" and post:
        body = data.get("body")
        if not isinstance(body, str) or not 1 <= len(body.strip()) <= 3000:
            raise ValueError("请输入 1 到 3000 字记忆")
        result = {
            "id": db.memory("workspace", data.get("kind", "semantic"), body, "user")
        }
    elif route == "graphs" and not post:
        result = db.objects("graph")
    elif route == "graphs" and post:
        order(data)
        name = data.get("name", "")
        if not isinstance(name, str) or not 1 <= len(name) <= 80:
            raise ValueError("请填写图名称")
        result = db.put("graph", name, data)
    elif route == "town" and not post:
        result = service.town.read()
    elif route == "town/tick" and post:
        result = service.town.tick()
    elif route == "town/speak" and post:
        result = service.town.speak(
            data.get("resident"), data.get("message"), data.get("backend", "local")
        )
    elif route == "agents" and post:
        result = protocols.register(db, data)
    elif route == "gaia-grade" and post:
        from .benchmarks import gaia_grade

        result = gaia_grade(data.get("truth"), data.get("predictions"))
    elif route == "compare" and post:
        from .benchmarks import compare

        result = compare(service, data.get("first"), data.get("second"))
    elif route == "mcp-probe" and post:
        try:
            result = asyncio.run(probe(service))
        except TimeoutError:
            h.reply(
                504, {"error": f"MCP 探测超时（{MCP_PROBE_TIMEOUT_SECONDS} 秒），请重试。"}
            )
            return True
    else:
        raise KeyError()
    h.reply(200, result)
    return True
