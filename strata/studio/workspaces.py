"""Repository catalog, workspace identity and publication of managed checkouts."""

import fcntl
import hashlib
import json
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from ..repository import Repository
from .git_process import GitOperation, isolated_env
from .repository_credentials import Credentials, credential_directory

ID = re.compile(r"[0-9a-f]{32}")
SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
BRANCH_TIMEOUT = 30
CHECKOUT_TIMEOUT = 300


@dataclass(frozen=True)
class Snapshot:
    repository_id: str
    branch: str | None
    head: str


class LocalWorkspace:
    def __init__(self, state, repo):
        identity = hashlib.sha256(str(repo.path).encode()).hexdigest()
        self.repository_id = identity[:32]
        self.directory = Path(state) / "studio" / identity[:12]
        self.repo = repo
        self.name = repo.path.name
        self.provider = "local"
        try:
            remote = repo.git("remote", "get-url", "origin").decode().strip()
        except ValueError:
            remote = ""
        github = re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?",
            remote,
        )
        self.repository_url = "https://github.com/" + github[1] if github else None
        self.lock = threading.RLock()

    def current(self):
        return Snapshot(self.repository_id, self.repo.branch(), self.repo.head())

    @contextmanager
    def capture(self):
        with self.lock:
            yield self.current()


class PublishedRepository(Repository):
    def __init__(self, workspace):
        self.workspace = workspace
        super().__init__(workspace.objects)
        if not self.bare or self.path != workspace.objects:
            raise ValueError("托管 Git 对象库无效")

    def environment(self):
        return isolated_env()

    def head(self):
        return self.workspace.current().head

    def branch(self):
        return self.workspace.current().branch


def remote_url(provider, url):
    invalid = ValueError("请输入不含凭据、查询或片段的仓库 HTTP(S) 地址")
    if not isinstance(url, str) or not 1 <= len(url) <= 1000:
        raise invalid
    if re.search(r"[\s\x00-\x1f\x7f\\?#]", url):
        raise invalid
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise invalid from None
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.username is not None
        or not re.fullmatch(r"(?:[A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\])(?::[0-9]+)?", parts.netloc)
        or port == 0
    ):
        raise invalid
    path = parts.path.rstrip("/").removesuffix(".git")
    names = path[1:].split("/")
    if not path.startswith("/") or len(names) < 2 or any(
        name in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
        for name in names
    ):
        raise invalid
    if provider == "github":
        if parts.scheme != "https" or parts.netloc.lower() != "github.com" or len(names) != 2:
            raise ValueError("GitHub 仅接受公开仓库的 github.com HTTPS 地址")
        path = path.lower()
    elif provider != "gitlab":
        raise ValueError("请选择 GitHub 或 GitLab")
    return f"{parts.scheme}://{parts.netloc.lower()}{path}"


def check_pat(pat):
    if not isinstance(pat, str) or not re.fullmatch(r"[!-~]{1,512}", pat):
        raise ValueError("请输入有效的 GitLab PAT")
    return pat


def safe_directory(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError("托管仓库目录无效")
    return path


class ManagedWorkspace:
    def __init__(self, catalog, entry):
        self.catalog = catalog
        self.repository_id = entry["id"]
        self.directory = catalog.state / "studio" / self.repository_id
        self.provider = entry["provider"]
        self.repository_url = entry["url"]
        self.name = self.repository_url.rsplit("/", 1)[-1]
        self.lock = threading.RLock()

    @property
    def root(self):
        return safe_directory(safe_directory(self.catalog.deployment / "repos") / self.repository_id)

    @property
    def objects(self):
        return safe_directory(self.root / "objects.git")

    def tree_path(self, generation):
        if not ID.fullmatch(generation):
            raise ValueError("托管代码目录无效")
        return self.catalog.deployment / "repos" / self.repository_id / "checkouts" / generation

    def tree(self, generation):
        parent = safe_directory(self.root / "checkouts")
        return safe_directory(parent / self.tree_path(generation).name)

    def current(self):
        active = self.catalog.entry(self.repository_id)["active"]
        if not active:
            raise KeyError()
        return Snapshot(self.repository_id, active["branch"], active["head"])

    @contextmanager
    def capture(self):
        with self.lock:
            yield self.current()

    def acquire_lease(self):
        root = self.root
        root.mkdir(parents=True, exist_ok=True)
        if (root / "operation.lock").is_symlink():
            raise ValueError("托管仓库操作锁无效")
        lease = (root / "operation.lock").open("a")
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            lease.close()
            raise
        return lease

    def verify_tree(self, git, active):
        tree = self.tree(active["generation"])
        pointer = tree / ".git"
        if pointer.is_symlink() or not pointer.is_file():
            raise ValueError("本地检出已移动或修改，请先还原")
        run = lambda *args, **kw: git.run("-C", tree, *args, **kw)
        head, common, top = run(
            "rev-parse", "HEAD", "--path-format=absolute", "--git-common-dir", "--show-toplevel"
        ).decode().splitlines()
        if (head, Path(common), Path(top)) != (active["head"], self.objects, tree):
            raise ValueError("本地检出已移动或修改，请先还原")
        if run(
            "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching",
            limit=65_536,
        ):
            raise ValueError("本地检出有未提交修改，请先还原")

    def checkout(self, git, entry, branch, generation):
        bare = self.objects
        worktree = self.tree(generation)
        git.run("check-ref-format", "refs/heads/" + branch)
        original = entry["active"]
        if original:
            self.verify_tree(git, original)
        else:
            git.run("init", "--bare", bare)
        pat = self.catalog.password(entry)
        run = lambda *args, **kw: git.run("--git-dir", bare, *args, **kw)
        run(
            "fetch", "--force", "--prune", "--no-recurse-submodules",
            "--", entry["url"] + ".git",
            "+refs/heads/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*",
            pat=pat,
        )
        head = run("rev-parse", "--verify", f"refs/remotes/origin/{branch}^{{commit}}").decode().strip()
        if not SHA.fullmatch(head) or run("rev-parse", "--is-shallow-repository").strip() != b"false":
            raise ValueError("Git 未返回完整的分支提交历史")
        if original and original["branch"] == branch and original["head"] == head:
            self.verify_tree(git, original)
            self.catalog.finish(self.repository_id, "completed")
            return
        worktree.parent.mkdir(exist_ok=True)
        run("worktree", "add", "--detach", "--", worktree, head)
        active = {"branch": branch, "head": head, "generation": generation}
        self.verify_tree(git, active)
        with self.lock:
            if original:
                self.verify_tree(git, original)
            run("update-ref", "refs/strata/pins/" + head, head)
            self.catalog.publish(self.repository_id, active)
        previous = entry["previous"]
        if previous:
            try:
                self.verify_tree(git, previous)
                run("worktree", "remove", "--", self.tree(previous["generation"]))
            except (ValueError, OSError):
                pass  # Leave modified, displaced or unavailable trees in place.


class Workspaces:
    def __init__(self, state, bootstrap_repo, key_file=None, *, deployment_root, credential_root=None, model=None):
        from .service import Service
        from .providers import ProviderCatalog

        self.state = Path(state).resolve()
        self.state.mkdir(parents=True, exist_ok=True)
        self.deployment = Path(deployment_root).resolve()
        self.credentials = Credentials(
            credential_root or credential_directory(), (self.deployment, self.state, bootstrap_repo.path)
        )
        self.db = self.state / "repositories.sqlite3"
        self.key_file, self.model = key_file, model
        self.bootstrap = LocalWorkspace(self.state, bootstrap_repo)
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.managed = {}
        self.services = {}
        self.catalog_lease = (self.state / "repositories.lock").open("a")
        try:
            try:
                fcntl.flock(self.catalog_lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("同一仓库目录已有 Studio 运行，请另选 --state") from None
            with self.connect() as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(
                    """CREATE TABLE IF NOT EXISTS repositories(
                        id TEXT PRIMARY KEY, provider TEXT NOT NULL, url TEXT UNIQUE NOT NULL,
                        pat BLOB, allow_http INTEGER NOT NULL, active TEXT, previous TEXT,
                        operation TEXT)"""
                )
            self.providers = ProviderCatalog(self.connect, Credentials(
                self.credentials.directory, self.credentials.protected, key_name="model-provider.key"))
            bootstrap_service = Service(
                self.state, bootstrap_repo, key_file, model, binding=self.bootstrap, providers=self.providers
            )
            self.services[self.bootstrap.repository_id] = bootstrap_service
            self.model = bootstrap_service.model
        except BaseException:
            self.catalog_lease.close()
            raise
        self.pool = ThreadPoolExecutor(max_workers=4)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.db, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def entry(self, identity):
        if not isinstance(identity, str) or not ID.fullmatch(identity):
            raise KeyError()
        with self.connect() as db:
            row = db.execute("SELECT * FROM repositories WHERE id=?", (identity,)).fetchone()
        if row is None:
            raise KeyError()
        return dict(row) | {k: json.loads(row[k]) if row[k] else None for k in ("active", "previous", "operation")}

    def binding(self, identity):
        with self.lock:
            if self.stopped.is_set():
                raise ValueError("工作室正在关闭")
            if identity not in self.managed:
                self.managed[identity] = ManagedWorkspace(self, self.entry(identity))
            return self.managed[identity]

    def resolve(self, identity=None):
        from .service import Service

        if identity is None:
            identity = self.bootstrap.repository_id
        if identity != self.bootstrap.repository_id and not self.entry(identity)["active"]:
            raise KeyError()
        with self.lock:
            if self.stopped.is_set():
                raise ValueError("工作室正在关闭")
            if identity not in self.services:
                workspace = self.binding(identity)
                self.services[identity] = Service(
                    self.state, PublishedRepository(workspace), self.key_file, self.model,
                    binding=workspace, providers=self.providers,
                )
            return self.services[identity]

    def close(self):
        with self.lock:
            self.stopped.set()
        self.pool.shutdown(wait=True)
        for service in self.services.values():
            service.close()
        self.catalog_lease.close()

    def describe(self, entry):
        workspace = self.binding(entry["id"])
        active = entry["active"]
        if active:
            active = {
                "branch": active["branch"], "head": active["head"],
                "checkout_path": str(workspace.tree_path(active["generation"])),
            }
        return {
            "id": entry["id"], "provider": entry["provider"], "url": entry["url"],
            "name": entry["url"].rsplit("/", 1)[-1], "active": active,
            "has_pat": bool(entry["pat"]), "allow_http": bool(entry["allow_http"]),
            "operation": entry["operation"],
        }

    def list(self):
        local = self.bootstrap
        with local.capture() as snapshot:
            branch, head = snapshot.branch, snapshot.head
        result = [{
            "id": local.repository_id, "provider": "local", "name": local.name,
            "url": local.repository_url, "has_pat": False, "operation": None,
            "active": {"branch": branch, "head": head, "checkout_path": str(local.repo.path)},
        }]
        with self.connect() as db:
            ids = [row["id"] for row in db.execute("SELECT id FROM repositories ORDER BY rowid")]
        for identity in ids:
            entry = self.entry(identity)
            if entry["operation"] and entry["operation"]["status"] == "running":
                try:
                    with self.binding(identity).acquire_lease():
                        entry = self.entry(identity)
                        if entry["operation"]["status"] == "running":
                            self.finish(identity, "failed", "上次 Git 操作中断，请重试")
                            entry = self.entry(identity)
                except BlockingIOError:
                    pass
            result.append(self.describe(entry))
        return result

    def add(self, provider, url, pat=None, allow_http=False):
        url = remote_url(provider, url)
        allow_http = url.startswith("http://") and allow_http is True
        if provider == "github" and pat is not None:
            raise ValueError("GitHub 公开仓库使用匿名访问")
        if url.startswith("http://") and not allow_http:
            raise ValueError("HTTP GitLab 需要确认 PAT 将以明文传输")
        token = self.credentials.encrypt(check_pat(pat)) if provider == "gitlab" else None
        identity = uuid4().hex
        try:
            with self.connect() as db:
                db.execute(
                    "INSERT INTO repositories(id,provider,url,pat,allow_http) VALUES(?,?,?,?,?)",
                    (identity, provider, url, token, allow_http),
                )
        except sqlite3.IntegrityError:
            raise ValueError("仓库已经添加") from None
        return self.describe(self.entry(identity))

    def password(self, entry):
        return self.credentials.decrypt(entry["pat"]) if entry["pat"] else None

    def replace_pat(self, identity, pat):
        entry = self.entry(identity)
        if entry["provider"] != "gitlab":
            raise ValueError("只有 GitLab 仓库支持替换 PAT")
        workspace = self.binding(identity)
        try:
            with workspace.acquire_lease():
                token = self.credentials.encrypt(check_pat(pat))
                with self.connect() as db:
                    db.execute("UPDATE repositories SET pat=? WHERE id=?", (token, identity))
        except BlockingIOError:
            raise ValueError("该仓库已有 Git 操作，请等待完成") from None
        return self.describe(self.entry(identity))

    def branches(self, identity):
        self.entry(identity)
        workspace = self.binding(identity)
        try:
            with workspace.acquire_lease() as lease:
                entry = self.entry(identity)
                git = GitOperation(lease, self.stopped, BRANCH_TIMEOUT)
                output = git.run("ls-remote", "--heads", "--", entry["url"] + ".git", pat=self.password(entry))
        except BlockingIOError:
            raise ValueError("该仓库已有 Git 操作，请等待完成") from None
        prefix = "\trefs/heads/"
        return {"branches": [
            line.split(prefix, 1)[1] for line in output.decode("utf-8", errors="replace").split("\n")
            if prefix in line and SHA.fullmatch(line.split(prefix, 1)[0])
        ]}

    def checkout(self, identity, branch):
        self.entry(identity)
        if not isinstance(branch, str) or not 1 <= len(branch) <= 255 or re.search(r"[\x00-\x20\x7f]", branch):
            raise ValueError("请选择有效的 Git 分支")
        workspace = self.binding(identity)
        with self.lock:
            if self.stopped.is_set():
                raise ValueError("工作室正在关闭")
            try:
                lease = workspace.acquire_lease()
            except BlockingIOError:
                raise ValueError("该仓库已有 Git 操作，请等待完成") from None
            operation = {"id": uuid4().hex, "branch": branch, "status": "running", "error": None}
            try:
                with self.connect() as db:
                    db.execute("UPDATE repositories SET operation=? WHERE id=?", (json.dumps(operation), identity))
                self.pool.submit(self.pull, workspace, lease, branch, operation["id"])
            except BaseException:
                lease.close()
                raise
        return operation

    def pull(self, workspace, lease, branch, generation):
        identity = workspace.repository_id
        try:
            git = GitOperation(lease, self.stopped, CHECKOUT_TIMEOUT)
            workspace.checkout(git, self.entry(identity), branch, generation)
        except ValueError as exc:
            self.finish(identity, "failed", str(exc))
        except (OSError, sqlite3.Error):
            self.finish(identity, "failed", "无法更新本地 Git 检出，请检查部署目录及可用空间")
        finally:
            lease.close()

    def finish(self, identity, status, error=None):
        with self.connect() as db:
            db.execute(
                "UPDATE repositories SET operation=json_set(operation,'$.status',?,'$.error',?) WHERE id=?",
                (status, error, identity),
            )

    def publish(self, identity, active):
        with self.connect() as db:
            db.execute(
                """UPDATE repositories
                SET previous=active, active=?, operation=json_set(operation,'$.status','completed')
                WHERE id=?""",
                (json.dumps(active), identity),
            )
