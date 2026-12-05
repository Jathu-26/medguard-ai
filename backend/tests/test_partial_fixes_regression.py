"""Regression tests verifying all repaired partial/broken clinical, UI-contract, and operational features."""
from __future__ import annotations

from pathlib import Path
from app.ai.provider import MockProvider
from app.core.auth import make_access_token
from app.medical_rules.engine import run_all_checks
from app.medical_rules.normalisation import convert_lab_value
from app.models import LabResult, MedicalDocument, Medication, Patient, SafetyAlert
from app.models.auth import User
from app.services import provider_recommendation_service as provider_svc
from app.services.analytics_service import build_timeline_events, get_lab_trends, get_overview, get_timeline
from app.services.chat_service import _get_patient_clinical_summary
from app.services.job_service import run_one
from app.services.processing_service import process_document, rerun_rules_for_patient


def test_patient_profile_known_allergies_trigger_rules_and_overview(client, db_session):
    """Patient-level known_allergies must drive rule-engine allergy checks and overview summary."""
    created = client.post("/api/patients", json={"name": "Allergy Profile Patient", "allergies": ["Penicillin"]})
    assert created.status_code == 201
    patient_id = created.json()["id"]

    upload = client.post(
        f"/api/patients/{patient_id}/documents",
        files={"files": ("rx.txt", b"PRESCRIPTION\nDate: 2025-02-01\nAmoxicillin 500 mg TID\n", "text/plain")},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["documents"][0]["id"]
    client.post(f"/api/documents/{doc_id}/process")
    job = run_one(db_session, "test-worker")
    assert job is not None and job.status == "completed"

    alerts = client.get(f"/api/patients/{patient_id}/alerts").json()
    assert any(a["category"] == "Allergy Conflict" and "Amoxicillin" in a["title"] for a in alerts)

    overview = client.get(f"/api/patients/{patient_id}/overview").json()
    assert "Penicillin" in overview["known_allergies"]


def test_cross_class_allergies_and_expanded_interactions():
    """Cross-class allergy detection and expanded knowledge base interactions must fire reliably."""
    # Aspirin allergy vs Ibuprofen (NSAID class), Penicillin allergy vs Cephalexin (1st-gen ceph), Sulfa vs Bactrim
    meds = [
        {"normalised_name": "Ibuprofen", "dose": "400 mg", "frequency": "TID", "status": "active", "source_document": "d1"},
        {"normalised_name": "Cephalexin", "dose": "500 mg", "frequency": "QID", "status": "active", "source_document": "d2"},
        {"normalised_name": "Sulfamethoxazole", "dose": "800 mg", "frequency": "BID", "status": "active", "source_document": "d3"},
        {"normalised_name": "Simvastatin", "dose": "40 mg", "frequency": "once daily", "status": "active", "source_document": "d4"},
        {"normalised_name": "Amiodarone", "dose": "200 mg", "frequency": "once daily", "status": "active", "source_document": "d4"},
        {"normalised_name": "Lisinopril", "dose": "10 mg", "frequency": "once daily", "status": "active", "source_document": "d5"},
        {"normalised_name": "Spironolactone", "dose": "25 mg", "frequency": "once daily", "status": "active", "source_document": "d5"},
    ]
    allergies = [
        {"substance": "Aspirin", "source_document": "profile"},
        {"substance": "Penicillin", "source_document": "profile"},
        {"substance": "Sulfa drugs", "source_document": "profile"},
    ]
    alerts = run_all_checks(meds, allergies)
    titles = " | ".join(a["title"] for a in alerts)
    assert "Ibuprofen" in titles
    assert "Cephalexin" in titles
    assert "Sulfamethoxazole" in titles
    assert any(a["category"] == "Drug Interaction" and "Simvastatin" in a["title"] and "Amiodarone" in a["title"] for a in alerts)
    assert any(a["category"] == "Drug Interaction" and "Lisinopril" in a["title"] and "Spironolactone" in a["title"] for a in alerts)


def test_dosage_and_frequency_normalisation_avoids_false_conflicts():
    """Equivalent doses (1 g == 1000 mg), equivalent frequencies (BID == twice daily), and discontinued meds must not false-trigger."""
    meds = [
        {"normalised_name": "Metformin", "dose": "1 g", "frequency": "BID", "status": "active", "source_document": "d1"},
        {"normalised_name": "Metformin", "dose": "1000 mg", "frequency": "twice daily", "status": "active", "source_document": "d2"},
        {"normalised_name": "Warfarin", "dose": "5 mg", "frequency": "once daily", "status": "active", "source_document": "d3"},
        {"normalised_name": "Ibuprofen", "dose": "400 mg", "frequency": "PRN", "status": "discontinued", "source_document": "d1"},
    ]
    alerts = run_all_checks(meds, [])
    assert not any(a["category"] == "Dosage Conflict" for a in alerts)
    assert not any(a["category"] == "Drug Interaction" for a in alerts)


def test_lab_unit_conversion_and_reference_ranges(db_session):
    """Glucose in mmol/L must convert accurately to mg/dL and expose normal_range_min/max."""
    val, unit, compat = convert_lab_value("Blood Glucose", 7.5, "mmol/L", "mg/dL")
    assert compat is True
    assert unit == "mg/dL"
    assert 134.0 <= val <= 136.0

    # Unknown unit must NOT be silently overwritten
    orig_val, orig_unit, orig_compat = convert_lab_value("Blood Glucose", 7.5, "weirdUnit", "mg/dL")
    assert orig_compat is False
    assert orig_val == 7.5
    assert orig_unit == "weirdUnit"

    patient = Patient(name="Unit Conversion Patient")
    db_session.add(patient)
    db_session.commit()
    db_session.add_all([
        LabResult(patient_id=patient.id, test_name_as_written="Blood Glucose", normalised_test_name="Blood Glucose", value=7.5, unit="mmol/L", status="High", date="2025-01-01"),
        LabResult(patient_id=patient.id, test_name_as_written="Blood Glucose", normalised_test_name="Blood Glucose", value=160.0, unit="mg/dL", status="High", date="2025-02-01"),
    ])
    db_session.commit()

    trends = get_lab_trends(db_session, patient.id)
    assert len(trends) == 1
    assert trends[0].unit == "mg/dL"
    assert trends[0].normal_range_min == 70.0
    assert trends[0].normal_range_max == 140.0
    assert trends[0].points[0].value > 130.0
    assert trends[0].trend_direction == "increasing"


def test_chat_session_persistence_citations_and_active_alerts_only(client, db_session):
    """Chat returns session_id, persists history across requests, and excludes inactive alerts from context."""
    demo = client.post("/api/demo/patient").json()
    patient_id = demo["id"]

    # Add an archived/inactive alert and confirm clinical summary excludes it
    inactive = SafetyAlert(
        patient_id=patient_id,
        title="Archived Fake Alert XYZ",
        category="Test",
        risk_level="High",
        active=False,
    )
    db_session.add(inactive)
    db_session.commit()
    summary = _get_patient_clinical_summary(db_session, patient_id)
    assert "Archived Fake Alert XYZ" not in summary

    # Timeline supporting_text should be populated for demo documents
    timeline = client.get(f"/api/patients/{patient_id}/timeline").json()
    assert len(timeline) >= 4
    assert all(ev.get("supporting_text") for ev in timeline)

    # Chat returns session_id and structured {document, snippet, page} evidence
    ans = client.post(f"/api/patients/{patient_id}/chat", json={"question": "What medications is this patient taking?"}).json()
    assert ans.get("session_id")
    assert len(ans.get("evidence", [])) >= 1
    assert "document" in ans["evidence"][0] and "snippet" in ans["evidence"][0]

    # Calling history without session_id restores the latest session
    hist = client.get(f"/api/patients/{patient_id}/chat/history").json()
    assert hist["session_id"] == ans["session_id"]
    assert len(hist["messages"]) == 2


def test_clinical_reviewer_can_review_clinician_patient_and_admin_audit_logs(client, db_session):
    """Care-team assignment grants least-privilege read/review access to clinical_reviewer without transferring ownership."""
    created = client.post("/api/patients", json={"name": "Clinician Owned Patient"}).json()
    patient_id = created["id"]
    alert = SafetyAlert(patient_id=patient_id, title="High Risk Finding", category="Drug Interaction", risk_level="High", active=True)
    db_session.add(alert)

    reviewer = User(email="reviewer2@example.invalid", password_hash="unused", role="clinical_reviewer")
    admin = User(email="admin2@example.invalid", password_hash="unused", role="administrator")
    db_session.add_all([reviewer, admin])
    db_session.commit()

    clinician_header = client.headers["Authorization"]

    # Before assignment, clinical_reviewer cannot see or access another clinician's patient (least privilege)
    client.headers["Authorization"] = "Bearer " + make_access_token(reviewer)
    assert client.get("/api/patients").json() == []
    assert client.get(f"/api/patients/{patient_id}").status_code == 404

    # Clinician assigns clinical_reviewer to the patient's care team without transferring ownership
    client.headers["Authorization"] = clinician_header
    assign = client.post(f"/api/patients/{patient_id}/reviewers", json={"reviewer_email": "reviewer2@example.invalid"})
    assert assign.status_code == 201
    listed = client.get(f"/api/patients/{patient_id}/reviewers").json()
    assert len(listed) == 1 and listed[0]["email"] == "reviewer2@example.invalid"

    # Assigned reviewer can now read the patient and submit alert review, but still cannot mutate or access admin APIs
    client.headers["Authorization"] = "Bearer " + make_access_token(reviewer)
    assert any(p["id"] == patient_id for p in client.get("/api/patients").json())
    assert client.get(f"/api/patients/{patient_id}").status_code == 200
    assert client.patch(f"/api/patients/{patient_id}/alerts/{alert.id}/review", json={"status": "confirmed", "reason": "Verified"}).status_code == 200
    assert client.delete(f"/api/patients/{patient_id}").status_code == 403
    assert client.get("/api/admin/audit-logs").status_code == 403

    # Clinician still owns patient and can revoke reviewer access immediately
    client.headers["Authorization"] = clinician_header
    assert client.delete(f"/api/patients/{patient_id}/reviewers/{reviewer.id}").status_code == 204
    client.headers["Authorization"] = "Bearer " + make_access_token(reviewer)
    assert client.get(f"/api/patients/{patient_id}").status_code == 404

    # Admin can inspect audit logs (including assignment/removal) and worker health
    client.headers["Authorization"] = "Bearer " + make_access_token(admin)
    logs = client.get("/api/admin/audit-logs").json()
    assert isinstance(logs, list) and any(entry["action"] == "patient_reviewer_assign" for entry in logs)
    assert any(entry["action"] == "patient_reviewer_remove" for entry in logs)
    wh = client.get("/api/admin/worker-health").json()
    assert "queued_jobs" in wh and "active_workers" in wh


def test_delete_patient_cleans_disk_files_and_demo_files_isolated(client, db_session):
    """Deleting a patient removes uploaded files from disk, and demo patients own isolated copies."""
    demo1 = client.post("/api/demo/patient").json()["id"]
    demo2 = client.post("/api/demo/patient").json()["id"]
    doc1 = db_session.query(MedicalDocument).filter(MedicalDocument.patient_id == demo1).first()
    doc2 = db_session.query(MedicalDocument).filter(MedicalDocument.patient_id == demo2).first()
    assert doc1 is not None and doc2 is not None
    assert doc1.stored_path != doc2.stored_path
    p1 = Path(doc1.stored_path)
    p2 = Path(doc2.stored_path)
    assert p1.exists() and p2.exists()

    assert client.delete(f"/api/patients/{demo1}").status_code == 204
    assert not p1.exists()
    assert p2.exists()


def test_mock_provider_no_fabrications_and_provider_url_sanitization(monkeypatch):
    """MockProvider must not fabricate doses/allergies/glucose, and provider search rejects unsafe website URLs."""
    provider = MockProvider()
    extracted = provider.extract_structured(
        "Patient notes: No allergy to penicillin. Takes Metformin. Discussed glucose monitoring.",
        "note.txt",
    )
    assert extracted["patient"]["allergies"] == []
    assert extracted["lab_results"] == []
    assert extracted["medications"][0]["dose"] is None
    assert extracted["medications"][0]["frequency"] is None

    # Specialty query must target pharmacy for Pharmacist and strip unsafe javascript: URLs
    q = provider_svc._build_overpass_query("Pharmacist", 9.66, 80.01, 5)
    assert "pharmacy" in q
    provider_svc._cache.clear()
    monkeypatch.setattr(provider_svc, "_geocode", lambda client, location: {"lat": "6.92", "lon": "79.86", "display_name": "Colombo"})
    monkeypatch.setattr(provider_svc, "_query_providers", lambda client, specialty, lat, lon, radius: [
        {"lat": 6.921, "lon": 79.861, "tags": {"name": "XSS Clinic", "healthcare": "clinic", "website": "javascript:alert(1)"}},
        {"lat": 6.922, "lon": 79.862, "tags": {"name": "Safe Pharmacy", "amenity": "pharmacy", "website": "https://safe.example"}},
    ])
    from app.schemas.provider_recommendation import ProviderSearchRequest
    res = provider_svc.search_providers(ProviderSearchRequest(specialty="Pharmacist", location="Colombo", availability_preference="Today"))
    provider_svc._cache.clear()
    by_name = {p.name: p for p in res.providers}
    assert by_name["XSS Clinic"].website is None
    assert by_name["Safe Pharmacy"].website == "https://safe.example"


def test_document_extracted_text_search_and_rule_provenance(client, db_session):
    """GET /patients/{id}/documents returns extracted_text and supports ?q= search; alerts carry structured rule_id/provenance."""
    demo = client.post("/api/demo/patient").json()
    patient_id = demo["id"]

    docs = client.get(f"/api/patients/{patient_id}/documents").json()
    assert len(docs) == 4
    assert all(d.get("extracted_text") for d in docs)

    # Search by text inside the document body (not in filename)
    filtered = client.get(f"/api/patients/{patient_id}/documents", params={"q": "unstable blood pressure"}).json()
    assert len(filtered) == 1
    assert filtered[0]["original_name"] == "visit4_discharge.txt"

    # Alerts should carry structured rule_id and non-"unverified" provenance
    alerts = client.get(f"/api/patients/{patient_id}/alerts").json()
    assert len(alerts) >= 1
    interaction = next(a for a in alerts if a["category"] == "Drug Interaction")
    assert interaction["rule_id"].startswith("mg.interaction.")
    assert interaction["rule_version"] == "2.0"
    assert interaction["rule_verification"] == "reference_sourced"


def test_knowledge_base_has_50_plus_interactions_and_external_connector(monkeypatch):
    """Local clinical knowledge base provides 50+ interactions, and DRUG_INTERACTION_API_KEY connector works when configured."""
    from app.medical_rules import external_client, knowledge
    from app.core.config import get_settings

    assert len(knowledge.DRUG_INTERACTIONS) >= 50
    # Verify every interaction pair references valid drugs in MEDICINE_MAP
    for a, b in knowledge.DRUG_INTERACTIONS:
        assert a in knowledge.MEDICINE_MAP, f"Missing {a} from MEDICINE_MAP"
        assert b in knowledge.MEDICINE_MAP, f"Missing {b} from MEDICINE_MAP"

    # Verify external drug interaction connector when configured
    external_client._CACHE.clear()
    monkeypatch.setattr(get_settings(), "drug_interaction_api_key", "synthetic-test-key")
    monkeypatch.setattr(get_settings(), "drug_interaction_api_url", "https://clinical.example.invalid/interactions")

    class _FakeResp:
        def raise_for_status(self):
            pass
        def json(self):
            return {
                "interaction": {
                    "risk": "High",
                    "description": "Synthetic external drug interaction detected.",
                    "rule_id": "ext.r1",
                    "source": "Synthetic Drug DB",
                }
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url, params=None, headers=None):
            assert headers["Authorization"] == "Bearer synthetic-test-key"
            return _FakeResp()

    monkeypatch.setattr(external_client.httpx, "Client", _FakeClient)
    alerts = run_all_checks(
        [
            {"name_as_written": "RareDrugA", "status": "active", "source_document": "d1"},
            {"name_as_written": "RareDrugB", "status": "active", "source_document": "d2"},
        ],
        [],
    )
    ext = [a for a in alerts if a.get("rule_verification") == "external_api"]
    assert len(ext) == 1
    assert ext[0]["rule_id"] == "ext.r1"
    external_client._CACHE.clear()


def test_vector_database_connector_patient_scoping(monkeypatch):
    """VECTOR_DATABASE_URL connector strictly filters results by patient_id."""
    import httpx
    from app.services import chat_service
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "vector_database_url", "https://vector.example.invalid")

    class _FakeResp:
        def raise_for_status(self):
            pass
        def json(self):
            return {
                "results": [
                    {"payload": {"patient_id": "p-target", "document": "rx.txt", "page": 2, "text": "Allowed patient snippet"}},
                    {"payload": {"patient_id": "p-other", "document": "other.txt", "page": 1, "text": "Leaked snippet must be dropped"}},
                ]
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def post(self, url, json=None):
            assert json["filter"]["patient_id"] == "p-target"
            return _FakeResp()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    hits = chat_service._vector_search("p-target", [0.1, 0.2], 5)
    assert len(hits) == 1
    assert hits[0]["text"] == "Allowed patient snippet"
    assert hits[0]["retrieval_method"] == "vector_store"
