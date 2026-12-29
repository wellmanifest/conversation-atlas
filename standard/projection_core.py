"""Shared canonical JSON, schema IDs, and SHA-256 digest helpers for Atlas projectors."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

VIEW_SCHEMA = "wellmanifest.conversation-atlas/view/v1"
JOURNAL_REPORT_SCHEMA = "wellmanifest.conversation-atlas/projection-report/v1"
URTLOG_PARITY_REPORT_SCHEMA = "wellmanifest.conversation-atlas/urtlog-parity-report/v1"
HEX64_RE = re.compile(r"\A[0-9a-f]{64}\Z")


def canonical_json(value: Any) -> str:
    """Serialize value deterministically using sorted keys and compact separators."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    """Return lowercase 64-hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_canonical_hex(value: Any) -> str:
    """Return lowercase 64-hex SHA-256 digest of canonical JSON representation."""
    return sha256_text(canonical_json(value))


def sha256_canonical_prefixed(value: Any) -> str:
    """Return 'sha256:'-prefixed lowercase SHA-256 digest of canonical JSON."""
    return "sha256:" + sha256_canonical_hex(value)


def normalize_sha256_hex(digest: str) -> str:
    """Strip an optional 'sha256:' prefix and validate lowercase 64-hex digest."""
    if not isinstance(digest, str):
        raise TypeError("sha256 digest must be a string")
    raw = digest.removeprefix("sha256:")
    if HEX64_RE.fullmatch(raw) is None:
        raise ValueError(f"invalid sha256 digest: {digest}")
    return raw


def format_sha256_prefixed(digest: str) -> str:
    """Normalize a bare or prefixed SHA-256 digest into 'sha256:<64-hex>' form."""
    return "sha256:" + normalize_sha256_hex(digest)
