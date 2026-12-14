import json
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from repository_fixture import PAT, REPLACEMENT, RemoteFixture, git
from strata import server
from strata.repository import Repository
from strata.store import Store
from strata.studio.git_process import GitOperation
from strata.studio.workspaces import Workspaces


class RepositoryWorkspacesTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp)
        self.remote = self.enterContext(RemoteFixture(self.root).serve())
        self.repo = Repository(self.remote.bootstrap)
        self.workspaces = self.open_workspaces()
        self.addCleanup(self.close_workspaces)

    def open_workspaces(self):
        return Workspaces(
            self.root / "state", self.repo, self.root / "unused-key",
            deployment_root=self.root / "deployment", credential_root=self.root / "credentials",
        )

    def close_workspaces(self):
        if self.workspaces:
            self.workspaces.close()
            self.workspaces = None

    def add(self, index=0, pat=PAT):
        return self.workspaces.add(
            "gitlab", self.remote.url(self.remote.paths[index]), pat, allow_http=True
        )["id"]

    def entry(self, identity):
        return next(row for row in self.workspaces.list() if row["id"] == identity)

    def wait_for(self, find, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if value := find():
                return value
            time.sleep(0.04)
        self.fail("operation did not finish")

    def wait_checkout(self, identity, operation):
        def finished():
            entry = self.entry(identity)
            current = entry["operation"]
            return entry if current["id"] == operation["id"] and current["status"] != "running" else None

        return self.wait_for(finished)

    def pull(self, identity, branch="main", status="completed"):
        operation = self.workspaces.checkout(identity, branch)
        result = self.wait_checkout(identity, operation)
        self.assertEqual(result["operation"]["status"], status, result["operation"])
        return result

    def test_credentials_urls_and_authenticated_fetch(self):
        url = self.remote.url(self.remote.paths[0])
        for bad in (url + "?trace=yes", url + "#token", url.replace("//", "//oauth2:x@"),
                    url.replace("http", "file"), url + "/../other"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.workspaces.add("gitlab", bad, PAT, allow_http=True)
        with self.assertRaisesRegex(ValueError, "明文"):
            self.workspaces.add("gitlab", url, PAT)
        with self.assertRaisesRegex(ValueError, "匿名"):
            self.workspaces.add("github", "https://github.com/org/project", PAT)
        public = self.workspaces.add("github", "https://GitHub.com/Org/Project.git")
        self.assertEqual(public["url"], "https://github.com/org/project")
        self.assertFalse(public["has_pat"])
        with self.assertRaisesRegex(ValueError, "凭据目录"):
            self.workspaces.credentials.directory = self.root / "state" / "keys-too-close"
            self.workspaces.add("gitlab", url, PAT, allow_http=True)
        self.workspaces.credentials.directory = self.root / "credentials"

        identity = self.add(pat="synthetic-wrong")
        with self.assertRaisesRegex(ValueError, "凭据"):
            self.workspaces.branches(identity)
        self.assertIsNone(self.pull(identity, status="failed")["active"])
        update = self.workspaces.replace_pat(identity, PAT)
        self.assertTrue(update["has_pat"])
        self.assertNotIn(PAT, json.dumps(update))
        self.assertEqual(
            self.workspaces.branches(identity)["branches"], ["feature/topic", "main"]
        )
        active = self.pull(identity)["active"]
        checkout = Path(active["checkout_path"])
        self.assertEqual(git(checkout, "rev-parse", "HEAD"), self.remote.a_heads[1])
        self.assertEqual(git(checkout, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(git(checkout, "rev-parse", "--is-shallow-repository"), "false")
        keydir = self.root / "credentials"
        self.assertEqual(keydir.stat().st_mode & 0o777, 0o700)
        self.assertEqual((keydir / "repository-pat.key").stat().st_mode & 0o777, 0o600)
        self.remote.token = REPLACEMENT
        new_entry = self.workspaces.replace_pat(identity, REPLACEMENT)
        self.assertNotIn(REPLACEMENT, json.dumps(new_entry))
        self.assertEqual(self.workspaces.branches(identity)["branches"], ["feature/topic", "main"])
        for file in (self.root / "state").glob("repositories.sqlite3*"):
            saved = file.read_bytes()
            for token in (PAT, REPLACEMENT, "synthetic-wrong"):
                self.assertNotIn(token.encode(), saved)
        store = self.workspaces.resolve(identity).repo
        config = (store.path / "config").read_text()
        self.assertNotIn(REPLACEMENT, config)
        self.assertNotIn("url", config)
        (keydir / "repository-pat.key").rename(self.root / "previous-key")
        self.assertEqual(self.workspaces.resolve(identity).repo.head(), active["head"])
        with self.assertRaisesRegex(ValueError, "重新录入"):
            self.workspaces.branches(identity)
        self.workspaces.replace_pat(identity, REPLACEMENT)
        self.assertEqual(self.workspaces.branches(identity)["branches"], ["feature/topic", "main"])

        with self.workspaces.binding(identity).acquire_lease() as lease:
            git_operation = GitOperation(lease, self.workspaces.stopped, 5)
            output = git_operation.run("ls-remote", "--heads", "--", self.remote.url("/public" + self.remote.paths[0] + ".git"))
            self.assertIn(b"refs/heads/main", output)
        redirect = self.workspaces.add(
            "gitlab", self.remote.url("/redirect/project"), PAT, allow_http=True
        )
        with self.assertRaises(ValueError):
            self.workspaces.branches(redirect["id"])
        self.assertEqual(self.remote.redirects, [])

    def test_failure_dirty_tree_force_update_and_old_git_review(self):
        identity = self.add()
        old = self.pull(identity)["active"]
        path = Path(old["checkout_path"])
        old_content = (path / "evidence.md").read_text()
        service = self.workspaces.resolve(identity)
        run = service.start_git("查字段", target="config.json#/value")
        from strata.engine import advance

        run = advance(service.db, run, 20)
        self.assertEqual(run["branch"], "main")
        self.assertEqual(run["repository_id"], identity)
        self.assertEqual(run["head"], old["head"])
        self.assertEqual(self.pull(identity, "missing", "failed")["active"], old)
        (path / "evidence.md").write_text("user work\n")
        failed = self.pull(identity, "feature/topic", "failed")
        self.assertIn("未提交修改", failed["operation"]["error"])
        self.assertEqual(failed["active"], old)
        self.assertEqual((path / "evidence.md").read_text(), "user work\n")
        (path / "evidence.md").write_text(old_content)
        current = self.pull(identity, "feature/topic")["active"]
        self.assertEqual(service.repo.head(), self.remote.a_heads[2])
        self.assertEqual(self.workspaces.resolve(identity), service)
        remote = self.remote.root / "team/alpha-repo.git"
        git(remote, "update-ref", "refs/heads/main", self.remote.a_heads[0])
        rewound = self.pull(identity)["active"]
        self.assertEqual(rewound["head"], self.remote.a_heads[0])
        self.wait_for(lambda: not path.exists())
        self.assertTrue(Path(current["checkout_path"]).exists())
        self.assertEqual(git(service.repo.path, "rev-parse", "refs/strata/pins/" + old["head"]), old["head"])
        reply = subprocess.run(
            [sys.executable, "-B", "strata.py", "--state", str(service.directory), "verify", run["id"]],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(reply.stdout), {"observations": 2, "mismatches": []})

    def test_server_death_leaves_usable_tree_and_bounded_git_lease(self):
        identity = self.add()
        old = self.pull(identity)["active"]
        self.close_workspaces()
        self.remote.stall = True
        code = """
import sys, time
from pathlib import Path
from strata.repository import Repository
from strata.studio import workspaces as w
root, identity = Path(sys.argv[1]), sys.argv[2]
w.CHECKOUT_TIMEOUT = 3
spaces = w.Workspaces(root / "state", Repository(root / "bootstrap"), root / "unused-key",
    deployment_root=root / "deployment", credential_root=root / "credentials")
spaces.checkout(identity, "feature/topic")
time.sleep(30)
"""
        with subprocess.Popen([sys.executable, "-B", "-c", code, str(self.root), identity]) as app:
            try:
                self.assertTrue(self.remote.request_started.wait(5))
            finally:
                app.kill()
                app.wait()
        self.workspaces = self.open_workspaces()
        with self.assertRaisesRegex(ValueError, "已有 Git 操作"):
            self.workspaces.checkout(identity, "feature/topic")
        self.assertEqual(self.workspaces.resolve(identity).repo.head(), old["head"])
        operation = self.entry(identity)["operation"]
        failed = self.wait_checkout(identity, operation)
        self.assertEqual(failed["active"], old)
        self.assertIn("中断", failed["operation"]["error"])
        self.remote.stall = False
        self.remote.release.set()
        self.assertEqual(self.pull(identity, "feature/topic")["active"]["head"], self.remote.a_heads[2])

    def test_scoped_http_isolation_protocols_and_restart(self):
        a, b = self.add(), self.add(1)
        for identity in (a, b):
            self.pull(identity)
        port = self.start_http()
        wa, wb = f"/w/{a}", f"/w/{b}"
        api = "/studio/api"
        a_overview = self.request(port, wa + api + "/overview")
        b_overview = self.request(port, wb + api + "/overview")
        boot = self.request(port, api + "/overview")
        self.assertEqual((a_overview["repository_id"], b_overview["repository_id"]), (a, b))
        self.assertEqual(boot["head"], self.repo.head())
        self.assertEqual(self.request(port, f"/w/{boot['repository_id']}" + api + "/overview")["repo"], "bootstrap")
        self.request(port, "/w/" + "0" * 32 + api + "/overview", status=404)
        self.request(port, wa + api + "/repositories", status=404)
        self.request(port, wa + api + "/documents", {"title": "private alpha", "body": "only alpha"})
        self.request(port, wa + api + "/memories", {"body": "alpha memory"})
        self.assertIn("private alpha", json.dumps(self.request(port, wa + api + "/documents")))
        self.assertNotIn("private alpha", json.dumps(self.request(port, wb + api + "/documents")))
        self.assertEqual(self.request(port, wb + api + "/memories"), [])

        revisions = self.request(port, wa + "/api/compare/commits")
        self.assertEqual(revisions[0]["sha"], a_overview["head"])
        target = {"base": revisions[-1]["sha"], "head": revisions[0]["sha"],
                  "path": "config.json", "pointer": "/value"}
        compared = self.request(port, wa + "/api/compare", target)
        self.assertEqual((compared["base"]["display"], compared["head"]["display"]), ("1", "2"))
        refs = self.request(port, wa + "/api/impact/refs")
        self.assertIn({"name": "refs/remotes/origin/main", "sha": target["head"]}, refs)
        self.assertFalse(any("strata/pins" in ref["name"] for ref in refs))
        report = self.request(port, wa + "/api/impact", target)
        self.assertEqual(report["files"][0]["path"], "config.json")
        self.assertEqual(report["files"][0]["commits"][0]["sha"], target["head"])
        self.request(port, wb + "/api/impact", target, status=400)
        unknown = self.request(port, wb + "/api/compare", target, status=400)
        self.assertIn("版本 A", unknown["error"])

        svc = self.workspaces.resolve(a)
        started, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        original = svc.work

        def delayed(rid):
            started.set()
            release.wait(12)
            return original(rid)

        with patch.object(svc, "work", delayed):
            old = self.request(port, wa + api + "/runs", {"question": "Git 提交 evidence", "backend": "local"}, status=202)
            evaluation = self.request(port, wa + api + "/runs", {"kind": "eval", "backend": "local"}, status=202)
        self.assertTrue(started.wait(5))
        self.pull(a, "feature/topic")
        self.assertEqual(self.request(port, wa + api + "/overview")["branch"], "feature/topic")
        path = api + "/runs/" + old["id"]
        with patch.object(svc.tools, "call", wraps=svc.tools.call) as calls, patch.object(
            svc.kb, "search", wraps=svc.kb.search
        ) as searches:
            release.set()
            stream = self.request(port, wa + path + "/stream", raw=True).decode()
            self.request(port, wa + api + "/runs/" + evaluation["id"] + "/stream", raw=True)
            self.assertTrue(calls.call_args_list)
            self.assertTrue(searches.call_args_list)
            for call in calls.call_args_list + searches.call_args_list:
                self.assertEqual(call.kwargs["head"], self.remote.a_heads[1])
        done = self.request(port, wa + path)
        self.assertIn("event: done", stream)
        self.assertEqual(done["request"]["branch"], "main")
        self.assertEqual(done["request"]["head"], self.remote.a_heads[1])
        self.assertEqual(done["status"], "completed")
        self.assertIn("git:" + self.remote.a_heads[1], json.dumps(done["result"]))
        self.assertIn(self.remote.a_heads[1], self.request(port, wa + path + "/export", raw=True).decode())
        self.assertIn("private alpha", json.dumps(self.request(port, wa + api + "/documents")))
        self.assertTrue(self.request(port, wa + api + "/memories"))
        for suffix in ("", "/events", "/stream", "/export"):
            self.request(port, wb + path + suffix, status=404)
        for suffix in ("/cancel", "/resume", "/predict"):
            self.request(port, wb + path + suffix, {}, status=404)

        git_run = self.request(port, wa + "/api/runs", {"question": "Git target", "target": "config.json#/value"}, status=201)
        self.assertEqual(git_run["branch"], "feature/topic")
        self.assertEqual(git_run["head"], self.remote.a_heads[2])
        self.request(port, wb + "/api/runs/" + git_run["id"], status=404)

        base = f"http://127.0.0.1:{port}" + wa
        self.assertEqual(self.request(port, wa + "/.well-known/agent-card.json")["url"], base + "/a2a/research")
        discovery = self.request(port, wa + "/.well-known/agent-descriptions")
        self.assertEqual(len(discovery["items"]), 1)
        for path, body in (("/agents/travel/card.json", None), ("/agents/travel/ad.json", None),
                           ("/a2a/travel", {}), (api + "/town", None), (api + "/town/tick", {}),
                           (api + "/town/speak", {})):
            self.request(port, wa + path, body, status=404)
        self.request(port, wa + api + "/runs", {"kind": "travel", "backend": "local"}, status=400)
        for item in discovery["items"]:
            self.assertTrue(item["@id"].startswith(base + "/agents/"))
        self.assertEqual(self.request(port, wa + "/integrations/openapi.json")["servers"], [{"url": base}])
        self.assertEqual(self.request(port, wa + "/integrations/n8n.json")["nodes"][1]["parameters"]["url"], base + "/integrations/research")
        integration = self.request(port, wa + "/integrations/research", {"question": "Git 提交", "backend": "local"})
        self.assertTrue(integration["result_url"].startswith(base + api + "/runs/"))
        sent = self.request(port, wa + "/a2a/research", {
            "jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {
                "message": {"role": "user", "messageId": "synthetic", "parts": [{"kind": "text", "text": "Git history"}]},
                "configuration": {"blocking": False},
            },
        })["result"]
        invalid = self.request(port, wb + "/a2a/research", {
            "jsonrpc": "2.0", "id": 2, "method": "tasks/get", "params": {"id": sent["id"]},
        })
        self.assertEqual(invalid["error"]["code"], -32001)
        probe = self.request(port, wa + api + "/mcp-probe", {})
        self.assertEqual(set(probe["tools"]), {"search_sources", "commit_history", "trace_target"})
        self.assertEqual(probe["result"][0]["source"], "git:" + self.remote.a_heads[2])
        self.stop_http()
        self.close_workspaces()
        self.workspaces = self.open_workspaces()
        self.assertEqual(self.workspaces.resolve(a).repo.head(), self.remote.a_heads[2])
        self.assertEqual(self.workspaces.resolve(a).db.run(old["id"])["request"]["branch"], "main")
        self.assertEqual(self.workspaces.resolve().repo.head(), self.repo.head())

    def start_http(self):
        ready = queue.Queue()

        class Listener(ThreadingHTTPServer):
            def serve_forever(self, *args, **kwargs):
                ready.put(self)
                return super().serve_forever(*args, **kwargs)

        with patch.object(server, "ThreadingHTTPServer", Listener):
            self.site_thread = threading.Thread(
                target=server.serve, args=(Store(self.root / "state"), self.repo),
                kwargs={"port": 0, "model": None, "demo": False, "workspaces": self.workspaces},
                daemon=True,
            )
            self.site_thread.start()
            self.listener = ready.get(timeout=5)
        self.addCleanup(self.stop_http)
        return self.listener.server_port

    def stop_http(self):
        if self.site_thread.is_alive():
            self.listener.shutdown()
            self.site_thread.join(timeout=5)

    def request(self, port, path, data=None, *, status=200, raw=False):
        conn = HTTPConnection("127.0.0.1", port, timeout=20)
        try:
            if data is not None:
                conn.request("POST", path, json.dumps(data), {"Content-Type": "application/json"})
            else:
                conn.request("GET", path)
            response = conn.getresponse()
            content = response.read()
            self.assertEqual(response.status, status, (path, content))
            return content if raw else json.loads(content)
        finally:
            conn.close()
