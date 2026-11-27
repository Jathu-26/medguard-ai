# Round 1 Requirement Audit

Audit date: 2026-08-18. Status reflects code inspection and automated tests, not unverified claims.

| Requirement | Existing implementation / API / UI | Test | Status | Fix required / final verification |
|---|---|---|---|---|
| Multi-document input | `/api/patients/{id}/documents`; `/upload` queue | `test_ocr_and_docs.py` | PASS | Verify browser flow at release |
| OCR and processing | PyMuPDF/Pillow/Tesseract extractor, page cache | `test_ocr_and_docs.py` | PASS WITH LIMITATIONS | Needs installed Tesseract for scanned documents |
| Structured extraction | Pydantic `StructuredExtraction`, repair/safe partial persistence | pipeline tests | PASS | Validate with representative records |
| Patient timeline | scoped visits in `analytics_service` | `test_full_clinical_pipeline.py` | PASS | Verified no cross-visit contamination |
| Prescription checks | deterministic `medical_rules.engine` | `test_rules_engine.py` | PASS | Dataset is intentionally limited |
| Normalisation | brand/generic and lab aliases | rule/pipeline tests | PASS | Extend mappings as needed |
| Interaction data | local deterministic knowledge data | rule tests | PASS WITH LIMITATIONS | UI must retain limited-coverage disclosure |
| Lab trends | `calculate_lab_trends` and `/lab-trends` | pipeline tests | PASS WITH LIMITATIONS | No unit conversion beyond compatible units |
| Cross-document QA | page retrieval and grounded response | pipeline tests | PASS WITH LIMITATIONS | Semantic embeddings depend on configured provider |
| Confidence / safety / evidence | schemas, evidence pages, disclaimer UI | pipeline tests | PASS | Manual UI confirmation required |
| Full frontend / real jobs | Next pages and job polling | frontend build | PASS WITH LIMITATIONS | Browser E2E is still required |

No blocking Round 1 code defect was found during this audit. The documented environmental and data-coverage limits remain non-blocking for the competition demo.
