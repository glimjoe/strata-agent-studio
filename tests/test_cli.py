"""Exercise the public CLI across independent processes against a non-demo repo."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CliTest(unittest.TestCase):
    def test_new_repo_resume_report_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "delivery-rules"
            state = Path(tmp) / "checkpoints"
            repo.mkdir()
            env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
            def git(*args):
                subprocess.run(["git","-c","core.hooksPath="+os.devnull,*args],cwd=repo,env=env,
                               capture_output=True,check=True)
            def cli(*args):
                return subprocess.run([sys.executable,"-B",str(ROOT/"strata.py"),"--state",str(state),*args],
                                      cwd=tmp,capture_output=True,text=True,check=True).stdout
            git("init","-q","-b","main","--template=")
            for fee in (9,0,12,9):
                (repo/"delivery.json").write_text(json.dumps({"rules":{"base_fee":fee}}))
                git("add","delivery.json")
                git("commit","-qm","update bounds")
            first = json.loads(cli("ask","配送费 base_fee 何时调整？","--repo",str(repo),"--budget","3","--json"))
            self.assertEqual(first["report"]["read"],1)
            rid = first["id"]
            done = json.loads(cli("resume",rid,"--json"))
            self.assertEqual([c["new"] for c in done["report"]["changes"]],["0","12","9"])
            self.assertIn("[E3] → [E4]", cli("report",rid))
            self.assertEqual(json.loads(cli("verify",rid)),{"observations":4,"mismatches":[]})
            self.assertEqual(json.loads(cli("report",rid,"--format","json"))["id"],rid)


if __name__ == "__main__":
    unittest.main()
