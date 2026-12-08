"""Tests for the smoke-check CLI, run against an in-process fake endpoint.

Seam: smoke_check.main(argv) -> exit code, plus its PASS/FAIL lines on stdout.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import smoke_check  # noqa: E402
from fake_openai import KEY, FakeServer  # noqa: E402


def run(server, checks, extra=(), out_dir=None, key_file=None):
    with tempfile.TemporaryDirectory() as d:
        if key_file is None:
            key_file = os.path.join(d, "key")
            with open(key_file, "w") as fh:
                fh.write(KEY + "\n")
        out = io.StringIO()
        argv = ["--base-url", server.base_url, "--api-key-file", key_file,
                "--ctx", str(server.ctx), "--out", out_dir or os.path.join(d, "out"),
                "--checks", ",".join(checks), *extra]
        with contextlib.redirect_stdout(out):
            code = smoke_check.main(argv)
        return code, out.getvalue()


class PlainCompletion(unittest.TestCase):
    def test_passes_on_a_healthy_endpoint(self):
        with FakeServer() as s:
            code, out = run(s, ["plain"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS plain", out)

    def test_fails_when_the_reply_is_empty(self):
        with FakeServer(faults={"no_content"}) as s:
            code, out = run(s, ["plain"])
        self.assertNotEqual(code, 0)
        self.assertIn("FAIL plain", out)


class Auth(unittest.TestCase):
    def test_passes_when_missing_and_wrong_keys_get_401(self):
        with FakeServer() as s:
            code, out = run(s, ["auth"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS auth", out)

    def test_fails_when_the_server_accepts_missing_or_wrong_keys(self):
        for fault in ("auth_bypass", "wrong_key_accepted"):
            with self.subTest(fault=fault), FakeServer(faults={fault}) as s:
                code, out = run(s, ["auth"])
                self.assertNotEqual(code, 0, out)
                self.assertIn("FAIL auth", out)


class Streaming(unittest.TestCase):
    def test_passes_when_content_arrives_in_several_sse_chunks(self):
        with FakeServer() as s:
            code, out = run(s, ["stream"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS stream", out)

    def test_fails_when_stream_is_ignored_or_never_finishes(self):
        for fault in ("no_stream", "stream_no_done"):
            with self.subTest(fault=fault), FakeServer(faults={fault}) as s:
                code, out = run(s, ["stream"])
                self.assertNotEqual(code, 0, out)
                self.assertIn("FAIL stream", out)


class StopSequence(unittest.TestCase):
    def test_passes_when_output_ends_before_the_stop_string(self):
        with FakeServer() as s:
            code, out = run(s, ["stop"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS stop", out)

    def test_fails_when_the_stop_string_is_ignored(self):
        with FakeServer(faults={"ignore_stop"}) as s:
            code, out = run(s, ["stop"])
        self.assertNotEqual(code, 0)
        self.assertIn("FAIL stop", out)


class ToolCall(unittest.TestCase):
    def test_passes_on_a_well_formed_tool_call(self):
        with FakeServer() as s:
            code, out = run(s, ["tool_call"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS tool_call", out)

    def test_fails_on_missing_id_bad_arguments_or_no_call(self):
        for fault in ("tool_call_no_id", "tool_call_bad_args", "no_tool_call"):
            with self.subTest(fault=fault), FakeServer(faults={fault}) as s:
                code, out = run(s, ["tool_call"])
                self.assertNotEqual(code, 0, out)
                self.assertIn("FAIL tool_call", out)


class Overflow(unittest.TestCase):
    def test_passes_on_a_clean_error_and_the_server_still_answers(self):
        with FakeServer() as s:
            code, out = run(s, ["overflow"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS overflow", out)

    def test_fails_when_the_server_crashes_or_accepts_the_prompt(self):
        for fault in ("crash_on_overflow", "overflow_accepted", "overflow_413"):
            with self.subTest(fault=fault), FakeServer(faults={fault}) as s:
                code, out = run(s, ["overflow"], extra=["--timeout", "5"])
                self.assertNotEqual(code, 0, out)
                self.assertIn("FAIL overflow", out)


class MultiTurnToolCalls(unittest.TestCase):
    def test_passes_when_every_round_calls_the_tool_and_then_answers(self):
        with FakeServer() as s:
            code, out = run(s, ["multi_turn"], extra=["--rounds", "5"])
        self.assertEqual(code, 0, out)
        self.assertIn("PASS multi_turn: 5 rounds", out)

    def test_fails_when_the_model_gives_no_answer_after_a_tool_result(self):
        with FakeServer(faults={"no_final_answer"}) as s:
            code, out = run(s, ["multi_turn"], extra=["--rounds", "5"])
        self.assertNotEqual(code, 0)
        self.assertIn("FAIL multi_turn", out)


class DefaultRun(unittest.TestCase):
    def test_runs_every_single_turn_check_and_writes_a_transcript_each(self):
        with FakeServer() as s, tempfile.TemporaryDirectory() as d:
            outdir = os.path.join(d, "out")
            code, out = run(s, ["default"], out_dir=outdir)
            self.assertEqual(code, 0, out)
            for name in ("plain", "auth", "stream", "stop", "tool_call", "overflow"):
                self.assertIn(f"PASS {name}", out)
                self.assertTrue(os.path.exists(os.path.join(outdir, f"{name}.json")), name)
            self.assertNotIn("multi_turn", out)


class Robustness(unittest.TestCase):
    def test_a_garbled_reply_is_a_fail_line_and_later_checks_still_run(self):
        with FakeServer(faults={"garbled_reply"}) as s:
            code, out = run(s, ["plain", "stream"], extra=["--timeout", "5"])
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL plain", out)
        self.assertIn("FAIL stream", out)
        self.assertIn("0/2 checks passed", out)

    def test_a_missing_key_file_is_a_usage_error(self):
        with FakeServer() as s:
            code, out = run(s, ["plain"], key_file="/nonexistent/api-key")
        self.assertEqual(code, 2, out)


if __name__ == "__main__":
    unittest.main()
