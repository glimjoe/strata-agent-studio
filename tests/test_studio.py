import os
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from unittest.mock import patch

from strata.demo import demo_repo
from strata.repository import Repository
from strata.studio.knowledge import context_pack
from strata.studio.model import OpenAI
from strata.studio.protocols import discovery, rpc
from strata.studio.service import Service
from strata.studio.workflow import DEFAULT, order


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Repository(demo_repo(self.tmp.name))
        self.s = Service(self.tmp.name, self.repo, model=OpenAI())
        self.addCleanup(self.s.close)

    def wait(self, rid):
        for _ in range(600):
            r = self.s.db.run(rid)
            if r["status"] not in ("running", "queued", "cancelling"):
                return r
            time.sleep(0.05)
        self.fail("任务没有结束")

    def test_modes_share_trace_and_grounded_report(self):
        for mode in ("simple", "react", "plan", "reflection", "team", "workflow"):
            row = self.wait(
                self.s.submit(
                    {"question": "ReAct 与计划执行", "backend": "local", "mode": mode}
                )
            )
            self.assertEqual(row["status"], "completed", row["error"])
            res = row["result"]
            self.assertTrue(res["citations"])
            self.assertEqual(set(res["citations"]), {d["id"] for d in res["sources"]})
            events = self.s.db.events_after(row["id"])
            self.assertEqual(
                [e["seq"] for e in events], list(range(1, len(events) + 1))
            )
            if mode == "team":
                self.assertGreaterEqual(
                    len({e["role"] for e in events if e["action"] == "message.sent"}), 4
                )
            if mode == "reflection":
                self.assertIn("draft.revised", [e["action"] for e in events])
        self.assertEqual(len(self.s.db.memories("workspace")), 6)

    def test_workflow_types_and_cycle(self):
        self.assertEqual(order(DEFAULT)[-1][1], "revise")
        cyclic = dict(DEFAULT, edges=DEFAULT["edges"] + [["final", "plan"]])
        for graph in [cyclic, {"nodes": [{"id": "x", "op": "write"}], "edges": []}]:
            with self.assertRaises(ValueError):
                order(graph)

    def test_index_replace_and_context_bounds(self):
        self.s.kb.upload("独立材料", "violet parcel calibration")
        hit = self.s.kb.search("violet parcel")[0]
        self.assertEqual(hit["title"], "独立材料")
        self.s.kb.upload("独立材料", "green kettle")
        self.assertNotIn(hit["id"], {d["id"] for d in self.s.kb.docs()})
        self.assertTrue(self.s.db.get("workspace", "index")["files"] > 0)
        pack = context_pack("test", self.s.kb.docs(), [], 700)
        self.assertLessEqual(pack["used_chars"], 700)
        self.assertFalse(any("key.property" == d["title"] for d in pack["sources"]))

    def test_upload_preserves_long_lines_and_repeated_chunks(self):
        title = "Long line regression"
        for line in ("x" * 1800, "x" * 1801, "x" * 1800 + " tailuniquetoken"):
            with self.subTest(length=len(line)):
                rows = self.s.kb.upload(title, line)
                self.assertEqual("".join(row["body"] for row in rows), line)
                self.assertEqual(len(rows), 1 if len(line) == 1800 else 2)
                self.assertEqual({r["source"] for r in rows}, {f"note:{title}#L1-1"})

        self.s.kb.upload(title, "x" * 1790 + ' {"nearbyboundaryword": true}')
        self.assertIn(
            "nearbyboundaryword", self.s.kb.search("nearbyboundaryword")[0]["body"]
        )

        line = "x" * 3600 + " tailuniquetoken"
        rows = self.s.kb.upload(
            title, "short first\nshort second\n" + line + "\nshort last"
        )
        self.assertEqual(rows[0]["body"], "short first\nshort second")
        self.assertEqual(rows[0]["source"], f"note:{title}#L1-2")
        self.assertEqual("".join(row["body"] for row in rows[1:-1]), line)
        self.assertEqual({r["source"] for r in rows[1:-1]}, {f"note:{title}#L3-3"})
        self.assertEqual(rows[-1]["body"], "short last")
        self.assertEqual(rows[-1]["source"], f"note:{title}#L4-4")
        ids = {r["id"] for r in rows}
        self.assertEqual(len(ids), len(rows))
        self.assertEqual(
            {r["id"] for r in self.s.kb.docs() if r["title"] == title}, ids
        )
        hit = self.s.kb.search("tailuniquetoken")[0]
        self.assertIn("tailuniquetoken", hit["body"])
        self.assertEqual(hit["source"], f"note:{title}#L3-3")

    def test_git_index_keeps_long_lines_and_original_line_numbers(self):
        name = "long-line.md"
        line = "x" * 3600 + " gitlongtailtoken"
        (self.repo.path / name).write_text(f"first\n{line}\nlast\n", encoding="utf-8")
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run(
            ["git", "add", "--", name], cwd=self.repo.path, env=git_env, check=True
        )
        subprocess.run(
            [
                "git", "-c", "user.name=Studio Test",
                "-c", "user.email=test@example.invalid",
                "-c", "commit.gpgsign=false",
                "-c", f"core.hooksPath={os.devnull}",
                "commit", "-qm", "Add long line fixture",
            ],
            cwd=self.repo.path,
            env=git_env,
            check=True,
        )
        idx = self.s.reindex()
        prefix = f"git:{idx['sha']}:{name}"
        rows = [r for r in self.s.kb.docs() if r["source"].startswith(prefix + "#")]
        fragments = [r for r in rows if r["source"] == prefix + "#L2-L2"]
        self.assertEqual(sum(len(r["body"]) for r in fragments), len(line))
        self.assertEqual(len({r["id"] for r in fragments}), len(fragments))
        self.assertEqual(
            {r["source"] for r in rows}, {prefix + f"#L{i}-L{i}" for i in (1, 2, 3)}
        )
        hit = self.s.kb.search("gitlongtailtoken")[0]
        self.assertEqual(hit["source"], prefix + "#L2-L2")
        self.assertIn("gitlongtailtoken", hit["body"])

        # Simulate the saved v2 index for this same commit before restarting.
        legacy_row = next(r for r in fragments if r["body"] == line[:1800])
        self.s.kb.replace("repo:" + idx["sha"], [legacy_row])
        self.s.db.put("workspace", "index", dict(idx, format=2, chunks=1))
        self.s.close()
        self.s = Service(self.tmp.name, self.repo, model=OpenAI())
        self.addCleanup(self.s.close)
        self.assertEqual(self.s.db.get("workspace", "index"), idx)
        self.assertEqual(self.s.kb.search("gitlongtailtoken")[0]["id"], hit["id"])

    def test_invalid_citations_fail(self):
        class Fabricator:
            key = True

            def request(self, *args, **kwargs):
                return (
                    {
                        "answer": "[Ddeadbeefdeadbee]",
                        "citations": ["Ddeadbeefdeadbee"],
                        "limitations": [],
                    },
                    [],
                    {"input": 1, "output": 1},
                )

        self.s.model = Fabricator()
        r = self.wait(
            self.s.submit({"question": "ReAct", "backend": "openai", "mode": "simple"})
        )
        self.assertEqual(r["status"], "failed")
        self.assertIn("引用", r["error"])

    def test_protocol_identity_and_idempotent_task(self):
        p = {
            "message": {
                "role": "user",
                "messageId": "42",
                "parts": [{"kind": "text", "text": "ReAct"}],
            }
        }
        body = {"jsonrpc": "2.0", "id": 10, "method": "message/send", "params": p}
        a = rpc(self.s, "research", body)["result"]
        b = rpc(self.s, "research", body)["result"]
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(a["status"]["state"], "completed")
        self.assertTrue(a["artifacts"])
        self.assertIn(
            "error",
            rpc(
                self.s, "travel", dict(body, method="tasks/get", params={"id": a["id"]})
            ),
        )
        self.assertEqual(len(discovery("http://localhost")["items"]), 2)

    def test_town_memory_is_resident_scoped(self):
        a = self.s.town.speak("lin", "谢谢，记住海风", "local")
        b = self.s.town.speak("lin", "上次说了什么", "local")
        c = self.s.town.speak("su", "上次说了什么", "local")
        self.assertEqual(a["affinity"], 2)
        self.assertIn("海风", b["text"])
        self.assertFalse(c["recalled"])
        for _ in range(15):
            world = self.s.town.tick()
        self.assertTrue(world["relations"])
        self.assertEqual(world["tick"], 15)

    def test_recovery_reuses_tool_observations(self):
        class Broken:
            key = True

            def request(self, *a, **kw):
                raise RuntimeError("model unavailable")

        self.s.model = Broken()
        r = self.wait(
            self.s.submit({"backend": "openai", "mode": "simple", "question": "ReAct"})
        )
        self.assertEqual(r["status"], "failed")
        before = self.s.db.events_after(r["id"])
        self.assertNotIn("run.resumed", [e["action"] for e in before])
        self.assertNotIn("checkpoint.replay", [e["action"] for e in before])

        class Recovered:
            key = True

            def request(self, instruction, data, **kw):
                source = data["context"]["sources"][0]["id"]
                return (
                    {
                        "answer": "证据 [" + source + "]",
                        "citations": [source],
                        "limitations": [],
                    },
                    [],
                    {"input": 1, "output": 1},
                )

        self.s.model = Recovered()
        request = r["request"]
        self.s.resume(r["id"])
        r = self.wait(r["id"])
        self.assertEqual(r["status"], "completed")
        self.assertEqual(r["request"], request)
        events = self.s.db.events_after(r["id"])
        self.assertEqual(events[: len(before)], before)
        boundary = events[len(before)]
        self.assertEqual(boundary["action"], "run.resumed")
        self.assertEqual(
            boundary["data"], {"kind": "research", "replay": "matching_checkpoints"}
        )
        self.assertIn("checkpoint.replay", [e["action"] for e in events[len(before) + 1 :]])
        self.assertEqual(events[-1]["action"], "run.completed")

    def test_recovery_starts_once_after_concurrent_resume(self):
        release_pool = threading.Event()
        for _ in range(4):
            self.s.pool.submit(release_pool.wait)
        try:
            rid = self.s.submit({"kind": "eval", "backend": "local"})
            self.s.cancel(rid)
        finally:
            release_pool.set()
        cancelled = self.wait(rid)
        self.assertEqual(cancelled["status"], "cancelled")
        before = self.s.db.events_after(rid)
        self.assertEqual([e["action"] for e in before], ["run.cancelled"])

        release_pool.clear()
        for _ in range(4):
            self.s.pool.submit(release_pool.wait)
        try:
            with ThreadPoolExecutor(max_workers=4) as callers:
                together = threading.Barrier(4)

                def resume():
                    together.wait(timeout=5)
                    return self.s.resume(rid)

                calls = [callers.submit(resume) for _ in range(4)]
                for call in calls:
                    self.assertEqual(call.result()["status"], "queued")
            self.assertEqual(self.s.db.events_after(rid), before)
        finally:
            release_pool.set()

        complete = self.wait(rid)
        self.assertEqual(complete["status"], "completed", complete["error"])
        self.assertEqual(complete["request"], cancelled["request"])
        self.assertEqual(self.s.resume(rid), complete)
        events = self.s.db.events_after(rid)
        self.assertEqual(events[: len(before)], before)
        actions = [e["action"] for e in events]
        self.assertEqual(actions[:3], ["run.cancelled", "run.resumed", "eval.case"])
        self.assertEqual(actions.count("run.resumed"), 1)
        self.assertEqual(actions[-1], "run.completed")
        self.assertEqual(events[1]["data"], {"kind": "eval", "replay": "from_start"})

    def test_recovery_cancelled_before_acquiring_training_lock(self):
        train_lock = self.s.train_lock
        waiting = threading.Event()

        @contextmanager
        def observe_lock():
            waiting.set()
            with train_lock:
                yield

        with patch.object(self.s, "train_lock", observe_lock()), train_lock:
            rid = self.s.submit({"kind": "training", "backend": "local"})
            self.assertTrue(waiting.wait(timeout=5))
            self.s.cancel(rid)
        self.assertEqual(self.wait(rid)["status"], "cancelled")
        before = self.s.db.events_after(rid)

        waiting.clear()
        with patch.object(self.s, "train_lock", observe_lock()), train_lock:
            self.s.resume(rid)
            self.assertTrue(waiting.wait(timeout=5))
            self.assertEqual(self.s.db.run(rid)["status"], "queued")
            self.assertEqual(self.s.db.events_after(rid), before)
            self.s.cancel(rid)
        self.assertEqual(self.wait(rid)["status"], "cancelled")
        self.assertEqual(
            [e["action"] for e in self.s.db.events_after(rid)],
            ["run.cancelled", "run.cancelled"],
        )


if __name__ == "__main__":
    unittest.main()
