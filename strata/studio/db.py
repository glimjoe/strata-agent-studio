"""Durable projects, research runs, trace events and lab artifacts."""

import json
import threading
from datetime import datetime, timezone
from uuid import uuid4

from ..store import Store, pack


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Database(Store):
    def __init__(self, directory):
        super().__init__(directory)
        self.wake = threading.Condition()
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS studio_runs(id TEXT PRIMARY KEY, created TEXT NOT NULL,
              status TEXT NOT NULL, kind TEXT NOT NULL, request TEXT NOT NULL, result TEXT, error TEXT);
            CREATE TABLE IF NOT EXISTS studio_events(run_id TEXT NOT NULL REFERENCES studio_runs(id),
              seq INTEGER NOT NULL, at TEXT NOT NULL, role TEXT NOT NULL, action TEXT NOT NULL,
              data TEXT NOT NULL, PRIMARY KEY(run_id,seq));
            CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, title TEXT NOT NULL,
              source TEXT NOT NULL, body TEXT NOT NULL, origin TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, scope TEXT NOT NULL,
              kind TEXT NOT NULL, body TEXT NOT NULL, at TEXT NOT NULL, origin TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS memory_scope ON memories(scope,at);
            CREATE TABLE IF NOT EXISTS studio_objects(kind TEXT NOT NULL,id TEXT NOT NULL,
              value TEXT NOT NULL,updated TEXT NOT NULL,PRIMARY KEY(kind,id));
            """)

    def start_run(self, kind, request, *, a2a_key=None):
        rid = uuid4().hex
        with self.connect() as db:
            db.execute(
                "INSERT INTO studio_runs VALUES(?,?,?,?,?,NULL,NULL)",
                (rid, stamp(), "queued", kind, pack(request)),
            )
            if a2a_key is not None:
                db.execute(
                    "INSERT INTO studio_objects(kind,id,value,updated) VALUES('a2a-message',?,?,?)",
                    (a2a_key, pack({"id": rid}), stamp()),
                )
        return rid

    def claim_run(self, rid, recovery=None):
        with self.connect() as db:
            changed = db.execute(
                "UPDATE studio_runs SET status='running' WHERE id=? AND status='queued'",
                (rid,),
            ).rowcount
            if changed and recovery is not None:
                self._append_event(db, rid, "调度器", "run.resumed", recovery)
        if changed and recovery is not None:
            with self.wake:
                self.wake.notify_all()
        return bool(changed)

    def finish_run(self, rid, status, *, result=None, error=None, expected="running"):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = db.execute("SELECT status,kind FROM studio_runs WHERE id=?", (rid,)).fetchone()
            if run["status"] == "cancelling":
                status, result, error = "cancelled", None, "Cancelled"
            elif run["status"] != expected or status == "cancelled":
                return
            db.execute("UPDATE studio_runs SET status=?,result=?,error=? WHERE id=?",
                       (status, pack(result) if result is not None else None, error, rid))
            data = {"kind": run["kind"]} if status == "completed" else {"reason": error}
            self._append_event(db, rid, "调度器", "run." + status, data)
        with self.wake:
            self.wake.notify_all()

    def _append_event(self, db, rid, role, action, data):
        db.execute(
            "INSERT INTO studio_events SELECT ?,coalesce(max(seq),0)+1,?,?,?,? "
            "FROM studio_events WHERE run_id=?",
            (rid, stamp(), role, action, pack(data), rid),
        )

    def trace(self, rid, role, action, data):
        with self.connect() as db:
            self._append_event(db, rid, role, action, data)
        with self.wake:
            self.wake.notify_all()

    def events_after(self, rid, seq=0):
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM studio_events WHERE run_id=? AND seq>? ORDER BY seq",
                (rid, seq),
            ).fetchall()
        return [dict(r) | {"data": json.loads(r["data"])} for r in rows]

    def run(self, rid):
        with self.connect() as db:
            row = db.execute("SELECT * FROM studio_runs WHERE id=?", (rid,)).fetchone()
        if not row:
            raise KeyError("任务不存在")
        return dict(row) | {
            "request": json.loads(row["request"]),
            "result": json.loads(row["result"]) if row["result"] else None,
        }

    def list_runs(self, before=None):
        with self.connect() as db:
            cursor = ""
            args = ()
            if before is not None:
                row = db.execute("SELECT rowid FROM studio_runs WHERE id=?", (before,)).fetchone()
                if not row:
                    raise KeyError("任务不存在")
                cursor, args = "WHERE rowid < ?", (row[0],)
            rows = db.execute(
                f"SELECT id,created,status,kind,request FROM studio_runs {cursor} ORDER BY rowid DESC LIMIT 80",
                args,
            ).fetchall()
        return [dict(r) | {"request": json.loads(r["request"])} for r in rows]

    def memory(self, scope, kind, body, origin):
        if kind not in ("episodic", "semantic", "procedural"):
            raise ValueError("未知记忆类型")
        mid = "M" + uuid4().hex[:12]
        with self.connect() as db:
            db.execute(
                "INSERT INTO memories VALUES(?,?,?,?,?,?)",
                (mid, scope, kind, body[:5000], stamp(), origin),
            )
        return mid

    def memories(self, scope):
        with self.connect() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM memories WHERE scope=? ORDER BY rowid DESC LIMIT 100",
                    (scope,),
                )
            ]

    def put(self, kind, oid, value):
        with self.connect() as db:
            db.execute(
                "INSERT INTO studio_objects VALUES(?,?,?,?) ON CONFLICT(kind,id) DO UPDATE "
                "SET value=excluded.value,updated=excluded.updated",
                (kind, oid, pack(value), stamp()),
            )
        return value

    def get(self, kind, oid):
        with self.connect() as db:
            row = db.execute(
                "SELECT value FROM studio_objects WHERE kind=? AND id=?", (kind, oid)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def objects(self, kind):
        with self.connect() as db:
            return [
                dict(id=r[0], value=json.loads(r[1]), updated=r[2])
                for r in db.execute(
                    "SELECT id,value,updated FROM studio_objects WHERE kind=? ORDER BY updated DESC LIMIT 80",
                    (kind,),
                )
            ]
