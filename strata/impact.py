"""Bounded, offline release review. Tree facts and review hints stay separate."""
import re
from pathlib import PurePosixPath
from time import monotonic

from .compare import commit_id
from .probes import excluded_path, validate_path
from .repository import GitError

DETAIL_LIMIT = 40
HISTORY_LIMIT = 200
FILE_LIMIT = 500
SOURCE = {".py", ".java", ".js", ".ts", ".jsx", ".tsx", ".go", ".kt", ".php", ".cs", ".rb", ".vue"}
SIGNATURE = re.compile(
    r"^(?:(?:async\s+)?(?:def|function|fun|func)\s+|"
    r"(?:public|protected|private)\s+(?:[\w<>,.\[\]?]+\s+){0,6})([a-zA-Z_]\w*)\s*\("
)
ROUTE = re.compile(r"^(?:@(?:\w*Mapping|Path|\w+\.(?:get|post|put|patch|delete|route))\b|"
                   r"(?:app|router)\.(?:get|post|put|patch|delete)\s*\()", re.I)
ADVICE = {
    "接口与参数": "旧客户端可能无法匹配新路由或参数。用旧请求和新请求各走一次，核对路径、参数缺省值、非法输入及返回结构。",
    "函数与参数": "旧调用可能少传参数或绑定到不同字段。对照两端签名，检查旧调用的参数顺序、缺省值和异常处理。",
    "配置": "不同环境的覆盖值可能导致行为不一致。分别以旧配置、新配置和缺省配置启动，核对覆盖顺序与实际生效值。",
    "数据库脚本": "新旧代码可能依赖不同的表结构或数据。请在隔离库验证全新初始化和存量升级，核对约束、历史数据与回退方案。",
    "代码": "复跑修改分支的正常与异常输入，比较输出和副作用。",
    "测试": "执行相关用例，核对删改的断言是否仍覆盖原业务场景。",
    "文档": "核对说明与实际行为是否一致，单凭说明无法确认功能变化。",
    "其他": "核对文件在打包和运行时的用途，确认是否有引用失效。",
}


def review(item):
    """Tie a proposed check to the same excerpts that will be shown to the reader."""
    kind, lines = item["kind"], item["lines"]
    focus = []
    if kind == "配置":
        pattern = r"""^["']?([\w.-]+)["']?\s*[:=]"""
    elif kind == "数据库脚本":
        pattern = r"(?i)\b(?:table|update|into|from)\s+(?:if (?:not )?exists\s+)?[\x60\"]?([\w.]+)"
    elif kind == "接口与参数":
        pattern = r"""["'](/[^"']*)["']"""
    elif kind == "代码":
        pattern = r"^(?:else\s+)?if\s*\(?(.+?)(?:\)\s*\{?|:)$"
    else:
        pattern = None
    if pattern:
        for line in lines:
            match = re.search(pattern, line["text"])
            if match and match[1] not in focus:
                focus.append(match[1])
    if kind in ("函数与参数", "接口与参数"):
        focus.extend(item["symbols"])
    prefix = "、".join(focus[:4])
    advice = ADVICE[kind]
    if kind == "代码" and focus:
        advice = "分别构造条件成立和不成立的输入，核对返回值、异常以及写入是否符合预期。"
    if item["status"] == "D" and kind in ("代码", "接口与参数", "函数与参数", "配置"):
        advice = "用旧入口和已有配置复测，核对替代路径、兼容处理和失败提示。"
    return (f"重点核对 {prefix}。" if prefix else "") + advice


def refs(repo):
    fmt = "%(refname)%00%(objecttype)%00%(objectname)%00%(*objecttype)%00%(*objectname)"
    raw = repo.git("for-each-ref", "--format=" + fmt, "refs/heads", "refs/remotes", "refs/tags")
    result = []
    for row in raw.splitlines():
        name, kind, sha, peeled, target = row.decode(errors="replace").split("\0")
        if kind == "commit" or peeled == "commit":
            result.append({"name": name, "sha": sha if kind == "commit" else target})
    return result


def related_commits(repo, files, base, head, warnings):
    # With -z, an empty field marks a record; the subject itself may also be empty.
    for side, span in (("B", f"{base}..{head}"), ("A", f"{head}..{base}")):
        try:
            raw = repo.git("log", "--no-show-signature", "--format=%x00%H%x00%s", "-z",
                           "--name-only", "--no-renames", "--diff-merges=first-parent",
                           "--no-ext-diff", "--no-textconv", f"-{HISTORY_LIMIT + 1}", span, "--")
        except GitError as error:
            warnings.append(f"{side} 侧提交关联不可用，{error}")
            continue
        fields = raw.split(b"\0")[:-1]
        i = count = 0
        while i < len(fields):
            if count == HISTORY_LIMIT:
                warnings.append(f"{side} 侧仅关联最近 {count} 个独有提交。")
                break
            commit = {"side": side, "sha": fields[i+1].decode(),
                      "title": fields[i+2].decode(errors="replace")[:180]}
            i += 3
            count += 1
            first = True
            while i < len(fields) and fields[i]:
                path = fields[i].removeprefix(b"\n") if first else fields[i]
                first = False
                i += 1
                if path in files:
                    item = files[path]
                    if sum(c["side"] == side for c in item["commits"]) < 5:
                        item["commits"].append(commit)
                    else:
                        item["more_commits"] = True


def category(path):
    if path.suffix.lower() in {".md", ".rst", ".adoc"}:
        return "文档"
    if path.suffix.lower() == ".sql":
        return "数据库脚本"
    if path.suffix.lower() in {".yaml", ".yml", ".properties", ".json", ".ini", ".toml", ".conf"}:
        return "配置"
    if {"test", "tests", "__tests__"} & set(path.parts) or re.search(r"^test_|[._]test\.|Test\.", path.name):
        return "测试"
    return "代码" if path.suffix.lower() in SOURCE else "其他"


def excerpts(repo, item, base, head):
    limit = 32768
    raw = repo.git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames",
                   "--unified=0", "--inter-hunk-context=0", "--diff-filter=" + item["status"],
                   base, head, "--", item["path"], limit=limit+1, prefix=True)
    if len(raw) > limit:
        item["limits"].append("仅检查差异前 32 KiB。")
        raw = raw[:limit].rpartition(b"\n")[0]
    try:
        lines = raw.decode().split("\n")
    except UnicodeError:
        item["limits"].append("无法按 UTF-8 读取差异。")
        return
    numbers = {}
    priority, other, route = [], [], False
    for line in lines:
        hunk = re.match(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if hunk:
            numbers = dict(zip("-+", map(int, hunk.groups())))
            continue
        sign = line[:1]
        if sign not in numbers:
            continue
        number = numbers[sign]
        numbers[sign] += 1
        text = line[1:].strip()
        if not text:
            continue
        hit = {"side": "A" if sign == "-" else "B", "line": number,
               "text": text[:200] + ("…" if len(text) > 200 else "")}
        if item["kind"] == "代码":
            declaration = SIGNATURE.match(text)
            if ROUTE.match(text) or declaration:
                priority.append(hit)
                if not declaration:
                    route = True
                continue
        other.append(hit)
    if not priority and not other:
        item["limits"].append("无可展示的非空文本行，可能为二进制、权限或空白变化。")
        return
    if priority:
        item["kind"] = "接口与参数" if route else "函数与参数"
    chosen = priority + other
    # Keep removals and additions visible even when one side contains many lines.
    for side in ("A", "B"):
        item["lines"].extend([line for line in chosen if line["side"] == side][:5])
    if len(item["lines"]) < len(chosen):
        item["limits"].append("每端最多摘录 5 行，优先展示路由与签名。")
    symbols = []
    if priority:
        symbols = [match[1] for line in item["lines"] if (match := SIGNATURE.match(line["text"]))]
    item["symbols"] = list(dict.fromkeys(symbols))[:5]
    if len(set(symbols)) > 5:
        item["limits"].append("仅检查前 5 个变更函数名。")


def callers(repo, items, head, warnings):
    names = {name for item in items for name in item.get("symbols", [])}
    if not names:
        return
    args = [arg for name in sorted(names) for arg in ("-e", name)]
    limit = 256000
    try:
        raw = repo.git("grep", "--no-color", "--no-heading", "-n", "-z", "-I", "-F", "-w", "--no-textconv", *args,
                       head, "--", limit=limit+1, prefix=True)
    except GitError:
        warnings.append("目标版本未取得同名引用，可能无匹配或 Git 读取失败。")
        return
    if len(raw) > limit:
        warnings.append("调用线索仅扫描前 256000 字节匹配结果。")
    hits = {}
    for row in raw[:limit].split(b"\n")[:-1]:
        fields = row.split(b"\0", 2)
        if len(fields) != 3 or not fields[1].isdigit():
            continue
        name, number, content = fields
        path = name.decode(errors="replace").removeprefix(head + ":")
        text = content.decode(errors="replace").strip()
        if (not name.startswith(head.encode() + b":") or excluded_path(path)
                or PurePosixPath(path).suffix.lower() not in SOURCE):
            continue
        try:
            validate_path(path)
        except ValueError:
            continue
        declaration = SIGNATURE.match(text)
        for symbol in set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", text)) & names:
            if declaration and declaration[1] == symbol:
                continue
            matches = hits.setdefault(symbol, [])
            if len(matches) < 5:
                matches.append({"path": path, "line": int(number), "text": text[:200], "symbol": symbol})
    for item in items:
        item["callers"] = [hit for name in item.get("symbols", []) for hit in hits.get(name, [])][:5]


def analyze(repo, base, head):
    base, head = commit_id(repo, base, "A"), commit_id(repo, head, "B")
    raw = repo.git("diff", "--raw", "--no-ext-diff", "--no-textconv", "--no-renames", "-z",
                   base, head, "--", limit=2_000_000)
    fields = raw.split(b"\0")[:-1]
    files, warnings, counts = {}, [], {}
    deadline = monotonic() + 12
    for header, name in zip(fields[::2], fields[1::2]):
        mode_a, mode_b, _, _, status = header[1:].decode().split()
        counts[status] = counts.get(status, 0) + 1
        if len(files) >= FILE_LIMIT:
            continue
        path = name.decode(errors="replace")
        p = PurePosixPath(path)
        module = "/".join(p.parts[:-1][:2]) or "根目录"
        item = files[name] = {"path": path, "status": status, "module": module, "kind": category(p),
                              "commits": [], "lines": [], "callers": [], "limits": [], "comparable": True}
        try:
            validate_path(name.decode())
        except ValueError:
            item["limits"].append("路径不支持原文对比。")
            item["comparable"] = False
        if excluded_path(path):
            item["limits"].append("隐藏或敏感路径，跳过自动摘录。")
        if {mode_a, mode_b} - {"000000", "100644", "100755"}:
            item["limits"].append("包含链接或子模块，未分析内容。")
    items = list(files.values())
    if len(items) < sum(counts.values()):
        warnings.append(f"仅列出 Git 返回的前 {FILE_LIMIT} 个路径，统计包含全部路径。")
    if files:
        if repo.git("rev-parse", "--is-shallow-repository").strip() == b"true":
            warnings.append("浅克隆的提交关联可能不完整。")
        related_commits(repo, files, base, head, warnings)
        items.sort(key=lambda item: item["kind"] in ("测试", "文档", "其他"))
        inspected = 0
        for item in items:
            if item["limits"]:
                continue
            if inspected >= DETAIL_LIMIT or monotonic() >= deadline:
                item["limits"].append("已达分析数量或时间上限，未检查内容。")
                continue
            try:
                inspected += 1
                excerpts(repo, item, base, head)
            except GitError as error:
                item["limits"].append(str(error))
            if item["lines"]:
                item["advice"] = review(item)
        if monotonic() < deadline:
            callers(repo, items, head, warnings)
        else:
            warnings.append("已达时间上限，跳过调用线索。")
    return {"base": base, "head": head, "counts": counts, "files": items, "warnings": warnings}
