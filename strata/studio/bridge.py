"""Isolate conflicting SDK dependencies; the parent owns all tools and model calls."""

import json
import os
import selectors
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXTERNAL = ("agentscope", "camel")


def python_for(name):
    if name not in EXTERNAL:
        raise ValueError("未知外部框架")
    return ROOT / ".strata-envs" / name / "bin" / "python"


def external_run(r, name):
    executable = python_for(name)
    if not executable.is_file():
        raise ValueError("请先运行 python3 scripts/framework_envs.py " + name)
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "SYSTEMROOT")
    }
    env.update(
        OTEL_SDK_DISABLED="true",
        PYTHONDONTWRITEBYTECODE="1",
        TOKENIZERS_PARALLELISM="false",
    )
    with (
        tempfile.TemporaryDirectory() as scratch,
        tempfile.TemporaryFile(mode="w+b") as log,
    ):
        proc = subprocess.Popen(
            [
                str(executable),
                "-I",
                "-B",
                str(Path(__file__).with_name("worker.py")),
                name,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            cwd=scratch,
            env=env,
        )
        latest = None
        review = None

        def send(value):
            proc.stdin.write((json.dumps(value, ensure_ascii=True) + "\n").encode())
            proc.stdin.flush()

        try:
            send({"question": r.question})
            # Unbuffered os.read avoids losing lines to a TextIO wrapper's read-ahead.
            buffer = b""
            deadline = time.monotonic() + 600
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while time.monotonic() < deadline:
                    r.check()
                    if b"\n" not in buffer:
                        if not selector.select(0.5):
                            continue
                        part = os.read(proc.stdout.fileno(), 65536)
                        if not part:
                            break
                        buffer += part
                        if len(buffer) > 250000:
                            raise ValueError("框架消息超过上限")
                        continue
                    line, buffer = buffer.split(b"\n", 1)
                    if not line.startswith(b"STRATA_RPC "):
                        continue
                    msg = json.loads(line[11:])
                    op = msg["op"]
                    role = msg.get("role", name)
                    r.trace(
                        name,
                        "framework.message",
                        {
                            "role": role,
                            "operation": op,
                            "received": msg.get("received", []),
                        },
                    )
                    if op == "done":
                        if not latest:
                            raise ValueError("框架没有生成报告")
                        proc.wait(timeout=8)
                        r.trace(
                            name,
                            "framework.completed",
                            {"runtime": name, "messages": msg["count"]},
                        )
                        return latest
                    if op == "plan":
                        value = r.plan()
                    elif op == "investigate":
                        r.collect(str(msg["task"])[:400], role, adaptive=r.live)
                        latest = r.write()
                        value = latest
                    elif op == "review":
                        if not latest:
                            raise ValueError("审稿缺少上游报告")
                        review = r.review(latest)
                        value = review
                    elif op == "revise":
                        if not latest or not review:
                            raise ValueError("修订缺少上游输入")
                        latest = r.write(latest, review)
                        value = latest
                    else:
                        raise ValueError("未知框架操作")
                    send(value)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()
        log.seek(0)
        lines = log.read().decode(errors="replace").splitlines()
        raise ValueError(
            "框架工作进程未完成：" + (lines[-1][:220] if lines else "无有效结果")
        )
