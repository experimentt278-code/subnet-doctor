"""Tests for the data model and the three checks.

The fixtures are real snapshots recorded on 29 Dec 2026 from the keyless
Metagraphed API for netuids 64, 1, 18 and 9999, plus the hyperparameters,
cost-to-participate and weight-similarity payloads for the same subnets. Every test
here runs offline.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subnet_doctor.checks import Context, all_checks, get
from subnet_doctor.checks.concentration import run as run_concentration
from subnet_doctor.doctor import diagnose
from subnet_doctor.model import NoSnapshot
from subnet_doctor.sources import FileSource

FIXTURES = Path(__file__).resolve().parent / "fixtures"
NETUIDS = (64, 1, 18)


def source() -> FileSource:
    return FileSource(str(FIXTURES))


class SnapshotArithmetic(unittest.TestCase):
    def test_incentive_and_dividends_sum_to_one(self):
        """The documented normalisation has to reproduce on the recorded snapshots."""
        for netuid in NETUIDS:
            snapshot = source().metagraph(netuid)
            self.assertAlmostEqual(snapshot.incentive_total(), 1.0, delta=0.01, msg=f"netuid {netuid} incentive")
            self.assertAlmostEqual(snapshot.dividends_total(), 1.0, delta=0.01, msg=f"netuid {netuid} dividends")

    def test_snapshot_carries_block_and_capture_time(self):
        snapshot = source().metagraph(64)
        self.assertEqual(snapshot.neuron_count, 256)
        self.assertIsNotNone(snapshot.block_number)
        self.assertTrue(snapshot.captured_at)


class NoPermitPartition(unittest.TestCase):
    """The regression this project exists to keep: never partition on validator_permit.

    On netuid 1 most incentive sits on permit-holders and on netuid 18 none of it
    does, so a permit-based split of "miners" and "validators" produces a
    confidently wrong concentration figure.
    """

    def test_incentive_sits_on_permit_holders_on_netuid_1(self):
        snapshot = source().metagraph(1)
        total = snapshot.incentive_total()
        on_permit = sum(n.incentive for n in snapshot.with_permit())
        self.assertGreater(on_permit / total, 0.5)

    def test_permit_partition_would_be_wrong_on_netuid_64(self):
        snapshot = source().metagraph(64)
        earning = snapshot.earning()
        permit = [n for n in snapshot.with_permit() if n.incentive > 0]
        # Some earning neurons do not hold a permit, so "earning == permit holders" is false.
        self.assertNotEqual(len(earning), len(permit))
        self.assertGreater(len(earning), len(permit))

    def test_concentration_counts_every_earning_neuron(self):
        for netuid in NETUIDS:
            snapshot = source().metagraph(netuid)
            context = Context(snapshot=snapshot)
            findings = run_concentration(context)
            self.assertEqual(len(findings), 1)
            evidence = findings[0].evidence
            if "earning_neurons" in evidence:
                self.assertEqual(evidence["earning_neurons"], len(snapshot.earning()))
                self.assertGreaterEqual(evidence["earning_neurons"], len([n for n in snapshot.with_permit() if n.incentive > 0]))


class ChecksOnRealData(unittest.TestCase):
    def test_every_check_runs_on_a_fixture(self):
        for netuid in NETUIDS:
            report = diagnose(source(), netuid)
            ran = {finding.check for finding in report.findings}
            self.assertEqual(ran, {check.id for check in all_checks()}, msg=f"netuid {netuid}")

    def test_weight_copying_flags_a_lockstep_subnet(self):
        report = diagnose(source(), 64)
        finding = next(f for f in report.findings if f.check == "weight-copying")
        self.assertEqual(finding.severity, "high")
        self.assertEqual(finding.evidence["near_identical_pairs"], finding.evidence["pair_count"])

    def test_weight_copying_is_not_high_on_a_diverse_subnet(self):
        report = diagnose(source(), 18)
        finding = next(f for f in report.findings if f.check == "weight-copying")
        self.assertNotEqual(finding.severity, "high")
        self.assertLess(finding.evidence["near_identical_share"], 0.5)

    def test_registration_economics_uses_cost_surface(self):
        report = diagnose(source(), 64)
        finding = next(f for f in report.findings if f.check == "registration-economics")
        self.assertEqual(finding.severity, "low")
        self.assertAlmostEqual(finding.evidence["zero_emission_pct"], 0.938, places=3)
        self.assertIn("93.8%", finding.headline)
        self.assertIn("relative to 40 subnets", finding.detail)

    def test_severity_is_relative_to_the_recorded_sample(self):
        from subnet_doctor.calibration import COPY_SHARE, ZERO_EMISSION, band

        self.assertEqual(band(1.0, COPY_SHARE), "high")
        self.assertEqual(band(0.5, COPY_SHARE), "low")
        self.assertEqual(band(0.93, ZERO_EMISSION), "low")
        self.assertEqual(band(0.999, ZERO_EMISSION), "high")

    def test_profile_separates_subnets(self):
        profiles = {netuid: diagnose(source(), netuid).profile_text() for netuid in NETUIDS}
        self.assertGreater(len(set(profiles.values())), 1, profiles)

    def test_checks_degrade_when_enrichment_is_missing(self):
        """No cost, no similarity: the checks say so instead of inventing numbers."""
        report = diagnose(source(), 64, enrich=False)
        by_check = {f.check: f for f in report.findings}
        self.assertEqual(by_check["registration-economics"].severity, "info")
        self.assertEqual(by_check["weight-copying"].severity, "info")
        self.assertIn("did not run", by_check["weight-copying"].headline)


class ErrorSentences(unittest.TestCase):
    def test_unknown_netuid_is_a_sentence_not_a_traceback(self):
        with self.assertRaises(NoSnapshot) as caught:
            source().metagraph(9999)
        self.assertEqual(
            caught.exception.sentence,
            "no snapshot for netuid 9999; it may not exist or may be new",
        )

    def test_empty_neurons_are_treated_as_no_snapshot(self):
        """The upstream API answers 200 with an empty list for a netuid that does not exist."""
        with self.assertRaises(NoSnapshot):
            source().metagraph(9999)


if __name__ == "__main__":
    unittest.main()
