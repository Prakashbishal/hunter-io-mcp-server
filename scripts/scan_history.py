"""Scan every reachable commit without printing matched data."""

import argparse
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

PATTERNS = (
    re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(rb"(?:AKIA|ASIA)[A-Z0-9]{16}"),
    re.compile(rb"""(?im)^\s*(?:export +)?HUNTER_API_KEY\s*=\s*['"]?[a-f0-9]{24,}"""),
)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare-local-env",
        action="store_true",
        help="Also compare against .env without printing its contents.",
    )
    options = parser.parse_args()
    key = None
    if options.compare_local_env:
        local = dotenv_values(Path(".env"), interpolate=False).get("HUNTER_API_KEY")
        if local and local != "test-api-key":
            key = local.strip().encode()
    findings = set()
    seen = set()
    commits = git("rev-list", "--all", "HEAD").splitlines()
    for revision in commits:
        for record in git("ls-tree", "-rz", revision.decode()).split(b"\0"):
            if not record:
                continue
            header, path = record.split(b"\t", 1)
            _, kind, oid = header.split()
            if kind != b"blob" or (oid, path) in seen:
                continue
            seen.add((oid, path))
            blob = git("cat-file", "blob", oid.decode())
            if blob.startswith((b"\xff\xfe", b"\xfe\xff")):
                blob = blob.decode("utf-16", errors="replace").encode()
            name = path.split(b"/")[-1]
            environment_file = (
                name == b".env" or name.startswith((b".env.", b".env-"))
            ) and name != b".env.example"
            if (
                environment_file
                or (key and key in blob)
                or any(p.search(blob) for p in PATTERNS)
            ):
                findings.add(oid)
    print(f"Scanned {len(commits)} reachable commits and {len(seen)} blob/path pairs.")
    print(f"Potential credential findings: {len(findings)}")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
