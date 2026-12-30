"""Refuse files that must never reach this public repository.

The commit hook runs this on the files about to be committed (--staged).
The tests run it on every file in the repository.
It needs only Python itself, so it works before any package is installed.
"""

import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 5 * 1024 * 1024

DATA_FILES = [
    "*.csv", "*.tsv", "*.xls", "*.xlsx", "*.parquet", "*.feather", "*.arrow",
    "*.jsonl", "*.db", "*.duckdb", "*.sqlite", "*.sqlite3",
    "*.zip", "*.gz", "*.7z", "*.bz2", "*.xz", "*.zst",
]  # fmt: skip

KEY_FILES = [
    ".env", ".env.*", ".envrc", "secrets.toml", "credentials*.json", "kaggle.json",
    "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", ".netrc", ".pypirc",
]  # fmt: skip

# Each pattern describes what one kind of key looks like.
KEY_TEXT = {
    "a private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "a GitHub token": r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "an AWS key": r"\b(AKIA|ASIA)[A-Z0-9]{16}\b",
    "a Google key": r"\bAIza[A-Za-z0-9_-]{35}",
    "an API key that starts with sk-": r"\bsk-[A-Za-z0-9_-]{20,}",
    # A name such as api_key or password, then a long value with a digit in it.
    "a password or key": (
        r"(?i)(api_?key|secret|token|passw(or)?d)\w*[\"']?\s*[:=]\s*[\"']?"
        r"(?=[\w+/=-]*\d)[\w+/=-]{20,}"
    ),
}


def find_problems(path, content):
    """Return the reasons to refuse one file. An empty list means it is fine."""
    name = path.split("/")[-1].lower()
    problems = []

    if any(fnmatch(name, pattern) for pattern in DATA_FILES):
        problems.append("is a data file")
    if name != ".env.example" and any(fnmatch(name, pattern) for pattern in KEY_FILES):
        problems.append("is a file that usually holds keys")
    if len(content) > MAX_BYTES:
        problems.append("is larger than 5 MB")

    # Some Windows programs save text with empty bytes between the letters. Drop them,
    # or a key in such a file would not be recognised.
    text = content.replace(b"\0", b"").decode("utf-8", errors="replace")
    for number, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in KEY_TEXT.items():
            if re.search(pattern, line):
                problems.append(f"has what looks like {kind} on line {number}")
    return problems


def git(*arguments):
    return subprocess.run(
        ["git", *arguments], cwd=ROOT, stdout=subprocess.PIPE, check=True
    ).stdout


def main(staged_only):
    """Check the files, print every problem, and return 1 if there were any."""
    if staged_only:
        # --diff-filter=d leaves out deleted files, which are always fine to commit.
        listing = git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")
    else:
        listing = git("ls-files", "-z")

    found = False
    for path in listing.decode("utf-8").split("\0")[:-1]:
        # ":path" is the version git is about to commit, not the one in the folder.
        for problem in find_problems(path, git("cat-file", "blob", f":{path}")):
            print(f"REFUSED  {path} {problem}", file=sys.stderr)
            found = True
    if found:
        print("To take a file out: git restore --staged <file>", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(staged_only="--staged" in sys.argv))
