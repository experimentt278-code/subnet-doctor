"""Tests for the command line: exit codes, the JSON contract, and the sentences."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subnet_doctor.cli import EXIT_CLEAN, EXIT_ERROR, EXIT_FINDINGS, main
from subnet_doctor.model import SCHEMA_VERSION

FIXTURES = str(Path(__file__).resolve().parent / "fixtures")


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ExitCodes(unittest.TestCase):
    def test_below_threshold_exits_zero(self):
        """Weight copying on netuid 18 is low, so a run at --fail-on high is clean."""
        code, out, _ = run_cli(
            "--netuid", "18", "--source", "file", "--file", FIXTURES,
            "--checks", "weight-copying", "--fail-on", "high",
        )
        self.assertEqual(code, EXIT_CLEAN, out)

    def test_threshold_is_compared_against_the_worst_finding(self):
        """64 is high on weight copying, so a --fail-on high run must fail."""
        code, _, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--fail-on", "high")
        self.assertEqual(code, EXIT_FINDINGS)

    def test_a_clean_profile_passes_the_gate(self):
        """18 is low or info on all three checks, so --fail-on medium passes."""
        code, _, _ = run_cli("--netuid", "18", "--source", "file", "--file", FIXTURES, "--fail-on", "medium")
        self.assertEqual(code, EXIT_CLEAN)

    def test_high_finding_exits_one(self):
        code, _, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES)
        self.assertEqual(code, EXIT_FINDINGS)

    def test_fail_on_none_never_fails_the_build(self):
        code, _, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--fail-on", "none")
        self.assertEqual(code, EXIT_CLEAN)

    def test_unknown_netuid_exits_two_with_a_sentence(self):
        code, out, err = run_cli("--netuid", "9999", "--source", "file", "--file", FIXTURES)
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("no snapshot for netuid 9999", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(out, "")

    def test_missing_netuid_explains_itself(self):
        code, _, err = run_cli("--source", "file", "--file", FIXTURES)
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("--netuid is required", err)

    def test_unknown_check_id_exits_two(self):
        code, _, err = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--checks", "nope")
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("unknown check", err)


class JsonContract(unittest.TestCase):
    def test_json_has_the_documented_shape(self):
        code, out, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--json")
        payload = json.loads(out)
        self.assertEqual(code, EXIT_FINDINGS)
        self.assertEqual(payload["schema_version"], SCHEMA_VERSION)
        self.assertEqual(payload["tool"]["name"], "subnet-doctor")
        self.assertEqual(payload["subnet"]["netuid"], 64)
        self.assertIn(payload["summary"]["highest_severity"], {"info", "low", "medium", "high"})
        self.assertIn("profile", payload["summary"])
        self.assertIn("profile_text", payload["summary"])
        self.assertTrue(payload["findings"])
        for finding in payload["findings"]:
            self.assertIn("check", finding)
            self.assertIn("severity", finding)
            self.assertIn("headline", finding)

    def test_json_is_stable_between_runs(self):
        _, first, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--json")
        _, second, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES, "--json")
        a, b = json.loads(first), json.loads(second)
        a.pop("generated_at"), b.pop("generated_at")
        self.assertEqual(a, b)


class TextOutput(unittest.TestCase):
    def test_text_leads_with_the_sentence(self):
        _, out, _ = run_cli("--netuid", "64", "--source", "file", "--file", FIXTURES)
        self.assertIn("netuid 64", out)
        self.assertIn("HIGH", out)
        self.assertIn("evidence:", out)

    def test_list_checks_prints_all_three(self):
        code, out, _ = run_cli("--list-checks")
        self.assertEqual(code, EXIT_CLEAN)
        for check_id in ("emission-concentration", "weight-copying", "registration-economics"):
            self.assertIn(check_id, out)


if __name__ == "__main__":
    unittest.main()
