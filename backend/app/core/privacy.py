"""PHI de-identification and untrusted-input delimiting before external LLM calls."""
from __future__ import annotations

import re

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?!\d)")
_LABELED_NAME_RE = re.compile(r"(?im)^(\s*(?:patient(?:\s+name)?|full\s+name|name)\s*[:=]\s*)(.+)$")
_LABELED_DOB_RE = re.compile(r"(?im)^(\s*(?:date\s+of\s+birth|dob|birth\s*date)\s*[:=]\s*)(.+)$")
_LABELED_ID_RE = re.compile(r"(?im)^(\s*(?:mrn|medical\s+record\s+(?:no|number|#)|patient\s+id|ssn|national\s+id|address|street)\s*[:=]\s*)(.+)$")


def redact_phi(text: str) -> str:
    """Redact common direct personal identifiers while preserving clinical data (meds, labs, allergies, dates)."""
    if not text:
        return text
    redacted = _SSN_RE.sub("[REDACTED_SSN]", text)
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", redacted)
    redacted = _PHONE_RE.sub("[REDACTED_PHONE]", redacted)
    redacted = _LABELED_NAME_RE.sub(r"\1[REDACTED_NAME]", redacted)
    redacted = _LABELED_DOB_RE.sub(r"\1[REDACTED_DOB]", redacted)
    redacted = _LABELED_ID_RE.sub(r"\1[REDACTED_ID]", redacted)
    return redacted


def wrap_untrusted(tag: str, content: str) -> str:
    """Wrap untrusted text in explicit XML-like boundaries and neutralize closing-tag injection."""
    safe = (content or "").replace(f"</{tag}>", f"&lt;/{tag}&gt;")
    return f"<{tag}>\n{safe}\n</{tag}>"
