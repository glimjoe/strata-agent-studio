"""OpenAI Responses adapter. Credentials stay in the server process."""

import json
import os
import re
from pathlib import Path

from jsonschema import Draft202012Validator

from .model_http import ModelError, request_json

MODEL = "gpt-6.1-terra"
EFFORT = "high"


def read_key(path=None):
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key and path and Path(path).is_file():
        raw = Path(path).read_text(encoding="utf-8-sig").strip()
        if re.fullmatch(r"[A-Za-z0-9._-]{15,}", raw):
            return raw
        for line in raw.splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() in {
                "OPENAI_API_KEY",
                "openai.api_key",
                "api_key",
                "key",
            }:
                key = value.strip().strip("'\"")
    return key


def obj(**properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


STRING = {"type": "string"}
STRINGS = {"type": "array", "items": STRING}
ANSWER = obj(answer=STRING, citations=STRINGS, limitations=STRINGS)
PLAN = obj(tasks=STRINGS)
REVIEW = obj(approved={"type": "boolean"}, feedback=STRING)


class OpenAI:
    protocol = "responses"

    def __init__(self, path=None, *, key=None, selection=None):
        self.key = read_key(path) if key is None else key
        self.selection = selection or {"model": MODEL, "effort": EFFORT, "preset": "openai",
                                       "url": "https://api.openai.com/v1/responses"}

    def request(self, instructions, data, *, tools=None, schema=None, tokens=3600, transcript=None):
        if not self.key:
            raise ModelError("模型服务尚未配置 API Key")
        try:
            payload = self.payload(instructions, json.dumps(data, ensure_ascii=False), tools, schema, tokens, transcript)
            raw = request_json(self.selection["url"], self.key, self.protocol, payload)
            text, calls, history, used_in, used_out = self.parse(raw, payload)
            if schema:
                text = json.loads(text)
                if not Draft202012Validator(schema).is_valid(text):
                    raise ModelError("模型结果不符合所需结构")
            meta = {"model": raw.get("model"), "effort": self.selection["effort"],
                    "input": used_in, "output": used_out, "response_id": raw.get("id", "")}
            if tools and calls:
                meta["_transcript"] = history
            return text, calls, meta
        except ModelError:
            raise
        except (IndexError, KeyError, TypeError, ValueError, AttributeError):
            raise ModelError("模型响应与所选接口或输出格式不匹配") from None

    def payload(self, instructions, text, tools, schema, tokens, transcript):
        payload = {"model": self.selection["model"], "store": False, "instructions": instructions,
                   "input": text, "max_output_tokens": tokens}
        if self.selection["effort"]:
            payload["reasoning"] = {"effort": self.selection["effort"]}
        if tools:
            payload["tools"] = tools
            payload["parallel_tool_calls"] = True
            if self.selection["preset"] == "openai":
                payload["include"] = ["reasoning.encrypted_content"]
            payload["input"] = transcript or [{"role": "user", "content": text}]
        if schema and self.selection["preset"] == "custom":
            payload["instructions"] += "\n只返回符合下列 JSON Schema 的 JSON 对象。\n" + json.dumps(schema, ensure_ascii=False)
        elif schema:
            payload["text"] = {"format": {"type": "json_schema", "name": "result", "strict": True, "schema": schema}}
        return payload

    def parse(self, raw, payload):
        if raw.get("status") != "completed":
            raise ModelError("模型响应未完成，请检查输出预算或服务状态")
        text, calls = [], []
        for item in raw["output"]:
            if item["type"] == "function_call":
                calls.append(tool_call(item["name"], item["arguments"], item["call_id"]))
            elif item["type"] == "message":
                text.extend(part["text"] for part in item["content"] if part["type"] == "output_text")
        history = payload["input"] + [item for item in raw["output"] if item["type"] in
                                      ("reasoning", "function_call", "message")] if calls else []
        usage = raw.get("usage") or {}
        return "\n".join(text), calls, history, usage.get("input_tokens", 0), usage.get("output_tokens", 0)


def tool_call(name, args, call_id):
    if isinstance(args, str):
        args = json.loads(args)
    if not isinstance(args, dict) or not isinstance(name, str) or not isinstance(call_id, str):
        raise ModelError("模型工具调用缺少名称、参数或调用 ID")
    return {"name": name, "args": args, "call_id": call_id}
