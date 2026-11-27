"""A deterministic synthetic history with an intentional red herring and rollback."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

QUESTIONS = [
    "冷缓存的 `cold_ttl_seconds` 何时调低？中途恢复过吗？",
    "热缓存的 `warm_ttl_seconds` 在哪次提交发生了变化？",
    "`src/reader.py::serve_stale()` 从哪次提交开始出现？",
]
CASES = [
    (QUESTIONS[0], [(3, "60", "5"), (5, "5", "60"), (7, "60", "5")]),
    (QUESTIONS[1], [(2, "900", "1200")]),
    (QUESTIONS[2], [(6, "false", "true")]),
    ("追踪 `config/cache.json#/never_existed`", []),
]


def demo_repo(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / "relay-cache"
    marker = ".git/strata-fixture-v1"
    if (dest / marker).is_file():
        return dest
    if dest.exists():
        raise ValueError("演示目标目录已存在且没有演示标记，请另选 --state 目录")
    work = Path(tempfile.mkdtemp(prefix=".building-relay-", dir=directory))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Relay Lab", GIT_AUTHOR_EMAIL="lab@example.invalid",
               GIT_COMMITTER_NAME="Relay Lab", GIT_COMMITTER_EMAIL="lab@example.invalid")

    def git(*args):
        subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(work), *args],
                       env=env, check=True, capture_output=True, timeout=8)

    def config(cold, warm):
        (work / "config/cache.json").write_text(json.dumps({"cache": {"cold_ttl_seconds": cold,
            "warm_ttl_seconds": warm}, "prefetch": {"enabled": False}, "metrics": {"enabled": True}},
            indent=2) + "\n", encoding="utf-8")

    def commit(day, title):
        stamp = f"2025-03-{day:02d}T10:00:00+08:00"
        env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        git("add", "--all")
        git("commit", "-q", "-m", title)

    try:
        git("init", "-q", "-b", "main", "--template=")
        (work / "src").mkdir()
        (work / "config").mkdir()
        config(60, 900)
        (work / "src/reader.py").write_text("def read(cache, key):\n    return cache.get(key)\n")
        commit(1, "Seed cache policy and reader")
        (work / "NOTES.md").write_text("Proposal: reduce the cold cache TTL to five seconds.\n")
        commit(2, "Propose a five-second cold cache")
        config(60, 1200)
        commit(3, "Extend the warm cache window")
        config(5, 1200)
        commit(4, "Tighten cold reads for the latency trial")
        (work / "NOTES.md").write_text("Measure cold reads over the trial period.\n")
        commit(5, "Record the observation window")
        config(60, 1200)
        commit(6, "Restore the previous cold cache policy")
        (work / "src/reader.py").write_text("def read(cache, key):\n    if cache.offline:\n"
                                            "        return cache.serve_stale()\n    return cache.get(key)\n")
        commit(7, "Serve stale entries while offline")
        config(5, 1200)
        commit(8, "Reapply the short cold cache window")
        (work / "NOTES.md").write_text("Trial complete. The short window is the repository default.\n")
        commit(9, "Publish trial notes")
        (work / marker).write_text("1\n")
        try:
            work.rename(dest)
        except OSError:
            if not (dest / marker).is_file():
                raise
        return dest
    finally:
        if work.exists():
            shutil.rmtree(work)
