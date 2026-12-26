"""Install the bundled Codex skill. No downloads or changes to AGENTS.md."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

NAME = "project-supervisor"
FILES = ("SKILL.md", "agents/openai.yaml", "references/raportare.md")
SOURCE = Path(__file__).resolve().parent / "skills" / NAME


def present(path):
    return path.is_symlink() or path.exists()


def install(update):
    home = Path.home()
    standard = home / ".agents" / "skills" / NAME
    profile = Path(os.environ.get("CODEX_HOME") or home / ".codex") / "skills" / NAME
    existing = [p for p in (standard, profile) if present(p)]
    if len(existing) == 2 and standard.resolve() != profile.resolve():
        raise SystemExit("Există două instalări. Verifică-le manual înainte de actualizare.")
    dest = existing[0] if existing else standard
    if existing and not update:
        raise SystemExit(f"Există deja {dest}. Pentru o actualizare explicită folosește --update.")
    if not existing and update:
        raise SystemExit("Lipsește instalarea. Pentru o instalare nouă omite --update.")
    if existing:
        if dest.is_symlink() or not dest.is_dir() or dest.resolve() == SOURCE:
            raise SystemExit("Destinație nesigură. Verifică instalarea manual.")
        entry = dest / "SKILL.md"
        if not entry.is_file() or entry.is_symlink() or "name: project-supervisor" not in entry.read_text(encoding="utf-8").splitlines():
            raise SystemExit("Directorul nu conține skill-ul așteptat.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Serialize concurrent installers. Publish only after all three files are staged.
    lock = dest.parent / ("." + NAME + ".install-lock")
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / NAME
            for rel in FILES:
                src = SOURCE / rel
                if src.is_symlink() or SOURCE not in src.resolve().parents:
                    raise SystemExit(f"Sursă invalidă pentru {rel}")
                (stage / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, stage / rel)
            if update:
                if all((dest / f).is_file() and (dest / f).read_bytes() == (stage / f).read_bytes() for f in FILES):
                    print(f"Versiune deja instalată în {dest}")
                    return
                backups = dest.parent.parent / "project-supervisor-backups"
                backups.mkdir(exist_ok=True)
                backup = Path(tempfile.mkdtemp(dir=backups)) / NAME
                dest.rename(backup)
            try:
                if present(dest):
                    raise SystemExit("Destinația s-a schimbat. Verifică instalarea.")
                stage.rename(dest)
            except BaseException:
                if update and not present(dest):
                    backup.rename(dest)
                raise
    finally:
        lock.rmdir()
    if update:
        print(f"Copie de siguranță în {backup}")
    print(f"Skill instalat în {dest}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="Actualizează cu o copie de siguranță.")
    install(parser.parse_args().update)
