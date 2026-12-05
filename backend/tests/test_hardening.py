"""Regression tests for revocation, roles, durable jobs, and alert history."""
from datetime import timedelta
import base64
import os
import pytest
from app.core.auth import make_access_token
from app.models import MedicalDocument, Medication, Patient, ProcessingJob, SafetyAlert
from app.models.base import utcnow
from app.models.auth import User
from app.services.job_service import enqueue, recover_stale, run_one
from app.services.processing_service import rerun_rules_for_patient
from app.core.config import get_settings
from app.core.storage import seal, open_bytes, readable_path


def test_logout_revokes_access_immediately(client):
    old = client.headers["Authorization"]
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/patients", headers={"Authorization": old}).status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_reviewer_cannot_change_patient_but_can_review(client, db_session):
    owner = db_session.query(User).filter(User.email == "test@example.invalid").one()
    owner.role = "clinical_reviewer"
    db_session.commit()
    client.headers["Authorization"] = "Bearer " + make_access_token(owner)
    patient = Patient(name="Synthetic reviewer patient", owner_id=owner.id)
    db_session.add(patient)
    db_session.commit()
    assert client.get(f"/api/patients/{patient.id}").status_code == 200
    assert client.post("/api/patients", json={"name": "Denied"}).status_code == 403
    alert = SafetyAlert(patient_id=patient.id, title="Synthetic review alert", category="Test", risk_level="High", active=True)
    db_session.add(alert)
    db_session.commit()
    endpoint = f"/api/patients/{patient.id}/alerts/{alert.id}/review"
    assert client.patch(endpoint, json={"status": "dismissed"}).status_code == 422
    assert client.patch(endpoint, json={"status": "dismissed", "reason": "Synthetic duplicate entry"}).status_code == 200
    assert len(client.get(endpoint.replace("/review", "/reviews")).json()) == 1


def test_queue_recovery_duplicate_prevention_and_worker(client, db_session):
    patient_id = client.post("/api/patients", json={"name": "Synthetic queue patient"}).json()["id"]
    upload = client.post(f"/api/patients/{patient_id}/documents", files={"files": ("sample.txt", b"Prescription: Metformin 500mg daily.", "text/plain")})
    doc_id = upload.json()["documents"][0]["id"]
    first = client.post(f"/api/documents/{doc_id}/process").json()
    second = client.post(f"/api/documents/{doc_id}/process").json()
    assert first["job_id"] == second["job_id"]
    job = db_session.get(ProcessingJob, first["job_id"])
    assert job.status == "queued"
    job.status = "processing"
    job.attempts = 1
    job.lease_until = utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert recover_stale(db_session) == 1
    assert db_session.get(ProcessingJob, job.id).status == "queued"
    result = run_one(db_session, "synthetic-worker")
    assert result.id == job.id
    assert result.status == "completed"
    assert db_session.get(MedicalDocument, doc_id).processing_status == "completed"


def test_alert_rerun_preserves_id_and_review_history(client, db_session):
    owner = db_session.query(User).filter(User.email == "test@example.invalid").one()
    patient = Patient(name="Synthetic alert patient", owner_id=owner.id)
    db_session.add(patient)
    db_session.flush()
    db_session.add(Medication(patient_id=patient.id, name_as_written="SyntheticMed", dose=None, frequency=None))
    db_session.commit()
    rerun_rules_for_patient(db_session, patient.id)
    alert = db_session.query(SafetyAlert).filter(SafetyAlert.patient_id == patient.id).first()
    assert alert is not None
    result = client.patch(f"/api/patients/{patient.id}/alerts/{alert.id}/review", json={"status": "reviewed"})
    assert result.status_code == 200
    rerun_rules_for_patient(db_session, patient.id)
    db_session.refresh(alert)
    assert alert.active is True
    assert alert.review_status == "reviewed"
    assert len(client.get(f"/api/patients/{patient.id}/alerts/{alert.id}/reviews").json()) == 1


def test_authenticated_storage_detects_tampering(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "storage_encryption_key", base64.b64encode(os.urandom(32)).decode())
    plain = b"Synthetic medical document"
    encrypted = seal(plain)
    assert encrypted != plain
    assert open_bytes(encrypted) == plain
    with pytest.raises(Exception):
        open_bytes(encrypted[:-1] + bytes([encrypted[-1] ^ 1]))
    path = tmp_path / "doc.enc"
    path.write_bytes(encrypted)
    with readable_path(path, "doc.txt") as temporary:
        assert temporary.read_bytes() == plain
    assert not temporary.exists()


def test_ip_limit_blocks_repeated_unknown_account_attempts(client):
    for index in range(20):
        response = client.post("/api/auth/login", json={"email": "unknown@example.invalid", "password": "Synthetic password 1234"})
        assert response.status_code == 401, index
    assert client.post("/api/auth/login", json={"email": "test@example.invalid", "password": "Strong test password 123!"}).status_code == 429


def test_admin_can_assign_legacy_patient_and_change_role(client, db_session):
    admin = User(email="admin@example.invalid", password_hash="unused", role="administrator")
    reviewer = User(email="reviewer@example.invalid", password_hash="unused", role="healthcare_professional")
    legacy = Patient(name="Synthetic legacy patient", owner_id=None)
    db_session.add_all([admin, reviewer, legacy])
    db_session.commit()
    client.headers["Authorization"] = "Bearer " + make_access_token(admin)
    assert any(row["id"] == legacy.id for row in client.get("/api/admin/unassigned-patients").json())
    assert client.patch(f"/api/admin/patients/{legacy.id}/owner", json={"owner_id": reviewer.id}).status_code == 200
    assert client.patch(f"/api/admin/users/{reviewer.id}", json={"role": "clinical_reviewer"}).status_code == 200
    db_session.refresh(reviewer)
    assert reviewer.role == "clinical_reviewer"
    client.headers["Authorization"] = "Bearer " + make_access_token(reviewer)
    assert client.get(f"/api/patients/{legacy.id}").status_code == 200
    assert client.get("/api/admin/users").status_code == 403
