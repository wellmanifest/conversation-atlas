"""Shared secret and PII detection/redaction core for Conversation Atlas projectors."""

from __future__ import annotations

import re

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bgho_[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{10,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?!\d{4}-\d{2}-\d{2}(?:[T\s]|$))"
    r"(?:\+\d[\d\s\-()]{7,}\d|\(\d{2,4}\)[\d\s\-]{6,}\d|\d{3}[\s\-]\d{3}[\s\-]\d{3,4})"
    r"(?!\w)"
)
SECRET_PII_PATTERNS: tuple[re.Pattern[str], ...] = (*SECRET_PATTERNS, EMAIL_RE, PHONE_RE)


def contains_secret_or_pii(text: str) -> bool:
    """Return True if text matches any shared secret, email, or phone pattern."""
    return any(pattern.search(text) is not None for pattern in SECRET_PII_PATTERNS)


def redact_summary(text: str) -> tuple[str, int]:
    """Replace secret literals, emails, and phone numbers with [REDACTED]."""
    redactions = 0
    sanitized = str(text)
    for pattern in SECRET_PII_PATTERNS:
        sanitized, count = pattern.subn("[REDACTED]", sanitized)
        redactions += count
    return sanitized, redactions
