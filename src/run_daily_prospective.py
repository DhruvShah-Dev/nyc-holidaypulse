"""Persistent-host daily capture, quality gate, issue, backup and public handoff."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
import uuid
from datetime import datetime, time as clock_time
from pathlib import Path

import issue_prospective_forecast as issuer
import prospective_issuance as tx
import prospective_pipeline as pp
from export_prospective_public import export, latest_issued
from publish_prospective_data import publish


def run_script(name, *args):
    result = subprocess.run([sys.executable, str(pp.ROOT / "src" / name), *args],
                            cwd=pp.ROOT, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(f"{name} failed: {result.stderr[-1200:] or result.stdout[-1200:]}")
    return json.loads(result.stdout)


def manifest_hashes():
    return {str(path): pp.sha256(path) for path in pp.source_manifest_paths()}


def wait_for_window():
    policy = tx.read(tx.SERVICE_POLICY)
    start_h, start_m = map(int, policy["start_local"].split(":"))
    end_h, end_m = map(int, policy["end_local"].split(":"))
    local = pp.now().astimezone(pp.NY)
    start = datetime.combine(local.date(), clock_time(start_h, start_m), pp.NY)
    end = datetime.combine(local.date(), clock_time(end_h, end_m), pp.NY)
    if local >= end:
        raise RuntimeError("daily issue window missed")
    if local < start:
        time.sleep((start - local).total_seconds())
    if pp.now().astimezone(pp.NY) >= end:
        raise RuntimeError("daily issue window missed")


def verify_backup(target: Path, issuance_id: str):
    check = sqlite3.connect(target / "issuance_ledger.sqlite3")
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("backup ledger integrity failed")
        rows = check.execute("SELECT request_id,issuance_id,issued_at_utc,manifest_sha256,records_sha256 FROM issuance WHERE lifecycle_status='ISSUED'").fetchall()
        if not any(row[1] == issuance_id for row in rows):
            raise ValueError("backup is missing the requested issuance")
        for request_id, issue_id, issued_at, manifest_sha, records_sha in rows:
            package = target / "issued" / issue_id
            tx.verify_package(package, (request_id, issued_at, manifest_sha))
            if pp.sha256(package / "records.json") != records_sha:
                raise ValueError("backup records checksum failed")
    finally:
        check.close()
    for name in ("service_authorization.json", "prospective_service_policy_v1.json"):
        if not (target / name).is_file():
            raise ValueError("backup authorization or service policy missing")
    return target


def backup_issued(backup_root: Path, issuance_id: str):
    backup_root = backup_root.resolve()
    if backup_root == pp.ROOT.resolve() or pp.ROOT.resolve() in backup_root.parents:
        raise ValueError("backup root must be outside the project workspace")
    target = backup_root / issuance_id
    if target.exists():
        raise FileExistsError(target)
    stage = backup_root / f".{issuance_id}.staging-{uuid.uuid4().hex}"
    stage.mkdir(parents=True)
    try:
        source = sqlite3.connect(pp.BASE / "issuance_ledger.sqlite3")
        dest = sqlite3.connect(stage / "issuance_ledger.sqlite3")
        try:
            source.backup(dest)
        finally:
            dest.close(); source.close()
        shutil.copytree(pp.BASE / "issued", stage / "issued")
        shutil.copytree(pp.BASE / "authorization", stage / "authorization")
        shutil.copy2(pp.BASE / "service_authorization.json", stage / "service_authorization.json")
        shutil.copy2(tx.SERVICE_POLICY, stage / "prospective_service_policy_v1.json")
        verify_backup(stage, issuance_id)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
        return target
    except Exception:
        shutil.rmtree(stage)
        raise


def alert(stage, error):
    payload = json.dumps({"project": "NYC HolidayPulse", "stage": stage,
                          "error": str(error), "at_utc": pp.iso(pp.now())}).encode()
    audit = pp.BASE / "alerts" / (pp.now().strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    pp.write_new(audit, json.loads(payload))
    url = os.environ.get("HOLIDAYPULSE_ALERT_WEBHOOK")
    if url:
        request = urllib.request.Request(url, payload, {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=15) as response:
            if response.status >= 300:
                raise RuntimeError("alert webhook rejected notification")


def resume_latest(output: Path, backup_root: Path, remote: str):
    """Finish backup/publication after an issue committed but handoff failed."""
    entry = latest_issued(pp.BASE)
    if entry is None:
        raise ValueError("no committed issue to resume")
    issue_id, package = entry[1], Path(entry[3])
    tx.verify_package(package, (entry[0], entry[2], entry[4]))
    backup = backup_root.resolve() / issue_id
    if not backup.exists():
        backup = backup_issued(backup_root, issue_id)
    verify_backup(backup, issue_id)
    public = export(output)
    published = publish(output, remote)
    return {"status": "published_to_data_branch", "issuance_id": issue_id,
            "backup": str(backup), "public": public, "publication_issuance_id": published}


def run(output: Path, backup_root: Path, remote: str):
    stage = "capture"
    try:
        if not os.environ.get("HOLIDAYPULSE_ALERT_WEBHOOK"):
            raise ValueError("HOLIDAYPULSE_ALERT_WEBHOOK is required for unattended operation")
        before = manifest_hashes()
        capture = run_script("capture_prospective_sources.py", "--download")
        if capture["status"] != "completed":
            raise RuntimeError("source capture reported errors")
        after = manifest_hashes()
        stage = "target build"
        if before != after:
            run_script("build_current_2026_targets.py")
        stage = "model fit"
        if before != after or pp.latest_fit() is None:
            pp.fit(pp.source_registry())
        stage = "rehearsal"
        rehearsal = issuer.rehearse()
        if rehearsal["row_count"] != 56 or rehearsal["preflight_counts"] != {"issue_feasible": 56}:
            raise RuntimeError("rehearsal grid or preflight incomplete")
        stage = "service authorization"
        wait_for_window()
        tx.verify_service({"body": {"series": list(pp.SERIES), "horizons": list(range(1, 8))}}, pp.now())
        stage = "issue"
        request = tx.prepare(issuer)
        result = tx.issue(issuer, request["request_id"], service=True)
        tx.verify_package(Path(result["path"]))
        stage = "backup"
        backup = backup_issued(backup_root, result["issuance_id"])
        stage = "export"
        public = export(output)
        stage = "publish"
        published = publish(output, remote)
        return {"status": "published_to_data_branch", "issuance": result, "backup": str(backup),
                "public": public, "publication_issuance_id": published}
    except Exception as exc:
        alert(stage, exc)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backup-root", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--resume-latest", action="store_true")
    args = parser.parse_args()
    if args.resume_latest:
        try:
            result = resume_latest(args.output, args.backup_root, args.remote)
        except Exception as exc:
            alert("resume publication", exc)
            raise
    else:
        result = run(args.output, args.backup_root, args.remote)
    print(json.dumps(result, indent=2))
