"""Tests for llama-launch.sh (ticket 08 Scenario B): profile-declared
RAM-resident weights, and the VRAM budget for the GPU-resident share.

The launcher runs for real against a fake llama-server (records its argv)
and a fake GPU sysfs folder; sizes are in MiB and scaled down.
"""
import os
import stat
import subprocess

import pytest

LAUNCH = os.path.join(os.path.dirname(__file__), "..", "llama-launch.sh")
MIB = 1024 * 1024


class Rig:
    def __init__(self, root):
        self.root = root
        self.argv_file = root / "argv"
        self.runtime = root / "llama-server"
        self.runtime.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {self.argv_file}\n')
        self.runtime.chmod(self.runtime.stat().st_mode | stat.S_IXUSR)
        self.sysfs = root / "gpu"
        self.sysfs.mkdir()
        self.key = root / "api-key"
        self.key.write_text("k")
        self.card(total_mib=8192, used_mib=0)

    def card(self, total_mib, used_mib):
        (self.sysfs / "mem_info_vram_total").write_text(str(total_mib * MIB))
        (self.sysfs / "mem_info_vram_used").write_text(str(used_mib * MIB))
        (self.sysfs / "mem_info_gtt_used").write_text("0")

    def profile(self, model_mib, **extra):
        model = self.root / "model.gguf"
        with open(model, "wb") as f:
            f.truncate(model_mib * MIB)
        keys = {
            "MODEL_PATH": model, "MODEL_SIZE": model_mib * MIB, "RUNTIME": self.runtime,
            "DEVICE": "Vulkan0", "GPU_SYSFS": self.sysfs, "CTX_SIZE": 1024,
            "KV_BYTES_PER_TOKEN": MIB,  # 1024 MiB of KV at CTX_SIZE 1024
            "COMPUTE_MARGIN_MIB": 256, "VRAM_RESERVE_MIB": 1024,
            "PORT": 9999, "API_KEY_FILE": self.key,
        }
        keys.update(extra)
        path = self.root / "profile.env"
        path.write_text("".join(f"{k}={v}\n" for k, v in keys.items() if v is not None))
        return path

    def launch(self, profile, *args):
        env = {"PATH": os.environ["PATH"], "BUDGET_WAIT_S": "0"}
        return subprocess.run(["bash", LAUNCH, str(profile), *args],
                              capture_output=True, text=True, env=env, timeout=30, check=False)

    def server_argv(self):
        return self.argv_file.read_text().split("\n")[:-1] if self.argv_file.exists() else None


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def flag(argv, name):
    """Value that follows `name` in argv, or None."""
    return argv[argv.index(name) + 1] if name in argv else None


def test_expert_offload_profile_budgets_only_the_gpu_share(rig):
    # 10000 MiB of weights would never fit an 8 GiB card, but with the experts
    # in RAM only 2000 MiB stay on the GPU: 2000 + 1024 KV + 256 <= 8192 - 1024.
    p = rig.profile(10000, N_CPU_MOE=48, GPU_WEIGHTS_MIB=2000)
    r = rig.launch(p)
    assert r.returncode == 0, r.stderr
    assert flag(rig.server_argv(), "--n-cpu-moe") == "48"


def test_expert_offload_without_measured_gpu_share_is_refused(rig):
    p = rig.profile(10000, N_CPU_MOE=48)
    r = rig.launch(p)
    assert r.returncode == 2
    assert "GPU_WEIGHTS_MIB" in r.stderr
    assert rig.server_argv() is None


def test_expert_offload_is_refused_when_the_gpu_share_does_not_fit(rig):
    # A model already holds 5000 MiB: 2000 + 1024 + 256 > 8192 - 5000 - 1024.
    rig.card(total_mib=8192, used_mib=5000)
    p = rig.profile(10000, N_CPU_MOE=48, GPU_WEIGHTS_MIB=2000)
    r = rig.launch(p)
    assert r.returncode == 4
    assert "need 3280 MiB, available 2168 MiB" in r.stderr
    assert rig.server_argv() is None


def test_cpu_only_profile_skips_the_vram_budget_and_offloads_nothing(rig):
    # The card is full (Qwen3.8 owns it); a CPU-only helper must still start.
    rig.card(total_mib=8192, used_mib=8000)
    p = rig.profile(5000, DEVICE="none")
    r = rig.launch(p)
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert flag(argv, "-dev") == "none"
    assert flag(argv, "-ngl") == "0"


@pytest.mark.parametrize("args", [
    ["--n-cpu-moe", "4"], ["-ncmoe", "4"], ["--n-cpu-moe=4"], ["-cmoe"], ["--cpu-moe"],
    ["-ot", "exps=CPU"], ["--override-tensor=exps=CPU"], ["-ncffn", "4"], ["--n-cpu-ffn", "4"],
    ["-nkvo"], ["--no-kv-offload"], ["--ctx-size=262144"], ["--device=none"],
    ["-ub", "4096"], ["--ubatch-size=4096"], ["-b", "4096"], ["--batch-size", "4096"],
])
def test_weight_placement_flags_are_refused_on_the_command_line(rig, args):
    p = rig.profile(1000)
    r = rig.launch(p, *args)
    assert r.returncode == 2, args
    assert "must be set in the profile" in r.stderr
    assert rig.server_argv() is None


def test_full_gpu_profile_still_budgets_the_whole_model(rig):
    # No N_CPU_MOE: GPU_WEIGHTS_MIB is ignored, the whole file must fit.
    p = rig.profile(10000, GPU_WEIGHTS_MIB=2000)
    assert rig.launch(p).returncode == 4
    p = rig.profile(4000)
    r = rig.launch(p)
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert flag(argv, "-ngl") == "99"
    assert "--n-cpu-moe" not in argv


def test_batch_size_comes_from_the_profile(rig):
    # Ticket 08 C: a 4096-token micro-batch makes prompt reading ~5x faster with
    # experts in RAM, at the cost of a larger compute buffer the profile budgets.
    p = rig.profile(1000, UBATCH_SIZE=4096)
    r = rig.launch(p)
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert flag(argv, "-b") == "4096"
    assert flag(argv, "-ub") == "4096"


def test_profile_without_batch_size_keeps_llama_cpp_defaults(rig):
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert "-b" not in argv and "-ub" not in argv
