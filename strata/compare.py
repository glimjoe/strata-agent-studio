"""Read the same path at two explicit Git commits."""
import re
from decimal import Decimal

from .probes import MAX_BLOB, display, inspect_blob, validate_path


def commit_id(repo, name, side):
    if not isinstance(name, str) or not re.fullmatch(r"[0-9a-fA-F]{4,64}", name):
        raise ValueError(f"版本 {side} 需要至少四位的十六进制提交号")
    candidates = repo.git("rev-parse", "--disambiguate=" + name.lower()).decode().splitlines()
    if len(candidates) != 1 or repo.git("cat-file", "-t", candidates[0]).strip() != b"commit":
        raise ValueError(f"版本 {side} 在此仓库中无法确定唯一提交，请选择或粘贴完整提交号")
    return candidates[0]


def read_side(repo, sha, path, pointer):
    side = {"sha": sha}
    entry = repo.entry(sha, path)
    if not entry:
        return side | {"type": "missing_file", "display": "文件缺失"}
    if not entry["regular"]:
        return side | {"type": "unknown", "display": "路径不是普通文件"}
    if entry["size"] > MAX_BLOB:
        return side | {"type": "unknown", "display": "文件超过 128 KiB 读取上限"}
    raw = repo.blob(entry["oid"])
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        text = None
    if text is None or "\0" in text:
        return side | {"type": "unknown", "display": "该文件不是可读取的 UTF-8 文本"}
    side["content"] = text
    if not pointer:
        return side | {"type": "text", "display": f"文本 · {len(raw)} 字节"}
    item = inspect_blob(raw, {"kind": "json", "operand": pointer})
    if item["kind"] != "value":
        return side | {"type": item["kind"], "display": item["excerpt"]}
    types = {type(None): "null", bool: "boolean", int: "number", float: "number", str: "string"}
    return side | {"type": types[type(item["value"])], "display": display(item)}


def compare(repo, base, head, path, pointer=""):
    validate_path(path)
    if not isinstance(pointer, str) or (pointer and (not pointer.startswith("/")
            or len(pointer) > 512 or re.search(r"~(?![01])|[\x00-\x1f]", pointer))):
        raise ValueError("请输入以 / 开头的有效 JSON 指针")
    a = read_side(repo, commit_id(repo, base, "A"), path, pointer)
    b = read_side(repo, commit_id(repo, head, "B"), path, pointer)
    result = {"base": a, "head": b, "path": path, "pointer": pointer}
    if "unknown" in (a["type"], b["type"]):
        return result | {"status": "unknown"}
    equal = a["type"] == b["type"]
    if equal and a["type"] == "text":
        equal = a["content"] == b["content"]
    elif equal and a["type"] == "number":
        equal = Decimal(a["display"]) == Decimal(b["display"])
    elif equal:
        equal = a["display"] == b["display"]
    result["status"] = "same" if equal else "changed"
    if not equal and not pointer:
        limit = 16384
        diff = repo.git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
                        "--text", "--unified=2", a["sha"], b["sha"], "--", path, limit=limit+1, prefix=True)
        result.update(diff=diff[:limit].decode("utf-8", errors="replace"), truncated=len(diff) > limit)
    return result
