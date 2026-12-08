#!/usr/bin/env python3
"""Smoke-check an OpenAI-compatible chat endpoint (llama-server) from outside.

Prints one `PASS <check>` or `FAIL <check>: <reason>` line per check and exits
non-zero if any check fails. Each check's requests and replies are written as
JSON transcripts to --out.

Standard library only.
"""
import argparse
import http.client
import json
import os
import sys
import urllib.error
import urllib.request
from typing import NamedTuple

DEFAULT_CHECKS = ["plain", "auth", "stream", "stop", "tool_call", "overflow"]
CITIES = ["Paris", "Tokyo", "Lima", "Oslo", "Cairo", "Sydney", "Toronto", "Nairobi"]


# A server misbehaving can surface as any of these; each becomes a FAIL line, never a traceback.
SERVER_ERRORS = (OSError, http.client.HTTPException, KeyError, IndexError, TypeError, ValueError, AttributeError)
NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}  # Qwen3 hybrid models; ignored by others
USE_CLIENT_KEY = object()


class CheckFailed(Exception):
    pass


class Reply(NamedTuple):
    status: int
    parsed: object  # decoded JSON, or None if the body was not JSON
    raw: str
    content_type: str


def content_of(message):
    return (message.get("content") or "").strip()


class Client:
    def __init__(self, base_url, key, timeout):
        self.url = base_url.rstrip("/") + "/v1/chat/completions"
        self.key = key
        self.timeout = timeout
        self.log = []

    def post(self, body, key=USE_CLIENT_KEY):
        """POST a chat request; key=None sends no Authorization header."""
        key = self.key if key is USE_CLIENT_KEY else key
        headers = {"Content-Type": "application/json"}
        if key is not None:
            headers["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(self.url, json.dumps(body).encode(), headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, raw, ctype = r.status, r.read().decode("utf-8", "replace"), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            status, raw, ctype = e.code, e.read().decode("utf-8", "replace"), e.headers.get("Content-Type", "")
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = None
        self.log.append({"request": body, "auth": key is not None, "status": status,
                         "response": parsed if parsed is not None else raw})
        return Reply(status, parsed, raw, ctype)

    def chat(self, messages, **extra):
        body = {"messages": messages, "max_tokens": 128, "temperature": 0, **NO_THINKING, **extra}
        reply = self.post(body)
        if reply.status != 200 or not reply.parsed:
            raise CheckFailed(f"HTTP {reply.status}: {reply.raw[:200]}")
        return reply.parsed["choices"][0]


# ---------------------------------------------------------------- checks
def check_plain(c, args):
    choice = c.chat([{"role": "user", "content": "Reply with one short sentence: what is 2+2?"}])
    content = content_of(choice["message"])
    if not content:
        raise CheckFailed("empty content")
    return f"{content[:60]!r}"


def check_auth(c, args):
    body = {"messages": [{"role": "user", "content": "hi"}], "max_tokens": 4}
    seen = []
    for label, key in (("no key", None), ("wrong key", "wrong-" + c.key)):
        status = c.post(body, key=key).status
        if status != 401:
            raise CheckFailed(f"{label} got HTTP {status}, expected 401")
        seen.append(f"{label}=401")
    return ", ".join(seen)


def check_stream(c, args):
    body = {"messages": [{"role": "user", "content": "Count from 1 to 10, separated by spaces."}],
            "max_tokens": 64, "temperature": 0, "stream": True, **NO_THINKING}
    reply = c.post(body)
    if reply.status != 200:
        raise CheckFailed(f"HTTP {reply.status}: {reply.raw[:200]}")
    if not reply.content_type.startswith("text/event-stream"):
        raise CheckFailed(f"Content-Type {reply.content_type!r}, expected text/event-stream")
    events = [ln[len("data:"):].strip() for ln in reply.raw.splitlines() if ln.startswith("data:")]
    if not events or events[-1] != "[DONE]":
        raise CheckFailed(f"not an SSE stream ending in [DONE]: {reply.raw[:120]!r}")
    choices = [ch for e in events[:-1] for ch in json.loads(e).get("choices") or []]
    pieces = [ch["delta"].get("content") for ch in choices if ch["delta"].get("content")]
    if len(pieces) < 2:
        raise CheckFailed(f"only {len(pieces)} content chunk(s)")
    finish = next((ch["finish_reason"] for ch in reversed(choices) if ch.get("finish_reason")), None)
    if finish not in ("stop", "length"):
        raise CheckFailed(f"stream ended without a finish_reason (got {finish!r})")
    return f"{len(pieces)} content chunks, finish_reason={finish}, ends with [DONE]"


def check_stop(c, args):
    choice = c.chat([{"role": "user", "content": "Count from 1 to 10, separated by spaces. Output only the numbers."}],
                    stop=["6"], max_tokens=64)
    content = choice["message"].get("content") or ""
    if "6" in content or "5" not in content:
        raise CheckFailed(f"stop '6' not honoured: {content[:80]!r}")
    if choice.get("finish_reason") != "stop":
        raise CheckFailed(f"finish_reason={choice.get('finish_reason')!r}")
    return f"stopped at {content.strip()[-20:]!r}"


WEATHER_TOOL = {"type": "function", "function": {
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}


def ask_for_tool_call(c, messages):
    """Send messages with the weather tool; return the assistant message after validating its one tool call."""
    choice = c.chat(messages, tools=[WEATHER_TOOL], max_tokens=256)
    msg = choice["message"]
    calls = msg.get("tool_calls") or []
    if len(calls) != 1:
        raise CheckFailed(f"expected 1 tool call, got {len(calls)}; content={str(msg.get('content'))[:80]!r}")
    call = calls[0]
    if not call.get("id"):
        raise CheckFailed("tool call has no id")
    if call.get("function", {}).get("name") != "get_weather":
        raise CheckFailed(f"wrong function {call.get('function')!r}")
    try:
        call_args = json.loads(call["function"]["arguments"])
    except (ValueError, TypeError, KeyError) as e:
        raise CheckFailed(f"arguments are not JSON: {call['function'].get('arguments')!r}") from e
    if not isinstance(call_args, dict) or not call_args.get("city"):
        raise CheckFailed(f"arguments lack 'city': {call_args!r}")
    return msg, call, call_args


def check_tool_call(c, args):
    _, call, call_args = ask_for_tool_call(
        c, [{"role": "user", "content": "Use the tool to get the weather in Paris."}])
    return f"id={call['id']} args={call_args}"


def check_overflow(c, args):
    words = args.ctx * 2  # " hello" is one token in common tokenizers, so this is ~2x the context
    body = {"messages": [{"role": "user", "content": "hello " * words}], "max_tokens": 4}
    try:
        reply = c.post(body)
    except (OSError, http.client.HTTPException) as e:
        raise CheckFailed(f"connection failed on over-context request: {e}") from e
    err = reply.parsed.get("error") if isinstance(reply.parsed, dict) else None
    if reply.status != 400 or not err:
        raise CheckFailed(f"over-context request got HTTP {reply.status}, expected 400 with an error: "
                          f"{reply.raw[:120]!r}")
    try:
        after = c.chat([{"role": "user", "content": "Say OK."}], max_tokens=8)
    except (OSError, http.client.HTTPException) as e:
        raise CheckFailed(f"server did not answer after the overflow: {e}") from e
    if not content_of(after["message"]):
        raise CheckFailed("empty reply after the overflow")
    detail = f"{err.get('type', '')} {str(err.get('message', ''))[:60]!r}" if isinstance(err, dict) else repr(err)[:60]
    return f"HTTP 400 {detail}; server still answers"


def check_multi_turn(c, args):
    system = "You are a helpful assistant. Use the get_weather tool for weather questions."
    messages = [{"role": "system", "content": system}]
    for i in range(args.rounds):
        city = CITIES[i % len(CITIES)]
        messages.append({"role": "user", "content": f"Use the tool to get the weather in {city}."})
        msg, call, call_args = ask_for_tool_call(c, messages)
        if city.lower() not in str(call_args.get("city", "")).lower():
            raise CheckFailed(f"round {i + 1}: asked for {city}, tool called with {call_args!r}")
        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": msg["tool_calls"]})
        messages.append({"role": "tool", "tool_call_id": call["id"],
                         "content": json.dumps({"city": city, "forecast": "sunny", "temp_c": 20 + i})})
        answer = c.chat(messages, tools=[WEATHER_TOOL], max_tokens=128)["message"]
        text = content_of(answer)
        if not text:
            raise CheckFailed(f"round {i + 1}: no answer after the tool result")
        messages.append({"role": "assistant", "content": text})
    return f"{args.rounds} rounds, each a valid tool call followed by an answer"


CHECKS = {"plain": check_plain, "auth": check_auth, "stream": check_stream, "stop": check_stop,
          "tool_call": check_tool_call, "overflow": check_overflow, "multi_turn": check_multi_turn}


# ---------------------------------------------------------------- CLI
def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base-url", default="http://127.0.0.1:8080")
    p.add_argument("--api-key-file", default=os.path.expanduser("~/.config/llama/api-key"))
    p.add_argument("--ctx", type=int, required=True, help="server context size in tokens")
    p.add_argument("--out", required=True, help="folder for JSON transcripts")
    p.add_argument("--checks", default="default",
                   help=f"comma list from {sorted(CHECKS)}; 'default' = {','.join(DEFAULT_CHECKS)}")
    p.add_argument("--rounds", type=int, default=5, help="rounds for multi_turn")
    p.add_argument("--timeout", type=float, default=300)
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        with open(args.api_key_file) as fh:
            key = fh.read().strip()
    except OSError as e:
        print(f"cannot read API key file: {e}", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    names = [n for part in args.checks.split(",") if part
             for n in (DEFAULT_CHECKS if part == "default" else [part])]
    names = list(dict.fromkeys(names))  # one run (and one transcript) per check
    unknown = [n for n in names if n not in CHECKS]
    if unknown or not names:
        print(f"unknown or no checks: {unknown}; choose from {sorted(CHECKS)}", file=sys.stderr)
        return 2
    failed = 0
    for name in names:
        c = Client(args.base_url, key, args.timeout)
        try:
            detail = CHECKS[name](c, args)
            print(f"PASS {name}: {detail}")
        except (CheckFailed, *SERVER_ERRORS) as e:
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
        with open(os.path.join(args.out, f"{name}.json"), "w") as fh:
            json.dump(c.log, fh, indent=2)
    print(f"{len(names) - failed}/{len(names)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
