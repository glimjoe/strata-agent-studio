"""OpenAI Responses adapter. Credentials stay in the server process."""

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

MODEL = "gpt-6.1-terra"
EFFORT = "high"


class ModelError(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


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
    def __init__(self, path=None):
        self.key = read_key(path)

    def _send(self, payload):
        # The key and request body travel over stdin, outside the process table.
        if shutil.which("curl"):
            config = (
                "header = " + json.dumps("Authorization: Bearer " + self.key) + "\n"
            )
            config += (
                "data-binary = "
                + json.dumps(json.dumps(payload, ensure_ascii=True))
                + "\n"
            )
            proc = subprocess.run(
                [
                    "curl",
                    "--disable",
                    "--silent",
                    "--show-error",
                    "--proto",
                    "=https",
                    "--connect-timeout",
                    "12",
                    "--max-time",
                    "120",
                    "--config",
                    "-",
                    "--header",
                    "Content-Type: application/json",
                    "--write-out",
                    "\n%{http_code}",
                    "https://api.openai.com/v1/responses",
                ],
                input=config,
                capture_output=True,
                text=True,
                timeout=125,
            )
            if proc.returncode:
                raise ModelError(f"OpenAI 网络传输失败 (curl {proc.returncode})")
            body, _, status = proc.stdout.rpartition("\n")
            if not status.startswith("2"):
                try:
                    code = json.loads(body)["error"].get("code") or "request_failed"
                except (KeyError, AttributeError, ValueError):
                    code = "request_failed"
                if not re.fullmatch("[a-z0-9_]{1,60}", str(code)):
                    code = "request_failed"
                raise ModelError(f"OpenAI HTTP {status} ({code})")
            return json.loads(body)
        req = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as res:
            return json.load(res)

    def request(
        self,
        instructions,
        data,
        *,
        tools=None,
        schema=None,
        tokens=3600,
        transcript=None,
    ):
        if not self.key:
            raise ModelError(
                "请在项目根目录的 key.property 或 OPENAI_API_KEY 中配置密钥"
            )
        payload = {
            "model": MODEL,
            "reasoning": {"effort": EFFORT},
            "store": False,
            "instructions": instructions,
            "input": json.dumps(data, ensure_ascii=False),
            "max_output_tokens": tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["parallel_tool_calls"] = True
            payload["include"] = ["reasoning.encrypted_content"]
            payload["input"] = transcript or [
                {"role": "user", "content": payload["input"]}
            ]
        if schema:
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "result",
                    "strict": True,
                    "schema": schema,
                }
            }
        try:
            raw = self._send(payload)
        except urllib.error.HTTPError as exc:
            try:
                code = json.load(exc).get("error", {}).get("code") or "request_failed"
            except (ValueError, TypeError, AttributeError):
                code = "request_failed"
            safe_code = (
                str(code)
                if re.fullmatch(r"[a-z0-9_]{1,60}", str(code))
                else "request_failed"
            )
            raise ModelError(f"OpenAI HTTP {exc.code} ({safe_code})") from None
        except (OSError, ValueError) as exc:
            raise ModelError("OpenAI 连接或响应异常：" + type(exc).__name__) from None
        if raw.get("status") != "completed":
            details = raw.get("incomplete_details") or {}
            raise ModelError(
                "模型响应未完成：" + str(details.get("reason", "unknown"))[:60]
            )
        text, calls = [], []
        for item in raw.get("output", []):
            if item.get("type") == "function_call":
                args = json.loads(item["arguments"])
                if not isinstance(args, dict):
                    raise ModelError("模型工具参数不是对象")
                calls.append(
                    {"name": item["name"], "args": args, "call_id": item["call_id"]}
                )
            elif item.get("type") == "message":
                text.extend(
                    part["text"]
                    for part in item.get("content", [])
                    if part["type"] == "output_text"
                )
        joined = "\n".join(text)
        usage = raw.get("usage") or {}
        meta = {
            "model": raw.get("model", MODEL),
            "effort": EFFORT,
            "input": usage.get("input_tokens", 0),
            "output": usage.get("output_tokens", 0),
            "response_id": raw.get("id", ""),
        }
        if tools and calls:
            meta["_transcript"] = payload["input"] + [
                item
                for item in raw["output"]
                if item["type"] in ("reasoning", "function_call", "message")
            ]
        if schema:
            try:
                result = json.loads(joined)
            except ValueError:
                raise ModelError("模型未返回所需结构化结果") from None
        else:
            result = joined
        return result, calls, meta
