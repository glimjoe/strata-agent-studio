"""Append the event and its checkpoint in a single optimistic transaction."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def pack(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"))


class Store:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "sessions.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(
                    id TEXT PRIMARY KEY, repo TEXT NOT NULL, version INTEGER NOT NULL,
                    state TEXT NOT NULL, created TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS runs_repo ON runs(repo, created DESC);
                CREATE TABLE IF NOT EXISTS events(
                    run_id TEXT NOT NULL REFERENCES runs(id), version INTEGER NOT NULL,
                    event TEXT NOT NULL, PRIMARY KEY(run_id, version));
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def create(self, state, event):
        with self.connect() as db:
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?)", (state["id"], state["repo"],
                       0, pack(state), state["created"]))
            db.execute("INSERT INTO events VALUES(?,?,?)", (state["id"], 0, pack(event)))

    def read(self, run_id, repo=None):
        with self.connect() as db:
            row = db.execute("SELECT state,repo FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None or (repo is not None and str(repo) != row["repo"]):
            raise KeyError("调查不存在")
        return json.loads(row["state"])

    def save(self, state, expected, event):
        state["version"] = expected + 1
        with self.connect() as db:
            write = db.execute("UPDATE runs SET version=?,state=? WHERE id=? AND version=?",
                               (expected+1, pack(state), state["id"], expected))
            if write.rowcount:
                db.execute("INSERT INTO events VALUES(?,?,?)",
                           (state["id"], expected+1, pack(event)))
                return True
        return False

    def events(self, run_id, version):
        with self.connect() as db:
            rows = db.execute("SELECT event FROM events WHERE run_id=? AND version<=? ORDER BY version",
                              (run_id, version)).fetchall()
        return [json.loads(r["event"]) for r in rows]

    def recent(self, repo):
        with self.connect() as db:
            rows = db.execute("SELECT state FROM runs WHERE repo=? ORDER BY created DESC LIMIT 20",
                              (str(repo),)).fetchall()
        return [{k: s[k] for k in ("id", "question", "created", "status", "version")}
                for s in (json.loads(r["state"]) for r in rows)]
