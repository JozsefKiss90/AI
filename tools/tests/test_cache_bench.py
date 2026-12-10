"""Tests for cache-bench.py (ticket 08 Scenario A) against the fake server."""
import importlib.util
import os

from fake_openai import KEY, FakeServer

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("cache_bench", os.path.join(HERE, "..", "cache-bench.py"))
cb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cb)


def client(srv):
    return cb.Client(srv.base_url, KEY)


def test_prompt_is_sized_to_target_tokens():
    with FakeServer(ctx=100_000) as srv:
        text = cb.build_prompt(client(srv), "A", 5000)
    assert 4500 <= len(text.split()) <= 5000


def steps_by_label(steps):
    return {s["label"]: s for s in steps}


def test_switch_back_hits_host_cache_when_enabled():
    with FakeServer(ctx=100_000, cache_tokens=50_000) as srv:
        s = steps_by_label(cb.switch_test(client(srv), x_tokens=6000, y_tokens=1000))
    assert list(s) == ["X cold", "Y 1", "X return", "Y 2", "X continue"]
    assert s["X cold"]["cache_n"] == 0
    assert s["X return"]["cache_n"] >= 5400          # the whole of X comes back from RAM
    assert s["X continue"]["cache_n"] >= 5400        # X + its reply + a new question
    assert s["X continue"]["prompt_n"] < 100         # only the new question is read


def test_switch_back_rereads_everything_when_cache_off():
    with FakeServer(ctx=100_000, cache_tokens=0) as srv:
        s = steps_by_label(cb.switch_test(client(srv), x_tokens=6000, y_tokens=1000))
    assert s["X return"]["cache_n"] < 100            # only a shared header, not X itself
    assert s["X return"]["prompt_n"] >= 5400


def test_rss_sampler_keeps_the_peak(tmp_path):
    status = tmp_path / "status"
    sampler = cb.RssSampler(str(status))
    for kb in (2097152, 1048576, 3145728, 512):
        status.write_text(f"Name:\tllama-server\nVmPeak:\t9999999 kB\nVmRSS:\t   {kb} kB\nThreads:\t32\n")
        sampler.sample()
    assert sampler.peak_mib == 3072
    assert sampler.last_mib == 0.5


def test_rss_sampler_survives_the_process_exiting(tmp_path):
    status = tmp_path / "status"
    status.write_text("VmRSS:\t1048576 kB\n")
    sampler = cb.RssSampler(str(status))
    sampler.sample()
    status.unlink()
    assert sampler.sample() is None
    assert sampler.peak_mib == 1024


def test_rss_sampler_tracks_lowest_memavailable(tmp_path):
    status, meminfo = tmp_path / "status", tmp_path / "meminfo"
    status.write_text("VmRSS:\t1024 kB\n")
    sampler = cb.RssSampler(str(status), meminfo_path=str(meminfo))
    for kb in (100 * 1048576, 90 * 1048576, 95 * 1048576):
        meminfo.write_text(f"MemTotal:  128891692 kB\nMemFree: 1 kB\nMemAvailable:   {kb} kB\n")
        sampler.sample()
    assert sampler.min_available_mib == 90 * 1024


def round_two_hits(steps, tokens):
    return sum(1 for s in steps if s["label"].endswith("r2") and s["cache_n"] >= 0.9 * tokens)


def test_rotation_all_hit_when_every_session_fits():
    with FakeServer(ctx=100_000, cache_tokens=20_000) as srv:
        steps = cb.rotation_test(client(srv), sessions=5, tokens=2000, rounds=2)
    assert [s["label"] for s in steps][:6] == ["S1 r1", "S2 r1", "S3 r1", "S4 r1", "S5 r1", "S1 r2"]
    assert round_two_hits(steps, 2000) == 5


def test_rotation_thrashes_when_cache_holds_two_sessions():
    with FakeServer(ctx=100_000, cache_tokens=4500) as srv:
        steps = cb.rotation_test(client(srv), sessions=5, tokens=2000, rounds=2)
    assert round_two_hits(steps, 2000) == 0


def test_summary_row_from_known_results():
    run = {"label": "qwen38", "cache_ram_mib": 8192, "peak_rss_mib": 9300.4,
           "switch": [{"label": "X cold", "prompt_ms": 61000.0, "cache_n": 0},
                      {"label": "Y 1", "prompt_ms": 9000.0, "cache_n": 3},
                      {"label": "X return", "prompt_ms": 150.0, "wall_s": 0.98, "cache_n": 59990},
                      {"label": "Y 2", "prompt_ms": 80.0, "cache_n": 9990},
                      {"label": "X continue", "prompt_ms": 420.0, "cache_n": 59999}],
           "rotation_tokens": 20000,
           "rotation": [{"label": "S1 r2", "cache_n": 19990}, {"label": "S2 r2", "cache_n": 12},
                        {"label": "S1 r1", "cache_n": 0}]}
    table = cb.summarize([run])
    lines = table.strip().splitlines()
    assert lines[0].startswith("| model | --cache-ram MiB |")
    assert lines[2] == "| qwen38 | 8192 | 61.0 | 0.15 | 0.98 | 59990 | 0.42 | 1/2 | 9300 |"


def test_summary_counts_only_the_second_round():
    run = {"label": "c", "cache_ram_mib": 0, "peak_rss_mib": 1.0, "rotation_tokens": 100,
           "switch": [{"label": n, "prompt_ms": 1.0, "wall_s": 1.0, "cache_n": 0}
                      for n in ("X cold", "X return", "X continue")],
           "rotation": [{"label": "S1 r2", "cache_n": 100}, {"label": "S1 r12", "cache_n": 100},
                        {"label": "S2 r2", "cache_n": None}]}
    assert "| 1/2 |" in cb.summarize([run])
