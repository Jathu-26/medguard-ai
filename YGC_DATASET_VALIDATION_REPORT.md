# YGC Official Dataset Validation Report

Validation date: 2026-08-18. The archive was processed through the real FastAPI patient, multipart-upload, background processing, analytics, and chat endpoints using a separate validation database. No demo records or manually injected clinical data were used.

## Dataset Summary

- Patients: 2 — Patient X and Patient Y (kept in separate profiles)
- Documents: 16 total — Patient X: 6; Patient Y: 10
- Formats: 7 PNG, 8 JPG, 1 JPEG; all are single-page raster scans/images (no PDF/text-PDF files)
- Grouping: three supplied Year folders per patient
- Quality: OCR text was recovered from every file (200–946 characters/page), but several scans have low confidence or unknown classification. The installed OCR path fell back from `pytesseract` to EasyOCR.

## Patient X Results

### Document Processing

| File | OCR/text | Extraction confidence | Status |
|---|---:|---:|---|
| Year 1/1.png | 941 chars | 64.0 | Needs Review — unknown classification |
| Year 1/2.png | 697 chars | 64.0 | Completed |
| Year 2/1.png | 651 chars | 64.0 | Completed |
| Year 2/2.png | 822 chars | 64.0 | Completed |
| Year 3/1.png | 802 chars | 64.0 | Completed |
| Year 3/2.png | 615 chars | 64.0 | Completed |

OCR confidence is not persisted in the document API response for this OCR fallback, so it is recorded as unavailable rather than invented.

### Structured Extraction / Timeline

**PARTIAL.** Six one-page timeline events were built and correctly remain inside Patient X. However, no medication, laboratory, or allergy entities were persisted from any Patient X file. Timeline dates are present but the UI source name is ambiguous because the supplied files repeat `1.png`/`2.png` across years. No claims about unreadable handwritten fields were made.

### Prescription Safety / Lab Trends

No valid alert detected in this dataset for Patient X. No repeated laboratory entities were extracted, therefore no lab trend was generated.

### Chat Validation

All six requested questions returned either the explicit insufficient-evidence response (44% confidence) or the cautious no-allergy-conflict response (66%). Disclaimers were present. Evidence citations used generic `uploaded record` labels and duplicate filenames, so evidence traceability is **PARTIAL**, not PASS.

## Patient Y Results

### Document Processing

| File | OCR/text | Extraction confidence | Status |
|---|---:|---:|---|
| Year 1/1.png | 475 chars | 51.5 | Needs Review |
| Year 1/2.png | 688 chars | 64.0 | Completed |
| Year 2/1.jpg | 946 chars | 64.0 | Completed |
| Year 2/2.jpg | 429 chars | 51.5 | Needs Review |
| Year 3/1.png | 186 chars | 69.5 | Completed |
| Year 3/2.jpg | 928 chars | 82.0 | Completed |
| Year 3/3.jpg | 928 chars | 82.0 | Completed |
| Year 3/4.jpg | 549 chars | 64.0 | Completed |
| Year 3/5.jpeg | 273 chars | 51.5 | Needs Review |
| Year 3/6.jpg | 200 chars | 51.5 | Needs Review |

### Structured Extraction / Timeline

**PARTIAL.** Ten events stayed isolated to Patient Y. Persisted medication data was limited to Amoxicillin (frequency BID, no dose) and multiple Aspirin records (one 100 mg, others with missing fields). No laboratories or allergies were extracted. Source pages are all page 1, which is correct for the supplied single-page images; source labels are still ambiguous for repeated base filenames.

### Prescription Safety

Actual generated alerts:

- High — Dosage Conflict, Aspirin, confidence 66%; source `2.jpg` and `3.jpg`, page 1.
- Medium — Duplicate Medication, Aspirin, confidence 78%; source `2.jpg` and `3.jpg`, page 1.
- Three Low missing-information alerts: missing Aspirin dose/frequency and missing Amoxicillin dose (48–50% confidence).

These findings are **PARTIAL**: the alerts are grounded in persisted extraction, but the repeated Aspirin items may reflect duplicate OCR/extraction of the same scanned content and require human review.

### Lab Trends

No laboratory entities or trends were extracted. Result: **FAIL for this dataset run**.

### Chat Validation

The duplicate-medicine question returned: “Yes, the following medicines appear in more than one record: Amoxicillin, Aspirin.” at 75% confidence with document snippets. Other requested questions returned the safe insufficient-evidence response (44%) or a cautious no-allergy-conflict answer (66%). Disclaimers were present. The dosage-conflict chat answer did not surface the persisted High alert, so chat validation is **PARTIAL**.

## Round 2 Trigger Validation

**Triggered.** Patient Y generated a real High dosage-conflict alert at 66% confidence. The internal specialty endpoint returned Pharmacist with General practitioner fallback and professional-review-required true.

Real Nominatim geocoding for Jaffna succeeded. The following real Overpass request returned HTTP 504; MedGuard returned the safe 503 directory-unavailable state and did not fabricate any provider. Therefore map, phone, website, radius-expansion, fallback-provider, and no-result behavior were not live-verified in this run.

## Failures and Bugs Fixed

- **Fixed:** uncertain documents were previously recorded `completed`. The pipeline now records low-confidence/unknown-classification documents as `needs_review` with a professional-review message. Rerun result: 5 documents correctly marked Needs Review.
- Structured extraction missed all Patient X entities and all lab/allergy entities for both patients.
- `ocr_confidence` is not exposed for the fallback OCR path.
- Repeated upload base names make source-document labels ambiguous across supplied Year folders.
- Live Overpass provider search failed with HTTP 504 during validation.

## Final Dataset Score

| Area | Score |
|---|---:|
| OCR reliability | 6/10 |
| Structured extraction | 2/10 |
| Timeline correctness | 4/10 |
| Prescription cross-checking | 5/10 |
| Lab trend analysis | 0/10 |
| Cross-document reasoning | 3/10 |
| Evidence correctness | 3/10 |
| Round 2 trigger flow | 4/10 |

## Final Verdict

**FAIL**

The real files are accepted and safely processed, and the high-risk trigger/specialty mapping work. However, the official dataset run does not meet the required extraction, lab-trend, evidence-traceability, chat, and live-provider-search reliability thresholds.
