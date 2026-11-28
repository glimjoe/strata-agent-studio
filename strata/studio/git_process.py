"""Bounded Git subprocesses for repository management.

The standalone supervisor keeps the operation lease and its own deadline
even if the HTTP server exits without running cleanup.
"""

import json
import os
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


GIT_OPTIONS = (
    "core.hooksPath=/dev/null",
    "core.fsmonitor=false",
    "core.untrackedCache=false",
    "init.templateDir=",
    "credential.helper=",
    "http.followRedirects=false",
    "http.sslVerify=true",
    "http.saveCookies=false",
    "protocol.allow=never",
    "protocol.http.allow=always",
    "protocol.https.allow=always",
    "submodule.recurse=false",
    "fetch.recurseSubmodules=false",
    "gc.auto=0",
    "maintenance.auto=false",
)
TRUSTED_ENV = {
    "PATH", "http_proxy", "https_proxy", "all_proxy", "no_proxy",
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    "GIT_SSL_CAINFO", "GIT_SSL_CAPATH", "CURL_CA_BUNDLE", "SSL_CERT_FILE", "SSL_CERT_DIR",
}
ASKPASS = """#!/bin/sh
case "$1" in
    Username*) printf '%s\\n' oauth2 ;;
    Password*) printf '%s\\n' "$STRATA_GIT_PAT" ;;
    *) exit 1 ;;
esac
"""
interrupted = False


def isolated_env():
    env = {key: os.environ[key] for key in TRUSTED_ENV if key in os.environ}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_NO_SYSTEM_ATTR="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        LC_ALL="C",
    )
    return env


class GitOperation:
    def __init__(self, lease, stopped, timeout):
        self.lease = lease
        self.stopped = stopped
        self.deadline = time.monotonic() + timeout

    def run(self, *args, pat=None, limit=1_000_000):
        remaining = self.deadline - time.monotonic()
        if self.stopped.is_set():
            raise ValueError("Git 操作已中断")
        if remaining <= 0:
            raise ValueError("Git 操作超时")
        request = json.dumps(
            {"args": list(map(str, args)), "pat": pat, "timeout": remaining, "limit": limit}
        ).encode()
        with subprocess.Popen(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=isolated_env(), start_new_session=True, pass_fds=(self.lease.fileno(),),
        ) as proc:
            try:
                while not self.stopped.is_set() and time.monotonic() < self.deadline + 2:
                    try:
                        output, _ = proc.communicate(request, timeout=0.25)
                        break
                    except subprocess.TimeoutExpired:
                        request = None
                else:
                    raise ValueError(
                        "Git 操作已中断" if self.stopped.is_set() else "Git 操作超时"
                    )
                if proc.returncode:
                    raise ValueError({
                        2: "Git 操作失败，请检查仓库地址与分支",
                        3: "Git 操作超时",
                        4: "Git 输出超过读取上限",
                        6: "Git 认证失败，请检查仓库权限与凭据",
                        7: "Git 无法验证 TLS 证书，请检查服务账号的 CA 配置",
                        8: "Git 无法连接远端，请检查网络、代理及仓库地址",
                    }.get(proc.returncode, "Git 操作已中断"))
                return output
            finally:
                if proc.poll() is None:
                    proc.terminate()


def error_code(stderr):
    message = stderr.lower()
    if any(part in message for part in (
        b"authentication failed", b"could not read username", b"returned error: 401",
        b"returned error: 403",
    )):
        return 6
    if any(part in message for part in (
        b"ssl certificate", b"certificate verification failed", b"certificate verify failed",
        b"certificate problem",
    )):
        return 7
    if any(part in message for part in (
        b"failed to connect", b"could not resolve host", b"could not resolve proxy",
        b"network is unreachable", b"connection timed out",
    )):
        return 8
    return 2


def run_git(request, scratch):
    env = isolated_env()
    env.update(HOME=scratch, XDG_CONFIG_HOME=scratch, XDG_CACHE_HOME=scratch)
    if request["pat"]:
        askpass = Path(scratch, "askpass")
        askpass.write_text(ASKPASS, encoding="utf-8")
        askpass.chmod(0o700)
        env.update(GIT_ASKPASS=str(askpass), STRATA_GIT_PAT=request["pat"])
    cmd = ["git", "--literal-pathspecs", "--no-pager"]
    for option in GIT_OPTIONS:
        cmd.extend(("-c", option))
    deadline = time.monotonic() + request["timeout"]
    if interrupted:
        return 5
    with subprocess.Popen(
        cmd + request["args"], cwd=scratch, env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=True,
    ) as git, selectors.DefaultSelector() as sel:
        try:
            output = bytearray()
            stderr = bytearray()
            sel.register(git.stdout, selectors.EVENT_READ, output)
            sel.register(git.stderr, selectors.EVENT_READ, stderr)
            while sel.get_map():
                remaining = deadline - time.monotonic()
                if interrupted:
                    return 5
                if remaining <= 0:
                    return 3
                for key, _ in sel.select(min(0.25, remaining)):
                    part = os.read(key.fd, 16384)
                    if not part:
                        sel.unregister(key.fileobj)
                        continue
                    key.data.extend(part)
                    if len(output) > request["limit"]:
                        return 4
                    if len(stderr) > 32768:
                        del stderr[:-32768]
            while git.poll() is None:
                if interrupted:
                    return 5
                if time.monotonic() >= deadline:
                    return 3
                time.sleep(0.025)
            if git.returncode:
                return error_code(stderr)
            if request["pat"] and request["pat"].encode() in output:
                return 2
            sys.stdout.buffer.write(output)
            return 0
        finally:
            try:
                os.killpg(git.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def interrupt(_signum, _frame):
    global interrupted
    interrupted = True


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt)
    try:
        with tempfile.TemporaryDirectory(prefix="strata-git-") as directory:
            sys.exit(run_git(json.load(sys.stdin.buffer), directory))
    except (OSError, ValueError):
        sys.exit(2)
