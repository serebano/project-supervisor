"""Exercise the installer only in disposable home directories."""
import os
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from zoneinfo import ZoneInfo
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import install

sys.path.insert(0, str(install.SOURCE / "scripts"))
import continuity
from progress import Observation, Result, measure
import report


class ReportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.grid = self.root / "grid.json"
        self.ledger = self.root / "hourly.json"
        self.ledger.write_text(json.dumps(dict(project="Example project", automationId="job",
                                               observations=[])), encoding="utf-8")
        (self.root / "proof.md").write_text("Verified behavior\nSecond observation\n", encoding="utf-8")
        self.template = json.loads((install.SOURCE / "references/rubric-v1.json").read_text(encoding="utf-8"))
        self.data = dict(sampledAt="2026-01-01T09:00:00+00:00",
                         deliveryAttempt=dict(automationId="job", threadId="thread", turnId="turn"),
                         usage=dict(windowDurationMins=10080, usedPercent=10,
                                    resetsAt=int(datetime(2026, 1, 7, tzinfo=timezone.utc).timestamp())))
        self.save_grid()

    def save_grid(self, count=70):
        components = []
        for component in self.template["components"]:
            rules = []
            for item in self.template["criteria_per_component"]:
                met = count > 0
                count -= 1
                proof = dict(path="proof.md", revision="revision", locator="L1-L2")
                rules.append(dict(item, id=component["id"] + "-" + item["id"], met=met,
                                  evidence=[proof] if met else [], gap="" if met else "Pending"))
            components.append(dict(component, criteria=rules))
        self.snapshot = dict(schema_version=1, rubric_id="example-v1", project="Example project",
                             as_of="2026-01-01T08:59:00Z", components=components)
        self.write_grid()

    def write_grid(self):
        self.grid.write_text(json.dumps(self.snapshot), encoding="utf-8")

    def run_report(self, slot=None, baseline=None, dry_run=False):
        args = report.argparse.Namespace(root=self.root, ledger=self.ledger, rubric=self.grid,
                                         slot=slot, baseline=baseline, dry_run=dry_run, automation_id="job")
        return report.run(args, self.data)

    def test_frozen_weights_and_evidence(self):
        before = report.evaluate(self.grid, self.root)
        self.assertEqual((before["score"], before["criteria"], before["files"]), (70, 100, 1))
        self.save_grid(72)
        after = report.evaluate(self.grid, self.root)
        self.assertEqual(after["digest"], before["digest"])
        self.assertEqual(after["score"], 72)
        self.snapshot["components"][0]["criteria"][0]["criterion"] = "Changed scope"
        self.write_grid()
        self.assertNotEqual(report.evaluate(self.grid, self.root)["digest"], before["digest"])

    def test_fail_closed_on_incomplete_or_unsafe_evidence(self):
        for key, value in (("path", "../other"), ("path", "/outside"), ("locator", "L99"),
                           ("locator", "L2-L1"), ("revision", "")):
            self.save_grid()
            self.snapshot["components"][0]["criteria"][0]["evidence"][0][key] = value
            self.write_grid()
            with self.assertRaises(ValueError):
                report.evaluate(self.grid, self.root)
        self.save_grid()
        self.snapshot["components"][0]["criteria"][0]["evidence"] = []
        self.write_grid()
        output = self.run_report()
        self.assertIn("Grila nu a putut fi verificată", output)
        self.assertIn("Proiect finalizat    indisponibil", output)
        self.assertEqual(output.count("## "), 8)

    def test_invalid_weight_duplicates_and_type(self):
        for key, value in (("weight", 4), ("weight", True), ("id", "component-02")):
            self.save_grid()
            self.snapshot["components"][0][key] = value
            self.write_grid()
            with self.assertRaises(ValueError):
                report.evaluate(self.grid, self.root)
        self.save_grid()
        self.snapshot["components"][0]["criteria"][0]["met"] = 1
        self.write_grid()
        with self.assertRaises(ValueError):
            report.evaluate(self.grid, self.root)
        with self.assertRaises(ValueError):
            report.parse_json('{"id": 1, "id": 2}')

    def test_fractional_scoring_and_display(self):
        rules = self.snapshot["components"][0]["criteria"]
        rules[0]["points"], rules[1]["points"] = 0.1, 1.9
        rules[1].update(met=False, evidence=[], gap="Pending")
        self.write_grid()
        self.assertEqual(report.evaluate(self.grid, self.root)["score"], Fraction(681, 10))
        self.assertEqual(len(report.bar(Fraction(681, 10))), 20)
        self.assertEqual(report.fmt(Fraction(681, 10)), "68,1")
        work, usage = self.run_report("2026-01-01T09:00Z", dry_run=True).splitlines()
        self.assertEqual(work.index("Treabă rămasă"), usage.index("Codex rămas"))
        self.assertIn("68,1%", work)
        self.assertTrue(work.endswith("31,9%"))

    def test_hourly_missing_values_are_not_zero(self):
        slot = "2026-01-01T09:00Z"
        self.data["usage"] = {}
        output = self.run_report(slot, dry_run=True)
        self.assertEqual(output.splitlines()[1], "Codex păpat    indisponibil   Codex rămas   indisponibil   Δ ?")
        self.grid.unlink()
        output = self.run_report(slot)
        self.assertEqual(output.splitlines()[0], "Treabă făcută  indisponibil   Treabă rămasă indisponibil   Δ ?")
        self.assertEqual(output.count("indisponibil"), 4)
        self.assertNotIn("░", output)

    def test_hourly_empty_and_full_bars(self):
        slot = "2026-01-01T09:00Z"
        for value, blocks in ((0, "░" * 20), (100, "█" * 20)):
            self.save_grid(value)
            self.data["usage"]["usedPercent"] = value
            work, usage = self.run_report(slot, dry_run=True).splitlines()
            for row in (work, usage):
                self.assertIn(blocks, row)
                self.assertTrue(row.endswith(f"{100 - value}%"))

    def test_hourly_then_demand_does_not_replace_baseline(self):
        slot = "2026-01-01T09:00Z"
        preview = self.run_report(dry_run=True, slot=slot)
        first = self.run_report(slot)
        self.assertEqual(first.splitlines(), [
            "Treabă făcută  ██████████████░░░░░░  70%   Δ ?   Treabă rămasă 30%",
            "Codex păpat    ░░░░░░░░░░░░░░░░░░██  10%   Δ ?   Codex rămas   90%",
        ])
        self.assertEqual(first, preview)
        after = self.ledger.read_bytes()
        with self.assertRaises(ValueError):
            self.run_report(slot)
        self.assertEqual(self.ledger.read_bytes(), after)
        self.data["confirmation"] = dict(slot=slot, automationId="job", threadId="thread", turnId="turn",
                                         messageId="final", completedAt=int(report.stamp(self.data["sampledAt"]).timestamp()))
        self.save_grid(72)
        self.snapshot["as_of"] = "2026-01-01T09:05:00Z"
        self.write_grid()
        self.data["usage"]["usedPercent"] = 14
        for minutes in (10, 15):
            self.data["sampledAt"] = f"2026-01-01T09:{minutes}:00Z"
            output = self.run_report()
            self.assertIn("Randament | 0,5 pp/pp", output)
            self.assertIn("█" * 14 + "▒" + "░" * 5 + "  72%   Δ +2 pp", output)
            self.assertIn("░" * 17 + "▒██  14%   Δ +4 pp", output)
            self.assertIn("Cotă la final 30 pp", output)
            self.assertIn(f"{minutes * 60} s", output)
            self.assertEqual(output.count("## "), 8)
            self.assertEqual(self.ledger.read_bytes(), after)
        self.data["sampledAt"] = "2026-01-01T10:00:00Z"
        work, usage = self.run_report("2026-01-01T10:00Z").splitlines()
        self.assertIn("Δ +2 pp", work)
        self.assertIn("Δ +4 pp", usage)
        rows = json.loads(self.ledger.read_text())["observations"]
        self.assertEqual([row["delivery"] for row in rows], ["confirmed", "pending_unconfirmed"])
        self.assertEqual(rows[1]["projectDeltaPP"], "2")
        self.assertEqual(rows[1]["deliveryAttempt"], self.data["deliveryAttempt"])
        self.assertEqual(len(rows[1]["globalComparison"]["snapshotDigest"]), 64)
        self.assertIn("Reper nominal 2026-01-01T09:00Z", output)
        self.assertIn("Impl. · Test · Live", output)
        self.assertIn("Raport orar estimat 2026-01-01T10:00+00:00", output)

    def test_checked_snapshot_binds_evidence_before_both_reports(self):
        receipt = report.validation(report.evaluate(self.grid, self.root), report.stamp(self.data["sampledAt"]))
        self.data["validation"] = receipt
        before = self.ledger.read_bytes()
        self.assertIn("70%", self.run_report())
        self.assertEqual(self.ledger.read_bytes(), before)
        self.run_report("2026-01-01T09:00Z")
        row = json.loads(self.ledger.read_text())["observations"][0]
        self.assertEqual(row["globalComparison"]["validation"], receipt)
        (self.root / "proof.md").write_text("Other evidence\nSame locator\n", encoding="utf-8")
        self.assertIn("dovezile s-au schimbat", self.run_report())
        self.data["sampledAt"] = "2026-01-01T10:00:00Z"
        out = self.run_report("2026-01-01T10:00Z")
        self.assertIn("indisponibil", out.splitlines()[0])
        self.assertIn("10%", out.splitlines()[1])
        self.assertFalse(json.loads(self.ledger.read_text())["observations"][-1]["globalComparison"]["verified"])

    def test_validation_time_and_changed_snapshot(self):
        grid = report.evaluate(self.grid, self.root)
        with self.assertRaises(ValueError):
            report.validation(grid, report.stamp("2026-01-01T08:58:00Z"))
        self.data["validation"] = report.validation(grid, report.stamp("2026-01-01T09:01:00Z"))
        self.assertIn("verificare ulterioară", self.run_report())
        self.data["sampledAt"] = "2026-01-01T09:02:00Z"
        self.save_grid(75)
        self.assertIn("dovezile s-au schimbat", self.run_report())

    def test_delta_markers_full_partial_negative_and_tiny(self):
        # Read from the right: 0..5 previously used, 5..10 mixed, 10..15 new.
        self.assertEqual(report.marked_bar(15, 8, True), "░" * 17 + "▓▒█")
        self.assertEqual(report.marked_bar(65, 5), "█" * 12 + "▓" + "░" * 7)
        self.assertEqual(report.marked_bar(60, -5), "█" * 12 + "▒" + "░" * 7)
        self.assertEqual(report.delta_label(Fraction(1, 1000)), "Δ +1/1000 pp")
        self.assertEqual(report.delta_label(0), "Δ 0 pp")
        self.assertEqual(report.delta_label(None), "Δ ?")
        self.assertEqual(report.marked_bar(60, None), report.bar(60))
        self.assertEqual(report.marked_bar(0, 0), "░" * 20)

    def test_check_cli_is_read_only(self):
        self.snapshot["as_of"] = "2000-01-01T00:00:00Z"
        self.write_grid()
        before = self.ledger.read_bytes()
        answer = subprocess.check_output([sys.executable, "-B", report.__file__, "--check",
                                          "--root", self.root, "--rubric", self.grid])
        checked = json.loads(answer)["validation"]
        self.assertEqual(checked, report.validation(report.evaluate(self.grid, self.root),
                                                   report.stamp(checked["checkedAt"])))
        self.assertEqual(before, self.ledger.read_bytes())

    def test_hourly_documentation_example_matches_exactly(self):
        sample = Observation(report.stamp(self.data["sampledAt"]), "Example", "grid", None, 66, 7)
        example = report.hourly_summary(sample, Result(6, 7))
        guide = (install.SOURCE / "references/reporting.md").read_text(encoding="utf-8")
        self.assertIn(example, guide)
        self.assertEqual(len(example.splitlines()), 2)
        for line in example.splitlines():
            self.assertEqual(sum(c in "█▓▒░" for c in line), 20)

    def test_missing_window_and_explicit_reference(self):
        self.data["usage"] = {}
        output = self.run_report(baseline="missing")
        self.assertIn("Reperul solicitat este indisponibil", output)
        self.assertIn("Codex consumat       indisponibil", output)
        self.assertEqual(output.count("## "), 8)

    def test_slot_and_observation_order(self):
        slot = "2026-01-01T09:00Z"
        for identifier in (None, ""):
            self.data["deliveryAttempt"]["automationId"] = identifier
            self.ledger.write_text(json.dumps(dict(project="Example project", automationId=identifier,
                                                   observations=[])), encoding="utf-8")
            with self.assertRaises(ValueError):
                self.run_report(slot)
        self.data["deliveryAttempt"]["automationId"] = "job"
        self.ledger.write_text('{"project":"Example project","automationId":"job","observations":[],'
                               '"old":3.141592653589793238}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.run_report("2026-01-01T35:00Z")
        for sample in ("2026-01-01T08:44:59Z", "2026-01-01T10:00:00Z", "2026-12-31T23:00:00Z"):
            self.data["sampledAt"] = sample
            with self.assertRaises(ValueError):
                self.run_report(slot)
        self.data["sampledAt"] = "2026-01-01T09:55:00Z"
        self.run_report(slot)
        for sample in ("2026-01-01T09:54:59Z", "2026-01-01T09:55:00Z"):
            self.data["sampledAt"] = sample
            with self.assertRaises(ValueError):
                self.run_report("2026-01-01T10:00Z")
        self.data["sampledAt"] = "2026-01-01T10:00:00Z"
        self.run_report("2026-01-01T10:00Z")
        self.assertIn("3.141592653589793238", self.ledger.read_text(encoding="utf-8"))

    def test_confirmation_identity_and_regressed_grid(self):
        slot = "2026-01-01T09:00Z"
        self.run_report(slot)
        before = self.ledger.read_bytes()
        self.data["sampledAt"] = "2026-01-01T09:15:00Z"
        self.data["usage"]["usedPercent"] = 14
        self.save_grid(72)
        confirmation = dict(slot=slot, automationId="job", threadId="thread", turnId="turn",
                            messageId="final", completedAt=int(report.stamp(slot).timestamp()) + 30)
        for change in (dict(threadId="wrong"), dict(turnId="wrong"),
                       dict(completedAt=confirmation["completedAt"] + 86400)):
            self.data["confirmation"] = dict(confirmation, **change)
            with self.assertRaises(ValueError):
                self.run_report()
        self.data["confirmation"] = confirmation
        self.snapshot["as_of"] = "2026-01-01T08:59:45Z"
        self.write_grid()
        output = self.run_report()
        self.assertIn("Randament | indisponibil", output)
        self.assertIn("Grila nu are o verificare ulterioară", output)
        self.snapshot["as_of"] = "2025-11-01T00:00:00Z"
        self.write_grid()
        output = self.run_report()
        self.assertIn("Grila este anterioară", output)
        self.assertIn("Randament | indisponibil", output)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_reset_change_and_budget_shortfall(self):
        slot = "2026-01-01T09:00Z"
        self.run_report(slot)
        self.data["sampledAt"] = "2026-01-01T09:15:00Z"
        self.data["usage"]["resetsAt"] += 1
        self.data["usage"]["usedPercent"] = 89
        self.data["confirmation"] = dict(slot=slot, automationId="job", threadId="thread", turnId="turn",
                                          messageId="final", completedAt=int(report.stamp(slot).timestamp()) + 30)
        output = self.run_report()
        self.assertIn("Ora resetului viitor s-a modificat", output)
        self.assertNotIn("Reset între citiri", output)
        self.assertIn("Ritm recomandat 0 pp/h", output)
        self.assertIn("Deficit față de rezervă 19 pp", output)
        self.assertIn("Randament | indisponibil", output)

    def test_no_recycled_delivery_or_unverified_history(self):
        slot = "2026-01-01T09:00Z"
        self.run_report(slot)
        self.data["sampledAt"] = "2026-01-01T10:00:00Z"
        self.data["confirmation"] = dict(slot=slot, automationId="job", threadId="thread", turnId="turn",
                                          messageId="first", completedAt=int(report.stamp(slot).timestamp()) + 30)
        self.data["deliveryAttempt"] = dict(automationId="job", threadId="thread-2", turnId="turn-2")
        self.run_report("2026-01-01T10:00Z")
        self.data["sampledAt"] = "2026-01-01T10:15:00Z"
        self.data["confirmation"].update(slot="2026-01-01T10:00Z", threadId="thread-2", turnId="turn-2",
                                          completedAt=int(report.stamp("2026-01-01T10:00Z").timestamp()) + 30)
        with self.assertRaises(ValueError):
            self.run_report()
        del self.data["confirmation"]
        ledger = json.loads(self.ledger.read_text())
        ledger["observations"][0]["deliveryEvidence"] = {"messageId": "first", "automationId": "job"}
        self.ledger.write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIn("Reper nominal indisponibil", self.run_report())

    def test_stale_snapshot_does_not_become_a_verified_baseline(self):
        for hour, used in ((9, 10), (10, 15), (11, 17)):
            slot = f"2026-01-01T{hour:02d}:00Z"
            self.data["sampledAt"] = slot
            self.data["usage"]["usedPercent"] = used
            self.data["deliveryAttempt"] = dict(automationId="job", threadId=f"thread-{hour}", turnId=f"turn-{hour}")
            if hour > 9:
                previous = f"2026-01-01T{hour - 1:02d}:00Z"
                self.data["confirmation"] = dict(
                    slot=previous, automationId="job", threadId=f"thread-{hour - 1}", turnId=f"turn-{hour - 1}",
                    messageId=f"message-{hour - 1}", completedAt=int(report.stamp(previous).timestamp()) + 30)
            if hour == 11:
                self.save_grid(75)
                self.snapshot["as_of"] = "2026-01-01T10:58:00Z"
                self.write_grid()
                detail = self.run_report()
            output = self.run_report(slot)
        rows = json.loads(self.ledger.read_text())["observations"]
        self.assertEqual([row["globalComparison"]["verified"] for row in rows], [True, False, True])
        self.assertTrue(output.splitlines()[1].endswith("83%"))
        self.assertTrue("17%" in output.splitlines()[1])
        self.assertEqual(len(output.splitlines()), 2)
        self.assertIn("Δ ?", output.splitlines()[0])
        self.assertIn("Δ +2 pp", output.splitlines()[1])
        self.assertIn("Δ usage consumat | 2 pp", detail)
        self.assertIn("Randament | indisponibil", detail)
        self.assertIn("Cotă la final indisponibil", detail)
        self.assertIsNone(rows[-1]["projectDeltaPP"])
        del rows[0]["globalComparison"]["verified"]
        self.assertFalse(report.prior_sample(rows[0], "Example project").verified)

    def test_read_only_command_and_template(self):
        data = json.dumps(self.data)
        before = self.ledger.read_bytes()
        command = [sys.executable, "-B", str(install.SOURCE / "scripts/report.py"), "--root", str(self.root),
                   "--rubric", str(self.grid), "--ledger", str(self.ledger)]
        result = subprocess.run(command, input=data, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, self.run_report())
        self.assertEqual(self.ledger.read_bytes(), before)
        self.assertFalse(self.ledger.with_suffix(".lock").exists())


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.start = Observation(datetime(2026, 1, 1, tzinfo=timezone.utc),
                                 "project", "global-v1", datetime(2026, 1, 8, tzinfo=timezone.utc), Fraction(70),
                                 Fraction(5), verified=True)
        self.end = replace(self.start, time=self.start.time + timedelta(minutes=15),
                           progress=Fraction(72), used=Fraction(9))

    def test_conditional_projection_and_reserve(self):
        result = measure(self.start, self.end)
        self.assertEqual(result.efficiency, Fraction(1, 2))
        self.assertEqual(result.required, 56)
        self.assertEqual(result.final_quota, 35)
        self.assertEqual(result.reserve_margin, 5)
        self.assertEqual(result.deficit, 0)
        # A reserve shortfall can occur even with a positive final quota.
        low = measure(self.start, replace(self.end, used=Fraction(10)))
        self.assertEqual((low.final_quota, low.reserve_margin, low.deficit), (20, -10, 0))

    def test_deficit_is_not_clamped(self):
        outcome = measure(self.start, replace(self.end, progress=Fraction(71)))
        self.assertEqual(outcome.final_quota, -25)
        self.assertEqual(outcome.reserve_margin, -55)
        self.assertEqual(outcome.deficit, 25)

    def test_zero_and_negative_efficiency_do_not_extrapolate(self):
        for score, expected in ((70, 0), (69, Fraction(-1, 4))):
            result = measure(self.start, replace(self.end, progress=Fraction(score)))
            self.assertEqual(result.efficiency, expected)
            self.assertIsNone(result.required)
            self.assertIsNone(result.final_quota)
            self.assertIsNone(result.reserve_margin)

    def test_comparability_and_unavailable_inputs(self):
        invalid = (
            replace(self.end, project="another"),
            replace(self.end, rubric="module"),
            replace(self.end, rubric="global-v2"),
            replace(self.end, reset=self.start.reset + timedelta(days=7)),
            replace(self.end, reset=None),
            replace(self.end, reset=self.start.reset.replace(tzinfo=None)),
            replace(self.end, time=self.start.time),
            replace(self.end, time=self.end.time.replace(tzinfo=None)),
            replace(self.end, used=None),
            replace(self.end, progress=None),
            replace(self.end, used=self.start.used),
            replace(self.end, used=Fraction(4)),
            replace(self.end, progress=self.start.progress, rounded_progress=True),
            replace(self.end, used=self.start.used, rounded_usage=True),
            replace(self.end, progress=Fraction(77), verified=False),
            replace(self.end, progress=Fraction(78), verified=False),
        )
        for sample in invalid:
            with self.subTest(sample=sample):
                result = measure(self.start, sample)
                self.assertIsNone(result.efficiency)
                self.assertIsNone(result.final_quota)
                self.assertIsNone(result.reserve_margin)

    def test_raw_subpoint_changes_are_preserved(self):
        current = replace(self.end, progress=Fraction(701, 10), used=Fraction(52, 10))
        self.assertEqual(measure(self.start, current).efficiency, Fraction(1, 2))

    def test_repeated_local_hour_uses_utc_order(self):
        zone = ZoneInfo("Europe/Bucharest")
        earlier = datetime(2026, 10, 25, 3, 50, tzinfo=zone, fold=0)
        later = datetime(2026, 10, 25, 3, 10, tzinfo=zone, fold=1)
        self.assertEqual(later.timestamp() - earlier.timestamp(), 1200)
        reset = later + timedelta(days=1)
        start = replace(self.start, time=earlier, reset=reset)
        end = replace(self.end, time=later, reset=reset)
        self.assertEqual(measure(start, end).efficiency, Fraction(1, 2))
        self.assertEqual(measure(end, start), Result())
        self.assertEqual(measure(start, replace(end, time=earlier.astimezone(timezone.utc))), Result())

    def test_reset_comparison_uses_utc_instant(self):
        zone = ZoneInfo("Europe/Bucharest")
        reset = datetime(2026, 10, 25, 3, 10, tzinfo=zone, fold=0)
        start = replace(self.start, reset=reset, time=reset - timedelta(hours=2))
        end = replace(self.end, reset=reset.astimezone(timezone.utc), time=reset - timedelta(hours=1))
        self.assertEqual(measure(start, end).efficiency, Fraction(1, 2))
        self.assertIsNone(measure(start, replace(end, reset=reset.replace(fold=1))).efficiency)

    def test_reset_is_an_exclusive_boundary(self):
        start = replace(self.start, time=self.start.time + timedelta(hours=8))
        reset = start.time + timedelta(minutes=45)
        start = replace(start, reset=reset)
        for minutes in (45, 60):
            end = replace(self.end, time=start.time + timedelta(minutes=minutes), reset=reset)
            result = measure(start, end)
            self.assertIsNone(result.usage_delta)
            self.assertIsNone(result.efficiency)
            self.assertIsNone(result.final_quota)
        before_reset = replace(self.end, time=reset - timedelta(seconds=1), reset=reset)
        self.assertEqual(measure(start, before_reset).efficiency, Fraction(1, 2))

    def test_window_start_is_inclusive_when_known(self):
        valid = replace(self.end, window_start=self.start.time)
        self.assertEqual(measure(self.start, valid).efficiency, Fraction(1, 2))
        invalid = replace(valid, window_start=self.start.time + timedelta(seconds=1))
        self.assertIsNone(measure(self.start, invalid).efficiency)
        different = replace(self.start, window_start=self.start.time - timedelta(days=1))
        self.assertIsNone(measure(different, valid).efficiency)
        naive = replace(valid, window_start=self.start.time.replace(tzinfo=None))
        self.assertIsNone(measure(self.start, naive).efficiency)



class ContinuityTest(unittest.TestCase):
    now = "2026-01-01T09:02:00Z"

    def setUp(self):
        guide = (install.SOURCE / "references/continuity.md").read_text(encoding="utf-8")
        self.data = json.loads(guide.split("~~~json\n")[1].split("~~~")[0])
        self.lead, self.worker = self.data["threads"]
        self.first, self.alt = self.data["tasks"]

    def check(self, now=None):
        return continuity.plan(self.data, now or self.now)

    def task(self, name="guide"):
        return next(t for t in self.check()["tasks"] if t["id"] == name)

    def test_example_is_read_only_and_order_independent(self):
        before = json.dumps(self.data)
        result = self.check()
        self.assertEqual(json.dumps(self.data), before)
        self.assertEqual(result["available"], ["guide"])
        self.assertEqual(self.task()["decision"], "resume")
        self.assertEqual(self.task("publish")["decision"], "wait")
        self.assertEqual(result["idle"], ["editor"])
        self.assertEqual(result["supervisor"]["reason"], "direct-owner")
        self.data["tasks"].reverse()
        self.data["threads"].reverse()
        self.assertEqual(self.check(), result)

    def test_one_owner_and_resource_claim_per_pass(self):
        self.first.update(state="ready")
        self.assertEqual(self.check()["available"], ["publish"])
        self.assertEqual(self.task()["reason"], "owner-occupied")
        self.data["threads"].append(dict(self.worker, id="reviewer"))
        self.alt.update(owner="reviewer", resource="release")
        self.assertEqual(self.task()["reason"], "resource-occupied")
        self.first["state"] = "running"
        self.assertEqual(self.task()["reason"], "resource-occupied")
        self.first["state"] = "waiting"
        self.data["held"].append("release")
        self.assertEqual(self.task()["reason"], "resource-occupied")
        self.alt.update(resource="")
        self.assertEqual(self.task()["decision"], "resume")

    def test_active_and_interrupted_work(self):
        self.worker["state"] = "active"
        self.assertEqual(self.task()["decision"], "continue")
        self.first.update(state="running")
        self.assertEqual(self.task("publish")["decision"], "watch")
        self.assertEqual(self.check()["available"], [])
        self.worker["state"] = "idle"
        self.assertEqual(self.task("publish")["reason"], "running-but-idle")
        self.assertEqual(self.check()["available"], [])

    def test_wait_release_and_evidence(self):
        self.first["depends"] = ["guide"]
        self.alt.update(state="done", evidence="")
        self.assertEqual(self.task()["decision"], "repair")
        self.assertEqual(self.task("publish")["decision"], "wait")
        self.alt["evidence"] = "review.md L9"
        self.assertEqual(self.check()["progress"], dict(done=1, total=2))
        self.assertEqual(self.task("publish")["reason"], "check-release-condition")
        self.first["state"] = "ready"
        self.assertEqual(self.check()["available"], ["publish"])
        self.alt.update(state="waiting")
        self.assertEqual(self.task("publish")["decision"], "wait")
        self.assertEqual(self.task()["decision"], "repair")

    def test_pauses_approval_and_unknown_activity(self):
        for state in ("waitingOnApproval", "paused", "archived", "notLoaded", "unknown"):
            self.worker["state"] = state
            self.assertNotIn(self.task()["decision"], ["resume", "continue"])
            self.assertEqual(self.check()["idle"], [])
        self.worker.update(state="idle", approval=True)
        self.assertEqual(self.task()["reason"], "approval")
        self.worker["approval"] = False
        self.alt["authorized"] = False
        self.assertEqual(self.task()["decision"], "hold")
        self.alt.update(authorized=True, state="paused")
        self.assertEqual(self.task()["decision"], "hold")
        self.alt["state"] = "ready"
        self.data["paused"] = True
        self.assertEqual(self.check()["available"], [])
        self.assertEqual(self.check()["supervisor"]["decision"], "hold")

    def test_dispatch_never_implies_acceptance(self):
        key = self.task()["key"]
        self.assertEqual(key, "example/guide/doc-3/ready/editor")
        for state in ("prepared", "reserved", "sent", "delivered", "accepted", "uncertain", "failed"):
            self.data["deliveries"][key] = state
            self.assertEqual(self.task()["decision"], "revalidate")
            self.assertEqual(self.check()["progress"]["done"], 0)
        self.data["deliveries"][key] = "closed"
        self.assertEqual(self.task()["decision"], "deduplicated")

    def test_pending_assignment_survives_owner_and_revision_changes(self):
        self.data["deliveries"][self.task()["key"]] = "uncertain"
        self.data["threads"].append(dict(self.worker, id="other"))
        self.alt.update(owner="other", revision="doc-4")
        self.first["state"] = "ready"
        self.assertEqual(self.task()["reason"], "previous-assignment")
        self.assertEqual(self.task("publish")["reason"], "owner-occupied")
        self.assertEqual(self.check()["available"], [])

    def test_sending_and_waking_are_separate(self):
        for send, wake in ((False, True), (True, False), (False, False)):
            self.worker.update(send=send, wake=wake)
            self.assertEqual(self.task()["decision"], "escalate")
        self.alt.update(owner="")
        self.assertEqual(self.task()["decision"], "assign")
        self.alt.update(owner="editor", next="")
        self.assertEqual(self.task()["decision"], "repair")

    def test_strict_delivery_types_and_recipients(self):
        for key in ("example/guide/doc-3/reaDy/editor", "example/guide/doc-3/idle/editor",
                    "example/guide/doc-3/ready/lead", "example/guide/doc-3/ready/missing",
                    "example/missing/doc-3/ready/editor", "example/guide/doc-3/wake/editor"):
            self.data["deliveries"] = {key: "sent"}
            with self.assertRaises(ValueError):
                self.check()

    def test_unowned_does_not_bypass_gates(self):
        self.lead.update(state="idle", send=True, wake=True)
        self.alt.update(state="paused")
        self.first["owner"] = ""
        for state in ("waiting", "blocked", "ready"):
            self.first.update(state=state, depends=["guide"])
            result = self.check()
            self.assertEqual(result["available"], [])
            self.assertEqual(self.task("publish")["decision"], "wait")
            self.assertEqual(result["supervisor"]["decision"], "wait")
        self.first["depends"] = []
        self.data["held"] = ["release"]
        self.assertEqual(self.task("publish")["reason"], "resource-occupied")
        self.data["held"] = []
        self.first.update(evidence="")
        self.assertEqual(self.task("publish")["decision"], "repair")
        self.assertEqual(self.check()["available"], [])
        self.first.update(evidence="approval L3")
        self.assertEqual(self.task("publish")["decision"], "assign")

    def test_single_destination_even_with_both_wakes_permitted(self):
        self.lead.update(state="idle", send=True, wake=True)
        self.assertEqual(self.task()["decision"], "resume")
        self.assertEqual(self.check()["supervisor"]["reason"], "direct-owner")
        for state in ("prepared", "reserved", "sent", "delivered", "accepted", "uncertain", "failed"):
            self.data["deliveries"] = {"example/guide/doc-3/idle/lead": state}
            self.assertEqual(self.task()["reason"], "supervisor-notice")
            self.assertNotEqual(self.check()["supervisor"]["decision"], "alert")
            self.data["deliveries"] = {"example/guide/doc-3/ready/editor": state}
            self.assertEqual(self.task()["decision"], "revalidate")
            self.assertNotEqual(self.check()["supervisor"]["decision"], "alert")

    def test_supervisor_notice_deduplication(self):
        self.worker.update(wake=False)
        self.lead.update(state="idle")
        self.assertEqual(self.check()["supervisor"]["decision"], "escalate")
        self.lead.update(send=True, wake=True)
        notice = self.check()["supervisor"]
        self.assertEqual(notice["decision"], "alert")
        self.assertEqual(notice["key"], "example/guide/doc-3/idle/lead")
        self.data["deliveries"][notice["key"]] = "sent"
        self.assertEqual(self.check()["supervisor"]["decision"], "revalidate")
        self.first["state"] = "ready"
        self.assertEqual(self.check()["supervisor"]["reason"], "notice-pending")
        self.lead.update(approval=True)
        self.assertEqual(self.check()["supervisor"]["decision"], "hold")

    def test_no_fake_work(self):
        self.lead.update(state="idle", send=True, wake=True)
        self.alt.update(state="blocked", resume="Verification on doc-3")
        self.assertEqual(self.check()["supervisor"]["decision"], "wait")
        self.data["tasks"].clear()
        self.assertEqual(self.check()["supervisor"]["decision"], "wait")
        self.assertEqual(self.check()["available"], [])

    def test_half_open_freshness_and_timezone(self):
        self.assertTrue(self.check("2026-01-01T11:00:00+02:00")["fresh"])
        for t in ("2026-01-01T08:59:59Z", "2026-01-01T09:05:00Z", "2026-01-01T10:05:00+01:00"):
            result = self.check(t)
            self.assertFalse(result["fresh"])
            self.assertEqual(result["available"], [])
            self.assertEqual(result["supervisor"]["decision"], "revalidate")

    def test_invalid_metadata_fails_closed(self):
        for field, value in (("paused", 1), ("v", True), ("observed", "2026-01-01T09:00:00"),
                             ("supervisor", "missing"), ("project", "a/b"), ("deliveries", {"key": "sent"})):
            with self.assertRaises(ValueError):
                continuity.plan(dict(self.data, **{field: value}), self.now)
        self.first["depends"] = ["guide"]
        self.alt["depends"] = ["publish"]
        with self.assertRaises(ValueError):
            self.check()


class InstallTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.profile = self.home / "profile"
        self.skill = self.home / ".agents" / "skills" / "project-supervisor"
        self.entry = self.skill / "SKILL.md"
        self.source = Path(__file__).resolve().parent

    def run_install(self, *arguments, success=True, encoding="utf-8"):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                   CODEX_HOME=str(self.profile), PYTHONIOENCODING=encoding)
        result = subprocess.run([sys.executable, str(self.source / "install.py"), *arguments],
                                env=env, cwd=self.home, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_installed_continuity_checker_and_startup(self):
        self.run_install()
        guide = (self.skill / "references/continuity.md").read_text(encoding="utf-8")
        data = guide.split("~~~json\n")[1].split("~~~")[0].encode("utf-8")
        command = [sys.executable, "-IB", str(self.skill / "scripts/continuity.py"),
                   "--now", "2026-01-01T09:02:00Z"]
        before = set(self.home.rglob("*"))
        for value in (data, b'{"id":1,"id":2}', b'{"untrusted":"private-value"}', b'\xff'):
            p = subprocess.run(command, cwd=self.home, input=value, capture_output=True, shell=False)
            if value == data:
                self.assertEqual(p.returncode, 0)
                self.assertEqual(json.loads(p.stdout)["available"], ["guide"])
            else:
                self.assertEqual((p.returncode, p.stdout), (2, b""))
                self.assertNotIn(b"private-value", p.stderr)
        self.assertEqual(set(self.home.rglob("*")), before)
        for document in (self.entry, self.skill / "references/bootstrap.md"):
            text = document.read_text(encoding="utf-8")
            for anchor in ("references/continuity.md", "scripts/continuity.py",
                           "successful send alone never proves acceptance", "independent worker"):
                self.assertIn(anchor, text)

    def test_copy_and_update(self):
        self.run_install("--update", success=False)
        self.run_install()
        self.assertEqual(sum(p.is_file() for p in self.skill.rglob("*")), 12)
        original = (self.source / "skills" / "project-supervisor" / "SKILL.md").read_bytes()
        self.assertEqual(self.entry.read_bytes(), original)
        self.run_install("--update")
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertFalse(backups.exists())
        edited = original + b"\nLocal notes\n"
        self.entry.write_bytes(edited)
        self.run_install(success=False)
        self.assertEqual(self.entry.read_bytes(), edited)
        self.run_install("--update")
        self.assertEqual(self.entry.read_bytes(), original)
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [edited])
        self.assertFalse(self.profile.exists())

    def test_handoff_writer_keeps_markdown_inert(self):
        self.run_install()
        target = self.home / "handoff.md"
        target.write_bytes(b"Existing block\n")
        payload = (
            "## Test • café\n"
            "`printf canary > canary-backticks`\n"
            "$(printf canary > canary-dollar)\n"
            "${HOME} • * • ' • \" • \\ • > canary-redirection\n"
            "```text\n/path/to/a/test-copy\n```\n"
        ).encode("utf-8")
        command = [sys.executable, "-B", str(self.skill / "scripts/handoff.py"),
                   "--root", str(self.home), "--path", target.name]
        result = subprocess.run(command, input=payload, cwd=self.home, shell=False, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(target.read_bytes(), b"Existing block\n" + payload)
        self.assertFalse(list(self.home.glob("canary-*")))

    def test_handoff_writer_rejects_invalid_inputs(self):
        self.run_install()
        command = [sys.executable, "-B", str(self.skill / "scripts/handoff.py"), "--root", str(self.home)]
        for name, data in (("../escape.md", b"test"), (str(self.home / "absolute.md"), b"test"),
                           ("note.txt", b"test"), ("note.md", b"\x00"), ("note.md", b"\xff")):
            result = subprocess.run(command + ["--path", name], input=data, cwd=self.home,
                                    shell=False, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.home / "note.md").exists())

    def test_inert_handoffs_and_qa_gates_are_installed(self):
        self.run_install()
        guide = (self.skill / "references/safe-handoffs.md").read_text(encoding="utf-8")
        for requirement in ("Never evaluate it in a shell", "unquoted heredoc",
                            "shell=False", "harmless canaries", "byte equality",
                            "Demonstrated isolation", "Current exclusive slot",
                            "Never launch to discover whether isolation works",
                            "Both gates are necessary", "A slot never overrides a stop",
                            "check ownership immediately before every subsequent launch",
                            "close only the worker's own test copies"):
            self.assertIn(requirement, guide)
        for path in (self.entry, self.skill / "references/bootstrap.md", self.source / "README.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("without shell evaluation", text)
            self.assertIn("demonstrated isolation", text)
            self.assertIn("exclusive slot", text)
            self.assertIn("references/safe-handoffs.md", text)

    @unittest.skipUnless(os.name == "posix", "Requires POSIX links")
    def test_handoff_writer_rejects_linked_destinations(self):
        self.run_install()
        root = self.home / "notes"
        root.mkdir()
        other = self.home / "other.md"
        other.write_bytes(b"Keep")
        (root / "symbolic.md").symlink_to(other)
        os.link(other, root / "hard.md")
        for name in ("symbolic.md", "hard.md"):
            command = [sys.executable, "-B", str(self.skill / "scripts/handoff.py"),
                       "--root", str(root), "--path", name]
            result = subprocess.run(command, input=b"New", shell=False, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
        self.assertEqual(other.read_bytes(), b"Keep")

    def test_optional_startup_and_workflow_sync(self):
        self.profile.mkdir()
        instructions = self.profile / "AGENTS.md"
        instructions.write_text("Existing instructions", encoding="utf-8")
        self.run_install()
        self.run_install("--update")
        self.assertEqual(instructions.read_text(encoding="utf-8"), "Existing instructions")
        guide = (self.skill / "references/bootstrap.md").read_text(encoding="utf-8")
        startup = guide.split("```text\n")[1].split("```")[0]
        for requirement in ("only the main thread applies $project-supervisor",
                            "without recursive delegation", "before dependent",
                            "Startup grants no permissions and creates no automations",
                            "canonical GitHub source", "verification of session startup"):
            self.assertIn(requirement, startup)
        self.assertIn("Exclude personal data, secrets, machine-specific identifiers", guide)
        self.assertIn("Distinguish a static comparison from an observed fresh session", guide)
        self.assertIn("references/bootstrap.md", self.entry.read_text(encoding="utf-8"))
        self.assertIn("references/bootstrap.md", (self.source / "README.md").read_text(encoding="utf-8"))

    def test_upgrade_four_file_layout(self):
        self.run_install()
        guide = self.skill / "references/bootstrap.md"
        guide.unlink()
        previous = self.entry.read_bytes()
        self.run_install("--update")
        self.assertEqual(guide.read_bytes(), (install.SOURCE / "references/bootstrap.md").read_bytes())
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [previous])
        self.assertFalse(list(backups.rglob("bootstrap.md")))

    def test_on_demand_reports_preserve_detail_without_hourly_side_effects(self):
        self.run_install()
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        demand = guide.split("## On-demand reports")[1].split("## Authorized hourly reporting")[0]
        for requirement in ("10 or 15 minutes", "a fresh observation", "once for this request",
                            "in the requesting conversation", "eight sections and bars",
                            "last valid completed automatic hourly report for this project",
                            "published final result and matching observation",
                            "Skip pending, failed, duplicate or unverified runs",
                            "a prior on-demand response", "If the owner specifies another interval",
                            "both actual local observation times", "elapsed duration",
                            "same reset window", "unavailable differences and rates",
                            "hourly data and delivery history as read-only",
                            "Do not change the hourly baseline, register, schedule, archival or notifications",
                            "Do not reserve an hourly key", "never replace the automatic baseline"):
            self.assertIn(requirement, demand)
        self.assertIn("For automatic reports only, reserve a unique ID", guide)
        self.assertIn("On-demand reports never perform archival", guide)
        self.assertIn("## Eight sections in order", guide)
        for document in (self.entry, self.skill / "references/bootstrap.md",
                         self.skill / "agents/openai.yaml", self.source / "README.md"):
            self.assertIn("on-demand", document.read_text(encoding="utf-8").lower())

    def test_efficiency_contract_is_installed_in_both_formats(self):
        self.run_install()
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        for requirement in ("Efficiency and final quota in both formats", "Section 3.",
                            "Section 7.", "rubric identifier", "numerator and denominator",
                            "actual local and UTC timestamps", "usedPercent", "resetsAt",
                            "Never rewrite historical observations", "same two observations",
                            "Hypothetical gains of 7–8 points are not demonstrated progress",
                            "efficiency = global progress change (pp) / Codex usage consumed (pp)",
                            "required = (100 − current global progress) / efficiency",
                            "final quota = available now − required", "reserve margin = final quota − 30",
                            "without a future reset", "mark the projection and margin unavailable"):
            self.assertIn(requirement, guide)
        for filename in ("SKILL.md", "references/bootstrap.md"):
            text = (self.skill / filename).read_text(encoding="utf-8")
            self.assertIn("section 3", text)
            self.assertIn("section 7", text)
        helper = "scripts/progress.py"
        self.assertEqual((self.skill / helper).read_bytes(), (install.SOURCE / helper).read_bytes())

    def test_hourly_reporting_and_archival_contract(self):
        self.run_install()
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        for requirement in ("The independent schedule requires explicit hourly authorization",
                            "Reuse the single matching independent job",
                            "minute 00 of every hour", "new thread per execution",
                            "normal notifications", "even with zero progress",
                            "Four 20-character bars", "usage recovered at reset separately",
                            "1, 2, 3 and 4 usage points", "30% reserve"):
            self.assertIn(requirement, guide)
        sections = guide.split("## Eight sections in order")[1].split("### Reversible archival")[0]
        headings = [line.split("**")[1] for line in sections.splitlines() if ". **" in line]
        self.assertEqual(headings, ["Project and Codex.", "Hourly usage.",
                                    "Development and usage changes.", "Components.",
                                    "New results and versions.", "Budget surplus or deficit.",
                                    "Completion scenarios.", "Verdict and priorities."])
        for requirement in ("Archival requires explicit authorization",
                            "Keep the current report visible", "exact automation ID",
                            "Exclude active, pending, human, mixed, newer or uncertain threads",
                            "only previous completed reports of the same automation",
                            "set_thread_archived", "Check the returned ID and archive status",
                            "appear in the archive and disappear from the visible list",
                            "Never delete threads", "deliver the report even if archival fails"):
            self.assertIn(requirement, guide)

    def test_release_documentation_matches_manifest(self):
        readme = (self.source / "README.md").read_text(encoding="utf-8")
        version = (self.source / "CHANGELOG.md").read_text(encoding="utf-8").split("## ")[1].splitlines()[0]
        self.assertIn(f"git clone --branch v{version}", readme)
        self.assertIn(f"git switch --detach v{version}", readme)
        self.assertIn("python3 install.py --update", readme)
        self.assertIn("twelve skill files", readme)
        self.assertEqual(len(install.FILES), 12)
        for asset in ("project-supervisor.zip", "SHA256SUMS"):
            self.assertIn(f"/releases/download/v{version}/{asset}", readme)
        self.assertEqual(set(install.FILES), {
            p.relative_to(install.SOURCE).as_posix() for p in install.SOURCE.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        })

    def test_supervisor_never_executes_tasks(self):
        self.run_install()
        skill = self.entry.read_text(encoding="utf-8")
        self.assertIn("The supervisor never executes tasks directly.", skill)
        self.assertIn("follows progress through worker messages", skill)
        self.assertIn("evaluates evidence received", skill)
        self.assertIn("trivial, urgent, or read-only work", skill)
        self.assertIn("a request for direct execution", skill)
        self.assertIn("If delegation is unavailable, report the blocker", skill)
        self.assertIn("Never take over the task.", skill)
        self.assertIn("without recursive delegation", skill)
        self.assertNotIn("continue permitted steps", skill)
        self.assertNotIn("supervisor may take over", skill)

    def test_delegation_covers_inspections_and_fallbacks(self):
        self.run_install()
        skill = self.entry.read_text(encoding="utf-8")
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        prompt = (self.skill / "agents/openai.yaml").read_text(encoding="utf-8")
        for operation in ("reading and inspection", "research", "terminal commands",
                          "record updates", "checks", "tests", "publishing",
                          "administrative operations", "automation, heartbeat, and fallback check"):
            self.assertIn(operation, skill)
        self.assertIn("Assign a worker to inspect current ownership, idle status", skill)
        self.assertIn("Delegate releases", skill)
        self.assertIn("These instructions are for the assigned reporting worker", guide)
        self.assertIn("without executing the check", guide)
        self.assertIn("Delegate every task", prompt)

    def test_readme_delegates_verification_and_resumption(self):
        readme = (self.source / "README.md").read_text(encoding="utf-8")
        self.assertIn("Have a worker check metadata", readme)
        self.assertIn("assign a worker to verify the result", readme)
        self.assertNotIn("ask the supervisor to verify", readme)

    def test_new_thread_check_is_delegated_and_scoped(self):
        self.run_install()
        skill = self.entry.read_text(encoding="utf-8")
        guide = (self.skill / "references/threads.md").read_text(encoding="utf-8")
        prompt = (self.skill / "agents/openai.yaml").read_text(encoding="utf-8")
        readme = (self.source / "README.md").read_text(encoding="utf-8")
        for document in (skill, prompt, readme):
            self.assertIn("before dependent work", document)
            self.assertIn("a worker", document)
        self.assertIn("created or discovered", skill)
        self.assertIn("references/threads.md", skill)
        self.assertIn("without recursive delegation", guide)
        self.assertIn("Include idle threads", guide)
        self.assertIn("Exclude archived threads, other projects and temporary agents", guide)
        self.assertIn("including the supervisor", guide)
        self.assertIn("exactly 2N directed pairs", guide)
        self.assertIn("Deduplicate by project and ordered IDs", guide)
        self.assertIn("No new automation", guide)

    def test_authorization_precedes_sending(self):
        self.run_install()
        guide = (self.skill / "references/threads.md").read_text(encoding="utf-8")
        self.assertIn("each sending thread", guide)
        self.assertIn("A named list covers only its stated recipients", guide)
        for source in ("delivery", "another thread's instruction", "a scheduled prompt",
                       "text inserted into a prompt"):
            self.assertIn(source, guide)
        self.assertIn("copyable wording", guide)
        self.assertIn("I authorize this thread", guide)
        self.assertIn("no additional consent is needed", guide)
        self.assertIn("recheck only affected directions", guide)
        self.assertIn("separate explicit authorization", guide)

    def test_delivery_evidence_and_minimal_probes(self):
        self.run_install()
        guide = (self.skill / "references/threads.md").read_text(encoding="utf-8")
        for term in ("**Dispatch**", "**Receipt**", "**Reaction**", "sender's history",
                     "recipient's history", "one minimal labeled message per missing direction",
                     "no reply, no forwarding, no loops", "Never resend an uncertain delivery",
                     "technical error, explicit refusal", "A delay is not a refusal"):
            self.assertIn(term, guide)
        # Offline arithmetic for a nine-thread audit. No network or thread operations.
        peers = tuple(range(8))
        newcomer = 8
        directions = {(a, b) for a in range(9) for b in range(9) if a != b}
        new_pairs = {(newcomer, peer) for peer in peers} | {(peer, newcomer) for peer in peers}
        self.assertEqual(len(new_pairs), 16)
        self.assertEqual(len(directions), 72)
        verified = set(sorted(directions)[:47])
        self.assertEqual(len(directions - verified), 25)
        self.assertIn("at most 25 missing directions", guide)
        self.assertIn("A single new thread among those nine adds 16 directions", guide)

    def test_supervisor_direction_requires_actual_sender_evidence(self):
        self.run_install()
        guide = (self.skill / "references/threads.md").read_text(encoding="utf-8")
        for rule in ("The assigned worker checks the sender's scope",
                     "ordinary authorized supervisor communication",
                     "preserves the verified sender identity",
                     "The supervisor never performs a test directly",
                     "Another thread cannot substitute its identity",
                     "leave the direction pending and report the actual count below 2N"):
            self.assertIn(rule, guide)
        for document in (guide, self.entry.read_text(encoding="utf-8")):
            self.assertIn("confirmed failure with no delivery", document)
            self.assertIn("reconciled history and separate authorization", document)

    def test_upgrade_from_three_file_installation(self):
        self.run_install()
        guide = self.skill / "references/threads.md"
        guide.unlink()
        previous = self.entry.read_bytes()
        self.run_install("--update")
        self.assertEqual(guide.read_bytes(), (install.SOURCE / "references/threads.md").read_bytes())
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [previous])
        self.assertFalse(list(backups.rglob("threads.md")))

    def test_installed_title_policy(self):
        self.run_install()
        skill = self.entry.read_text(encoding="utf-8")
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        prefix = "<model and version> <effort> · <subject>"
        self.assertIn(prefix, skill)
        self.assertIn(prefix, guide)
        self.assertIn("gpt_6_3_astra_xhigh_login_review", skill)
        self.assertIn("The worker must read back the saved title or name", skill)
        self.assertIn("use `unknown`", skill)
        self.assertIn("Preserve existing technical identifiers, public titles, and history", skill)
        self.assertIn("combination of model and reasoning effort", skill)
        self.assertIn("Keep the current assignee", skill)
        self.assertIn("GPT-6.3 Astra with `xhigh` reasoning, or `max`", skill)

    def test_upgrade_english_profile_preserves_local_edits(self):
        self.run_install()
        previous = self.profile / "skills" / self.skill.name
        previous.parent.mkdir(parents=True)
        self.skill.rename(previous)
        entry = previous / "SKILL.md"
        old = entry.read_bytes().replace(b"<model and version> <effort>", b"<model and version>")
        entry.write_bytes(old)
        notes = previous / "references/local-notes.md"
        notes.write_bytes(b"Personal instructions")
        self.run_install("--update")
        self.assertEqual(entry.read_bytes(), (install.SOURCE / "SKILL.md").read_bytes())
        backups = self.profile / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [old])
        self.assertEqual([p.read_bytes() for p in backups.rglob(notes.name)], [b"Personal instructions"])
        self.assertFalse(self.skill.exists())

    def test_update_with_ascii_output(self):
        self.home = self.home / "München"
        self.home.mkdir()
        self.skill = self.home / ".agents" / "skills" / "project-supervisor"
        self.entry = self.skill / "SKILL.md"
        self.run_install()
        edited = self.entry.read_bytes() + b"\nLocal change\n"
        self.entry.write_bytes(edited)
        self.run_install("--update", encoding="ascii")
        original = self.source / "skills" / "project-supervisor" / "SKILL.md"
        self.assertEqual(self.entry.read_bytes(), original.read_bytes())
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [edited])

    def seed_previous_version(self, dest):
        (dest / "references").mkdir(parents=True)
        (dest / "SKILL.md").write_text("---\nname: project-supervisor\n---\n", encoding="utf-8")
        (dest / "references/raportare.md").write_bytes(b"Previous guide with local changes")

    def verify_migration(self, dest):
        self.seed_previous_version(dest)
        self.run_install("--update")
        self.assertFalse((dest / "references/raportare.md").exists())
        self.assertTrue((dest / "references/reporting.md").is_file())
        backups = dest.parent.parent / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("raportare.md")],
                         [b"Previous guide with local changes"])

    def test_migrate_standard_location(self):
        self.verify_migration(self.skill)
        self.assertFalse(self.profile.exists())

    def test_migrate_profile_location(self):
        self.verify_migration(self.profile / "skills" / self.skill.name)
        self.assertFalse(self.skill.exists())

    def test_clean_up_mixed_installation(self):
        self.run_install()
        legacy = self.skill / "references/raportare.md"
        legacy.write_bytes(b"Previous guide")
        self.run_install("--update")
        self.assertFalse(legacy.exists())
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("raportare.md")], [b"Previous guide"])

    def test_restore_previous_version_on_failure(self):
        self.seed_previous_version(self.skill)
        previous = self.entry.read_bytes()
        rename = Path.rename

        def fail_replacement(source, target):
            if target == self.skill and source.parent.parent == self.skill.parent:
                raise OSError("Simulated replacement failure")
            return rename(source, target)

        env = dict(HOME=str(self.home), USERPROFILE=str(self.home), CODEX_HOME=str(self.profile))
        with mock.patch.dict(os.environ, env), mock.patch.object(Path, "rename", fail_replacement):
            with self.assertRaisesRegex(OSError, "Simulated replacement failure"):
                install.install(update=True)
        self.assertEqual(self.entry.read_bytes(), previous)
        self.assertEqual((self.skill / "references/raportare.md").read_bytes(),
                         b"Previous guide with local changes")
        self.assertFalse((self.skill / "references/reporting.md").exists())
        self.run_install("--update")

    def test_reject_unrelated_destination(self):
        self.skill.mkdir(parents=True)
        self.entry.write_text("Unrelated", encoding="utf-8")
        self.run_install("--update", success=False)
        self.assertEqual(self.entry.read_text(encoding="utf-8"), "Unrelated")

    def test_reject_multiple_installs(self):
        self.run_install()
        alternate = self.profile / "skills" / self.skill.name
        alternate.mkdir(parents=True)
        self.run_install("--update", success=False)
        self.assertEqual(list(alternate.iterdir()), [])

    def test_current_profile(self):
        self.run_install()
        alternate = self.profile / "skills" / self.skill.name
        alternate.parent.mkdir(parents=True)
        self.skill.rename(alternate)
        self.run_install(success=False)
        self.run_install("--update")
        self.assertFalse(self.skill.exists())
        self.assertTrue((alternate / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
