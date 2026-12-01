"""Offline contracts for endpoint selection, directory state and wire formats."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from strata.demo import demo_repo
from strata.repository import Repository
from strata.studio.model import OpenAI
from strata.studio.workspaces import Workspaces


class ProviderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = Repository(demo_repo(self.root))
        self.host = self.open_host()
        self.addCleanup(lambda: self.host.close())
        self.catalog = self.host.providers
        self.flash = {"id": "deepseek-flash", "effort": {"supported_levels": ["high", "max"]}}
        self.rows = {"data": [self.flash, {"id": "embedding-test", "output_modalities": ["embedding"]}, {"id": "custom"}]}
        self.net = self.enterContext(patch("strata.studio.providers.request_json", return_value=self.rows))

    def open_host(self):
        return Workspaces(self.root / "state", self.repo, deployment_root=self.root / "deploy",
                          credential_root=self.root / "secrets", model=OpenAI())

    def connection(self, protocol="messages", preset="deepseek", base="https://qa.example/team", model="deepseek-flash", key="qa-secret"):
        draft = self.catalog.discover({"name": "QA " + protocol, "preset": preset, "protocol": protocol,
                                      "base_url": base, "key": key})
        return self.catalog.save({"draft": draft["draft"], "enabled": [model]})

    def test_catalog_pin_and_restart(self):
        a = self.connection()
        self.assertEqual(self.net.call_args.args[:2], ("https://qa.example/team/v1/models", "qa-secret"))
        selected = self.catalog.select(a["id"], "deepseek-flash", "max")
        self.assertEqual(selected["url"], "https://qa.example/team/v1/messages")
        for model, effort in (("deepseek-flash","medium"), ("custom", None), ("embedding-test",None)):
            with self.assertRaises(ValueError):
                self.catalog.select(a["id"], model, effort)
        self.host.close()
        self.host = self.open_host()
        self.catalog = self.host.providers
        self.assertEqual(self.catalog.client(selected).key, "qa-secret")
        self.assertNotIn("qa-secret", json.dumps(self.catalog.list()))
        self.net.return_value = {"data": []}
        updated = self.catalog.refresh(a["id"], a["version"])
        self.assertEqual(updated["enabled"], [])
        with self.assertRaises(ValueError):
            self.catalog.select(a["id"], "deepseek-flash", "max")
        self.assertEqual(self.catalog.client(selected).key, "qa-secret")

    def test_protocol_and_origin_boundaries(self):
        a = self.connection()
        with self.assertRaises(ValueError):
            self.catalog.discover({**a, "base_url": "https://other.example/team"})
        with self.assertRaises(ValueError):
            self.catalog.discover({**a, "preset":"openai","protocol":"messages","key":"qa"})
        with self.assertRaises(ValueError):
            self.catalog.discover({**a, "directory_path":"//other.example/models"})
        self.assertEqual(self.net.call_count, 1)

    def test_refresh_failure_conflict_and_address_revision(self):
        from strata.studio.model_http import ModelError
        a = self.connection()
        chosen = self.catalog.select(a["id"], "deepseek-flash", "max")
        self.net.side_effect = ModelError("模型服务 HTTP 401")
        with self.assertRaisesRegex(ValueError, "401"):
            self.catalog.refresh(a["id"], a["version"])
        saved, = self.catalog.list()
        self.assertEqual(saved["models"], a["models"])
        self.assertEqual(saved["enabled"], a["enabled"])
        self.assertIn("401", saved["error"])
        self.net.side_effect = None
        rotated = self.catalog.discover({**saved, "key":"qa-rotated"})
        latest = self.catalog.save({"draft":rotated["draft"],"enabled":["deepseek-flash"]})
        self.assertEqual(self.catalog.client(chosen).key, "qa-rotated")
        with self.assertRaisesRegex(ValueError, "更新"):
            self.catalog.save({**saved, "enabled":[]})
        moved = self.catalog.discover({**latest, "base_url":"https://other.example/team", "key":"qa-new"})
        self.catalog.save({"draft":moved["draft"],"enabled":["deepseek-flash"]})
        with self.assertRaisesRegex(ValueError, "原任务"):
            self.catalog.client(chosen)

    def test_normal_research_across_three_protocols(self):
        from model_fixture import gateway
        from strata.studio.model_http import request_json
        import time
        self.net.side_effect = request_json
        svc = self.host.resolve()
        def wait(rid):
            for _ in range(250):
                row = svc.db.run(rid)
                if row["status"] not in ("running", "queued"):
                    return row
                time.sleep(.04)
            self.fail("研究任务未结束")
        with gateway() as (base, requests):
            cases = [("messages", "deepseek", "/claude", "deepseek-flash", "max"),
                     ("chat", "deepseek", "/chat/v1", "deepseek-flash", "max"),
                     ("responses", "openai", "/openai/v1", "gpt-6.1-terra", "high"),
                     ("responses", "deepseek", "/deepseek", "deepseek-flash", "max")]
            running = []
            for fmt, preset, path, model, effort in cases:
                c = self.connection(fmt, preset, base + path, model, key="qa-key-" + path.strip("/").replace("/", "-"))
                rid = svc.submit({"question":"最近一次 Git 提交修改了什么？", "mode":"react",
                                  "connection_id":c["id"], "model":model, "effort":effort})
                running.append((rid, c))
            for (rid, c), (fmt, preset, path, model, effort) in zip(running, cases):
                row = wait(rid)
                self.assertEqual(row["status"], "completed", row["error"])
                self.assertTrue(row["result"]["citations"])
                self.assertEqual(row["result"]["models"], [model + "-qa"])
                self.assertEqual(row["result"]["usage"], {"input":21,"output":9})
                calls = [p for p in requests if p[0].startswith(path + "/") and p[2]]
                self.assertEqual(len(calls), 3)
                for endpoint, headers, body in calls:
                    self.assertEqual(base + endpoint, c["url"])
                    self.assertEqual(body["model"], model)
                    auth = "" if fmt == "messages" else "Bearer "
                    self.assertEqual(headers.get("x-api-key") or headers.get("authorization"),
                                     auth + "qa-key-" + path.strip("/").replace("/", "-"))
                first, second, last = (p[2] for p in calls)
                if fmt == "messages":
                    self.assertEqual(first["output_config"]["effort"], effort)
                    self.assertEqual(second["messages"][-1]["content"][0]["tool_use_id"], "t1")
                    self.assertIn("qa-continuation", json.dumps(second))
                elif fmt == "chat":
                    self.assertEqual(first["reasoning_effort"], effort)
                    self.assertEqual(second["messages"][-1]["tool_call_id"], "t1")
                    self.assertIn("qa-continuation", json.dumps(second))
                else:
                    self.assertEqual(first["reasoning"]["effort"], effort)
                    self.assertEqual(second["input"][-1]["call_id"], "t1")
                    self.assertEqual("include" in first, preset == "openai")
                public = json.dumps(svc.db.events_after(rid)) + json.dumps(row)
                self.assertNotIn("qa-key-", public)
                self.assertNotIn("qa-continuation", public)
            # A real HTTP 503 interrupts writing after the tool round has been checkpointed.
            flaky = self.connection("messages", "deepseek", base + "/flaky")
            rid = svc.submit({"question":"恢复前一次研究", "connection_id":flaky["id"],
                              "model":"deepseek-flash","effort":"max"})
            failed = wait(rid)
            self.assertEqual(failed["status"], "failed")
            self.assertIn("503", failed["error"])
            self.host.close()
            self.host = self.open_host()
            svc = self.host.resolve()
            before = len(requests)
            svc.resume(rid)
            done = wait(rid)
            self.assertEqual(done["status"], "completed", done["error"])
            self.assertEqual(done["request"]["selection"], failed["request"]["selection"])
            self.assertEqual([r[0] for r in requests[before:]], ["/flaky/v1/messages"])
            self.assertTrue(any(e["action"] == "checkpoint.replay" for e in svc.db.events_after(rid)))

    def test_official_addresses_and_capability_fallbacks(self):
        from strata.studio.providers import endpoints, model_info
        for preset, fmt, url, directory in [
            ("deepseek","messages","https://api.deepseek.com/anthropic/v1/messages","https://api.deepseek.com/models"),
            ("deepseek","chat","https://api.deepseek.com/chat/completions","https://api.deepseek.com/models"),
            ("openai","responses","https://api.openai.com/v1/responses","https://api.openai.com/v1/models"),
        ]:
            config = endpoints({"preset":preset,"protocol":fmt})
            self.assertEqual((config["url"], config["directory_url"]), (url, directory))
        custom = {"protocol":"messages"}
        self.assertEqual(model_info({"id":"unnamed-agent"}, custom)["levels"], [])
        custom_model = model_info({"id":"qa-anthropic","capabilities":{"effort":{
            "supported": True, "medium":{"supported":True}, "max":{"supported":False}}}}, custom)
        self.assertEqual(custom_model["levels"], ["medium"])
        self.assertIsNone(custom_model["default"])
        self.assertEqual(model_info({"id":"deepseek-flash","effort":{"supported_levels":["high","invented"]}},
                                    custom)["levels"], ["none","high"])
        self.assertTrue(model_info({"id":"gpt-6.1-terra"}, {"protocol":"chat"})["unavailable"])

    def test_wire_effort_disabled_and_unspecified(self):
        for protocol in ("messages", "chat", "responses"):
            config = self.connection(protocol=protocol)
            chosen = self.catalog.select(config["id"], "deepseek-flash", "none")
            payload = self.catalog.client(chosen).payload("", "", None, None, 50, None)
            if protocol == "responses":
                self.assertEqual(payload["reasoning"], {"effort": "none"})
            else:
                self.assertEqual(payload["thinking"], {"type": "disabled"})
                self.assertNotIn("reasoning_effort", payload)
                self.assertNotIn("output_config", payload)
            updated = self.catalog.save({**config, "enabled": ["custom"]})
            with self.assertRaisesRegex(ValueError, "连接已更新"):
                self.catalog.select(config["id"], "custom", None, config["version"])
            chosen = self.catalog.select(updated["id"], "custom", None, updated["version"])
            payload = self.catalog.client(chosen).payload("", "", None, None, 50, None)
            self.assertFalse({"reasoning", "reasoning_effort", "thinking", "output_config"} & payload.keys())
