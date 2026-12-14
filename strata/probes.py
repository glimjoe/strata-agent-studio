"""Typed, reproducible observations on one Git blob."""
from __future__ import annotations

import json
import math
import re
from decimal import Decimal
from pathlib import PurePosixPath

MAX_BLOB = 131072


def excluded_path(path):
    return any(part.startswith(".") for part in PurePosixPath(path).parts) or bool(
        re.search(r"secret|credential|password|key\.property", path, re.I)
    )


def validate_path(path):
    if (not isinstance(path, str) or len(path) > 512 or path.startswith("-")
            or any(ord(c) < 32 for c in path)
            or any(part in ("", ".", "..") for part in path.split("/"))):
        raise ValueError("请输入仓库根目录下的相对文件路径")
    path.encode("utf-8")


def target_spec(spec):
    if not isinstance(spec, str) or len(spec) > 512 or any(ord(c) < 32 for c in spec):
        raise ValueError("目标必须为单行，最长 512 字符")
    spec.encode("utf-8")
    match = re.fullmatch(r"(.+?)(#/|::)(.*)", spec.strip())
    if not match:
        raise ValueError("请输入 文件路径#/JSON指针 或 文件路径::文本")
    path, sep, operand = match.groups()
    validate_path(path)
    if sep == "#/":
        if re.search(r"~(?![01])", operand):
            raise ValueError("JSON 指针中的 ~ 须写作 ~0 或 ~1")
        return {"path": path, "kind": "json", "operand": "/" + operand, "spec": spec.strip()}
    if not operand:
        raise ValueError("搜索文本不能为空")
    return {"path": path, "kind": "text", "operand": operand, "spec": spec.strip()}


def parse_json(data):
    def mapping(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("JSON 含有重复键")
            result[key] = value
        return result

    def reject(value):
        raise ValueError("JSON 含有无效数值")
    return json.loads(data, object_pairs_hook=mapping, parse_constant=reject, parse_float=Decimal)


def observation(kind, value, excerpt, line=None):
    return {"kind": kind, "value": value, "excerpt": excerpt, "line": line}


def inspect_blob(data, target):
    try:
        text = data.decode("utf-8-sig")
        if "\0" in text:
            raise ValueError("二进制文件")
        operand = target["operand"]
        if target["kind"] == "text":
            for n, line in enumerate(text.splitlines(), 1):
                start = line.find(operand)
                if start >= 0:
                    return observation("value", True, line[max(0, start-48):start+len(operand)+48], n)
            return observation("value", False, "已逐行检查该版本，没有匹配文本")
        node = parse_json(text)
        for encoded in operand[1:].split("/"):
            part = encoded.replace("~1", "/").replace("~0", "~")
            if isinstance(node, dict) and part in node:
                node = node[part]
            elif isinstance(node, list) and re.fullmatch("0|[1-9][0-9]*", part) and int(part) < len(node):
                node = node[int(part)]
            else:
                return observation("missing_key", None, f"该版本没有 JSON 指针 {operand}")
        if isinstance(node, (list, dict)):
            raise ValueError("所选 JSON 指针指向容器，请选择标量字段")
        if isinstance(node, Decimal):
            number = float(node)
            if not math.isfinite(number) or Decimal(str(number)) != node:
                raise ValueError("数值超出可无损显示的精度")
            node = number
        if isinstance(node, str) and len(node) > 512:
            raise ValueError("标量文本超过 512 字符")
        if isinstance(node, str):
            node.encode("utf-8")
        return observation("value", node, operand + " = " + json.dumps(node, ensure_ascii=False))
    except (UnicodeError, ValueError, RecursionError) as exc:
        return observation("unknown", None, "无法判读该版本：" + str(exc)[:150])


def observe(repo, sha, target, prior):
    entry = repo.entry(sha, target["path"])
    if not entry:
        return dict(observation("missing_file", None, "该提交的树中没有此路径"), blob=None), False
    oid = entry["oid"]
    if not entry["regular"]:
        return dict(observation("unknown", None, "路径不是普通文件"), blob=None), False
    for item in prior.values():
        if item["blob"] == oid:
            return item.copy(), True
    if entry["size"] > MAX_BLOB:
        item = observation("unknown", None, "文件超过 128 KiB 读取上限")
    else:
        item = inspect_blob(repo.blob(oid), target)
    return dict(item, blob=oid), False


def escape_pointer(key):
    return key.replace("~", "~0").replace("/", "~1")


def scalar_paths(node, prefix="", depth=0):
    if depth > 12:
        return
    if isinstance(node, dict):
        for key, val in node.items():
            yield from scalar_paths(val, prefix + "/" + escape_pointer(key), depth+1)
    elif isinstance(node, list):
        for i, val in enumerate(node[:12]):
            yield from scalar_paths(val, prefix + "/" + str(i), depth+1)
    elif prefix:
        yield prefix


def discover(repo, head):
    specs = []
    paths = [p for p in repo.paths(head) if p.lower().endswith(".json")][:24]
    for path in paths:
        entry = repo.entry(head, path)
        if not entry or not entry["regular"] or entry["size"] > MAX_BLOB:
            continue
        try:
            doc = parse_json(repo.blob(entry["oid"]).decode("utf-8-sig"))
            for pointer in scalar_paths(doc):
                try:
                    target = target_spec(path + "#" + pointer)
                except ValueError:
                    continue
                specs.append(target["spec"])
                if len(specs) == 128:
                    return specs
        except (ValueError, RecursionError):
            continue
    return specs


def display(item):
    if item["kind"] == "value":
        return json.dumps(item["value"], ensure_ascii=False)
    return {"missing_key": "字段缺失", "missing_file": "文件缺失", "unknown": "无法判读"}[item["kind"]]


def identity(item):
    if item["kind"] in ("missing_key", "missing_file"):
        return ("absent",)
    if type(item["value"]) in (float, int):
        return "number", Decimal(str(item["value"]))
    return item["kind"], json.dumps(item["value"], ensure_ascii=False)
