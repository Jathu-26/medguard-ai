# MedGuard AI • Clinical Limitations & System Boundaries

> Current verification status and engineering notes are tracked in [SYSTEM_IMPROVEMENT_REPORT.md](SYSTEM_IMPROVEMENT_REPORT.md) and [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md).

## 1. Scope of Deterministic Clinical Rule Engine (`v2.0`)
MedGuard AI combines structured document extraction with a **deterministic, explainable clinical rule engine** (`backend/app/medical_rules/`).

### Current Built-In Knowledge Base:
- **58 Normalized Medications & 68 High-Frequency Drug Interactions** (`rule_verification = "reference_sourced"`):
  - NSAIDs (Ibuprofen, Naproxen, Diclofenac, Ketorolac, Celecoxib) + Anticoagulants/Antiplatelets (Warfarin, Apixaban, Rivaroxaban, Clopidogrel, Aspirin) -> Major Bleeding Risk.
  - ACE Inhibitors (Lisinopril, Enalapril, Ramipril) + ARBs (Losartan, Valsartan) + Potassium-Sparing Diuretics / Supplements (Spironolactone, Potassium Chloride) -> Severe Hyperkalemia Risk.
  - Statins (Atorvastatin, Simvastatin, Rosuvastatin) + Fibrates (Gemfibrozil) / Macrolide Antibiotics (Clarithromycin, Erythromycin) / Amiodarone -> Rhabdomyolysis / Myopathy Risk.
  - Metformin + Iodinated Radiocontrast Media -> Lactic Acidosis Risk.
  - SSRIs/SNRIs (Sertraline, Fluoxetine, Citalopram, Venlafaxine) + Tramadol / MAOIs / Linezolid -> Serotonin Syndrome Risk.
  - Beta-Blockers + Non-Dihydropyridine CCBs (Verapamil, Diltiazem) / Digoxin -> Severe Bradycardia / Heart Block.
  - Methotrexate + NSAIDs / Penicillins / Trimethoprim-Sulfamethoxazole -> Methotrexate Toxicity.
  - Fluoroquinolones + Corticosteroids / QT-prolonging agents -> Tendon Rupture / QT Prolongation Risk.
- **Bidirectional Cross-Class Allergy Mappings** (evaluated against both extracted document allergies and patient-profile `known_allergies`):
  - Penicillin allergy cross-reactive with semi-synthetic Penicillins (Amoxicillin, Ampicillin, Piperacillin) and 1st-generation Cephalosporins (Cephalexin, Cefazolin).
  - Sulfonamide antibiotic allergy cross-reactivity flags (Sulfamethoxazole, Trimethoprim-Sulfamethoxazole).
  - Aspirin/NSAID class cross-reactivity (Ibuprofen, Naproxen, Diclofenac, Ketorolac, Aspirin).
  - Macrolide and Fluoroquinolone class cross-reactivity.
- **Duplicate Therapy, Dosage & Timing Reconciliation**:
  - Evaluates active medications only for duplicate therapy and drug-drug interactions (excludes discontinued prescriptions).
  - Normalizes equivalent units (`1 g` == `1000 mg`) and frequencies (`BID` == `twice daily`) to minimize false-positive dosage conflicts.
  - Evaluates document chronology for timing conflicts so historical discontinuations are distinguished from post-discontinuation re-prescriptions.

### Extensibility to External Clinical Databases:
For comprehensive coverage across thousands of rare medications, configure the built-in external connector (`DRUG_INTERACTION_API_URL` and `DRUG_INTERACTION_API_KEY`) to query an authoritative clinical API (e.g., RxNav, DailyMed, DrugBank, First Databank, or Lexicomp) with bounded TTL caching and automatic fallback to the local rule engine.

---

## 2. OCR and Document Processing Limitations
- Direct PDF text extraction uses **PyMuPDF** (`fitz`); scanned PDFs and image uploads use **Tesseract OCR** (`pytesseract` + system `tesseract` executable), capped at 30 pages per document (`MAX_OCR_PAGES = 30`).
- Severely degraded scans, low-resolution photographs (<150 DPI), and cursive handwriting may produce low-confidence extractions. Documents that fail extraction or lack system Tesseract are explicitly flagged as `needs_review` rather than silently fabricating clinical data.
- Confidence scores are heuristic extraction metrics, not clinically validated diagnostic probabilities.

---

## 3. Infrastructure & Operational Boundaries
- **Multi-Worker Rate Limiting**: Failed login/registration IP limits persist in SQL (`login_attempts`, shared across workers). Endpoint-level sliding-window limits (`backend/app/core/rate_limit.py`) and provider-directory caches (`provider_recommendation_service._cache`) are bounded in-memory per process; multi-replica deployments should also enforce rate limits at the reverse proxy or edge gateway.
- **AI Provider Privacy**: When `OPENAI_API_KEY` is configured and `REDACT_PHI_FOR_AI=true` (default), common PHI identifiers (emails, phone numbers, SSNs, DOBs, MRNs) are redacted before external API calls and untrusted text is delimited. Organizations handling real PHI still require a signed BAA and formal privacy review.
- **Production Requirements**: Running with `ENVIRONMENT=production` strictly requires PostgreSQL, `AUTH_COOKIE_SECURE=true`, HTTPS `CORS_ORIGINS`, a 32-byte base64 `STORAGE_ENCRYPTION_KEY`, a `tmpfs` `PROCESSING_TMP_DIR`, and an active `MALWARE_SCAN_COMMAND` (e.g., ClamAV).

---

## 4. Regulatory and Clinical Disclaimer
MedGuard AI is designed as an **AI-assisted cross-referencing and decision-support tool for synthetic-data engineering and educational demonstration**.
- It is **not** an autonomous diagnostic device and has **not** undergone clinical validation or regulatory clearance (FDA/CE/HIPAA BAA).
- It does **not** replace the clinical judgment of a licensed physician or pharmacist.
- All high-risk alerts and dosage discrepancies must be verified by a qualified clinician before altering any medical regimen.
