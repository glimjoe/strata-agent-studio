import concurrent.futures
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from strata import engine, impact
from strata.demo import QUESTIONS, demo_repo
from strata.planner import model_suggestion, resolve
from strata.probes import display, identity, inspect_blob, target_spec
from strata.report import markdown, report, verify
from strata.repository import Repository
from strata.store import Store


class AgentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.repo, self.store = Repository(demo_repo(self.base)), Store(self.base)
        self.target = "config/cache.json#/cache/cold_ttl_seconds"

    def start(self, **kwargs):
        return engine.start(self.store, self.repo, QUESTIONS[0], **kwargs)

    def finish(self, s):
        return engine.advance(self.store, s, 132)

    def git(self, *args):
        env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["git","-c","user.name=Test","-c","user.email=test@example.invalid",
                               "-c","core.hooksPath="+os.devnull,*args], cwd=self.repo.path,
                              env=env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, path, data):
        (self.repo.path / path).write_text(data)
        self.git("add", "--all")
        self.git("commit", "-qm", "fixture update")

    def test_two_fixed_commits_and_typed_evidence(self):
        from strata.compare import compare
        shas = [self.repo.head()]
        for value in (30, 60, 30):
            self.commit("qa.json", json.dumps({"v":value, "n":None, "flag":False, "zero":0}))
            shas.append(self.repo.head())
        absent, a, b, c = shas
        (self.repo.path / "qa.json").write_text("worktree")
        for first, second, expected in ((a, b, ["30", "60"]), (b, a, ["60", "30"]), (a, c, ["30", "30"])):
            r = compare(self.repo, first[:12], second, "qa.json", "/v")
            self.assertEqual([r[k]["display"] for k in ("base", "head")], expected)
            self.assertEqual(r["status"], "same" if expected[0] == expected[1] else "changed")
            self.assertEqual(r["base"]["sha"], first)
        for pointer, kind in (("/n", "null"), ("/flag", "boolean"), ("/zero", "number"), ("/other", "missing_key")):
            r = compare(self.repo, absent, a, "qa.json", pointer)
            self.assertEqual((r["base"]["type"], r["head"]["type"]), ("missing_file", kind))
        for first, second, sign in ((absent, a, "+"), (a, absent, "-")):
            self.assertIn(sign + '{"v":', compare(self.repo, first, second, "qa.json")["diff"])
        with self.assertRaisesRegex(ValueError, "版本 A"):
            compare(self.repo, "main", b, "qa.json")
        with self.assertRaisesRegex(ValueError, "版本 B"):
            compare(self.repo, a, "aabbcc001122", "qa.json")
        (self.repo.path / "binary.md").write_bytes(b"a\0b")
        self.commit("large.md", "z" * 131073)
        for path in ("binary.md", "large.md"):
            self.assertEqual(compare(self.repo, a, self.repo.head(), path)["status"], "unknown")
        self.commit("qa.json", "{bad JSON")
        unreadable = compare(self.repo, a, self.repo.head(), "qa.json", "/v")
        self.assertEqual(unreadable["status"], "unknown")
        self.assertEqual(unreadable["head"]["content"], "{bad JSON")
        self.commit("added.txt", "line of evidence\n" * 3000)
        large_diff = compare(self.repo, a, self.repo.head(), "added.txt")
        self.assertTrue(large_diff["truncated"])
        self.assertLessEqual(len(large_diff["diff"]), 16384)

    def test_release_impact_from_committed_evidence(self):
        self.commit("order.py", '@app.get("/order")\ndef lookup(code):\n    return code\n')
        self.commit("client.py", "def show():\n    return lookup(3)\n")
        base = self.repo.head()
        self.git("tag", "-a", "v1", "-m", "old release")
        self.git("branch", "release/old")
        self.commit("order.py", '@app.get("/orders")\ndef lookup(code, page):\n    return code\n')
        changed = self.repo.head()
        self.git("rm", "-q", "NOTES.md")
        self.commit("upgrade.sql", "ALTER TABLE orders ADD state INT;\n")
        self.git("commit", "--allow-empty", "-qm", "no paths")
        head = self.repo.head()
        refs = {ref["name"]:ref["sha"] for ref in impact.refs(self.repo)}
        self.assertEqual(refs["refs/tags/v1"], base)
        self.assertEqual(refs["refs/heads/release/old"], base)
        (self.repo.path / "client.py").write_text("dirty")
        result = impact.analyze(self.repo, base[:12], head)
        self.assertEqual(result["counts"], {"D":1, "M":1, "A":1})
        files = {f["path"]:f for f in result["files"]}
        order = files["order.py"]
        self.assertEqual(order["kind"], "接口与参数")
        self.assertEqual(order["commits"][0]["sha"], changed)
        self.assertEqual(order["lines"][-1], {"side":"B", "line":2, "text":"def lookup(code, page):"})
        self.assertEqual(order["callers"], [{"path":"client.py", "line":2, "symbol":"lookup", "text":"return lookup(3)"}])
        self.assertIn("旧请求", order["advice"])
        self.assertIn("/orders", order["advice"])
        self.assertIn("orders", files["upgrade.sql"]["advice"])
        self.assertEqual(files["upgrade.sql"]["kind"], "数据库脚本")
        self.assertEqual(files["NOTES.md"]["lines"][0]["side"], "A")
        with self.assertRaisesRegex(ValueError, "版本 A"):
            impact.analyze(self.repo, "HEAD~1", head)

    def test_release_impact_divergence_and_revert(self):
        common = self.repo.head()
        self.commit("flags.yml", "active: trial\n")
        self.git("rm", "flags.yml")
        self.git("commit", "-qm", "revert")
        self.assertEqual(impact.analyze(self.repo, common, self.repo.head())["files"], [])
        self.commit("flags.yml", "active: false\n")
        base = self.repo.head()
        self.git("switch", "-q", "-c", "release/next", common)
        self.commit("flags.yml", "active: true\n")
        head = self.repo.head()
        file = impact.analyze(self.repo, base, head)["files"][0]
        self.assertEqual((file["kind"], file["status"]), ("配置", "M"))
        self.assertEqual([(c["side"], c["sha"]) for c in file["commits"]][:2], [("B", head), ("A", base)])
        self.assertEqual([l["text"] for l in file["lines"]], ["active: false", "active: true"])
        self.assertIn("active", file["advice"])

    def test_release_impact_excluded_content(self):
        base = self.repo.head()
        self.commit(".env", "FOO=QA_HIDDEN")
        self.commit("secrets.py", "value = lookup('QA_EXCLUDED')")
        self.commit("order.py", "def lookup(code): return code")
        result = impact.analyze(self.repo, base, self.repo.head())
        self.assertEqual(result["counts"], {"A":3})
        self.assertNotIn("QA_HIDDEN", json.dumps(result))
        self.assertNotIn("QA_EXCLUDED", json.dumps(result))
        self.assertTrue(next(f for f in result["files"] if f["path"] == ".env")["limits"])

    def test_release_impact_limits_and_binary(self):
        base = self.repo.head()
        (self.repo.path / "binary.bin").write_bytes(b"QA\0fixture")
        (self.repo.path / "link").symlink_to("binary.bin")
        self.commit("a.sql", "SELECT 1;\n" * 5000)
        result = impact.analyze(self.repo, base, self.repo.head())
        for item in result["files"]:
            self.assertTrue(item["limits"])
            if item["path"] != "a.sql":
                self.assertNotIn("advice", item)
        with patch.object(impact, "FILE_LIMIT", 2), patch.object(impact, "DETAIL_LIMIT", 1):
            limited = impact.analyze(self.repo, base, self.repo.head())
        self.assertEqual(limited["counts"], {"A": 3})
        self.assertEqual(len(limited["files"]), 2)
        self.assertTrue(limited["warnings"])
        self.assertIn("上限", limited["files"][1]["limits"][0])

    def test_reverts_and_red_herring(self):
        s = self.finish(self.start())
        self.assertEqual([(c["after"], c["label"]) for c in report(s)["changes"]],
                         [(3,"调低"), (5,"恢复"), (7,"再次调低")])
        self.assertEqual(verify(s), {"observations":9, "mismatches":[]})
        self.assertIn("[E3] → [E4]", markdown(s))
        self.assertIn("blob.reuse", {e["tool"] for e in self.store.events(s["id"], s["version"])})

    def test_resume_after_branch_moves_and_dirty_worktree(self):
        s = engine.advance(self.store, self.start(), 4)
        self.commit("config/cache.json", '{"cache":{"cold_ttl_seconds":123}}')
        (self.repo.path / "config/cache.json").write_text("uncommitted")
        fresh = Store(self.base)
        done = engine.advance(fresh, fresh.read(s["id"]), 132)
        self.assertNotEqual(done["head"], self.repo.head())
        self.assertEqual(done["observations"]["8"]["value"], 5)
        self.assertEqual(len(report(done)["changes"]), 3)
        self.assertFalse(verify(done)["mismatches"])

    def test_stale_and_concurrent_steps_only_append_one_event(self):
        s = self.start(target=self.target)
        def step_once(_):
            return engine.step(self.store, s["id"], 0)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(step_once, range(8)))
        self.assertEqual(self.store.read(s["id"])["version"], 1)
        self.assertEqual(len(self.store.events(s["id"], 100)), 2)

    def test_partial_does_not_bridge_gaps(self):
        s = engine.advance(self.store, self.start(target=self.target), 3)
        self.assertEqual(set(s["observations"]), {"0","8"})
        self.assertEqual(report(s)["changes"], [])
        self.assertFalse(report(s)["complete"])

    def test_equal_endpoints_still_scan_for_reversal(self):
        self.commit("config/cache.json", '{"cache":{"cold_ttl_seconds":60}}')
        s = self.finish(self.start())
        self.assertEqual(len(report(s)["changes"]), 4)
        self.assertEqual(report(s)["comparable"], 9)

    def test_ambiguous_key_waits_for_confirmation(self):
        s = self.finish(engine.start(self.store, self.repo, "调查 enabled"))
        self.assertEqual(s["status"], "needs_target")
        self.assertEqual(len(s["choices"]), 2)
        confirmed = engine.choose(self.store, s["id"], s["choices"][0], s["version"])
        self.assertEqual(confirmed["target"]["spec"], s["choices"][0])
        self.assertEqual(engine.choose(self.store, s["id"], s["choices"][1], s["version"]), confirmed)
        self.assertEqual(self.finish(confirmed)["status"], "complete")

    def test_file_added_without_field_is_not_a_value_change(self):
        self.commit("new.json", '{}')
        s = self.finish(self.start(target="new.json#/absent"))
        self.assertEqual({i["kind"] for i in s["observations"].values()}, {"missing_key","missing_file"})
        self.assertEqual(report(s)["changes"], [])

    def test_unknown_breaks_the_evidence_chain(self):
        self.commit("config/cache.json", '{"cache": ')
        self.commit("config/cache.json", '{"cache":{"cold_ttl_seconds":0}}')
        s = self.finish(self.start(target=self.target))
        self.assertEqual(report(s)["unknown"], [9])
        self.assertEqual(len(report(s)["changes"]), 3)
        self.assertIn("无法判读", report(s)["summary"])

    def test_merge_is_one_first_parent_transition(self):
        self.git("switch", "-qc", "side")
        self.commit("config/cache.json", '{"cache":{"cold_ttl_seconds":30}}')
        side = self.repo.head()
        self.git("switch", "-q", "main")
        self.commit("about.md", "test")
        self.git("merge", "--no-ff", "side", "-qm", "integrate change")
        s = self.finish(self.start())
        self.assertNotIn(side, [c["sha"] for c in s["commits"]])
        self.assertEqual(report(s)["changes"][-1]["sha"], self.repo.head())

    def test_window_and_exact_deleted_path(self):
        self.git("rm", "config/cache.json")
        self.git("commit", "-qm", "remove policy")
        s = self.finish(engine.start(self.store, self.repo, "追踪 `"+self.target+"`", window=2))
        self.assertTrue(s["truncated"])
        self.assertEqual((report(s)["read"], report(s)["changes"][0]["new"]), (2,"文件缺失"))
        self.assertIn("ls-tree", markdown(s))
        self.assertEqual(report(self.finish(self.start(target=self.target, window=1)))["comparable"], 0)

    def test_repo_scoped_reads_and_empty_budget(self):
        s = self.start()
        self.assertEqual(engine.advance(self.store, s, 0), s)
        with self.assertRaises(KeyError):
            self.store.read(s["id"], self.base)
        self.assertEqual(self.store.recent(self.base), [])


class ProbeTest(unittest.TestCase):
    def read(self, raw, spec="f.json#/v"):
        return inspect_blob(raw.encode(), target_spec(spec))

    def test_json_types_paths_and_precision(self):
        self.assertNotEqual(identity(self.read('{"v":true}')), identity(self.read('{"v":1}')))
        self.assertEqual(identity(self.read('{"v":1.0}')), identity(self.read('{"v":1}')))
        self.assertNotEqual(identity(self.read('{"v":null}')), identity(self.read('{}')))
        self.assertEqual(self.read('{"a/b":{"x~":[7]}}', 'f.json#/a~1b/x~0/0')["value"], 7)
        self.assertEqual(display(self.read('{"v":123456789012345678900}')), "123456789012345678900")
        for raw in ('{"v":1,"v":2}', '{"v":NaN}', '{"v":1e999}', '{"v":0.100000000000000001}'):
            self.assertEqual(self.read(raw)["kind"], "unknown")

    def test_text_evidence_line(self):
        item = self.read("first\nsecond line\n", "read.py::second")
        self.assertEqual((item["line"],item["excerpt"],item["value"]), (2,"second line",True))
        self.assertFalse(self.read("first", "read.py::second")["value"])

    def test_explicit_and_ambiguous_targets(self):
        choices = ["a.json#/one/ttl","a.json#/two/ttl"]
        self.assertEqual(resolve("调查 ttl", choices)[:2], (None, choices))
        self.assertEqual(resolve("查 `a.json#/one/ttl`", choices)[0], choices[0])
        for spec in ("../a#/v","-x::text","a::","a#/x~7","a::\nb"):
            with self.assertRaises(ValueError):
                target_spec(spec)

    @patch("strata.planner.http.client.HTTPConnection")
    def test_model_must_pick_from_catalog(self, mock):
        conn = mock.return_value
        response = conn.getresponse.return_value
        response.status = 200
        specs = ["a.json#/v"]
        for raw, expected in [('{"choice":0}',specs[0]),('{"choice":3}',None),
                              ('{"choice":true}',None),('{"choice":-1}',None)]:
            response.read.return_value = json.dumps({"message":{"content":raw}}).encode()
            self.assertEqual(model_suggestion("fixture","温度",specs)[0], expected)
        conn.request.side_effect = ConnectionRefusedError()
        self.assertIsNone(model_suggestion("fixture","温度",specs)[0])


if __name__ == "__main__":
    unittest.main()
