"""Read committed Git objects, never the working tree."""
from __future__ import annotations

import os
import selectors
import subprocess
import time
from pathlib import Path


class GitError(ValueError):
    pass


class Repository:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        if not self.path.is_dir():
            raise GitError("仓库目录不存在")
        self.bare = False
        self.bare = self.git("rev-parse", "--is-bare-repository").strip() == b"true"
        flag = "--absolute-git-dir" if self.bare else "--show-toplevel"
        self.path = Path(os.fsdecode(self.git("rev-parse", flag).rstrip(b"\n")))

    def environment(self):
        return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(self, *args, limit=512_000, prefix=False):
        env = self.environment()
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                   GIT_TERMINAL_PROMPT="0", LC_ALL="C")
        location = "--git-dir" if self.bare else "-C"
        cmd = ["git", "--literal-pathspecs", "--no-pager", location, str(self.path), *args]
        with subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc, selectors.DefaultSelector() as sel:
            try:
                sel.register(proc.stdout, selectors.EVENT_READ)
                output = bytearray()
                deadline = time.monotonic() + 5
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not sel.select(remaining):
                        raise GitError("Git 读取超过 5 秒")
                    block = os.read(proc.stdout.fileno(), 16384)
                    if not block:
                        break
                    output.extend(block)
                    if len(output) > limit:
                        if prefix:
                            return bytes(output[:limit])
                        raise GitError("Git 输出超过读取上限")
                if proc.wait(timeout=max(.1, deadline - time.monotonic())):
                    raise GitError("无法读取 Git 对象，请检查仓库或提交是否仍然可用")
                return bytes(output)
            finally:
                if proc.poll() is None:
                    proc.kill()

    def head(self):
        return self.git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()

    def branch(self):
        ref = self.git("rev-parse", "--symbolic-full-name", "HEAD").decode().strip()
        return ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else None

    def history(self, head, window):
        raw = self.git("log", "--first-parent", "--no-show-signature", "-z",
                       f"--max-count={window + 1}", "--format=%H%x00%cI%x00%s", head, "--")
        fields = raw.rstrip(b"\0").split(b"\0") if raw else []
        # An empty final subject is a valid field.
        fields = raw.split(b"\0")[:-1] if raw.endswith(b"\0") else fields
        commits = [{"sha": fields[i].decode(), "date": fields[i+1].decode(),
                    "title": fields[i+2].decode(errors="replace")[:240]}
                   for i in range(0, len(fields), 3)]
        shallow = self.git("rev-parse", "--is-shallow-repository").strip() == b"true"
        return list(reversed(commits[:window])), len(commits) > window or shallow

    def paths(self, head):
        raw = self.git("ls-tree", "-r", "-z", "--name-only", head, limit=64000, prefix=True)
        return [p.decode(errors="replace") for p in raw.split(b"\0")[:-1][:512]]

    def entry(self, sha, path):
        raw = self.git("ls-tree", "-z", "-l", sha, "--", path)
        if not raw:
            return None
        header = raw.split(b"\t", 1)[0].split()
        return {"regular": header[0] in (b"100644", b"100755"), "oid": header[2].decode(),
                "size": int(header[3]) if header[3].isdigit() else 0}

    def blob(self, oid):
        return self.git("cat-file", "blob", oid, limit=131072)
