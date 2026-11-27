"""Text extraction from PDFs and images, with OCR fallback."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def _extract_pdf_pymupdf(path: Path) -> list[str]:
    """Extract text per page using PyMuPDF."""
    import fitz  # PyMuPDF

    pages: list[str] = []
    doc = fitz.open(str(path))
    for page in doc:
        pages.append(page.get_text("text") or "")
    doc.close()
    return pages


def _extract_pdf_pypdf(path: Path) -> list[str]:
    """Fallback extraction using pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return pages


def _heuristic_confidence(text: str) -> float:
    """Calculate a conservative OCR confidence heuristic."""
    if not text.strip():
        return 0.0
    
    # Text length component
    length_score = min(len(text) / 20.0, 40.0)
    
    # Valid words component
    import re
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text)
    word_count = len(words)
    word_score = min(word_count * 2.0, 40.0)
    
    # Medical tokens component
    medical_tokens = ['mg', 'ml', 'tab', 'cap', 'dr', 'patient', 'diagnosis', 'date', 'refill', 'daily', 'twice', 'blood', 'test', 'result', 'range']
    med_matches = sum(1 for token in medical_tokens if token.lower() in text.lower())
    med_score = min(med_matches * 5.0, 20.0)
    
    # Noise penalty
    noise_chars = len(re.findall(r'[^a-zA-Z0-9\s.,:;()/-]', text))
    noise_ratio = noise_chars / max(len(text), 1)
    penalty = min(noise_ratio * 100.0, 30.0)
    
    return round(max(5.0, min(95.0, length_score + word_score + med_score - penalty)), 1)


def _ocr_single_pass(image_bytes: bytes, engine: str, config: str = "") -> str:
    """Run a single OCR pass on the image bytes."""
    try:
        import io
        from PIL import Image
        import pytesseract

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        text = pytesseract.image_to_string(img, config=config)
        return text.strip()
    except Exception as e:
        logger.debug("pytesseract pass failed: %s", e)
        pass

    try:
        import easyocr
        import numpy as np
        from PIL import Image

        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        img = Image.open(__import__("io").BytesIO(image_bytes)).convert("RGB")
        arr = np.array(img)
        result = reader.readtext(arr, detail=0, paragraph=True)
        return "\n".join(result).strip()
    except Exception as exc:
        logger.debug("easyocr pass failed: %s", exc)
        return ""


def _ocr_image_bytes(image_bytes: bytes) -> str:
    """Multi-pass OCR with adaptive preprocessing to find the best result."""
    
    # Pass 1: Original image with Exif orientation only
    pass1_bytes = preprocess_image(image_bytes, mode='basic')
    text1 = _ocr_single_pass(pass1_bytes, "tesseract", config="--psm 1 --oem 3")
    if not text1:
        text1 = _ocr_single_pass(pass1_bytes, "tesseract", config="--psm 3")
        
    score1 = _heuristic_confidence(text1)
    
    # If Pass 1 is excellent, stop early
    if score1 > 85.0:
        return text1

    # Pass 2: Enhanced contrast, grayscale
    pass2_bytes = preprocess_image(image_bytes, mode='enhanced')
    text2 = _ocr_single_pass(pass2_bytes, "tesseract", config="--psm 1 --oem 3")
    if not text2:
        text2 = _ocr_single_pass(pass2_bytes, "tesseract", config="--psm 3")
        
    score2 = _heuristic_confidence(text2)

    # Pass 3: Adaptive threshold / binarization
    pass3_bytes = preprocess_image(image_bytes, mode='binarize')
    text3 = _ocr_single_pass(pass3_bytes, "tesseract", config="--psm 1 --oem 3")
    if not text3:
        text3 = _ocr_single_pass(pass3_bytes, "tesseract", config="--psm 3")
        
    score3 = _heuristic_confidence(text3)

    # Compare and return best
    results = [(text1, score1), (text2, score2), (text3, score3)]
    results.sort(key=lambda x: x[1], reverse=True)
    
    best_text = results[0][0]
    best_score = results[0][1]
    
    if not best_text.strip():
        logger.warning("All OCR passes failed or returned empty text.")
        
    return best_text


def _ocr_pdf_page(page_image_bytes: bytes) -> str:
    return _ocr_image_bytes(page_image_bytes)


def extract_text(path: Path, mime_type: str | None = None) -> tuple[list[str], str, bool]:
    """Extract per-page text from a file.

    Returns (pages, method, ocr_used).
    """
    suffix = path.suffix.lower()
    pages: list[str] = []
    method = "text-extraction"
    ocr_used = False

    if suffix == ".pdf":
        try:
            pages = _extract_pdf_pymupdf(path)
            method = "pymupdf"
        except Exception:
            try:
                pages = _extract_pdf_pypdf(path)
                method = "pypdf"
            except Exception as exc:
                logger.warning("PDF text extraction failed for %s: %s", path.name, exc)
                pages = []
                method = "ocr"

        # If PDF yielded no usable text, try OCR on rendered pages
        if not any(p.strip() for p in pages):
            ocr_used = True
            method = "ocr"
            pages = _ocr_pdf(path)
    elif suffix in {".jpg", ".jpeg", ".png"}:
        ocr_used = True
        method = "ocr"
        text = _ocr_image_bytes(path.read_bytes())
        pages = [text]
    elif suffix == ".txt":
        pages = [path.read_text(encoding="utf-8", errors="ignore")]
        method = "plaintext"
    else:
        pages = [""]
        method = "unsupported"

    return pages, method, ocr_used


def _ocr_pdf(path: Path) -> list[str]:
    """Render each PDF page to an image and OCR it."""
    try:
        import fitz

        pages: list[str] = []
        doc = fitz.open(str(path))
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            pages.append(_ocr_image_bytes(img_bytes))
        doc.close()
        return pages
    except Exception as exc:  # pragma: no cover
        logger.warning("PDF OCR failed for %s: %s", path.name, exc)
        return [""] * 1


def preprocess_image(image_bytes: bytes, mode: str = 'basic') -> bytes:
    """Correct orientation, contrast, and noise for better OCR. Returns PNG bytes."""
    try:
        from PIL import Image, ImageEnhance, ImageOps

        img = Image.open(__import__("io").BytesIO(image_bytes)).convert("RGB")
        img = ImageOps.exif_transpose(img)
        
        if mode == 'basic':
            # Just rotation/orientation and save
            pass
        elif mode == 'enhanced':
            img = ImageOps.grayscale(img)
            img = ImageEnhance.Contrast(img).enhance(1.5)
            img = ImageEnhance.Sharpness(img).enhance(1.5)
        elif mode == 'binarize':
            img = ImageOps.grayscale(img)
            # Simple thresholding
            img = img.point(lambda p: p > 128 and 255)
            
        out = __import__("io").BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()
    except Exception:  # pragma: no cover
        return image_bytes
