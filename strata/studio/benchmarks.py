"""Pinned BFCL sample and local GAIA-format grading; no gated data is bundled."""

import json
import re
import string
import subprocess
from pathlib import Path

from .model import obj, STRING

REV = "58f57e9124ea981403792dd51e00a6577e621fae"
BASE = "https://api.github.com/repos/ShishirPatil/gorilla/contents/berkeley-function-call-leaderboard/bfcl_eval/data/"


def bfcl_data(directory, subpath):
    folder = Path(directory) / "benchmarks"
    folder.mkdir(exist_ok=True)
    dest = folder / (REV + "-" + subpath.replace("/", "_"))
    if dest.is_file():
        raw = dest.read_bytes()
    else:
        url = BASE + subpath + "?ref=" + REV
        proc = subprocess.run(
            [
                "curl",
                "--disable",
                "-fsS",
                "--retry",
                "2",
                "--proto",
                "=https",
                "--max-time",
                "35",
                "-H",
                "Accept: application/vnd.github.raw+json",
                url,
            ],
            capture_output=True,
            timeout=115,
        )
        if proc.returncode or len(proc.stdout) > 3_000_000:
            raise ValueError("BFCL 官方数据下载失败，请稍后重试")
        raw = proc.stdout
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if not rows or not all(isinstance(r, dict) and "id" in r for r in rows):
        raise ValueError("BFCL 数据格式无效")
    if not dest.exists():
        import tempfile

        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(raw)
            tmp = Path(f.name)
        tmp.replace(dest)
    return {row["id"]: row for row in rows}


def bfcl(service, trace):
    name = "BFCL_v4_simple_python.json"
    questions = bfcl_data(service.directory, name)
    answers = bfcl_data(service.directory, "possible_answer/" + name)
    rows = []
    for i in range(3):
        ident = "simple_python_" + str(i)
        question = questions[ident]
        func = question["function"][0]
        schema = json.loads(
            json.dumps(func["parameters"])
            .replace('"dict"', '"object"')
            .replace('"float"', '"number"')
        )
        alias = func["name"].replace(".", "_")
        spec = {
            "type": "function",
            "name": alias,
            "description": func["description"],
            "parameters": schema,
            "strict": False,
        }
        prompt = question["question"][0][0]["content"]
        _, calls, meta = service.model.request(
            "Select the best tool and provide its arguments.", prompt, tools=[spec]
        )
        truth = answers[ident]["ground_truth"][0]
        expected = truth[func["name"]]
        actual = (
            calls[0]["args"] if len(calls) == 1 and calls[0]["name"] == alias else {}
        )
        correct = (
            len(calls) == 1
            and calls[0]["name"] == alias
            and set(actual) <= set(expected)
            and all(
                (k in actual and actual[k] in accepted)
                or (k not in actual and "" in accepted)
                for k, accepted in expected.items()
            )
        )
        row = {
            "name": ident,
            "suite": "BFCL v4 simple_python",
            "pass": correct,
            "expected": truth,
            "actual": [{"name": c["name"], "args": c["args"]} for c in calls],
            "model": meta["model"],
        }
        rows.append(row)
        trace("BFCL", "eval.case", row)
    return {
        "benchmark": "BFCL v4 · 3 个固定样本 · 项目参数匹配器",
        "revision": REV,
        "passed": sum(r["pass"] for r in rows),
        "total": len(rows),
        "cases": rows,
        "source": "https://github.com/ShishirPatil/gorilla/tree/" + REV,
    }


def gaia_equal(predicted, reference):
    def number(s, *, prediction=False):
        if prediction:
            s = s.translate(str.maketrans("", "", ",$%"))
        try:
            return float(s)
        except ValueError:
            return None

    def norm(s, punctuation=True):
        text = "".join(str(s).lower().split())
        return (
            text.translate(str.maketrans("", "", string.punctuation))
            if punctuation
            else text
        )

    reference = str(reference)
    predicted = str(predicted)
    if number(reference) is not None:
        return number(reference) == number(predicted, prediction=True)
    if "," in reference or ";" in reference:
        left = re.split("[,;]", reference)
        right = re.split("[,;]", predicted)
        if len(left) != len(right):
            return False
        return all(
            number(x) == number(y, prediction=True)
            if number(x) is not None
            else norm(x, False) == norm(y, False)
            for x, y in zip(left, right)
        )
    return norm(reference) == norm(predicted)


def gaia_grade(truth_jsonl, submission_jsonl):
    def parse(raw, field):
        if not isinstance(raw, str) or len(raw) > 25000:
            raise ValueError("每个输入限 25000 字")
        rows = {}
        for line in raw.splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            key = item.get("task_id")
            if not isinstance(key, str) or key in rows or field not in item:
                raise ValueError("缺少字段或 task_id 重复")
            rows[key] = item[field]
        if not rows:
            raise ValueError("数据为空")
        return rows

    truth = parse(truth_jsonl, "Final answer")
    pred = parse(submission_jsonl, "model_answer")
    cases = [
        {"id": k, "pass": k in pred and gaia_equal(pred[k], v)}
        for k, v in truth.items()
    ]
    return {
        "passed": sum(c["pass"] for c in cases),
        "total": len(cases),
        "cases": cases,
        "extra_ids": sorted(set(pred) - set(truth)),
    }


def compare(service, first, second):
    if first == second:
        raise ValueError("请选择两份不同的报告")
    runs = [service.db.run(uid) for uid in (first, second)]
    if any(r["kind"] != "research" or r["status"] != "completed" for r in runs):
        raise ValueError("只能比较已完成的研究报告")
    if runs[0]["request"]["question"] != runs[1]["request"]["question"]:
        raise ValueError("盲评需要两份回答相同问题的报告")
    votes = []
    for order in ((0, 1), (1, 0)):
        samples = [runs[k]["result"] for k in order]
        data = {
            "question": runs[0]["request"]["question"],
            "answers": [
                {
                    "answer": a["answer"][:6000],
                    "sources": [d["body"][:550] for d in a["sources"][:4]],
                }
                for a in samples
            ],
        }
        out, _, usage = service.model.request(
            "Blind judge factual grounding and relevance. Output A, B or tie, with a brief Chinese reason.",
            data,
            schema=obj(
                winner={"type": "string", "enum": ["A", "B", "tie"]}, reason=STRING
            ),
        )
        winner = (
            "tie"
            if out["winner"] == "tie"
            else runs[order[0 if out["winner"] == "A" else 1]]["id"]
        )
        votes.append(
            {
                "order": [runs[k]["id"] for k in order],
                "winner": winner,
                "reason": out["reason"],
                "usage": usage,
            }
        )
    return {
        "votes": votes,
        "winner": votes[0]["winner"]
        if votes[0]["winner"] == votes[1]["winner"]
        else "inconclusive",
    }
