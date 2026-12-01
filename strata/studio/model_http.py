"""Authenticated JSON transport shared by model discovery and inference."""
import json
import shutil
import subprocess
import urllib.error
import urllib.request
from urllib.parse import urlsplit


class ModelError(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request_json(url, key, protocol, payload=None):
    headers = {"Content-Type": "application/json"}
    if protocol == "messages":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    else:
        headers["Authorization"] = "Bearer " + key
    data = json.dumps(payload) if payload is not None else None
    limit = 8 * 1024 * 1024
    try:
        if shutil.which("curl"):
            config = "".join("header = " + json.dumps(k + ": " + v) + "\n" for k, v in headers.items())
            if data is not None:
                config += "data-binary = " + json.dumps(data) + "\n"
            proc = subprocess.run([
                "curl", "--disable", "--silent", "--show-error", "--globoff",
                "--proto", "=" + urlsplit(url).scheme, "--connect-timeout", "12",
                "--max-time", "120", "--max-filesize", str(limit), "--config", "-",
                "--write-out", "\n%{http_code}", "--url", url,
            ], input=config, capture_output=True, text=True, timeout=125)
            if proc.returncode:
                raise ModelError(f"模型服务网络请求失败（curl {proc.returncode}）")
            body, _, status = proc.stdout.rpartition("\n")
            if not status.startswith("2"):
                raise ModelError("模型服务 HTTP " + status + ("，请检查 API Key 和权限" if status in ("401", "403") else ""))
        else:
            req = urllib.request.Request(url, data=data.encode() if data is not None else None, headers=headers)
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as resp:
                body = resp.read(limit + 1)
                if len(body) > limit:
                    raise ModelError("模型服务响应过大")
        result = json.loads(body)
        if not isinstance(result, dict):
            raise ModelError("模型服务返回的 JSON 格式无效")
        return result
    except urllib.error.HTTPError as exc:
        raise ModelError(f"模型服务 HTTP {exc.code}，请检查地址和服务权限") from None
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, UnicodeError):
        raise ModelError("模型服务连接失败或未返回有效 JSON") from None
