"""A loopback-only workspace for one repository."""
import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import engine, impact
from .compare import compare
from .demo import QUESTIONS
from .report import markdown, present

STATIC = Path(__file__).with_name("static")
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/impact.js": ("impact.js", "text/javascript"),
          "/compare.js": ("compare.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def serve(store, repo, *, port, model, demo, launch=False, studio=None, workspaces=None):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, media="application/json", filename=None):
            if media == "application/json":
                body = json.dumps(body, ensure_ascii=True).encode()
            elif isinstance(body, str):
                body = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", media + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.dispatch(False)

        def do_POST(self):
            self.dispatch(True)

        def dispatch(self, mutating):
            try:
                port = self.server.server_port
                if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                    return self.reply(403, {"error": "仅接受本机访问"})
                origin = self.headers.get("Origin")
                if origin and origin != "http://" + self.headers["Host"]:
                    return self.reply(403, {"error": "请求来源不匹配"})
                path = urlsplit(self.path).path
                scope, workspace_id = "", None
                if path == "/w" or path.startswith("/w/"):
                    scoped = re.fullmatch(r"(/w/([0-9a-f]{32}))(/.*)", path)
                    if not scoped or workspaces is None:
                        raise KeyError()
                    scope, workspace_id, path = scoped.groups()
                if mutating:
                    if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                        return self.reply(415, {"error": "请求需为 JSON"})
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= length <= (65536 if studio or workspaces else 16384):
                        return self.reply(413, {"error": "请求长度不合法"})
                    data = json.loads(self.rfile.read(length))
                    if not isinstance(data, dict):
                        raise ValueError("请求必须是对象")
                else:
                    data = {}
                if workspaces:
                    from .studio.http import catalog
                    if not scope and catalog(self, workspaces, path, mutating, data):
                        return
                active = workspaces.resolve(workspace_id) if workspaces else studio
                if active:
                    from .studio.http import handle
                    if handle(self, active, path, mutating, data, scope=scope):
                        return
                git_repo, git_store = (active.repo, active.db) if active else (repo, store)
                if not mutating and path in ASSETS:
                    name, media = ASSETS[path]
                    return self.reply(200, (STATIC / name).read_bytes(), media)
                if not mutating and path == "/api/workspace":
                    if workspaces:
                        with active.binding.capture() as snapshot:
                            result = {"name": active.binding.name, "head": snapshot.head,
                                      "repository_id": snapshot.repository_id, "branch": snapshot.branch}
                    else:
                        result = {"name": git_repo.path.name, "head": git_repo.head()}
                    return self.reply(200, result | {"path": str(git_repo.path),
                        "demo": demo, "model": model, "questions": QUESTIONS if demo else [],
                        "recent": git_store.recent(git_repo.path)})
                if not mutating and path == "/api/compare/commits":
                    if active:
                        with active.binding.capture() as snapshot:
                            commits, _ = git_repo.history(snapshot.head, 64)
                    else:
                        commits, _ = git_repo.history(git_repo.head(), 64)
                    return self.reply(200, list(reversed(commits)))
                if not mutating and path == "/api/impact/refs":
                    return self.reply(200, impact.refs(git_repo))
                if mutating and path == "/api/impact":
                    return self.reply(200, impact.analyze(git_repo, data.get("base"), data.get("head")))
                if mutating and path == "/api/compare":
                    return self.reply(200, compare(git_repo, data.get("base"), data.get("head"),
                                                   data.get("path"), data.get("pointer", "")))
                if mutating and path == "/api/runs":
                    options = {"target": data.get("target"), "model": model, "window": data.get("window", 64)}
                    state = active.start_git(data.get("question"), **options) if active else engine.start(
                        git_store, git_repo, data.get("question"), **options
                    )
                    return self.reply(201, present(git_store, state))
                match = re.fullmatch(r"/api/runs/([a-f0-9]{32})(?:/(step|target|report\.md))?", path)
                if not match:
                    raise KeyError()
                rid, action = match.groups()
                if mutating and type(data.get("version")) is not int:
                    raise ValueError("缺少检查点版本")
                if mutating and action == "step":
                    state = engine.step(git_store, rid, data["version"], git_repo.path)
                elif mutating and action == "target":
                    state = engine.choose(git_store, rid, data.get("target"), data["version"], git_repo.path)
                elif not mutating and action in (None, "report.md"):
                    state = git_store.read(rid, git_repo.path)
                    if action:
                        return self.reply(200, markdown(state), "text/markdown", "strata-" + rid[:8] + ".md")
                else:
                    raise KeyError()
                self.reply(200, present(git_store, state))
            except (BrokenPipeError,ConnectionResetError):
                return
            except KeyError:
                self.reply(404, {"error": "调查或路径不存在"})
            except (TypeError, ValueError, OSError) as exc:
                self.reply(400, {"error": str(exc)})
            except Exception as exc:
                print(f"请求失败：{type(exc).__name__}: {exc}", file=sys.stderr)
                self.reply(500, {"error": "调查中断，可从上一检查点重试"})

        def log_message(self, fmt, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}"
        print(f"Strata · {repo.path.name}\n{url}", flush=True)
        if launch:
            threading.Timer(.25, webbrowser.open, args=(url,)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
