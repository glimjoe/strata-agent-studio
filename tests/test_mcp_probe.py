import json
import os
import queue
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mcp.client.stdio import stdio_client

from strata import server
from strata.demo import demo_repo
from strata.repository import Repository
from strata.studio import http
from strata.studio.db import Database


STALLED_MCP = """
import json, os, signal, sys, time
from pathlib import Path

marker = Path(sys.argv[1])
for line in sys.stdin:
    request = json.loads(line)
    if 'id' not in request:
        continue
    method = request['method']
    if method == 'initialize':
        result = {
            'protocolVersion': request['params']['protocolVersion'],
            'capabilities': {'tools': {}},
            'serverInfo': {'name': 'probe-fixture', 'version': '1'},
        }
    elif method == 'tools/list':
        result = {'tools': [{'name': 'commit_history', 'inputSchema': {'type': 'object'}}]}
    elif method == 'resources/list':
        result = {'resources': []}
    elif method == 'prompts/list':
        result = {'prompts': []}
    elif method == 'tools/call' and request['params']['name'] == 'commit_history':
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        pending = marker.with_suffix('.tmp')
        pending.write_text(str(os.getpid()))
        pending.replace(marker)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not marker.with_suffix('.release').exists():
            time.sleep(0.025)
        break
    else:
        raise RuntimeError(method)
    print(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': result}), flush=True)
"""


class McpProbeTest(unittest.TestCase):
    def test_probe_timeout_reaps_worker_and_stdio_with_or_without_client(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            repo = Repository(demo_repo(directory))
            state = directory / "state"
            db = Database(state)
            app = SimpleNamespace(repo=repo, directory=state, db=db)
            ready, workers = queue.Queue(), queue.Queue()

            class TestHTTPServer(ThreadingHTTPServer):
                def serve_forever(self, *args, **kwargs):
                    ready.put(self)
                    return super().serve_forever(*args, **kwargs)

                def process_request_thread(self, *args):
                    workers.put(threading.current_thread())
                    return super().process_request_thread(*args)

            with patch.object(server, "ThreadingHTTPServer", TestHTTPServer):
                host = threading.Thread(
                    target=server.serve,
                    args=(db, repo),
                    kwargs=dict(port=0, model="local", demo=False, studio=app),
                    daemon=True,
                )
                host.start()
                listener = ready.get(timeout=5)
                try:
                    for disconnect in (False, True):
                        with self.subTest(disconnect=disconnect):
                            self.check_stalled_probe(
                                listener.server_port, workers, directory, disconnect
                            )

                    client = self.send_probe(listener.server_port, timeout=12)
                    try:
                        reply = client.getresponse()
                        self.assertEqual(reply.status, 200)
                        result = json.load(reply)
                    finally:
                        client.close()
                    self.assertTrue(result["protocol"])
                    self.assertIn("commit_history", result["tools"])
                    self.assertIn("strata://workspace", result["resources"])
                    self.assertIn("research", result["prompts"])
                    self.assertEqual(result["result"][0]["source"], f"git:{repo.head()}")
                finally:
                    listener.shutdown()
                    host.join(timeout=5)

    def send_probe(self, port, timeout):
        conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
        conn.request(
            "POST", "/studio/api/mcp-probe", "{}", {"Content-Type": "application/json"}
        )
        return conn

    def check_stalled_probe(self, port, workers, directory, disconnect):
        marker = directory / f"call-{disconnect}.pid"
        probe_timeout = 1
        # MCP 1.30 allows 4 s before SIGKILL; leave room for scheduling and reaping.
        bound = probe_timeout + 4 + 2

        def stalled_transport(params):
            command = params.model_copy(
                update={"args": ["-B", "-c", STALLED_MCP, str(marker)]}
            )
            return stdio_client(command)

        with (
            patch.object(http, "MCP_PROBE_TIMEOUT_SECONDS", probe_timeout, create=True),
            patch("mcp.client.stdio.stdio_client", stalled_transport),
        ):
            started = time.monotonic()
            conn = self.send_probe(port, timeout=bound)
            worker = workers.get(timeout=3)
            try:
                while not marker.exists() and time.monotonic() < started + 2:
                    time.sleep(0.025)
                self.assertTrue(marker.exists(), "Child did not receive commit_history")
                pid = int(marker.read_text())
                if disconnect:
                    conn.close()
                else:
                    try:
                        reply = conn.getresponse()
                    except TimeoutError:
                        self.fail("HTTP probe did not reply before the cleanup bound")
                    self.assertEqual(reply.status, 504)
                    self.assertIn("超时", json.load(reply)["error"])

                worker.join(timeout=max(0, started + bound - time.monotonic()))
                elapsed = time.monotonic() - started
                self.assertFalse(worker.is_alive(), f"Probe worker remained after {elapsed:.2f}s")
                self.assertLess(elapsed, bound)
                with self.assertRaises(ProcessLookupError):
                    os.kill(pid, 0)
                print(
                    f"MCP deadline {probe_timeout}s, disconnect={disconnect}: "
                    f"worker and child exited in {elapsed:.2f}s"
                )
            finally:
                marker.with_suffix(".release").touch()
                conn.close()
                worker.join(timeout=5)
