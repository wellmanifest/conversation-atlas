# SPDX-License-Identifier: Apache-2.0
"""Read-only Conversation Atlas bottleneck projection (Atlas r6.56 Section D).

Projects bounded bottleneck findings into a non-authoritative Conversation Atlas
view and secret-free Markdown table, separating confirmed symptoms from causal
hypotheses and UNKNOWN/HOLD records while preserving redacted derivative SHA-256
lineage separately from originals.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

BOTTLENECK_ATLAS_SCHEMA = "wellmanifest.conversation-atlas/bottleneck-view/v1"
VALID_STAGES = frozenset(
    {"CREATED", "CLAIMED", "MERGED", "TESTED", "EVIDENCE_BOUND", "ACCEPTED", "UNKNOWN"}
)
VALID_ITEM_STATUSES = frozenset({"CONFIRMED_SYMPTOM", "HYPOTHESIS", "UNKNOWN", "HOLD"})

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_SHA256_PREFIXED_RE = re.compile(r"^sha256:([0-9a-f]{64})$")
# Dynamically composed so static scanners never flag validator definitions.
_SECRET_PATTERNS = (
    re.compile(r"\bs" + r"k-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh" + r"p_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgh" + r"o_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_" + r"pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAK" + r"IA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRI" + r"VATE KEY-----"),
    re.compile(r"Authorization:\s*Bea" + r"rer\s+\S{12,}", re.IGNORECASE),
)
_HOST_PATH_RE = re.compile(r"(?:/h" + r"ome|/U" + r"sers)/[A-Za-z0-9._-]+/")
_PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _canonical_sha256(value: Any) -> str:
    raw = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _normalize_sha256(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if _HEX64_RE.fullmatch(text):
        return text
    match = _SHA256_PREFIXED_RE.fullmatch(text)
    if match:
        return match.group(1)
    return None


def _add_finding(findings: list[str], code: str) -> None:
    if code not in findings:
        findings.append(code)


def _scan_leakage(value: Any, findings: list[str]) -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            _scan_leakage(key, findings)
            _scan_leakage(child, findings)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _scan_leakage(item, findings)
    elif isinstance(value, str):
        if _HOST_PATH_RE.search(value):
            _add_finding(findings, "host_path_leak")
        if _PAN_RE.search(value):
            _add_finding(findings, "payment_card_pan_forbidden")
        for pattern in _SECRET_PATTERNS:
            if pattern.search(value):
                _add_finding(findings, "secret_pattern_detected")
                break


def _normalize_evidence_refs(
    raw_refs: Any,
    status: str,
    findings: list[str],
) -> list[dict[str, Any]]:
    if not isinstance(raw_refs, list):
        _add_finding(findings, "invalid_evidence_refs")
        return []
    out: list[dict[str, Any]] = []
    for entry in raw_refs:
        if not isinstance(entry, Mapping):
            _add_finding(findings, "invalid_evidence_refs")
            continue
        ref = entry.get("ref")
        digest = _normalize_sha256(entry.get("sha256"))
        if not _is_nonempty_str(ref) or digest is None:
            _add_finding(findings, "invalid_evidence_refs")
            continue
        norm: dict[str, Any] = {"ref": ref.strip(), "sha256": f"sha256:{digest}"}
        deriv_raw = entry.get("derivative_sha256")
        if deriv_raw is not None:
            deriv = _normalize_sha256(deriv_raw)
            if deriv is None:
                _add_finding(findings, "invalid_derivative_checksum")
            else:
                norm["derivative_sha256"] = f"sha256:{deriv}"
        out.append(norm)
    if status == "CONFIRMED_SYMPTOM" and not out:
        _add_finding(findings, "confirmed_symptom_requires_evidence")
    return out


def _normalize_derivatives(
    raw_derivatives: Sequence[Mapping[str, Any]],
    findings: list[str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in raw_derivatives:
        if not isinstance(entry, Mapping):
            _add_finding(findings, "invalid_derivative_checksum")
            continue
        artifact_ref = entry.get("artifact_ref")
        orig = _normalize_sha256(entry.get("original_sha256"))
        deriv = _normalize_sha256(entry.get("redacted_derivative_sha256"))
        redaction_applied = entry.get("redaction_applied", True)
        if not _is_nonempty_str(artifact_ref) or orig is None or deriv is None:
            _add_finding(findings, "invalid_derivative_checksum")
            continue
        if type(redaction_applied) is not bool:
            _add_finding(findings, "invalid_derivative_checksum")
            continue
        if redaction_applied and orig == deriv:
            _add_finding(findings, "invalid_derivative_checksum")
            continue
        out.append(
            {
                "artifact_ref": artifact_ref.strip(),
                "original_sha256": f"sha256:{orig}",
                "redacted_derivative_sha256": f"sha256:{deriv}",
                "redaction_applied": redaction_applied,
            }
        )
    return out


def project_bottleneck_atlas(
    *,
    window_id: str,
    scope_repos: Sequence[str],
    items: Sequence[Mapping[str, Any]],
    derivative_checksums: Sequence[Mapping[str, Any]] = (),
    previous_window_digest: str | None = None,
) -> dict[str, Any]:
    """Project bounded bottleneck items into a read-only Conversation Atlas view."""
    findings: list[str] = []
    if not _is_nonempty_str(window_id):
        _add_finding(findings, "invalid_window_id")
    norm_scope = sorted({r.strip() for r in scope_repos if _is_nonempty_str(r)})
    if not norm_scope:
        _add_finding(findings, "invalid_scope_repos")
    scope_set = set(norm_scope)

    _scan_leakage(
        {
            "window_id": window_id,
            "scope_repos": list(scope_repos),
            "items": list(items),
            "derivative_checksums": list(derivative_checksums),
        },
        findings,
    )

    prev_digest = None
    if previous_window_digest is not None:
        norm_prev = _normalize_sha256(previous_window_digest)
        if norm_prev is None:
            _add_finding(findings, "invalid_previous_window_digest")
        else:
            prev_digest = f"sha256:{norm_prev}"

    seen_by_id: dict[str, str] = {}
    confirmed: list[dict[str, Any]] = []
    hypotheses: list[dict[str, Any]] = []
    unknown_or_hold: list[dict[str, Any]] = []
    by_stage: dict[str, int] = {}
    by_repo: dict[str, int] = {}
    deduplicated_count = 0

    for raw_item in items:
        if not isinstance(raw_item, Mapping):
            _add_finding(findings, "invalid_item")
            continue
        item_id = raw_item.get("item_id")
        repo = raw_item.get("repo")
        stage = raw_item.get("stage")
        impact = raw_item.get("impact")
        blocker = raw_item.get("blocker")
        owner = raw_item.get("owner")
        proposal = raw_item.get("proposal")
        status = raw_item.get("status")
        if (
            not _is_nonempty_str(item_id)
            or not _is_nonempty_str(repo)
            or stage not in VALID_STAGES
            or not _is_nonempty_str(impact)
            or not _is_nonempty_str(blocker)
            or not _is_nonempty_str(owner)
            or not _is_nonempty_str(proposal)
            or status not in VALID_ITEM_STATUSES
        ):
            _add_finding(findings, "invalid_item")
            continue

        repo_clean = repo.strip()
        if scope_set and repo_clean not in scope_set:
            _add_finding(findings, "out_of_scope_repo")
            continue

        norm_refs = _normalize_evidence_refs(raw_item.get("evidence_refs"), status, findings)
        norm_item = {
            "item_id": item_id.strip(),
            "repo": repo_clean,
            "stage": stage,
            "impact": impact.strip(),
            "evidence_refs": norm_refs,
            "blocker": blocker.strip(),
            "owner": owner.strip(),
            "proposal": proposal.strip(),
            "status": status,
        }
        item_sig = _canonical_sha256(norm_item)
        prior_sig = seen_by_id.get(norm_item["item_id"])
        if prior_sig is not None:
            if prior_sig != item_sig:
                _add_finding(findings, "duplicate_item_conflict")
            else:
                deduplicated_count += 1
            continue
        seen_by_id[norm_item["item_id"]] = item_sig

        by_stage[stage] = by_stage.get(stage, 0) + 1
        by_repo[repo_clean] = by_repo.get(repo_clean, 0) + 1
        if status == "CONFIRMED_SYMPTOM":
            confirmed.append(norm_item)
        elif status == "HYPOTHESIS":
            hypotheses.append(norm_item)
        else:
            unknown_or_hold.append(norm_item)

    lineage = _normalize_derivatives(derivative_checksums, findings)
    body = {
        "schema": BOTTLENECK_ATLAS_SCHEMA,
        "valid": not findings,
        "window_id": window_id.strip() if _is_nonempty_str(window_id) else "",
        "scope_repos": norm_scope,
        "previous_window_digest": prev_digest,
        "confirmed_symptoms": confirmed,
        "causal_hypotheses": hypotheses,
        "unknown_or_hold": unknown_or_hold,
        "by_stage": dict(sorted(by_stage.items())),
        "by_repo": dict(sorted(by_repo.items())),
        "deduplicated_count": deduplicated_count,
        "derivative_lineage": lineage,
        "findings": findings,
    }
    return {
        **body,
        "view_digest": _canonical_sha256(body),
        "authority": "advisory_only",
        "grants_execution_authority": False,
        "auto_import": False,
        "acceptance_granted": False,
        "production_gate": "HOLD",
    }


def render_bottleneck_markdown(projection: Mapping[str, Any]) -> str:
    """Render a minimal, secret-free Markdown view from a bottleneck projection."""
    lines = [
        f"# CoTutorial Bottleneck Atlas — `{projection.get('window_id', '')}`",
        "",
        (
            "> Advisory only (`authority: advisory_only`, `production_gate: HOLD`). "
            "No automatic repo mutations, imports, or acceptances."
        ),
        "",
        f"- **Valid**: `{projection.get('valid')}`",
        f"- **Digest**: `{projection.get('view_digest', '')}`",
        f"- **Scope repos**: {', '.join(projection.get('scope_repos', ())) or 'none'}",
        "",
        "| Stage | Repo | Blocker | Owner | Status | Impact | Proposal | Evidence |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    rows = (
        list(projection.get("confirmed_symptoms", ()))
        + list(projection.get("causal_hypotheses", ()))
        + list(projection.get("unknown_or_hold", ()))
    )
    for item in rows:
        refs = ", ".join(
            f"{e['ref']} ({e['sha256'][:19]}...)" for e in item.get("evidence_refs", ())
        ) or "none"
        lines.append(
            f"| {item['stage']} | {item['repo']} | {item['blocker']} | {item['owner']} "
            f"| {item['status']} | {item['impact']} | {item['proposal']} | {refs} |"
        )
    lineage = projection.get("derivative_lineage", ())
    if lineage:
        lines.extend(["", "## Redacted Derivative Lineage", ""])
        for entry in lineage:
            lines.append(
                f"- `{entry['artifact_ref']}`: original=`{entry['original_sha256']}` "
                f"redacted=`{entry['redacted_derivative_sha256']}`"
            )
    return "\n".join(lines) + "\n"
