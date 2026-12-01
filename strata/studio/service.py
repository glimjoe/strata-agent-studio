"""One durable coordinator per workspace. Workers publish replayable events."""

import fcntl
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import asdict

from .. import engine
from .db import Database
from .knowledge import INDEX_FORMAT, Knowledge
from .model import OpenAI
from .tools import Registry
from .modes import MODES
from .research import Research, Cancelled
from .town import Town
from .workflow import DEFAULT, order
from .workspaces import LocalWorkspace


TRAINING_LOCK = threading.Lock()


class Service:
    def __init__(self, state, repo, key_file=None, model=None, *, binding=None, providers=None):
        self.providers = providers
        self.binding = binding or LocalWorkspace(state, repo)
        self.directory = self.binding.directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lease = (self.directory / "worker.lock").open("a")
        try:
            fcntl.flock(self.lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lease.close()
            raise ValueError(
                "同一工作区已有 Studio 运行，请使用现有服务或另选 --state"
            ) from None
        self.db = Database(self.directory)
        self.repo = repo
        self.repository_url = self.binding.repository_url
        self.model = model or OpenAI(key_file)
        self.kb = Knowledge(self.db)
        self.tools = Registry(self.db, self.kb, repo)
        self.town = Town(self.db, self.model)
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.protocol_lock = threading.RLock()
        self.train_lock = TRAINING_LOCK
        with self.db.connect() as db:
            db.execute(
                "UPDATE studio_runs SET status='interrupted' WHERE status IN ('running','queued','cancelling')"
            )
        with self.indexed():
            pass

    def _index(self, head):
        return self.db.put("workspace", "index", self.kb.index_repo(self.repo, head))

    @contextmanager
    def indexed(self):
        with self.binding.capture() as snapshot:
            pinned = self.db.get("workspace", "index")
            if not pinned or pinned.get("format") != INDEX_FORMAT or pinned["sha"] != snapshot.head:
                self._index(snapshot.head)
            yield snapshot

    def reindex(self):
        with self.binding.capture() as snapshot:
            return self._index(snapshot.head)

    def start_git(self, question, **options):
        with self.binding.capture() as snapshot:
            return engine.start(self.db, self.repo, question, **asdict(snapshot), **options)

    def close(self):
        self.pool.shutdown(wait=True)
        self.lease.close()

    def submit(self, req, *, a2a_key=None):
        kind = req.get("kind", "research")
        if kind not in ("research", "travel", "eval", "training"):
            raise ValueError("未知任务类型")
        chosen = None
        backend = req.get("backend", "provider" if "connection_id" in req else "openai")
        if backend == "provider" or "connection_id" in req:
            if backend != "provider" or kind != "research" or not self.providers:
                raise ValueError("模型连接只适用于在线研究")
            chosen = self.providers.select(req.get("connection_id"), req.get("model"), req.get("effort"),
                                           req.get("connection_version"))
        if backend not in ("openai", "local", "provider"):
            raise ValueError("未知执行后端")
        if backend == "openai" and kind != "training" and not self.model.key:
            raise ValueError("模型未配置，可选择本地策略")
        question = req.get(
            "question",
            {"travel": "制定行程", "training": "策略训练", "eval": "运行评测"}.get(
                kind, ""
            ),
        )
        if not isinstance(question, str) or not 0 < len(question.strip()) <= 1200:
            raise ValueError("问题长度须为 1 到 1200 字")
        mode = req.get("mode", "react")
        budget = req.get("budget", 8500)
        if mode not in MODES or type(budget) is not int or not 600 <= budget <= 18000:
            raise ValueError("模式或上下文预算无效")
        safe = {
            k: req[k]
            for k in (
                "city",
                "days",
                "money",
                "start",
                "seed",
                "context_id",
                "a2a_agent",
                "parent",
                "profile",
            )
            if k in req
        }
        safe.update(
            question=question,
            mode=mode,
            backend=backend,
            budget=budget,
            web=req.get("web") is True,
            live_data=req.get("live_data") is True,
            scope="workspace",
        )
        if chosen:
            safe["selection"] = chosen
        if "parent" in safe:
            old = self.db.run(safe["parent"])
            if old["status"] != "completed":
                raise ValueError("父任务尚未完成")
            safe["parent_summary"] = (
                old["result"].get("answer")
                or json.dumps(old["result"], ensure_ascii=False)
            )[:1400]
        if mode == "workflow":
            graph = req.get("graph", DEFAULT)
            order(graph)
            safe["graph"] = graph
        with self.indexed() as snapshot:
            safe.update(asdict(snapshot))
            rid = self.db.start_run(kind, safe, a2a_key=a2a_key)
            self._dispatch(rid)
        return rid

    def _dispatch(self, rid, **work_options):
        try:
            self.pool.submit(self.work, rid, **work_options)
        except RuntimeError as exc:
            self.db.finish_run(rid, "failed", error=str(exc)[:400], expected="queued")

    def cancel(self, rid):
        with self.db.connect() as db:
            db.execute(
                "UPDATE studio_runs SET status='cancelling' WHERE id=? AND status IN ('running','queued')",
                (rid,),
            )
        return self.db.run(rid)

    def resume(self, rid):
        with self.db.connect() as db:
            changed = db.execute(
                "UPDATE studio_runs SET status='queued',error=NULL WHERE id=? AND status IN ('failed','interrupted','cancelled')",
                (rid,),
            ).rowcount
        if changed:
            self._dispatch(rid, resumed=True)
        return self.db.run(rid)

    def work(self, rid, *, resumed=False):
        row = self.db.run(rid)
        kind, req = row["kind"], row["request"]
        recovery = None
        if resumed:
            recovery = {
                "kind": kind,
                "replay": "matching_checkpoints" if kind == "research" else "from_start",
            }

        def trace(role, action, data):
            if self.db.run(rid)["status"] == "cancelling":
                raise Cancelled()
            self.db.trace(rid, role, action, data)

        try:
            with self.train_lock if kind == "training" else nullcontext():
                if not self.db.claim_run(rid, recovery):
                    raise Cancelled()
                if kind == "research":
                    result = Research(self, rid, req).execute()
                elif kind == "travel":
                    from .travel import itinerary

                    result = itinerary(self, req, trace)
                elif kind == "training":
                    from .training import train

                    seed = req.get("seed", 17)
                    if type(seed) is not int or not 0 <= seed < 100000:
                        raise ValueError("种子须为 0 至 99999 的整数")
                    result = train(self.directory, rid, seed, trace)
                elif req.get("profile") == "bfcl":
                    if req["backend"] != "openai":
                        raise ValueError("BFCL 模型评测需要 OpenAI 后端")
                    from .benchmarks import bfcl

                    result = bfcl(self, trace)
                else:
                    from .evaluation import evaluate

                    result = evaluate(self, req, trace)
            self.db.finish_run(rid, "completed", result=result)
        except Exception as exc:
            status = "cancelled" if isinstance(exc, Cancelled) else "failed"
            reason = (str(exc) or type(exc).__name__)[:400]
            self.db.finish_run(rid, status, error=reason)
