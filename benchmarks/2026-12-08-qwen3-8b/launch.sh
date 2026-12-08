#!/usr/bin/env bash
# Exact command used for the ticket 03 run (2026-12-08). The verbose rerun added `-lv 4` (server-verbose.log).
exec ~/AI/runtimes/llama.cpp/current/llama-server \
  -m ~/AI/models/Qwen/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf \
  -dev Vulkan0 -ngl 99 -c 8192 -np 1 -fa on --jinja \
  --host 127.0.0.1 --port 8080 --api-key-file ~/.config/llama/api-key
