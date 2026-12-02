"""Owner-approved local issuance. The SQLite ledger is the authority for ISSUED."""
from __future__ import annotations

import getpass
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

import prospective_pipeline as pp
from forecast_issue_preflight import instant, sha256

CONVENTION = "prospective_next_full_day_v1"
SERVICE_POLICY = pp.ROOT / "config/prospective_service_policy_v1.json"
STATES = {"ISSUED", "INVALIDATED"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def write_once(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, sort_keys=True, indent=2, allow_nan=False)
        output.flush()
        os.fsync(output.fileno())
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def approval_paths(base, request_id):
    return base / "authorization" / (request_id + ".request.json"), base / "authorization" / (request_id + ".approval.json")


def grid(moment, policy):
    day = moment.astimezone(pp.NY).date()
    return {str(h): (day + timedelta(days=h)).isoformat() for h in policy["horizons"]}


def pinned_identity(issuer, sources, fit, policy):
    paths = [pp.POLICY, issuer.ISSUANCE_POLICY, *pp.source_manifest_paths(),
             pp.ROOT / "data/validation/tlc_files.json", pp.ROOT / "data/validation/mta_queries.json",
             pp.current_target_path(),
             pp.BASE / "models" / fit["model"]["artifact_id"].removeprefix("model:") / "manifest.json",
             pp.ROOT / fit["training_manifest_path"]]
    return {str(path.resolve()): sha256(path) for path in paths}


def request_body(issuer, *, clock=None):
    moment = clock or pp.now()
    if moment.tzinfo is None:
        raise ValueError("aware UTC clock required")
    policy = read(issuer.ISSUANCE_POLICY)
    if (policy["convention"] != CONVENTION or policy["series"] != list(pp.SERIES) or
            policy["horizons"] != list(range(1, 8)) or policy["interval_status"] != "unavailable"):
        raise ValueError("unsupported issuance policy")
    sources = pp.source_registry()
    fit = issuer.load_model()
    frame, _ = pp.targets(sources, moment)
    model_policy = pp.policy()
    freshness = {}
    for series in policy["series"]:
        group = frame.loc[frame.series_id.eq(series)]
        if group.empty:
            raise ValueError("missing eligible series: " + series)
        latest = max(group.service_date)
        family = "station" if series.startswith("mta_") else "airport"
        age = (moment.astimezone(pp.NY).date() - latest).days
        threshold = model_policy["required_freshness_days"][family]
        if age > threshold:
            raise ValueError("freshness hard gate exceeded: " + series)
        freshness[series] = {"latest_complete_observation_date": latest.isoformat(),
            "history_age_days": age, "hard_gate_days": threshold,
            "latest_source_snapshot_id": group.iloc[-1].source_ids,
            "latest_source_capture_at_utc": group.available_at_utc.max()}
    expires = moment + timedelta(minutes=30)
    end = min(expires, datetime.combine(moment.astimezone(pp.NY).date() + timedelta(days=1),
        datetime.min.time(), pp.NY).astimezone(timezone.utc))
    body = {"request_id": uuid.uuid4().hex, "owner_account": getpass.getuser(),
        "created_at_utc": pp.iso(moment), "expires_at_utc": pp.iso(expires),
        "allowed_issue_window_utc": [pp.iso(moment), pp.iso(end)],
        "source_mode": "actual_snapshot", "policy_id": policy["id"],
        "policy_sha256": sha256(issuer.ISSUANCE_POLICY), "model_policy_sha256": sha256(pp.POLICY),
        "model_id": fit["model"]["artifact_id"], "model_sha256": fit["model"]["sha256"],
        "preprocessing_id": fit["preprocessing"]["artifact_id"],
        "preprocessing_sha256": fit["preprocessing"]["sha256"],
        "source_snapshots": [{"id": s["artifact_id"], "sha256": s["sha256"],
            "path": s["local_path"]} for s in sources],
        "pinned_files": pinned_identity(issuer, sources, fit, policy),
        "feature_schema_fingerprint": pp.SCHEMA, "convention": CONVENTION,
        "series": policy["series"], "horizons": policy["horizons"],
        "target_dates": grid(moment, policy),
        "target_units": {s: ("estimated_subway_entries" if s.startswith("mta_") else "recorded_yellow_taxi_trips") for s in policy["series"]},
        "freshness": freshness, "calibration_status": "unavailable",
        "material_warnings": ["Point forecasts only; no independently eligible calibration artifact.",
            "TLC and MTA freshness limits are project governance thresholds, not provider guarantees.",
            "Local account and clock are not independent identity or timestamp attestation."]}
    return body


def prepare(issuer, *, base=None, clock=None):
    base = base or pp.BASE
    body = request_body(issuer, clock=clock)
    request = {"body": body, "sha256": digest(body)}
    path, _ = approval_paths(base, body["request_id"])
    write_once(path, request)
    return {"request_id": body["request_id"], "request_sha256": request["sha256"], "path": str(path),
        "expires_at_utc": body["expires_at_utc"], "review": body}


def approve(request_id, exact_hash, *, base=None, clock=None):
    base = base or pp.BASE
    path, approval_path = approval_paths(base, request_id)
    request = read(path)
    body = request["body"]
    moment = clock or pp.now()
    if digest(body) != request["sha256"] or exact_hash != request["sha256"]:
        raise ValueError("approval request hash mismatch")
    if body["request_id"] != request_id or getpass.getuser() != body["owner_account"]:
        raise ValueError("owner account mismatch")
    if not instant(body["created_at_utc"]) <= moment < instant(body["expires_at_utc"]):
        raise ValueError("approval request expired")
    approval = {"request_id": request_id, "request_sha256": exact_hash,
        "approved_by_local_account": getpass.getuser(), "approved_at_utc": pp.iso(moment),
        "statement": "I reviewed and approve this exact request for one issuance."}
    write_once(approval_path, approval)
    return {"approval_path": str(approval_path), "request_id": request_id}


def approve_service(exact_hash, service_user, *, base=None, clock=None):
    """One explicit owner action authorizes a bounded unattended service."""
    base = base or pp.BASE
    policy = read(SERVICE_POLICY)
    if exact_hash != sha256(SERVICE_POLICY) or not service_user.strip():
        raise ValueError("service policy hash or service user mismatch")
    issuance = read(pp.ROOT / "config/prospective_issuance_policy_v1.json")
    if (policy["issuer_policy_id"] != issuance["id"] or
            policy["convention"] != CONVENTION or
            policy["series"] != issuance["series"] or
            policy["horizons"] != issuance["horizons"] or
            policy["interval_status"] != "unavailable" or
            policy["max_issues_per_local_date"] != 1):
        raise ValueError("service policy exceeds issuer contract")
    grant = {"service_policy_sha256": exact_hash,
             "issuance_policy_sha256": sha256(pp.ROOT / "config/prospective_issuance_policy_v1.json"),
             "model_policy_sha256": sha256(pp.POLICY),
             "approved_by_local_account": getpass.getuser(), "service_user": service_user.strip(),
             "approved_at_utc": pp.iso(clock or pp.now()),
             "statement": "I authorize unattended daily issuance within this exact service policy."}
    path = base / "service_authorization.json"
    write_once(path, grant)
    return {"path": str(path), "service_policy_sha256": exact_hash,
            "service_user": service_user.strip()}


def verify_service(request, moment, *, base=None):
    base = base or pp.BASE
    policy, grant = read(SERVICE_POLICY), read(base / "service_authorization.json")
    issuance = read(pp.ROOT / "config/prospective_issuance_policy_v1.json")
    local = moment.astimezone(pp.NY)
    minute = local.hour * 60 + local.minute
    start_h, start_m = map(int, policy["start_local"].split(":"))
    end_h, end_m = map(int, policy["end_local"].split(":"))
    if (grant["service_policy_sha256"] != sha256(SERVICE_POLICY) or
            grant["issuance_policy_sha256"] != sha256(pp.ROOT / "config/prospective_issuance_policy_v1.json") or
            grant["model_policy_sha256"] != sha256(pp.POLICY) or
            grant["service_user"] != getpass.getuser() or
            grant["statement"] != "I authorize unattended daily issuance within this exact service policy." or
            instant(grant["approved_at_utc"]) > moment or
            local.date().isoformat() > policy["expires_local_date"] or
            not start_h * 60 + start_m <= minute < end_h * 60 + end_m or
            policy["convention"] != CONVENTION or
            policy["issuer_policy_id"] != issuance["id"] or
            policy["series"] != issuance["series"] or
            policy["horizons"] != issuance["horizons"] or
            policy["interval_status"] != issuance["interval_status"] or
            request["body"]["series"] != policy["series"] or
            request["body"]["horizons"] != policy["horizons"]):
        raise ValueError("service authorization or daily window invalid")
    return grant


def connect(base):
    base.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(base / "issuance_ledger.sqlite3", timeout=60, isolation_level=None)
    db.execute("PRAGMA busy_timeout=60000")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS issuance (request_id TEXT PRIMARY KEY, request_sha256 TEXT NOT NULL, issuance_id TEXT UNIQUE NOT NULL, issued_at_utc TEXT NOT NULL, package_path TEXT NOT NULL, manifest_sha256 TEXT NOT NULL, records_sha256 TEXT NOT NULL, lifecycle_status TEXT NOT NULL CHECK(lifecycle_status='ISSUED'))")
    db.execute("CREATE TABLE IF NOT EXISTS attempts (attempt_id TEXT PRIMARY KEY, request_id TEXT NOT NULL, started_at_utc TEXT NOT NULL, result TEXT NOT NULL)")
    db.execute("CREATE TRIGGER IF NOT EXISTS issuance_no_update BEFORE UPDATE ON issuance BEGIN SELECT RAISE(ABORT,'issued records are immutable'); END")
    db.execute("CREATE TRIGGER IF NOT EXISTS issuance_no_delete BEFORE DELETE ON issuance BEGIN SELECT RAISE(ABORT,'issued records are immutable'); END")
    return db


def verify_package(path, ledger_row=None):
    manifest = read(path / "manifest.json")
    if manifest.get("lifecycle_status") != "ISSUED" or manifest.get("interval_status") != "unavailable":
        raise ValueError("unknown package lifecycle or interval status")
    for filename, expected in manifest["contents_sha256"].items():
        if filename not in {"records.json", "audit.json"} or sha256(path / filename) != expected:
            raise ValueError("package checksum mismatch")
    if set(manifest["contents_sha256"]) != {"records.json", "audit.json"}:
        raise ValueError("package content list incomplete")
    records = read(path / "records.json")
    if len(records) != manifest["row_count"] or any(r.get("issuance_id") != manifest["issuance_id"] or
            r.get("actual_issuance_at_utc") != manifest["issued_at_utc"] or
            r.get("status") != "ISSUED" or r.get("interval_status") != "unavailable" or
            any(r.get(k) is not None for k in ("lower_80", "upper_80", "lower_90", "upper_90")) for r in records):
        raise ValueError("issued record mismatch")
    if ledger_row and (ledger_row[0] != manifest["request_id"] or ledger_row[1] != manifest["issued_at_utc"] or ledger_row[2] != sha256(path / "manifest.json")):
        raise ValueError("registry-package mismatch")
    return manifest


def verify_bound(issuer, request, moment):
    body = request["body"]
    if digest(body) != request["sha256"]:
        raise ValueError("approval request changed")
    if not instant(body["allowed_issue_window_utc"][0]) <= moment < instant(body["allowed_issue_window_utc"][1]):
        raise ValueError("outside approved issue window")
    if moment >= instant(body["expires_at_utc"]):
        raise ValueError("approval expired")
    policy = read(issuer.ISSUANCE_POLICY)
    if grid(moment, policy) != body["target_dates"]:
        raise ValueError("approved target grid changed at calendar boundary")
    if (policy["convention"] != body["convention"] or sha256(issuer.ISSUANCE_POLICY) != body["policy_sha256"] or
            sha256(pp.POLICY) != body["model_policy_sha256"] or pp.SCHEMA != body["feature_schema_fingerprint"]):
        raise ValueError("policy or schema changed")
    for path, expected in body["pinned_files"].items():
        if sha256(Path(path)) != expected:
            raise ValueError("pinned dependency changed: " + path)
    fit = issuer.load_model()
    if (fit["model"]["artifact_id"] != body["model_id"] or fit["model"]["sha256"] != body["model_sha256"] or
            fit["preprocessing"]["artifact_id"] != body["preprocessing_id"] or
            fit["preprocessing"]["sha256"] != body["preprocessing_sha256"]):
        raise ValueError("model or preprocessing changed")
    sources = pp.source_registry()
    actual = [{"id": s["artifact_id"], "sha256": s["sha256"], "path": s["local_path"]} for s in sources]
    if actual != body["source_snapshots"]:
        raise ValueError("source snapshot changed")
    issuer.verify_bytes([*sources, fit["model"], fit["preprocessing"]])
    for item in [*sources, fit["model"], fit["preprocessing"]]:
        if any(instant(item.get(field)) > moment for field in ("created_at_utc", "available_at_utc") if item.get(field)):
            raise ValueError("future artifact")
    if not fit["model"].get("training_label_vintage_manifest_sha256") or not fit["model"].get("training_labels_eligible"):
        raise ValueError("incomplete training lineage")
    return fit, sources, policy


def issue(issuer, request_id, *, base=None, clock=None, compute=None, fault=None, service=False):
    """Only call on real inputs after owner approval; tests inject an isolated base and compute."""
    base = base or pp.BASE
    clock = clock or pp.now
    request_path, approval_path = approval_paths(base, request_id)
    request = read(request_path)
    approval = None if service else read(approval_path)
    body = request["body"]
    if body["request_id"] != request_id or digest(body) != request["sha256"]:
        raise ValueError("invalid issuance request")
    if service:
        verify_service(request, clock(), base=base)
    elif (approval["request_id"] != request_id or approval["request_sha256"] != request["sha256"] or
            approval["approved_by_local_account"] != body["owner_account"] or
            getpass.getuser() != body["owner_account"] or
            approval["statement"] != "I reviewed and approve this exact request for one issuance."):
        raise ValueError("invalid owner approval")
    db = connect(base)
    db.execute("BEGIN IMMEDIATE")
    stage = None
    final = None
    try:
        prior = db.execute("SELECT issuance_id,package_path,request_sha256,issued_at_utc,manifest_sha256,records_sha256 FROM issuance WHERE request_id=?", (request_id,)).fetchone()
        if prior:
            if prior[2] != request["sha256"]:
                raise ValueError("authorization reused for changed request")
            verify_package(Path(prior[1]), (request_id, prior[3], prior[4]))
            if sha256(Path(prior[1]) / "records.json") != prior[5]:
                raise ValueError("registry-records mismatch")
            db.execute("COMMIT")
            return {"issuance_id": prior[0], "path": prior[1], "idempotent": True}
        started = clock()
        if service:
            verify_service(request, started, base=base)
            prior_today = db.execute("SELECT issued_at_utc FROM issuance").fetchall()
            local_day = started.astimezone(pp.NY).date()
            if any(instant(row[0]).astimezone(pp.NY).date() == local_day for row in prior_today):
                raise ValueError("daily issuance already committed")
        elif instant(approval["approved_at_utc"]) > started:
            raise ValueError("approval from future")
        verify_bound(issuer, request, started)
        attempt = uuid.uuid4().hex
        db.execute("INSERT INTO attempts VALUES (?,?,?,?)", (attempt, request_id, pp.iso(started), "STARTED"))
        if fault == "before_predictions":
            raise RuntimeError("injected before predictions")
        payload = (compute or (lambda: issuer.compute_forecast(commit_rehearsal=False)))()
        if fault == "after_preflight":
            raise RuntimeError("injected after preflight")
        rows = payload["rows"]
        if any(r.get("status") != issuer.LABEL for r in rows):
            raise ValueError("rehearsal payload state invalid")
        issuer.validate_rows(rows, instant(payload["origin_utc"]), payload["policy"])
        if {r["series_id"] for r in rows} != set(body["series"]) or {r["horizon"] for r in rows} != set(body["horizons"]):
            raise ValueError("approved forecast coverage changed")
        if any(r["target_date"] != body["target_dates"][str(r["horizon"])] for r in rows):
            raise ValueError("approved target grid changed")
        issued_id = "issue-" + uuid.uuid4().hex
        stage = base / "issued" / (".staging-" + issued_id)
        stage.mkdir(parents=True, exist_ok=False)
        if fault == "after_temporary_package":
            raise RuntimeError("injected after temporary package")
        # Final clock and dependency checks follow all prediction work.
        precommit_check = clock()
        if service:
            verify_service(request, precommit_check, base=base)
        verify_bound(issuer, request, precommit_check)
        issuer.verify_bytes(payload["dependencies"])
        for path, expected in payload["pinned"].items():
            if sha256(Path(path)) != expected:
                raise ValueError("dependency changed before commit")
        if payload["model"]["model"]["sha256"] != body["model_sha256"]:
            raise ValueError("computed with changed model")
        commit_time = clock()
        if service:
            verify_service(request, commit_time, base=base)
        if (grid(commit_time, payload["policy"]) != body["target_dates"] or
                not instant(body["allowed_issue_window_utc"][0]) <= commit_time < instant(body["allowed_issue_window_utc"][1]) or
                commit_time >= instant(body["expires_at_utc"])):
            raise ValueError("approval window or date grid changed at final commit")
        if any(instant(d.get(field)) > commit_time for d in payload["dependencies"]
               for field in ("created_at_utc", "available_at_utc") if d.get(field)):
            raise ValueError("feature or source created after intended issue")
        if fault == "before_finalization":
            raise RuntimeError("injected before finalization")
        issue_utc = pp.iso(commit_time)
        issued_rows = []
        for row in rows:
            item = dict(row)
            item.update({"run_id": issued_id, "issuance_id": issued_id, "status": "ISSUED",
                "actual_issuance_at_utc": issue_utc, "actual_issuance_at_ny": commit_time.astimezone(pp.NY).isoformat(),
                "authorization_request_id": request_id, "source_mode": "actual_snapshot",
                "forecast_convention": CONVENTION, "preprocessing_id": body["preprocessing_id"],
                "preprocessing_sha256": body["preprocessing_sha256"]})
            issued_rows.append(item)
        audit = dict(payload["audit"])
        audit.update({"status": "ISSUED", "issued_at_utc": issue_utc, "authorization_request_sha256": request["sha256"]})
        records_sha = pp.write_new(stage / "records.json", issued_rows)
        audit_sha = pp.write_new(stage / "audit.json", audit)
        manifest = {"issuance_id": issued_id, "request_id": request_id,
            "request_sha256": request["sha256"], "lifecycle_status": "ISSUED",
            "issued_at_utc": issue_utc, "issued_at_ny": commit_time.astimezone(pp.NY).isoformat(),
            "convention": CONVENTION, "target_dates": body["target_dates"],
            "series": body["series"], "horizons": body["horizons"], "units": body["target_units"],
            "model_id": body["model_id"], "model_sha256": body["model_sha256"],
            "preprocessing_id": body["preprocessing_id"], "preprocessing_sha256": body["preprocessing_sha256"],
            "source_snapshots": body["source_snapshots"], "feature_schema_fingerprint": body["feature_schema_fingerprint"],
            "feature_snapshots": [{"id": r["feature_snapshot_id"], "sha256": r["feature_sha256"]} for r in rows],
            "training_label_manifest_sha256": payload["model"]["model"]["training_label_vintage_manifest_sha256"],
            "freshness": body["freshness"], "interval_status": "unavailable",
            "software_versions": {"python": sys.version.split()[0], "pandas": pd.__version__},
            "pipeline_version": "phase14c-v1", "authorization_mode": "service" if service else "manual",
            "service_policy_sha256": sha256(SERVICE_POLICY) if service else None,
            "service_grant_sha256": sha256(base / "service_authorization.json") if service else None,
            "row_count": len(rows),
            "contents_sha256": {"records.json": records_sha, "audit.json": audit_sha}}
        pp.write_new(stage / "manifest.json", manifest)
        verify_package(stage)
        final_time = clock()
        if service:
            verify_service(request, final_time, base=base)
        if (grid(final_time, payload["policy"]) != body["target_dates"] or
                not instant(body["allowed_issue_window_utc"][0]) <= final_time < instant(body["allowed_issue_window_utc"][1]) or
                final_time >= instant(body["expires_at_utc"])):
            raise ValueError("approval or target grid changed before package finalization")
        final = base / "issued" / issued_id
        if final.exists():
            raise FileExistsError(final)
        os.rename(stage, final)
        stage = None
        if fault == "after_finalization":
            raise RuntimeError("injected after package finalization")
        manifest_sha = sha256(final / "manifest.json")
        db.execute("INSERT INTO issuance VALUES (?,?,?,?,?,?,?,?)", (request_id, request["sha256"], issued_id,
            issue_utc, str(final), manifest_sha, records_sha, "ISSUED"))
        db.execute("UPDATE attempts SET result='ISSUED' WHERE attempt_id=?", (attempt,))
        db.execute("COMMIT")
        return {"issuance_id": issued_id, "path": str(final), "issued_at_utc": issue_utc, "idempotent": False}
    except Exception:
        db.execute("ROLLBACK")
        if stage and stage.exists():
            shutil.rmtree(stage)
        if final and final.exists():
            quarantine = base / "invalidated" / final.name
            quarantine.parent.mkdir(parents=True, exist_ok=True)
            os.rename(final, quarantine)
        if 'attempt' in locals():
            db.execute("INSERT INTO attempts VALUES (?,?,?,?)", (attempt, request_id, pp.iso(started), "FAILED"))
        raise
    finally:
        db.close()


def recover(base=None):
    """Quarantine orphan packages; never create a new issuance or timestamp."""
    base = base or pp.BASE
    db = connect(base)
    known = {Path(row[0]).resolve() for row in db.execute("SELECT package_path FROM issuance")}
    moved = []
    for path in (base / "issued").glob("*"):
        if path.resolve() not in known:
            target = base / "invalidated" / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(path, target)
            moved.append(str(target))
    for request_id, issued_at, package_path, manifest_sha, records_sha in db.execute("SELECT request_id,issued_at_utc,package_path,manifest_sha256,records_sha256 FROM issuance"):
        path = Path(package_path)
        verify_package(path, (request_id, issued_at, manifest_sha))
        if sha256(path / "records.json") != records_sha:
            raise ValueError("registry-records mismatch")
    db.close()
    return {"invalidated_orphans": moved, "issued_count": len(known)}
