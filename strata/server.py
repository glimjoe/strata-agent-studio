"""A loopback-only workspace for one repository."""
import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import engine
from .demo import QUESTIONS
from .report import markdown, present

STATIC = Path(__file__).with_name("static")
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def serve(store, repo, *, port, model, demo, launch=False, studio=None):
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
                if mutating:
                    if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                        return self.reply(415, {"error": "请求需为 JSON"})
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= length <= (65536 if studio else 16384):
                        return self.reply(413, {"error": "请求长度不合法"})
                    data = json.loads(self.rfile.read(length))
                    if not isinstance(data, dict):
                        raise ValueError("请求必须是对象")
                else:
                    data = {}
                if studio:
                    from .studio.http import handle
                    if handle(self,studio,path,mutating,data):
                        return
                if not mutating and path in ASSETS:
                    name, media = ASSETS[path]
                    return self.reply(200, (STATIC / name).read_bytes(), media)
                if not mutating and path == "/api/workspace":
                    return self.reply(200, {"name": repo.path.name, "path": str(repo.path),
                        "head": repo.head(), "demo": demo, "model": model, "questions": QUESTIONS if demo else [],
                        "recent": store.recent(repo.path)})
                if mutating and path == "/api/runs":
                    state = engine.start(store, repo, data.get("question"), target=data.get("target"),
                                         model=model, window=data.get("window", 64))
                    return self.reply(201, present(store, state))
                match = re.fullmatch(r"/api/runs/([a-f0-9]{32})(?:/(step|target|report\.md))?", path)
                if not match:
                    raise KeyError()
                rid, action = match.groups()
                if mutating and type(data.get("version")) is not int:
                    raise ValueError("缺少检查点版本")
                if mutating and action == "step":
                    state = engine.step(store, rid, data["version"], repo.path)
                elif mutating and action == "target":
                    state = engine.choose(store, rid, data.get("target"), data["version"], repo.path)
                elif not mutating and action in (None, "report.md"):
                    state = store.read(rid, repo.path)
                    if action:
                        return self.reply(200, markdown(state), "text/markdown", "strata-" + rid[:8] + ".md")
                else:
                    raise KeyError()
                self.reply(200, present(store, state))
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
