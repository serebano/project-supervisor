"""Append literal UTF-8 Markdown from standard input without invoking a shell."""
import argparse
import os
from pathlib import Path
import stat
import sys


def append_handoff(root: Path, relative: Path, payload: bytes) -> None:
    if relative.is_absolute() or ".." in relative.parts or relative.suffix != ".md":
        raise ValueError("Expected a relative Markdown path inside the authorized directory.")
    root = root.resolve(strict=True)
    target = root / relative
    if target.resolve() != target or not target.parent.is_dir():
        raise ValueError("Expected an existing directory without symbolic links.")
    if target.exists() and not target.is_file():
        raise ValueError("Expected a regular Markdown file.")
    payload.decode("utf-8")
    if not payload or b"\x00" in payload:
        raise ValueError("Expected nonempty UTF-8 text.")
    # One authorized writer owns this handoff. Existing blocks remain byte-for-byte intact.
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(target, flags, 0o600), "ab") as output:
        info = os.fstat(output.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected an unshared regular file.")
        output.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--path", required=True, type=Path)
    args = parser.parse_args()
    append_handoff(args.root, args.path, sys.stdin.buffer.read())


if __name__ == "__main__":
    main()
