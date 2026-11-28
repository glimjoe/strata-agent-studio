"""One persisted decision per step. All reads use the pinned commit."""
import re
from datetime import datetime, timezone
from uuid import uuid4

from .planner import next_probe, resolve
from .probes import discover, display, observe, target_spec
from .repository import Repository


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def event(tool, note, detail):
    return {"time": now(), "tool": tool, "note": note, "detail": detail}


def start(store, repo, question, *, target=None, window=64, model=None, head=None,
          repository_id=None, branch=None):
    if not isinstance(question, str) or not question.strip() or len(question) > 1200:
        raise ValueError("请输入 1 到 1200 字的问题")
    if type(window) is not int or not 1 <= window <= 128:
        raise ValueError("历史窗口须为 1 到 128")
    head = head or repo.head()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        raise ValueError("调查起点须为完整 Git 提交 ID")
    probe = target_spec(target) if target is not None else None
    state = {"id": uuid4().hex, "repo": str(repo.path), "question": question.strip(),
             "head": head, "created": now(), "window": window, "model": model, "target": probe,
             "status": "planning" if probe else "locating", "version": 0, "commits": [],
             "observations": {}, "truncated": None, "choices": [], "suggestion": None}
    if repository_id is not None:
        state.update(repository_id=repository_id, branch=branch)
    store.create(state, event("git.pin", "固定调查起点", f"HEAD {head}"))
    return state


def choose(store, run_id, spec, version, repo_path=None):
    s = store.read(run_id, repo_path)
    if s["version"] == version and s["status"] == "needs_target":
        s.update(target=target_spec(spec), status="planning", choices=[], suggestion=None)
        store.save(s, version, event("target.confirm", "采用用户指定的观察条件", s["target"]["spec"]))
    return store.read(run_id, repo_path)


def step(store, run_id, version, repo_path=None):
    s = store.read(run_id, repo_path)
    if s["version"] != version or s["status"] in ("complete", "needs_target"):
        return s
    repo = Repository(s["repo"])
    status = s["status"]
    if status == "locating":
        # Recognize an explicit path without needing a file still present at HEAD.
        hit, choices, suggestion, reason = resolve(s["question"], [])
        if not hit and not choices:
            hit, choices, suggestion, reason = resolve(s["question"], discover(repo, s["head"]), s["model"])
        s.update(target=target_spec(hit) if hit else None, choices=choices, suggestion=suggestion,
                 status="planning" if hit else "needs_target")
        action = event("target.resolve", reason, hit or f"{len(choices)} 个候选；也可输入完整目标")
    elif status == "planning":
        commits, truncated = repo.history(s["head"], s["window"])
        if not commits:
            raise ValueError("固定提交的历史为空")
        s.update(commits=commits, truncated=truncated, status="scanning")
        action = event("git.first_parent", "确定需要覆盖的提交", f"第一父链，共 {len(commits)} 个快照")
    else:
        idx, reason = next_probe(s)
        commit = s["commits"][idx]
        found, reused = observe(repo, commit["sha"], s["target"], s["observations"])
        s["observations"][str(idx)] = found
        if len(s["observations"]) == len(s["commits"]):
            s["status"] = "complete"
        action = event("blob.reuse" if reused else "git.observe", reason,
                       commit["sha"][:9] + " · " + display(found))
    store.save(s, version, action)
    return store.read(run_id, repo_path)


def advance(store, state, budget):
    if not 0 <= budget <= 132:
        raise ValueError("步数预算须为 0 到 132")
    for _ in range(budget):
        if state["status"] in ("complete", "needs_target"):
            break
        state = step(store, state["id"], state["version"])
    return state
