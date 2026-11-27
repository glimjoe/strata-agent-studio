import importlib.util
import tempfile
import time
import unittest

from strata.demo import demo_repo
from strata.repository import Repository
from strata.studio.benchmarks import gaia_equal, gaia_grade
from strata.studio.bridge import python_for
from strata.studio.integrations import api_schema, n8n_workflow
from strata.studio.protocols import register, discovery
from strata.studio.service import Service


class ResearchExtras(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.s = Service(work.name, Repository(demo_repo(work.name)))
        self.addCleanup(self.s.close)

    def test_gaia_local_grading_alignment(self):
        truth = '{"task_id":"a","Final answer":"1200"}\n{"task_id":"b","Final answer":"A;B"}'
        pred = '{"task_id":"b","model_answer":"a,b"}\n{"task_id":"a","model_answer":"$1,200"}'
        self.assertEqual(gaia_grade(truth, pred)["passed"], 2)
        self.assertEqual(gaia_grade(truth, pred.splitlines()[0])["passed"], 1)

    def test_gaia_list_boundaries(self):
        self.assertFalse(gaia_equal("12", "1,2"))
        self.assertTrue(gaia_equal("1%;2", "1,2"))
        self.assertFalse(gaia_equal("AB,2", "A.B,2"))
        self.assertTrue(gaia_equal("A B", "A.B"))

    def test_lowcode_contract_and_local_discovery(self):
        schema = api_schema("http://localhost")
        self.assertIn("/integrations/research", schema["paths"])
        graph = n8n_workflow("http://localhost")
        self.assertEqual(
            graph["nodes"][1]["parameters"]["url"],
            "http://localhost/integrations/research",
        )
        register(
            self.s.db,
            {
                "id": "archive",
                "name": "归档助手",
                "url": "http://localhost/a2a/research",
            },
        )
        self.assertEqual(
            len(discovery("http://localhost", self.s.db.objects("agent"))["items"]), 3
        )

    def framework(self, mode):
        rid = self.s.submit(
            {"mode": mode, "backend": "local", "question": "解释 ReAct 证据采集"}
        )
        deadline = time.monotonic() + 90
        while (r := self.s.db.run(rid))["status"] in (
            "queued",
            "running",
        ) and time.monotonic() < deadline:
            time.sleep(0.06)
        self.assertEqual(r["status"], "completed", r["error"])
        self.assertTrue(r["result"]["citations"])
        self.assertTrue(
            any(
                e["action"] == "framework.completed"
                for e in self.s.db.events_after(rid)
            )
        )

    @unittest.skipUnless(
        importlib.util.find_spec("langgraph"), "安装 Studio 主依赖以运行 LangGraph"
    )
    def test_langgraph(self):
        self.framework("langgraph")

    @unittest.skipUnless(
        importlib.util.find_spec("autogen_agentchat"),
        "安装 Studio 主依赖以运行 AutoGen",
    )
    def test_autogen(self):
        self.framework("autogen")

    @unittest.skipUnless(python_for("camel").is_file(), "安装 CAMEL 隔离环境以运行")
    def test_camel(self):
        self.framework("camel")

    @unittest.skipUnless(
        python_for("agentscope").is_file(), "安装 AgentScope 隔离环境以运行"
    )
    def test_agentscope(self):
        self.framework("agentscope")
