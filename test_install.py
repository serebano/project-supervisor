"""Exercise the installer only in disposable home directories."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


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

    def test_update_with_ascii_output(self):
        self.run_install()
        edited = self.entry.read_bytes() + b"\nLocal change\n"
        self.entry.write_bytes(edited)
        self.run_install("--update", encoding="ascii")
        original = self.source / "skills" / "project-supervisor" / "SKILL.md"
        self.assertEqual(self.entry.read_bytes(), original.read_bytes())
        backups = self.home / ".agents" / "project-supervisor-backups"
        self.assertEqual([p.read_bytes() for p in backups.rglob("SKILL.md")], [edited])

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
