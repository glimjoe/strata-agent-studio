"""Synthetic Git smart HTTP server for repository API and Chrome checks."""

import argparse
import base64
import json
import os
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from strata.repository import Repository
from strata.server import serve
from strata.store import Store
from strata.studio.research import Research
from strata.studio.workspaces import Workspaces

PAT = "synthetic-pat"
REPLACEMENT = "synthetic-replacement"


def git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args], capture_output=True, text=True, check=True,
    ).stdout.strip()


def source(root, name):
    path = root / name
    path.mkdir(parents=True)
    git(path, "init", "-b", "main")
    git(path, "config", "user.name", "Strata Fixture")
    git(path, "config", "user.email", "fixture@example.invalid")

    def commit(value, marker):
        (path / "evidence.md").write_text(f"{name} fixture evidence {marker}\n")
        (path / "config.json").write_text(json.dumps({"value": value}) + "\n")
        git(path, "add", ".")
        git(path, "commit", "-m", f"{name} {marker}")
        return git(path, "rev-parse", "HEAD")

    first = commit(1, "alpha")
    main = commit(2, "main")
    git(path, "switch", "-c", "feature/topic")
    topic = commit(3, "topic")
    git(path, "switch", "main")
    return path, (first, main, topic)


class RemoteFixture:
    def __init__(self, directory):
        self.root = directory / "remotes"
        self.root.mkdir()
        self.bootstrap, self.local_heads = source(directory, "bootstrap")
        self.a, self.a_heads = source(directory, "alpha-repo")
        self.b, self.b_heads = source(directory, "beta-repo")
        self.paths = ("/team/alpha-repo", "/team/nested/beta-repo")
        for path, repo in zip(self.paths, (self.a, self.b)):
            dest = self.root / (path.removeprefix("/") + ".git")
            dest.parent.mkdir(parents=True, exist_ok=True)
            git(repo, "clone", "--bare", ".", str(dest))
        self.token = PAT
        self.stall = False
        self.release = threading.Event()
        self.request_started = threading.Event()
        self.redirects = []
        self.port = None

    @contextmanager
    def serve(self):
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def dispatch(self):
                url = urlsplit(self.path)
                if url.path.startswith("/redirect/"):
                    self.send_response(302)
                    self.send_header("Location", f"http://localhost:{fixture.port}{fixture.paths[0]}.git/info/refs?{url.query}")
                    self.end_headers()
                    return
                if self.headers.get("Host", "").startswith("localhost:"):
                    fixture.redirects.append(bool(self.headers.get("Authorization")))
                auth = base64.b64encode(("oauth2:" + fixture.token).encode()).decode()
                if not url.path.startswith("/public/") and self.headers.get("Authorization") != "Basic " + auth:
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Basic realm="Strata fixture"')
                    self.end_headers()
                    self.wfile.write(fixture.token.encode())
                    return
                if fixture.stall:
                    fixture.request_started.set()
                    fixture.release.wait(20)
                    return
                path = url.path
                if path.startswith("/public/"):
                    path = path.removeprefix("/public")
                size = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(size)
                env = os.environ | {
                    "GIT_PROJECT_ROOT": str(fixture.root),
                    "GIT_HTTP_EXPORT_ALL": "1",
                    "REQUEST_METHOD": self.command,
                    "PATH_INFO": path,
                    "QUERY_STRING": url.query,
                    "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                    "CONTENT_LENGTH": str(size),
                    "HTTP_GIT_PROTOCOL": self.headers.get("Git-Protocol", ""),
                }
                response = subprocess.run(
                    ["git", "http-backend"], input=body, capture_output=True, env=env,
                    check=True, timeout=15,
                ).stdout
                headers, payload = response.split(b"\r\n\r\n", 1)
                fields = dict(line.decode().split(": ", 1) for line in headers.split(b"\r\n"))
                code = int(fields.pop("Status", "200").split(" ", 1)[0])
                self.send_response(code)
                for name, value in fields.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = do_POST = dispatch

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            self.port = server.server_port
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield self
            finally:
                self.release.set()
                server.shutdown()
                thread.join()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory.resolve()
    root.mkdir(parents=True, exist_ok=True)
    remote = RemoteFixture(root)
    research = Research.execute

    def execute(self):
        if self.question == "Held browser Git lookup":
            deadline = time.monotonic() + 15
            while not (root / "release-browser-run").exists() and time.monotonic() < deadline:
                time.sleep(0.05)
        return research(self)

    Research.execute = execute
    with remote.serve():
        print(json.dumps({"urls": [remote.url(path) for path in remote.paths]}), flush=True)
        repo = Repository(remote.bootstrap)
        state = root / "state"
        workspaces = Workspaces(
            state, repo, root / "unused-key", deployment_root=root / "deployment",
            credential_root=root / "credentials",
        )
        try:
            serve(Store(state), repo, port=0, model=None, demo=False, workspaces=workspaces)
        finally:
            workspaces.close()
