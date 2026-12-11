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
IGPU = "AMD Ryzen 9 9950X 16-Core Processor (RADV RAPHAEL_MENDOCINO) (64983 MiB, 64182 MiB free)"
R9700 = "AMD Radeon Graphics (RADV GFX1201) (32624 MiB, 32498 MiB free)"


class Rig:
    def __init__(self, root):
        self.root = root
        self.argv_file = root / "argv"
        self.runtime = root / "llama-server"
        self.devices_file = root / "devices"
        # --list-devices prints the device list (as b13070 does); anything else is a
        # server start, whose argv is recorded.
        self.runtime.write_text(
            f'#!/bin/sh\nif [ "$1" = --list-devices ]; then cat {self.devices_file}; exit 0; fi\n'
            f'printf "%s\\n" "$@" > {self.argv_file}\n')
        self.runtime.chmod(self.runtime.stat().st_mode | stat.S_IXUSR)
        self.sysfs = root / "gpu"
        self.sysfs.mkdir()
        self.key = root / "api-key"
        self.key.write_text("k")
        self.card(total_mib=8192, used_mib=0)
        self.devices(IGPU, R9700)  # the order seen after the 2026-12-11 boot

    def devices(self, *names):
        lines = [f"  Vulkan{i}: {n}" for i, n in enumerate(names)]
        self.devices_file.write_text("Available devices:\n" + "\n".join(lines) + "\n")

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
            "DEVICE": "auto", "GPU_NAME": "GFX1201", "GPU_SYSFS": self.sysfs, "CTX_SIZE": 1024,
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


def test_kv_cache_type_comes_from_the_profile(rig):
    # Ticket 08 E: 8-bit KV halves the per-token cost so 256K fits on the card.
    r = rig.launch(rig.profile(1000, KV_CACHE="q8_0"))
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert flag(argv, "-ctk") == "q8_0"
    assert flag(argv, "-ctv") == "q8_0"


def test_profile_without_kv_cache_keeps_f16(rig):
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 0, r.stderr
    argv = rig.server_argv()
    assert flag(argv, "-ctk") == "f16" and flag(argv, "-ctv") == "f16"


def test_unknown_kv_cache_type_is_refused(rig):
    r = rig.launch(rig.profile(1000, KV_CACHE="q3_x"))
    assert r.returncode == 2
    assert "KV_CACHE" in r.stderr
    assert rig.server_argv() is None


def test_kv_in_ram_profile_leaves_the_kv_out_of_the_vram_budget(rig):
    # 6000 weights + 1024 KV + 256 > 8192 - 1024, so this profile is refused
    # with the KV on the card; with KV_IN_RAM only 6256 MiB stay there.
    on_card = rig.launch(rig.profile(6000))
    assert on_card.returncode == 4
    r = rig.launch(rig.profile(6000, KV_IN_RAM=1))
    assert r.returncode == 0, r.stderr
    assert "need 6256 MiB" in r.stderr
    assert "--no-kv-offload" in rig.server_argv()


def test_profile_without_kv_in_ram_keeps_the_kv_on_the_card(rig):
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 0, r.stderr
    assert "--no-kv-offload" not in rig.server_argv()


@pytest.mark.parametrize("value", ["yes", "true", "2"])
def test_kv_in_ram_other_than_0_or_1_is_refused(rig, value):
    # Fail closed: a typo must not silently keep the KV on the card.
    r = rig.launch(rig.profile(1000, KV_IN_RAM=value))
    assert r.returncode == 2
    assert "KV_IN_RAM" in r.stderr
    assert rig.server_argv() is None


@pytest.mark.parametrize("order, expected", [((IGPU, R9700), "Vulkan1"), ((R9700, IGPU), "Vulkan0")])
def test_auto_device_follows_the_card_named_in_the_profile(rig, order, expected):
    # The Vulkan order is not stable across boots; DEVICE=auto picks the card
    # whose name contains GPU_NAME, whichever number it has today.
    rig.devices(*order)
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 0, r.stderr
    assert flag(rig.server_argv(), "-dev") == expected


def test_card_not_among_the_devices_is_refused(rig):
    # Only the iGPU is visible: never fall back to it.
    rig.devices(IGPU)
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 3
    assert "GFX1201" in r.stderr
    assert rig.server_argv() is None


def test_two_matching_cards_are_refused(rig):
    # The list shows no PCI address, so two cards of the same name cannot be
    # told apart from GPU_SYSFS: refuse instead of guessing.
    rig.devices(IGPU, R9700, R9700)
    r = rig.launch(rig.profile(1000))
    assert r.returncode == 3
    assert "more than one" in r.stderr
    assert rig.server_argv() is None


def test_fixed_device_that_is_not_the_named_card_is_refused(rig):
    # Stricter form: the profile pins a number, and the launcher only checks it.
    # Vulkan0 is the iGPU here (the 2026-12-11 order), so the start is refused.
    r = rig.launch(rig.profile(1000, DEVICE="Vulkan0"))
    assert r.returncode == 2
    assert "DEVICE=Vulkan0" in r.stderr and "Vulkan1" in r.stderr
    assert rig.server_argv() is None


def test_fixed_device_that_is_the_named_card_starts(rig):
    r = rig.launch(rig.profile(1000, DEVICE="Vulkan1"))
    assert r.returncode == 0, r.stderr
    assert flag(rig.server_argv(), "-dev") == "Vulkan1"


def test_gpu_profile_without_gpu_name_is_refused(rig):
    r = rig.launch(rig.profile(1000, GPU_NAME=None))
    assert r.returncode == 2
    assert "GPU_NAME" in r.stderr
    assert rig.server_argv() is None


def test_cpu_only_profile_needs_no_gpu_name(rig):
    rig.devices()  # no Vulkan device at all
    r = rig.launch(rig.profile(1000, DEVICE="none", GPU_NAME=None))
    assert r.returncode == 0, r.stderr
    assert flag(rig.server_argv(), "-dev") == "none"
