"""A loopback provider with fixed Responses, Chat Completions and Messages examples."""
import json
import re
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


@contextmanager
def gateway():
    records = []
    failed_writes = set()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, value, code=200):
            data = json.dumps(value).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def record(self, body=None):
            records.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))

        def do_GET(self):
            self.record()
            if self.path.startswith("/deny/"):
                return self.reply({}, 401)
            if not urlsplit(self.path).path.endswith("/models"):
                return self.reply({}, 404)
            if self.path.startswith("/claude/") and "after_id=" not in self.path:
                return self.reply({"data": [{"id": "custom", "display_name": "长文助手"}], "has_more": True, "last_id": "custom"})
            self.reply({"data": [{"id": "deepseek-flash"}, {"id": "gpt-6.1-terra"}], "has_more": False})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.record(body)
            text = json.dumps(body, ensure_ascii=False)
            ids = re.findall(r"D[0-9a-f]{15}", text)
            answer = json.dumps({"answer": "QA [" + ids[0] + "]", "citations": ids[:1], "limitations": []}) if ids else "QA"
            tools = body.get("tools")
            if self.path.startswith("/flaky/") and not tools and self.path not in failed_writes:
                failed_writes.add(self.path)
                return self.reply({}, 503)
            base = {"id": "qa-response", "model": body["model"] + "-qa"}
            args = {"query": "Git"}
            if self.path.endswith("/messages"):
                call = tools and "tool_result" not in text
                blocks = [{"type":"thinking","thinking":"qa-continuation","signature":"qa"},
                          {"type":"tool_use","id":"t1","name":"search_sources","input":args}] if call else [{"type":"text","text":answer}]
                result = {"stop_reason":"tool_use" if call else "end_turn","content":blocks}
            elif self.path.endswith("/chat/completions"):
                call = tools and "tool_call_id" not in text
                message = {"role":"assistant","content":answer}
                if call:
                    message.update(content=None, reasoning_content="qa-continuation", tool_calls=[
                        {"type":"function","id":"t1","function":{"name":"search_sources","arguments":json.dumps(args)}}])
                result = {"choices":[{"finish_reason":"tool_calls" if call else "stop", "message":message}]}
            elif self.path.endswith("/responses"):
                call = tools and "function_call_output" not in text
                output = [{"type":"function_call","call_id":"t1","name":"search_sources","arguments":json.dumps(args)}] if call else [
                    {"type":"message","content":[{"type":"output_text","text":answer}]}]
                result = {"status":"completed","output":output}
            else:
                return self.reply({}, 404)
            self.reply(base | result | {"usage":{"input_tokens":7,"output_tokens":3,"prompt_tokens":7,"completion_tokens":3}})

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}", records
        finally:
            http.shutdown()
            thread.join()


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from strata.demo import demo_repo
    from strata.repository import Repository
    from strata.server import serve
    from strata.studio.workspaces import Workspaces

    root = Path(sys.argv[1])
    repo = Repository(demo_repo(root))
    with gateway() as (url, _):
        host = Workspaces(root / "state", repo, root / "no-key", deployment_root=root / "deploy", credential_root=root / "secrets")
        try:
            print("MODEL_GATEWAY=" + url, flush=True)
            serve(None, repo, port=0, model=None, demo=False, workspaces=host)
        finally:
            host.close()
