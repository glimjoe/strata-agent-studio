"""Chat Completions and Anthropic Messages wire formats for the research loop."""
import json

from .model import ModelError, OpenAI, tool_call


def schema_instruction(instructions, schema):
    if schema:
        return instructions + "\n只返回符合下列 JSON Schema 的 JSON 对象。\n" + json.dumps(schema, ensure_ascii=False)
    return instructions


class ChatCompletions(OpenAI):
    protocol = "chat"

    def payload(self, instructions, text, tools, schema, tokens, transcript):
        messages = [{"role": "system", "content": schema_instruction(instructions, schema)},
                    {"role": "user", "content": text}]
        if transcript:
            messages = [{"role": "tool", "tool_call_id": item["call_id"], "content": item["output"]}
                        if item.get("type") == "function_call_output" else item for item in transcript]
        payload = {"model": self.selection["model"], "messages": messages}
        payload["max_completion_tokens" if self.selection["preset"] == "openai" else "max_tokens"] = tokens
        effort = self.selection["effort"]
        if self.selection["preset"] == "deepseek" and effort == "none":
            payload["thinking"] = {"type": "disabled"}
        elif effort:
            payload["reasoning_effort"] = effort
        if tools:
            payload["tools"] = [{"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters")}}
                                for t in tools]
        if schema and self.selection["preset"] != "custom":
            payload["response_format"] = {"type": "json_object"}
        return payload

    def parse(self, raw, payload):
        choice = raw["choices"][0]
        if choice["finish_reason"] not in ("stop", "tool_calls"):
            raise ModelError("模型回复中止，请检查输出预算或服务状态")
        message = choice["message"]
        calls = [tool_call(item["function"]["name"], item["function"]["arguments"], item["id"])
                 for item in message.get("tool_calls") or []]
        usage = raw.get("usage") or {}
        return (message.get("content") or "", calls, payload["messages"] + [message],
                usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))


class Messages(OpenAI):
    protocol = "messages"

    def payload(self, instructions, text, tools, schema, tokens, transcript):
        messages = []
        results = []
        for item in transcript or [{"role": "user", "content": text}]:
            if item.get("type") == "function_call_output":
                results.append({"type": "tool_result", "tool_use_id": item["call_id"], "content": item["output"]})
            else:
                messages.append(item)
        if results:
            messages.append({"role": "user", "content": results})
        payload = {"model": self.selection["model"], "system": schema_instruction(instructions, schema),
                   "messages": messages, "max_tokens": tokens}
        effort = self.selection["effort"]
        if effort == "none":
            payload["thinking"] = {"type": "disabled"}
        elif effort:
            payload["output_config"] = {"effort": effort}
            if self.selection["preset"] == "deepseek":
                payload["thinking"] = {"type": "enabled"}
        if tools:
            payload["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
                                for t in tools]
        return payload

    def parse(self, raw, payload):
        if raw["stop_reason"] not in ("end_turn", "tool_use", "stop_sequence"):
            raise ModelError("模型回复中止，请检查输出预算或服务状态")
        blocks, usage = raw["content"], raw.get("usage") or {}
        calls = [tool_call(b["name"], b["input"], b["id"]) for b in blocks if b["type"] == "tool_use"]
        text = "\n".join(b["text"] for b in blocks if b["type"] == "text")
        return (text, calls, payload["messages"] + [{"role": "assistant", "content": blocks}],
                usage.get("input_tokens", 0), usage.get("output_tokens", 0))


ADAPTERS = {adapter.protocol: adapter for adapter in (OpenAI, ChatCompletions, Messages)}
