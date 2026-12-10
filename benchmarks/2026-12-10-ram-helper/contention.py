#!/usr/bin/env python3
"""Contention driver (ticket 08 Scenario B): does a helper server slow Qwen3.8?

Main arm: the live per-step metric on the main server. A warm prefix, then
each step appends ~STEP new prompt tokens and forces OUT output tokens
(ignore_eos), so every step does the same work: prompt-process the new part
from a warm cache, then decode.
Load arm: while the steps run, a thread keeps the helper busy with requests of
fresh text (no cache hits) plus 200 forced output tokens, like an explore agent.
--no-main runs only the load for --load-seconds (helper speed without Qwen3.8).

Benchmark driver, not a tool: reuses tools/cache-bench.py's client.
Called by run-contention.sh in this folder.
"""
import argparse
import importlib.util
import json
import os
import statistics
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "cache_bench", os.path.join(HERE, "..", "..", "tools", "cache-bench.py"))
cb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cb)


def complete(client, text, max_tokens):
    t0 = time.monotonic()
    r = client.post("/v1/chat/completions", {
        "messages": [{"role": "user", "content": text}],
        "max_tokens": max_tokens, "ignore_eos": True, "temperature": 0})
    t = r.get("timings", {})
    return {"wall_s": round(time.monotonic() - t0, 2),
            "prompt_n": t.get("prompt_n"), "cache_n": t.get("cache_n"),
            "prompt_tps": round(t.get("prompt_per_second") or 0, 1),
            "predicted_n": t.get("predicted_n"),
            "gen_tps": round(t.get("predicted_per_second") or 0, 2)}


class Load(threading.Thread):
    def __init__(self, client, label, prompt_tokens=1500, out_tokens=200):
        super().__init__(daemon=True)
        self.client, self.label = client, label
        self.prompt_tokens, self.out_tokens = prompt_tokens, out_tokens
        self.stop = threading.Event()
        self.requests = []
        self.error = None  # set if the load died; the arm is then invalid

    def run(self):
        n = 0
        try:
            while not self.stop.is_set():
                text = cb.build_prompt(self.client, f"{self.label}-L{n}", self.prompt_tokens)
                self.requests.append(complete(self.client, text + "\nSummarise the notes.", self.out_tokens))
                n += 1
        except Exception as e:  # noqa: BLE001 - recorded in the result, not swallowed
            self.error = repr(e)


def median(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return round(statistics.median(vals), 2) if vals else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--label", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--main-url", default="http://127.0.0.1:8081")
    p.add_argument("--helper-url")
    p.add_argument("--api-key-file", default=os.path.expanduser("~/.config/llama/api-key"))
    p.add_argument("--prefix-tokens", type=int, default=20000)
    p.add_argument("--step-tokens", type=int, default=3000)
    p.add_argument("--out-tokens", type=int, default=500)
    p.add_argument("--steps", type=int, default=5)
    p.add_argument("--no-main", action="store_true")
    p.add_argument("--load-seconds", type=int, default=120)
    a = p.parse_args()
    with open(a.api_key_file) as f:
        key = f.read().strip()

    load = None
    if a.helper_url:
        load = Load(cb.Client(a.helper_url, key), a.label)
        load.start()
        time.sleep(5)  # load is in flight before the first measured step

    result = {"label": a.label, "main_url": None if a.no_main else a.main_url,
              "helper_url": a.helper_url, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if a.no_main:
        time.sleep(a.load_seconds)
    else:
        main_client = cb.Client(a.main_url, key)
        text = cb.build_prompt(main_client, f"{a.label}-P", a.prefix_tokens)
        result["warmup"] = complete(main_client, text, 1)
        steps = []
        for i in range(a.steps):
            text += "\n" + cb.build_prompt(main_client, f"{a.label}-S{i}", a.step_tokens)
            steps.append(complete(main_client, text, a.out_tokens))
            print(a.label, "step", i, steps[-1], flush=True)
        result["steps"] = steps
        result["median_step_wall_s"] = median(steps, "wall_s")
        result["median_prompt_tps"] = median(steps, "prompt_tps")
        result["median_gen_tps"] = median(steps, "gen_tps")

    if load:
        load.stop.set()
        load.join()
        if load.error:
            print(f"{a.label}: helper load failed, arm invalid: {load.error}", flush=True)
        done = load.requests
        result["helper_requests"] = done
        result["helper_median_gen_tps"] = median(done, "gen_tps")
        result["helper_median_prompt_tps"] = median(done, "prompt_tps")
        result["helper_median_wall_s"] = median(done, "wall_s")
        result["helper_error"] = load.error
    with open(a.out, "w") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, (list, dict))}))


if __name__ == "__main__":
    main()
