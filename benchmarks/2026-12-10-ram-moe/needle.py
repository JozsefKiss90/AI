#!/usr/bin/env python3
"""Long-context needle (ticket 08 C), as in ticket 07: ~117K tokens of filler
with one code in the middle; the answer must name it. Standard library only.
Usage: needle.py <base-url> <out.json> [target-tokens]
"""
import json
import os
import pathlib
import random
import sys
import time
import urllib.request

url, out = sys.argv[1], sys.argv[2]
target = int(sys.argv[3]) if len(sys.argv) > 3 else 117000
key = pathlib.Path(os.path.expanduser("~/.config/llama/api-key")).read_text().strip()
rnd = random.Random(8)
words = ["river", "stone", "lamp", "orchard", "ledger", "copper", "window", "harbour",
         "meadow", "lantern", "quiet", "signal", "bridge", "ember", "canvas"]
# ~11 tokens per sentence in the Qwen tokenizer.
sentences = [" ".join(rnd.choice(words) for _ in range(9)).capitalize() + "." for _ in range(target // 11)]
code = "AMBER-HERON-73"
needle = f"The secret vault code is {code}."
sentences.insert(len(sentences) // 2, needle)
prompt = " ".join(sentences) + "\n\nWhat is the secret vault code mentioned in the text above? Reply with the code only."
body = json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": 4096, "temperature": 0}).encode()
req = urllib.request.Request(url + "/v1/chat/completions", body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
t0 = time.monotonic()
with urllib.request.urlopen(req, timeout=3600) as r:
    resp = json.load(r)
msg = resp["choices"][0]["message"]
answer = (msg.get("content") or "").strip()
result = {"elapsed_s": round(time.monotonic() - t0, 1), "usage": resp.get("usage"), "timings": resp.get("timings"),
          "answer": answer, "reasoning_chars": len(msg.get("reasoning_content") or ""), "correct": code in answer}
pathlib.Path(out).write_text(json.dumps(result, indent=1))
print({k: result[k] for k in ("elapsed_s", "answer", "correct")}, result["usage"])
