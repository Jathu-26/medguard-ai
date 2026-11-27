# Fix Official YGC Dataset Validation Failures

This plan outlines the root causes of the dataset extraction failures and the required fixes to address all 18 priorities listed by the user.

## Root Causes Discovered
1. **Missing JSON Schema in LLM Prompt**: The `OpenAIProvider` instructs the LLM to output JSON matching a schema, but *never actually provides the schema in the prompt*. The LLM guesses the structure, causing Pydantic validation to fail, which triggers the fallback that silently discards all extracted entities.
2. **Brittle Image Preprocessing**: The current `preprocess_image` applies a hardcoded 1.6x contrast and 1.4x sharpness to all images. This damages already-noisy scans. There is no fallback or adaptive multi-pass OCR.
3. **No Fallback OCR Confidence**: If `pytesseract` or `easyocr` succeeds but doesn't return confidence scores (or they aren't parsed), the confidence is effectively arbitrary or 0.
4. **Unknown Classification Halts Extraction**: Wait, actually, looking at `classifier.py`, `classify_document` returns `"Unknown – requires review"` if it doesn't match regexes. Then `processing_status` becomes `needs_review`. The entities *are* extracted and persisted, but because of the LLM JSON schema bug (or MockProvider being used), they were empty.
5. **Lab Extraction Regex Hardcoding**: The `MockProvider` and the LLM prompts were not robust enough for real lab formats (like "FBS 145 mg/dL" without reference ranges).
6. **Chat Alert Retrieval**: Chat only searches document text via vector/keyword. It doesn't query the `SafetyAlert` SQLite table to see if the rule engine already flagged a high-priority dosage conflict.
7. **Overpass 504 Timeout**: The provider search doesn't handle 504 Gateway Timeouts, lacks retries, and uses excessively large radiuses by default.

## Proposed Changes

### 1. Image Preprocessing & Multi-pass OCR (Priorities 2, 3, 4)
#### [MODIFY] `backend/app/document_processing/extractor.py`
- Update `preprocess_image` to generate multiple variations of the image (original, upscaled/grayscale, adaptive threshold).
- Implement multi-pass OCR in `_ocr_image_bytes`:
  - Pass 1: Original image.
  - Pass 2: Grayscale + upscale + contrast.
  - Pass 3: Adaptive thresholding.
  - Compare the passes by text length, dictionary word ratio, and medical token density to select the best OCR result.
- Calculate a heuristic OCR confidence based on the selected pass's text quality (word length, valid characters).

### 2. Structured Extraction & LLM Prompting (Priorities 6, 7, 8, 9)
#### [MODIFY] `backend/app/ai/provider.py`
- Fix the `OpenAIProvider` to inject `StructuredExtraction.model_json_schema()` into the system prompt.
- Update the prompt instructions to explicitly handle irregular prescriptions, missing dosages, unreferenced lab values, and allergy extraction (NKDA vs explicit).
- Add robust partial salvage during Pydantic validation: if the whole JSON fails, attempt to extract and persist valid sub-lists (like medications or labs) instead of returning an empty salvage object.
- Ensure `MockProvider` isn't silently masking failures by using strict regexes, though `OpenAIProvider` is the focus for real extraction.

### 3. Document Classification (Priority 5)
#### [MODIFY] `backend/app/document_processing/classifier.py`
- Improve keyword regexes to handle generic clinic notes and labs.
- Ensure that an "Unknown" classification does not artificially drop the document confidence to 0.

### 4. Chat + Safety Alert Integration (Priority 11)
#### [MODIFY] `backend/app/services/chat_service.py`
- In `answer_question`, before hitting the LLM with raw chunks, query the `SafetyAlert` table for the patient.
- If the question asks about "dosage conflict", "interaction", or "duplicate", inject the active `SafetyAlert` findings into the LLM context so it can reliably report them.

### 5. Overpass Reliability (Priorities 12, 13)
#### [MODIFY] `backend/app/services/provider_ranking_service.py` (or relevant Round 2 service)
- Add exponential backoff and retries (up to 3 times) for the Overpass API.
- Use a tiered search radius: start at 5km, expand to 10km, then 25km.
- Fallback to an alternate Overpass endpoint if the primary times out.

### 6. Unique Source Identification (Priority 10)
#### [MODIFY] `backend/app/services/processing_service.py`
- Update `persist_extraction` to store a unique label (e.g. `Patient Y / Year 2 / Prescription / {doc_id}`) rather than just the original filename.

## Verification Plan

### Automated Tests
- Run backend tests to ensure the new adaptive OCR and chat integration don't break existing functionality.
- Add new regression tests in `tests/` for the Overpass retry logic and the chat alert integration.

### Manual Verification
- Execute `python process_official_dataset.py` using Gemini / OpenAI API to rerun the entire official dataset from a clean state.
- Manually compare the extracted entities (medications, labs) for Patient X and Patient Y against the visual documents.
- Generate the final `YGC_DATASET_VALIDATION_REPORT.md` containing the rerun results.
