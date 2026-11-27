"""Run the official YGC archive through MedGuard's real HTTP application flow."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "dataset-validation-input" / "DataSet YGC26"
OUT = ROOT / "ygc_dataset_validation.json"
os.environ["DATABASE_URL"] = "sqlite:///./ygc_dataset_validation.db"
os.environ["UPLOAD_DIR"] = "validation-uploads"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def main() -> None:
    db_file = Path("ygc_dataset_validation.db")
    if db_file.exists(): db_file.unlink()
    if Path("validation-uploads").exists(): shutil.rmtree("validation-uploads")
    result: dict = {"patients": {}, "questions": {}}
    with TestClient(app) as client:
        for directory in sorted(INPUT.iterdir()):
            if not directory.is_dir(): continue
            patient_name = directory.name.title()
            patient = client.post("/api/patients", json={"name": patient_name}).json()
            files = sorted(p for p in directory.rglob("*") if p.is_file())
            docs = []
            for path in files:
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                response = client.post(f"/api/patients/{patient['id']}/documents", files=[("files", (path.name, path.read_bytes(), mime))])
                response.raise_for_status()
                doc = response.json()["documents"][0]
                job = client.post(f"/api/documents/{doc['id']}/process").json()
                status = client.get(f"/api/processing/{job['job_id']}").json()
                detail = client.get(f"/api/documents/{doc['id']}").json()
                pages = client.get(f"/api/documents/{doc['id']}/pages").json()
                docs.append({"dataset_path": str(path.relative_to(INPUT)), "document": detail, "job": status, "pages": pages})
            pid = patient["id"]
            result["patients"][patient_name] = {
                "id": pid, "documents": docs,
                "timeline": client.get(f"/api/patients/{pid}/timeline").json(),
                "alerts": client.get(f"/api/patients/{pid}/alerts").json(),
                "trends": client.get(f"/api/patients/{pid}/lab-trends").json(),
            }
            queries = ["Which medicines changed between visits?", "Was the same medicine prescribed more than once?", "Were there any dosage conflicts?", "Which findings have low confidence?", "Did any allergy conflict with a later prescription?", "How did repeated lab results change over time?"]
            result["questions"][patient_name] = [{"question": q, "answer": client.post(f"/api/patients/{pid}/chat", json={"question": q}).json()} for q in queries]
    OUT.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(OUT)


if __name__ == "__main__": main()
