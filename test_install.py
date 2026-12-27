"""Exercise the installer only in disposable home directories."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import install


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
        self.assertEqual(sum(p.is_file() for p in self.skill.rglob("*")), 3)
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

    def test_installed_title_policy(self):
        self.run_install()
        skill = self.entry.read_text(encoding="utf-8")
        guide = (self.skill / "references/reporting.md").read_text(encoding="utf-8")
        prefix = "<model and version> <effort> · <subject>"
        self.assertIn(prefix, skill)
        self.assertIn(prefix, guide)
        self.assertIn("gpt_6_3_astra_xhigh_login_review", skill)
        self.assertIn("Read back the saved title or name", skill)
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
