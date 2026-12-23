"""Check that secrets and env files never enter the repo."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

BLOCKED_NAMES = {".env", ".env.local", ".env.production", ".env.example"}
SECRET_PATTERNS = [
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".md", ".yml", ".yaml", ".toml", ".ini", ".txt", ".css", ".html"}


def tracked_files() -> list[Path]:
    """Return all files tracked by git."""
    try:
        output = subprocess.check_output(["git", "ls-files"], text=True)
    except Exception:
        return [p for p in Path(".").rglob("*") if p.is_file() and ".git" not in p.parts]
    return [Path(line) for line in output.splitlines() if line]


def main() -> int:
    problems: list[str] = []
    for path in tracked_files():
        name = path.name.lower()
        if name in BLOCKED_NAMES or name.startswith(".env."):
            problems.append(f"env file is tracked: {path}")
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES or not path.exists():
            continue
        if path.name == "check_hygiene.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"secret-like value in {path}")
    if problems:
        print("Hygiene check failed:")
        for item in problems:
            print(f" - {item}")
        return 1
    print("Hygiene check passed: no env files or secrets found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
