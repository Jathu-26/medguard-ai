"""Synthetic security regression tests."""
import io


def test_auth_and_patient_document_isolation(client):
    first = client.post("/api/patients", json={"name": "Synthetic One"})
    assert first.status_code == 201
    patient_id = first.json()["id"]
    upload = client.post(f"/api/patients/{patient_id}/documents", files={"files": ("note.txt", b"Synthetic note only", "text/plain")})
    assert upload.status_code == 201
    doc_id = upload.json()["documents"][0]["id"]
    second = client.post("/api/auth/register", json={"email": "other@example.invalid", "password": "Another strong password 123!"})
    assert second.status_code == 201
    client.headers["Authorization"] = "Bearer " + second.json()["access_token"]
    assert client.get("/api/patients").json() == []
    assert client.get(f"/api/patients/{patient_id}").status_code == 404
    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    assert client.get(f"/api/documents/{doc_id}/file").status_code == 404
    assert client.get(f"/api/patients/{patient_id}/chat/history").status_code == 404
    assert client.post("/api/provider-recommendations/specialty", json={"patient_id": patient_id}).status_code == 404


def test_upload_content_validation_and_auth(client):
    patient_id = client.post("/api/patients", json={"name": "Synthetic Two"}).json()["id"]
    assert client.post(f"/api/patients/{patient_id}/documents", files={"files": ("fake.pdf", b"not a PDF", "application/pdf")}).status_code == 400
    assert client.post(f"/api/patients/{patient_id}/documents", files={"files": ("fake.png", b"not an image", "image/png")}).status_code == 400
    client.headers.pop("Authorization")
    assert client.get("/api/patients").status_code == 401
    client.headers["Authorization"] = "Bearer invalid"
    assert client.get("/api/patients").status_code == 401


def test_refresh_rotation(client):
    login = client.post("/api/auth/login", json={"email": "test@example.invalid", "password": "Strong test password 123!"})
    assert login.status_code == 200
    old = login.cookies.get("medguard_refresh")
    rotated = client.post("/api/auth/refresh", cookies={"medguard_refresh": old})
    assert rotated.status_code == 200
    assert client.post("/api/auth/refresh", cookies={"medguard_refresh": old}).status_code == 401
