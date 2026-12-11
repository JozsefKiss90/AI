"""In-process fake of a llama-server style OpenAI-compatible endpoint.

Behaves correctly by default. Each `faults` flag makes it misbehave in one
specific way, so the tests can show that each smoke check FAILS when it should.
"""
import json
import re
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "test-key"

FAULTS = {
    "auth_bypass",        # accepts requests without a valid key
    "no_content",         # replies with empty content
    "no_stream",          # ignores stream=true and sends one JSON body
    "ignore_stop",        # does not honour stop sequences
    "tool_call_no_id",    # tool_calls without an id
    "tool_call_bad_args", # tool_call arguments that are not JSON
    "no_tool_call",       # answers in text instead of calling the tool
    "crash_on_overflow",  # drops the connection and stops serving on overflow
    "overflow_accepted",  # answers over-context prompts with 200
    "no_final_answer",    # after a tool result, returns empty content
    "garbled_reply",      # writes a non-HTTP line instead of a response
    "overflow_413",       # answers over-context prompts with 413 instead of 400
    "stream_no_done",     # stream never sends the final [DONE] event
    "wrong_key_accepted", # rejects a missing key but accepts any key
}

COUNT = "1 2 3 4 5 6 7 8 9 10"
EMBED_DIM = 256


def _bag_of_words(text):
    """Unit-length hashed word counts: texts that share words point the same way."""
    vec = [0.0] * EMBED_DIM
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        vec[zlib.crc32(w.encode()) % EMBED_DIM] += 1.0
    norm = sum(x * x for x in vec) ** 0.5 or 1.0
    return [x / norm for x in vec]


class FakeServer:
    def __init__(self, faults=(), ctx=512, cache_tokens=0):
        unknown = set(faults) - FAULTS
        if unknown:
            raise ValueError(f"unknown faults: {unknown}")
        self.faults = set(faults)
        self.ctx = ctx
        self.dead = False
        self.embed_requests = 0
        # Prompt-cache model (tokens = words): one slot holds the last sequence;
        # on a switch the old slot moves to a host cache capped at cache_tokens.
        self.cache_tokens = cache_tokens
        self.slot = []
        self.cache = []
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()

    # ------------------------------------------------------------------
    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, obj):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if fake.dead:
                    self.close_connection = True
                    return
                if self.path == "/tokenize":
                    req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    return self._json(200, {"tokens": list(range(len(req["content"].split())))})
                if self.path == "/v1/embeddings":
                    req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    if self.headers.get("Authorization", "") != f"Bearer {KEY}":
                        return self._json(401, {"error": {"code": 401, "message": "Invalid API Key"}})
                    inputs = req["input"] if isinstance(req["input"], list) else [req["input"]]
                    fake.embed_requests += 1
                    if any(len(t.split()) > fake.ctx for t in inputs):
                        # llama-server refuses an input larger than its batch; it never truncates.
                        return self._json(500, {"error": {"code": 500, "message":
                                                          "input is too large to process. increase the physical batch size"}})
                    data = [{"object": "embedding", "index": i, "embedding": _bag_of_words(t)}
                            for i, t in enumerate(inputs)]
                    return self._json(200, {"object": "list", "data": data})
                if self.path != "/v1/chat/completions":
                    return self._json(404, {"error": {"message": "not found"}})
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if "garbled_reply" in fake.faults:
                    self.wfile.write(b"garbage\r\n\r\n")
                    self.close_connection = True
                    return
                auth = self.headers.get("Authorization", "")
                key_ok = auth == f"Bearer {KEY}" or ("wrong_key_accepted" in fake.faults and auth)
                if not key_ok and "auth_bypass" not in fake.faults:
                    return self._json(401, {"error": {"code": 401, "message": "Invalid API Key"}})
                words = sum(len(str(m.get("content") or "").split()) for m in req["messages"])
                if words > fake.ctx:
                    if "crash_on_overflow" in fake.faults:
                        fake.dead = True
                        self.close_connection = True
                        return
                    if "overflow_413" in fake.faults:
                        return self._json(413, {"error": {"code": 413, "message": "too large"}})
                    if "overflow_accepted" not in fake.faults:
                        return self._json(400, {"error": {"code": 400, "type": "exceed_context_size_error",
                                                          "message": "request exceeds context size"}})
                msg, finish = fake._reply(req)
                if req.get("stream") and "no_stream" not in fake.faults:
                    return self._stream(msg, finish)
                timings = fake._account(req, msg)
                self._json(200, {"object": "chat.completion",
                                 "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                                 "usage": {"prompt_tokens": timings["cache_n"] + timings["prompt_n"]},
                                 "timings": timings})

            def _stream(self, msg, finish):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for tok in (msg.get("content") or "").split(" "):
                    chunk = {"object": "chat.completion.chunk",
                             "choices": [{"index": 0, "delta": {"content": tok + " "}, "finish_reason": None}]}
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                end = {"object": "chat.completion.chunk",
                       "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}
                self.wfile.write(f"data: {json.dumps(end)}\n\n".encode())
                if "stream_no_done" not in fake.faults:
                    self.wfile.write(b"data: [DONE]\n\n")
                self.close_connection = True

        return Handler

    def _account(self, req, msg):
        """Prompt-cache bookkeeping; tokens are words of the message contents."""
        prompt = [w for m in req["messages"] for w in str(m.get("content") or "").split()]

        def lcp(seq):
            n = 0
            for a, b in zip(seq, prompt):
                if a != b:
                    break
                n += 1
            return n

        best, src = lcp(self.slot), None
        for entry in self.cache:
            if lcp(entry) > best:
                best, src = lcp(entry), entry
        if src is not None:
            self.cache.remove(src)
        if self.slot and best < len(self.slot) and self.cache_tokens > 0:
            self.cache.append(self.slot)
            while sum(map(len, self.cache)) > self.cache_tokens:
                self.cache.pop(0)
        self.slot = prompt + str(msg.get("content") or "").split()
        return {"cache_n": best, "prompt_n": len(prompt) - best, "prompt_ms": float(len(prompt) - best)}

    def _reply(self, req):
        faults = self.faults
        last = req["messages"][-1]
        if last["role"] == "tool":
            content = "" if "no_final_answer" in faults else "It is sunny there."
            return {"role": "assistant", "content": content}, "stop"
        if req.get("tools"):
            if "no_tool_call" in faults:
                return {"role": "assistant", "content": "I think it is sunny."}, "stop"
            city = str(last["content"]).split(" in ")[-1].rstrip("?. ").split()[0]
            call = {"type": "function",
                    "function": {"name": req["tools"][0]["function"]["name"],
                                 "arguments": "{city" if "tool_call_bad_args" in faults
                                 else json.dumps({"city": city})}}
            if "tool_call_no_id" not in faults:
                call["id"] = f"call_{city}"
            return {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
        if "no_content" in faults:
            return {"role": "assistant", "content": ""}, "stop"
        text = COUNT
        stops = req.get("stop") or []
        if isinstance(stops, str):
            stops = [stops]
        if "ignore_stop" not in faults:
            for s in stops:
                if s in text:
                    text = text[: text.index(s)]
        return {"role": "assistant", "content": text}, "stop"
