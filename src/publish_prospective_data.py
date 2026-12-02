"""Push a verified public snapshot to the dedicated Pages data branch."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from validate_public_prospective import validate


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True,
                          capture_output=True).stdout.strip()


def publish(public_dir: Path, remote: str):
    latest = public_dir / "prospective_latest.json"
    snapshot = validate(latest)
    version = public_dir / "issues" / (snapshot["issuance_id"] + ".json")
    if not version.is_file() or version.read_bytes() != latest.read_bytes():
        raise ValueError("versioned snapshot and latest pointer differ")
    with tempfile.TemporaryDirectory(prefix="holidaypulse-publish-") as temp:
        work = Path(temp) / "data"
        git("clone", "--single-branch", "--branch", "forecast-data", remote, str(work))
        destination = work / "prospective_latest.json"
        if destination.is_file():
            previous = validate(destination)
            if previous["issued_at_utc"] > snapshot["issued_at_utc"]:
                raise ValueError("refusing to replace a newer public issue")
            if previous["issued_at_utc"] == snapshot["issued_at_utc"] and previous["issuance_id"] != snapshot["issuance_id"]:
                raise ValueError("conflicting public issue at same timestamp")
        issue_path = work / "issues" / version.name
        issue_path.parent.mkdir(parents=True, exist_ok=True)
        if issue_path.exists() and issue_path.read_bytes() != version.read_bytes():
            raise ValueError("immutable public issue changed")
        shutil.copy2(version, issue_path)
        shutil.copy2(latest, destination)
        git("add", "prospective_latest.json", f"issues/{version.name}", cwd=work)
        if git("status", "--porcelain", cwd=work):
            git("commit", "-m", f"Publish verified {snapshot['issuance_id']}", cwd=work)
            git("push", "origin", "forecast-data", cwd=work)
    return snapshot["issuance_id"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-dir", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    args = parser.parse_args()
    print(publish(args.public_dir, args.remote))
