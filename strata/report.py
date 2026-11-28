"""Derive claims only from observed adjacent first-parent snapshots."""
import json
import shlex

from .probes import display, identity, observe
from .repository import Repository


def report(s):
    history = s["commits"]
    seen = s["observations"]
    changes, unknown, witnessed = [], [], set()
    previous = None
    initial = None
    comparable = 0
    for i, commit in enumerate(history):
        item = seen.get(str(i))
        if not item or item["kind"] == "unknown":
            if item:
                unknown.append(i)
            previous = None
            initial = None
            witnessed.clear()
            continue
        current = identity(item)
        if initial is None:
            initial = current
        if previous is not None:
            comparable += 1
            if current != previous:
                old = seen[str(i-1)]
                a, b = old["value"], item["value"]
                label = "变化"
                if type(a) in (int, float) and type(b) in (int, float):
                    label = "调低" if b < a else "调高" if b > a else "类型变化"
                elif old["kind"] in ("missing_key", "missing_file"):
                    label = "出现"
                elif item["kind"] in ("missing_key", "missing_file"):
                    label = "移除"
                if current in witnessed:
                    label = "恢复" if current == initial else "再次" + label
                changes.append({"before": i-1, "after": i, "old": display(old), "new": display(item),
                                "label": label, "sha": commit["sha"]})
        witnessed.add(current)
        previous = current
    complete = s["status"] == "complete"
    no_target = bool(seen) and all(v["kind"] in ("missing_file", "missing_key") for v in seen.values())
    if s["status"] == "needs_target":
        summary = "请确认要追踪的字段或文本。"
    elif not complete:
        summary = f"调查进行中，已观察 {len(seen)} / {len(history)} 个快照。" if history else "正在定位调查目标。"
    elif len(unknown) == len(history):
        summary = "所有快照均无法判读，证据不足以确定变化。"
    elif no_target and not unknown:
        summary = "所查窗口内没有找到这个目标。"
    elif changes:
        sequence = " → ".join([changes[0]["old"], *(c["new"] for c in changes)])
        contiguous = all(str(i) in seen and seen[str(i)]["kind"] != "unknown"
                         for i in range(changes[0]["before"], changes[-1]["after"]+1))
        summary = f"已证实 {len(changes)} 次变化" + ("：" + sequence if contiguous else "，详见各相邻提交") + "。"
    elif comparable:
        summary = "可比较的相邻提交中没有发现变化。"
    else:
        summary = "没有可比较的相邻提交，无法确定变化。"
    if complete and unknown and len(unknown) < len(history):
        summary += f" 有 {len(unknown)} 个快照无法判读。"
    return {"summary": summary, "changes": changes, "unknown": unknown, "comparable": comparable,
            "read": len(seen), "total": len(history), "complete": complete}


def command(s, idx):
    sha, path = s["commits"][idx]["sha"], s["target"]["path"]
    if s["observations"][str(idx)]["kind"] == "missing_file":
        return shlex.join(["git", "--literal-pathspecs", "-C", s["repo"], "ls-tree", sha, "--", path])
    return shlex.join(["git", "-C", s["repo"], "show", sha + ":" + path])


def present(store, s):
    data = dict(s)
    data["observations"] = {k: dict(o, display=display(o)) for k, o in s["observations"].items()}
    data["report"] = report(s)
    data["events"] = store.events(s["id"], s["version"])
    data["commands"] = {key: command(s, int(key)) for key in s["observations"]}
    return data


def markdown(s):
    r = report(s)
    lines = ["# Strata · 版本调查", "", s["question"], "", r["summary"], "",
             f"- 会话 `{s['id']}`", f"- 固定 HEAD `{s['head']}`"]
    if s.get("repository_id"):
        lines.append("- 分支 " + (s.get("branch") or "未知"))
    lines += [f"- 观察目标 `{s['target']['spec'] if s['target'] else '待确认'}`",
              f"- 第一父链快照 {r['read']} / {r['total']}，可比较边 {r['comparable']}",
              f"- 状态 `{s['status']}`"]
    if s["truncated"]:
        lines.append("- 只覆盖可见历史窗口，更早历史待查。")
    lines += ["", "## 变化证据", ""]
    for c in r["changes"]:
        lines.append(f"- {c['label']} · {c['old']} → {c['new']} · [E{c['before']+1}] → [E{c['after']+1}]")
    lines += ["", "## 快照索引", ""]
    for key in sorted(s["observations"], key=int):
        i = int(key)
        row, item = s["commits"][i], s["observations"][key]
        lines.extend([f"### E{i+1} · {row['title']}", "", f"{row['date']} · `{row['sha']}`",
                      "", item["excerpt"], "", "复核命令", "", "    " + command(s, i), ""])
    return "\n".join(lines) + "\n"


def verify(s):
    repo = Repository(s["repo"])
    mismatches = []
    for key, saved in s["observations"].items():
        current, _ = observe(repo, s["commits"][int(key)]["sha"], s["target"], {})
        if json.dumps(saved, sort_keys=True) != json.dumps(current, sort_keys=True):
            mismatches.append(int(key) + 1)
    return {"observations": len(s["observations"]), "mismatches": mismatches}
