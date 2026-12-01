"""Host-wide model connections. Research tasks pin a public endpoint and model."""
import json
import re
import threading
import time
from urllib.parse import urlencode, urlsplit, urlunsplit
from uuid import uuid4

from .db import stamp
from .model import MODEL
from .model_http import ModelError, request_json
from .model_protocols import ADAPTERS

PRESETS = {
    "openai": {"name": "ChatGPT", "bases": {"responses": "https://api.openai.com/v1",
                                          "chat": "https://api.openai.com/v1"}, "default_model": MODEL},
    "deepseek": {"name": "DeepSeek", "bases": {"chat": "https://api.deepseek.com",
                                              "messages": "https://api.deepseek.com/anthropic",
                                              "responses": "https://api.deepseek.com"}, "default_model": "deepseek-flash"},
    "custom": {"name": "自定义服务", "bases": dict.fromkeys(ADAPTERS, ""), "default_model": None},
}
GPT_LEVELS = ["low", "medium", "high", "xhigh", "max"]
EFFORTS = {"gpt-6.2-astra": (GPT_LEVELS, None), "gpt-6.2-sol": (GPT_LEVELS, None),
           "gpt-6-luna": (["none", *GPT_LEVELS], None), MODEL: (["none", "low", "medium", "high", "xhigh", "max"], "high"),
           "deepseek-flash": (["none", "low", "high", "max"], "max"),
           "deepseek-v4-pro": (["none", "low", "high", "max"], "high")}


def endpoints(data):
    preset, protocol = data.get("preset"), data.get("protocol")
    if preset not in PRESETS or protocol not in PRESETS[preset]["bases"]:
        raise ValueError("该服务不支持所选接口格式")
    base = data.get("base_url") or PRESETS[preset]["bases"][protocol]
    if not isinstance(base, str):
        raise ValueError("基础地址无效")
    base = base.rstrip("/")
    u = urlsplit(base)
    if (not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment
            or u.scheme not in ("https", "http") or (u.scheme == "http" and u.hostname not in ("127.0.0.1", "::1", "localhost"))
            or re.search(r"[\s\\\x00-\x1f]", base) or len(base) > 2048):
        raise ValueError("请输入 HTTPS 基础地址；本机回环服务也可使用 HTTP")
    _ = u.port  # Validate even when the URL is only being previewed.
    prefix = base + ("/v1" if protocol == "messages" and not u.path.endswith("/v1") else "")
    route = {"chat": "chat/completions", "responses": "responses", "messages": "messages"}[protocol]
    directory = prefix + "/models"
    if protocol == "messages" and base == PRESETS["deepseek"]["bases"]["messages"]:
        directory = "https://api.deepseek.com/models"
    path = data.get("directory_path") or ""
    if path:
        if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or re.search(r"[\s?#\\\x00-\x1f]", path):
            raise ValueError("目录覆盖须为同一服务内以 / 开头的路径")
        directory = urlunsplit((u.scheme, u.netloc, path, "", ""))
    return {"preset": preset, "protocol": protocol, "base_url": base, "directory_path": path,
            "url": prefix + "/" + route, "directory_url": directory}


def model_info(raw, config):
    mid = raw.get("id")
    if not isinstance(mid, str) or not mid.strip() or len(mid) > 256 or not mid.isprintable():
        raise ValueError("模型目录包含无效的模型 ID")
    known, preferred = EFFORTS.get(mid, ([], None))
    effort = raw.get("effort") or {}
    if not isinstance(effort, dict):
        raise ValueError("模型目录返回了无效的思考能力")
    levels = effort.get("supported_levels")
    caps = raw.get("capabilities") or {}
    if config["protocol"] == "messages" and isinstance(caps, dict) and "effort" in caps:
        native = caps["effort"]
        if not isinstance(native, dict):
            raise ValueError("Messages 目录的能力字段无效")
        levels = [level for level in GPT_LEVELS if native.get("supported") is True
                  and isinstance(native.get(level), dict) and native[level].get("supported") is True]
        disabled = caps
        for field in ("thinking", "types", "disabled"):
            disabled = disabled.get(field, {}) if isinstance(disabled, dict) else {}
        if isinstance(disabled, dict) and disabled.get("supported") is True:
            levels.insert(0, "none")
    if levels is None:
        levels = known.copy()
    else:
        if not isinstance(levels, list) or not all(isinstance(x, str) and re.fullmatch(r"[a-z0-9_-]{1,24}", x) for x in levels):
            raise ValueError("模型目录返回了无效的思考等级")
        levels = list(dict.fromkeys(x for x in levels if not known or x in known))
        if mid in ("deepseek-flash", "deepseek-v4-pro") and "none" not in levels:
            levels.insert(0, "none")
    default = preferred if preferred in levels else effort.get("default_level")
    if default not in levels:
        default = None
    reason = ""
    modalities = raw.get("output_modalities")
    if ((isinstance(modalities, list) and "text" not in modalities)
            or re.search(r"embedding|moderation|^dall-e|^gpt-image|^tts-|^whisper-", mid, re.I)):
        reason = "非研究文本模型"
    if mid == "gpt-6-luna" and config["protocol"] == "chat":
        if "none" in levels:
            levels, default = ["none"], "none"
        else:
            reason = "此模型的 Chat 工具调用需要关闭思考"
    if mid in (MODEL, "gpt-6.2-astra", "gpt-6.2-sol") and config["protocol"] != "responses":
        reason = "此模型的工具调用需要 OpenAI Responses"
    return {"id": mid, "name": raw.get("display_name") or raw.get("name") or mid,
            "levels": levels, "default": default, "unavailable": reason}


def fetch_models(config, key):
    url = config["directory_url"]
    protocol = config["protocol"]
    if url == "https://api.deepseek.com/models":
        protocol = "chat"  # The official directory uses Bearer auth in both presets.
    rows, cursors = {}, set()
    while True:
        page = request_json(url, key, protocol)
        if not isinstance(page.get("data"), list):
            raise ValueError("模型目录缺少 data 列表")
        for raw in page["data"]:
            if not isinstance(raw, dict):
                raise ValueError("模型目录条目无效")
            info = model_info(raw, config)
            rows[info["id"]] = info
        if not page.get("has_more"):
            return list(rows.values())
        cursor = page.get("last_id")
        if not isinstance(cursor, str) or not cursor or cursor in cursors or len(cursors) >= 100:
            raise ValueError("模型目录分页游标无效")
        cursors.add(cursor)
        url = config["directory_url"] + "?" + urlencode({"after_id": cursor})


class ProviderCatalog:
    def __init__(self, connect, credentials):
        self.connect, self.credentials = connect, credentials
        self.lock = threading.RLock()
        self.drafts = {}
        with connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS model_connections(id TEXT PRIMARY KEY, config TEXT NOT NULL, secret BLOB NOT NULL)")

    def list(self):
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute("SELECT config FROM model_connections ORDER BY rowid")]

    def menu(self):
        return [{"id": c["id"], "name": c["name"], "version": c["version"], "models": [m for m in c["models"] if m["id"] in c["enabled"]]}
                for c in self.list() if c["enabled"]]

    def _read(self, identity):
        with self.connect() as db:
            row = db.execute("SELECT config,secret FROM model_connections WHERE id=?", (identity,)).fetchone()
        if not row:
            raise ValueError("模型服务连接不存在")
        return json.loads(row[0]), row[1]

    def discover(self, data):
        config = endpoints(data)
        name = data.get("name", "")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("请填写服务名称（最多 100 字）")
        old, encrypted = self._read(data["id"]) if data.get("id") else ({}, None)
        if old and data.get("version") != old["version"]:
            raise ValueError("连接已更新，请重新打开设置")
        key = data.get("key")
        if key:
            if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,2048}", key):
                raise ValueError("API Key 格式无效")
            encrypted = self.credentials.encrypt(key)
        elif encrypted and urlsplit(config["base_url"])[:2] == urlsplit(old["base_url"])[:2]:
            key = self.credentials.decrypt(encrypted)
        else:
            raise ValueError("请为这个地址填写 API Key")
        models = fetch_models(config, key)
        config.update(id=old.get("id") or uuid4().hex, name=name.strip(), version=old.get("version", 0),
                      models=models, checked_at=stamp(), error="", enabled=old.get("enabled", []))
        token = uuid4().hex
        with self.lock:
            now = time.monotonic()
            self.drafts = {k:v for k,v in self.drafts.items() if v[0] > now}
            if len(self.drafts) >= 128:
                del self.drafts[next(iter(self.drafts))]
            self.drafts[token] = (now + 1800, config, encrypted)
        return config | {"draft": token}

    def _write(self, config, encrypted, version):
        config = config | {"version": version + 1}
        with self.connect() as db:
            if version == 0:
                db.execute("INSERT INTO model_connections VALUES(?,?,?)", (config["id"], json.dumps(config), encrypted))
            else:
                updated = db.execute("UPDATE model_connections SET config=?,secret=? WHERE id=? AND json_extract(config,'$.version')=?",
                                     (json.dumps(config), encrypted, config["id"], version))
                if not updated.rowcount:
                    raise ValueError("连接已更新，请刷新后重试")
        return config

    def save(self, data):
        with self.lock:
            if token := data.get("draft"):
                draft = self.drafts.get(token)
                if not draft or draft[0] <= time.monotonic():
                    raise ValueError("目录预览已过期，请重新获取模型")
                _, config, secret = draft
                version = config["version"]
            else:
                config, secret = self._read(data.get("id"))
                version = data.get("version")
                if version != config["version"]:
                    raise ValueError("连接已更新，请刷新后重试")
            enabled = data.get("enabled")
            allowed = {m["id"] for m in config["models"] if not m["unavailable"]}
            if not isinstance(enabled, list) or not all(isinstance(m, str) and m in allowed for m in enabled):
                raise ValueError("只能勾选当前目录中的研究模型")
            result = self._write(config | {"enabled": list(dict.fromkeys(enabled))}, secret, version)
            self.drafts.pop(token, None)
            return result

    def refresh(self, identity, version):
        config, secret = self._read(identity)
        if version != config["version"]:
            raise ValueError("连接已更新，请刷新后重试")
        try:
            models = fetch_models(config, self.credentials.decrypt(secret))
        except (ModelError, ValueError) as exc:
            self._write(config | {"error": str(exc)}, secret, version)
            raise
        allowed = {m["id"] for m in models if not m["unavailable"]}
        return self._write(config | {"models": models, "enabled": [m for m in config["enabled"] if m in allowed],
                                     "checked_at": stamp(), "error": ""}, secret, version)

    def select(self, identity, model, effort, version=None):
        config, _ = self._read(identity)
        if version is not None and config["version"] != version:
            raise ValueError("模型连接已更新，请在管理模型服务中刷新选项")
        if model not in config["enabled"]:
            raise ValueError("模型未经勾选或已从目录撤回，请重新选择")
        info = next(m for m in config["models"] if m["id"] == model)
        if effort is None:
            effort = info["default"]
        if effort is not None and effort not in info["levels"]:
            raise ValueError("该模型不支持所选思考等级")
        return {k: config[k] for k in ("id", "name", "preset", "url", "protocol")} | {"model": model, "effort": effort}

    def client(self, selected):
        config, encrypted = self._read(selected["id"])
        if any(config[k] != selected[k] for k in ("url", "protocol", "preset")):
            raise ValueError("原任务的服务地址或协议已变更，请恢复原连接或新建研究")
        return ADAPTERS[selected["protocol"]](key=self.credentials.decrypt(encrypted), selection=selected)
