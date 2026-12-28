"""Exercise the installer only in disposable home directories."""
import os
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
from progress import Observation, Result, measure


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

    def test_copy_and_update(self):
        self.run_install("--update", success=False)
        self.run_install()
        self.assertEqual(sum(p.is_file() for p in self.skill.rglob("*")), 6)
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

    def test_on_demand_reports_share_format_without_hourly_side_effects(self):
        self.run_install()
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        demand = guide.split("## On-demand reports")[1].split("## Authorized hourly reporting")[0]
        for requirement in ("10 or 15 minutes", "a fresh observation", "once for this request",
                            "in the requesting conversation", "same eight sections and bars",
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
        self.assertIn("six skill files", readme)
        self.assertEqual(len(install.FILES), 6)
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
