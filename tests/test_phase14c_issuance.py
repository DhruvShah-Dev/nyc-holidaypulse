import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import issue_prospective_forecast as issuer
import prospective_issuance as tx

T = datetime(2026, 11, 27, 15, tzinfo=timezone.utc)


def fixture(tmp_path, monkeypatch):
    body = {"request_id": "r1", "owner_account": tx.getpass.getuser(),
        "created_at_utc": tx.pp.iso(T - timedelta(minutes=1)),
        "expires_at_utc": tx.pp.iso(T + timedelta(minutes=30)),
        "allowed_issue_window_utc": [tx.pp.iso(T - timedelta(minutes=1)), tx.pp.iso(T + timedelta(minutes=30))],
        "target_dates": {"1": "2026-11-28"}, "series": ["mta_607"], "horizons": [1],
        "target_units": {"mta_607": "estimated_subway_entries"},
        "model_id": "m", "model_sha256": "modelhash", "preprocessing_id": "p", "preprocessing_sha256": "prephash",
        "source_snapshots": [], "feature_schema_fingerprint": tx.pp.SCHEMA, "freshness": {}}
    req = {"body": body, "sha256": tx.digest(body)}
    path, approval_path = tx.approval_paths(tmp_path, "r1")
    tx.write_once(path, req)
    tx.write_once(approval_path, {"request_id": "r1", "request_sha256": req["sha256"],
        "approved_by_local_account": body["owner_account"], "approved_at_utc": tx.pp.iso(T),
        "statement": "I reviewed and approve this exact request for one issuance."})
    row = {"run_id": "temporary", "status": issuer.LABEL, "series_id": "mta_607", "horizon": 1,
        "target_date": "2026-11-28", "point_forecast": 42.0, "target_unit": "estimated_subway_entries",
        "preflight": {"status": "issue_feasible"}, "interval_status": "unavailable",
        "lower_80": None, "upper_80": None, "lower_90": None, "upper_90": None,
        "feature_schema_fingerprint": tx.pp.SCHEMA, "model_policy_id": "prospective_policy_v1",
        "feature_snapshot_id": "f", "feature_sha256": "fhash"}
    payload = {"rows": [row], "policy": {"series": ["mta_607"], "horizons": [1],
        "calendar_last_target_date": "2027-01-07", "point_model_policy_id": "prospective_policy_v1"},
        "origin_utc": tx.pp.iso(T), "dependencies": [], "pinned": {},
        "model": {"model": {"sha256": "modelhash", "training_label_vintage_manifest_sha256": "lineage"}},
        "audit": {"convention": tx.CONVENTION}}
    monkeypatch.setattr(tx, "verify_bound", lambda *args: None)
    monkeypatch.setattr(issuer, "verify_bytes", lambda *args: None)
    return req, payload


def test_approval_requires_exact_hash_and_is_immutable(tmp_path):
    body = {"request_id": "r", "owner_account": tx.getpass.getuser(),
        "created_at_utc": tx.pp.iso(T), "expires_at_utc": tx.pp.iso(T + timedelta(minutes=1))}
    path, _ = tx.approval_paths(tmp_path, "r")
    tx.write_once(path, {"body": body, "sha256": tx.digest(body)})
    with pytest.raises(ValueError, match="hash"):
        tx.approve("r", "wrong", base=tmp_path, clock=T)
    tx.approve("r", tx.digest(body), base=tmp_path, clock=T)
    with pytest.raises(FileExistsError):
        tx.approve("r", tx.digest(body), base=tmp_path, clock=T)


def test_expired_approval_rejected(tmp_path):
    body = {"request_id": "r", "owner_account": tx.getpass.getuser(),
        "created_at_utc": tx.pp.iso(T), "expires_at_utc": tx.pp.iso(T + timedelta(minutes=1))}
    path, _ = tx.approval_paths(tmp_path, "r")
    tx.write_once(path, {"body": body, "sha256": tx.digest(body)})
    with pytest.raises(ValueError, match="expired"):
        tx.approve("r", tx.digest(body), base=tmp_path, clock=T + timedelta(minutes=2))


def test_genuine_path_and_idempotent_retry(tmp_path, monkeypatch):
    _, payload = fixture(tmp_path, monkeypatch)
    count = [0]
    def compute():
        count[0] += 1
        return payload
    first = tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=compute)
    second = tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=compute)
    assert count == [1]
    assert second["idempotent"] is True
    assert first["issuance_id"] == second["issuance_id"]
    assert tx.recover(tmp_path)["issued_count"] == 1
    records = tx.read(Path(first["path"]) / "records.json")
    assert records[0]["lower_80"] is None and records[0]["actual_issuance_at_utc"] == tx.pp.iso(T)
    db = tx.connect(tmp_path)
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        db.execute("UPDATE issuance SET lifecycle_status='ISSUED' WHERE request_id='r1'")
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        db.execute("DELETE FROM issuance WHERE request_id='r1'")
    db.close()


@pytest.mark.parametrize("fault", ["before_predictions", "after_preflight", "after_temporary_package", "before_finalization", "after_finalization"])
def test_interrupted_attempt_can_retry_without_backdating(tmp_path, monkeypatch, fault):
    _, payload = fixture(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="injected"):
        tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=lambda: payload, fault=fault)
    assert tx.recover(tmp_path)["issued_count"] == 0
    db = tx.connect(tmp_path)
    assert db.execute("SELECT COUNT(*) FROM attempts WHERE result='FAILED'").fetchone()[0] == 1
    db.close()
    result = tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T + timedelta(seconds=1), compute=lambda: payload)
    assert result["issued_at_utc"] == tx.pp.iso(T + timedelta(seconds=1))


def test_missing_and_changed_approval_rejected(tmp_path, monkeypatch):
    req, payload = fixture(tmp_path, monkeypatch)
    _, approval_path = tx.approval_paths(tmp_path, "r1")
    approval_path.unlink()
    with pytest.raises(FileNotFoundError):
        tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=lambda: payload)
    tx.write_once(approval_path, {"request_id": "r1", "request_sha256": "changed",
        "approved_by_local_account": tx.getpass.getuser(), "approved_at_utc": tx.pp.iso(T),
        "statement": "I reviewed and approve this exact request for one issuance."})
    with pytest.raises(ValueError, match="invalid owner approval"):
        tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=lambda: payload)


def test_package_and_registry_tamper_rejected(tmp_path, monkeypatch):
    _, payload = fixture(tmp_path, monkeypatch)
    result = tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=lambda: payload)
    path = Path(result["path"])
    records = path / "records.json"
    records.write_text("[]")
    with pytest.raises(ValueError, match="checksum"):
        tx.verify_package(path)
    with pytest.raises(ValueError, match="checksum"):
        tx.recover(tmp_path)


def test_orphan_final_package_is_invalidated(tmp_path):
    path = tmp_path / "issued" / "orphan"
    path.mkdir(parents=True)
    (path / "records.json").write_text("[]")
    result = tx.recover(tmp_path)
    assert len(result["invalidated_orphans"]) == 1
    assert not path.exists()


def test_rehearsal_payload_cannot_enter_registry(tmp_path, monkeypatch):
    _, payload = fixture(tmp_path, monkeypatch)
    payload["rows"][0]["status"] = "ISSUED"
    with pytest.raises(ValueError, match="rehearsal payload"):
        tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T, compute=lambda: payload)
    assert tx.recover(tmp_path)["issued_count"] == 0


def test_midnight_crossing_during_finalization_aborts(tmp_path, monkeypatch):
    req, payload = fixture(tmp_path, monkeypatch)
    body = req["body"]
    body["allowed_issue_window_utc"] = [tx.pp.iso(T - timedelta(minutes=1)), tx.pp.iso(T + timedelta(days=2))]
    body["expires_at_utc"] = tx.pp.iso(T + timedelta(days=2))
    request_path, approval_path = tx.approval_paths(tmp_path, "r1")
    request_path.unlink()
    tx.write_once(request_path, {"body": body, "sha256": tx.digest(body)})
    approval = tx.read(approval_path)
    approval["request_sha256"] = tx.digest(body)
    approval_path.unlink()
    tx.write_once(approval_path, approval)
    moments = iter([T, T, T, T + timedelta(days=1)])
    with pytest.raises(ValueError, match="grid"):
        tx.issue(issuer, "r1", base=tmp_path, clock=lambda: next(moments), compute=lambda: payload)
    assert tx.recover(tmp_path)["issued_count"] == 0


def test_future_outcome_and_invalid_value_rejected():
    from test_phase14b_issuer import row, policy, ISSUE
    for change in ({"future_label": 1}, {"observed_outcome": 1}, {"point_forecast": float("inf")}):
        with pytest.raises(ValueError):
            issuer.validate_rows([row() | change], ISSUE, policy())


def test_unknown_lifecycle_rejected(tmp_path):
    path = tmp_path / "p"
    path.mkdir()
    (path / "manifest.json").write_text(json.dumps({"lifecycle_status": "PENDING", "interval_status": "unavailable"}))
    with pytest.raises(ValueError, match="lifecycle"):
        tx.verify_package(path)


def test_concurrent_identical_issue_is_single_use(tmp_path, monkeypatch):
    _, payload = fixture(tmp_path, monkeypatch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: tx.issue(issuer, "r1", base=tmp_path, clock=lambda: T,
            compute=lambda: payload), range(2)))
    assert {r["issuance_id"] for r in results}.__len__() == 1
    assert sorted(r["idempotent"] for r in results) == [False, True]


def test_target_grid_dst_and_midnight():
    policy = {"horizons": [1, 7]}
    assert tx.grid(datetime(2027, 3, 14, 6, 59, tzinfo=timezone.utc), policy)["1"] == "2027-03-15"
    assert tx.grid(datetime(2027, 3, 14, 7, 1, tzinfo=timezone.utc), policy)["7"] == "2027-03-21"
    assert tx.grid(datetime(2026, 11, 28, 4, 59, tzinfo=timezone.utc), policy)["1"] == "2026-11-28"
    assert tx.grid(datetime(2026, 11, 28, 5, 1, tzinfo=timezone.utc), policy)["1"] == "2026-11-29"


@pytest.mark.parametrize("changed", ["policy", "model", "preprocessing", "source", "schema", "grid", "lineage", "future"])
def test_dependency_binding_rejects_changes(tmp_path, monkeypatch, changed):
    policy_path = tmp_path / "policy.json"
    model_policy_path = tmp_path / "model_policy.json"
    pinned_path = tmp_path / "pinned"
    for path in (policy_path, model_policy_path, pinned_path):
        path.write_text("v1")
    policy = {"convention": tx.CONVENTION, "horizons": [1]}
    body = {"allowed_issue_window_utc": [tx.pp.iso(T - timedelta(minutes=1)), tx.pp.iso(T + timedelta(minutes=1))],
        "expires_at_utc": tx.pp.iso(T + timedelta(minutes=1)), "target_dates": {"1": "2026-11-28"},
        "convention": tx.CONVENTION, "policy_sha256": tx.sha256(policy_path),
        "model_policy_sha256": tx.sha256(model_policy_path), "feature_schema_fingerprint": tx.pp.SCHEMA,
        "pinned_files": {str(pinned_path): tx.sha256(pinned_path)}, "model_id": "m",
        "model_sha256": "mh", "preprocessing_id": "p", "preprocessing_sha256": "ph",
        "source_snapshots": [{"id": "s", "sha256": "sh", "path": "source"}]}
    request = {"body": body, "sha256": tx.digest(body)}
    fit = {"model": {"artifact_id": "m", "sha256": "mh", "training_labels_eligible": True,
        "training_label_vintage_manifest_sha256": "lineage"},
        "preprocessing": {"artifact_id": "p", "sha256": "ph"}}
    sources = [{"artifact_id": "s", "sha256": "sh", "local_path": "source",
        "created_at_utc": tx.pp.iso(T - timedelta(days=1))}]
    fake = SimpleNamespace(ISSUANCE_POLICY=policy_path, load_model=lambda: fit,
        verify_bytes=lambda _: None)
    monkeypatch.setattr(tx.pp, "POLICY", model_policy_path)
    monkeypatch.setattr(tx.pp, "source_registry", lambda: sources)
    monkeypatch.setattr(tx, "read", lambda _: policy)
    if changed == "policy": policy_path.write_text("v2")
    if changed == "model": fit["model"]["sha256"] = "changed"
    if changed == "preprocessing": fit["preprocessing"]["sha256"] = "changed"
    if changed == "source": sources[0]["sha256"] = "changed"
    if changed == "schema": body["feature_schema_fingerprint"] = "changed"
    if changed == "grid": body["target_dates"] = {"1": "2026-11-29"}
    if changed == "lineage": fit["model"]["training_label_vintage_manifest_sha256"] = None
    if changed == "future": sources[0]["created_at_utc"] = tx.pp.iso(T + timedelta(seconds=1))
    request["sha256"] = tx.digest(body)
    with pytest.raises(ValueError):
        tx.verify_bound(fake, request, T)
