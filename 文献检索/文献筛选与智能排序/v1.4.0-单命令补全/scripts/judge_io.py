#!/usr/bin/env python3
"""Optional Agent reading: load one JSON array, gate every quote, audit coverage.

Division of labour (docs/METHOD.md §11):

  * the evaluator Agent (the LLM that runs this Skill) *may* read each
    candidate's title + abstract and report, per criterion, a three-value state
    plus a six-slot profile -- always with a **verbatim** quote;
  * this module never calls a model.  It only (a) loads one optional JSON array,
    (b) verifies every quote against the raw field, fail-closed, and
    (c) counts what survived.  Tiers, scores, k, ties and dedup stay
    deterministic and stay in tier.py / rank.py / dedup.py.

Everything the Agent writes (optionally) lives in ``<work>/judge/judgments.json``
-- a JSON array, never a ``.jsonl`` stream.  A record with no usable judgment is
handled by the unchanged v1.1.0 keyword grid, so ``run.py`` always lands a
complete ``result.json`` -- with or without a model.  v1.4.0 also enforces the
monotonic rule at the merge site (``match.merge_judgment_monotonic``): the
reading may only fill ``unknown``, never overturn a grid decision.

Gate rules (docs/CODEBOOK.md §6):

  * ``state`` is one of match / mismatch / unknown; a missing criterion entry
    is unknown.
  * ``match`` and ``mismatch`` need a quote that is a whitespace-normalised
    substring of the record's **abstract**; a quote that only appears in the
    title is demoted to ``unknown`` with ``title_only=true`` (the codebook
    rule "a title alone is never a match").
  * a quote that does not verify is dropped, the entry becomes ``unknown``,
    ``quote_verified=false`` and ``quote_rejected`` lands in ``evidence_flags``.

Module-level constants are code constants, not hidden state: the same
judgments.json always produces the same result.json.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from normalize import ABSTRACT_KEYS, TITLE_KEYS, norm_ws, text_of
from profile import DESIGN_ORDER

JUDGE_DIRNAME = "judge"
JUDGMENTS_FILE = "judgments.json"

STATES = ("match", "mismatch", "unknown")
PROFILE_SLOTS = ("population", "design", "intervention", "outcome", "year", "species")
SPECIES_VALUES = ("human", "animal", "cell", "material", "unknown")
DESIGN_VALUES = tuple(DESIGN_ORDER)

_EVIDENCE_STATES = ("match", "mismatch")


class JudgeInputError(Exception):
    """Raised when the judge directory cannot be written."""


# --------------------------------------------------------------------------
# paths
# --------------------------------------------------------------------------


def judge_dir(work: Path) -> Path:
    return Path(work) / JUDGE_DIRNAME


# --------------------------------------------------------------------------
# load the optional Agent reading (single JSON array, no .jsonl anywhere)
# --------------------------------------------------------------------------


def judgments_path(work: Path) -> Path:
    return judge_dir(work) / JUDGMENTS_FILE


def load_judgments(work: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Return ({doc_id: judgment}, errors) from ``<work>/judge/judgments.json``.

    Accepted shapes: a JSON array of judgment objects, or an object with a
    ``judgments`` array.  A missing file is not an error (that is the normal
    deterministic mode).  Malformed entries are reported, never fatal.
    """
    path = judgments_path(work)
    judgments: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, Any]] = []
    if not path.is_file():
        return judgments, errors
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"{type(exc).__name__}: {exc}"})
        return judgments, errors
    rows = obj.get("judgments") if isinstance(obj, dict) else obj
    if not isinstance(rows, list):
        errors.append({"path": str(path), "kind": "judgment_parse", "detail": "root is not a JSON array"})
        return judgments, errors
    for index, entry in enumerate(rows):
        if not isinstance(entry, dict):
            errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"entry {index}: not an object"})
            continue
        doc_id = entry.get("doc_id")
        if not isinstance(doc_id, str) or not doc_id.strip():
            errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"entry {index}: missing doc_id"})
            continue
        if doc_id in judgments:
            errors.append({"path": str(path), "kind": "judgment_duplicate", "detail": f"entry {index}: duplicate doc_id {doc_id}"})
            continue
        judgments[doc_id] = entry
    return judgments, errors


# --------------------------------------------------------------------------
# quote gate
# --------------------------------------------------------------------------


def _shingle_present(needle: str, haystack: str, width: int = 25, step: int = 5) -> bool:
    """True when some width-char window of needle occurs in haystack."""
    if not needle or not haystack:
        return False
    if len(needle) <= width:
        return needle in haystack
    for i in range(0, len(needle) - width + 1, step):
        if needle[i : i + width] in haystack:
            return True
    return needle[-width:] in haystack


def verify_quote(quote: Any, title: str, abstract: str) -> tuple[bool, str, str | None]:
    """(ok, reason, field). field is 'abstract' or 'title' when the quote resolves."""
    if not isinstance(quote, str) or not quote.strip():
        return False, "empty_quote", None
    nq = norm_ws(quote)
    if nq and nq in norm_ws(abstract):
        return True, "", "abstract"
    if nq and nq in norm_ws(title):
        return True, "", "title"
    if _shingle_present(nq, norm_ws(abstract)) or _shingle_present(nq, norm_ws(title)):
        return False, "paraphrase_not_verbatim", None
    return False, "not_in_source", None


def _raw_span(field: str, quote: str) -> tuple[int, int] | None:
    idx = field.find(quote)
    if idx < 0:
        return None
    return idx, idx + len(quote)


def build_locator(base: str, field: str, field_text: str, quote: str) -> str:
    span = _raw_span(field_text, quote)
    if base:
        loc = f"{base}.{field}"
    else:
        loc = field
    if span is not None:
        loc += f"#chars={span[0]}-{span[1]}"
    return loc


def _as_value(raw: Any) -> str | None:
    if isinstance(raw, str):
        value = raw.strip()
        return value or None
    if isinstance(raw, (int, float)):
        return str(raw)
    return None


def _has_any_content(judgment: dict[str, Any]) -> bool:
    """True when the entry actually reports something (state or profile value)."""
    for item in judgment.get("criteria_hits") or []:
        if isinstance(item, dict) and item.get("state") in STATES:
            return True
    profile = judgment.get("profile")
    if isinstance(profile, dict):
        for slot in PROFILE_SLOTS:
            item = profile.get(slot)
            if isinstance(item, dict) and _as_value(item.get("value")) is not None:
                return True
            if isinstance(item, str) and item.strip():
                return True
    return False


def gate_record(rec: dict[str, Any], criteria: list[dict[str, Any]], judgment: dict[str, Any] | None) -> dict[str, Any]:
    """Verify one judgment. Fail-closed: nothing unverified reaches the tier grid."""
    doc_id = rec["_doc_id"]
    title = rec.get("_title") or ""
    abstract = rec.get("_abstract") or ""
    base = rec.get("_base_locator") or ""

    gated: dict[str, Any] = {
        "doc_id": doc_id,
        "accepted": False,
        "reason": "",
        "profile": {},
        "criteria": {},
        "evidence_flags": [],
        "quotes_checked": 0,
        "quotes_rejected": 0,
        "criteria_from_model": 0,
        "criteria_missing": [],
    }

    if not isinstance(judgment, dict):
        gated["reason"] = "no_judgment"
        return gated

    has_criteria = isinstance(judgment.get("criteria_hits"), list)
    has_profile = isinstance(judgment.get("profile"), dict)
    if not has_criteria and not has_profile:
        gated["reason"] = "judgment_unusable"
        gated["evidence_flags"].append("judgment_unusable")
        return gated

    # an untouched template line (or a blank judgement) must never pass as a
    # reading: no reported state and no profile value means "no judgment"
    if not _has_any_content(judgment):
        gated["reason"] = "judgment_empty"
        gated["evidence_flags"].append("judgment_empty")
        return gated

    gated["accepted"] = True
    gated["reason"] = "judgment_loaded"

    # ---- criteria ----
    reported: dict[str, dict[str, Any]] = {}
    if has_criteria:
        for item in judgment["criteria_hits"]:
            if not isinstance(item, dict):
                continue
            cid = item.get("id")
            if isinstance(cid, str) and cid not in reported:
                reported[cid] = item

    known_ids = {c["id"] for c in criteria}
    for extra in sorted(set(reported) - known_ids):
        gated["evidence_flags"].append(f"unknown_criterion_ignored:{extra}")

    for criterion in criteria:
        cid = criterion["id"]
        item = reported.get(cid)
        if item is None:
            gated["criteria"][cid] = {"state": "unknown", "quote": None, "locator": None,
                                      "quote_verified": None, "title_only": False, "rejected": False}
            gated["criteria_missing"].append(cid)
            continue
        state = item.get("state")
        if state not in STATES:
            gated["criteria"][cid] = {"state": "unknown", "quote": None, "locator": None,
                                      "quote_verified": None, "title_only": False, "rejected": False}
            gated["evidence_flags"].append(f"bad_state_ignored:{cid}")
            continue
        if state not in _EVIDENCE_STATES:
            gated["criteria"][cid] = {"state": "unknown", "quote": None, "locator": None,
                                      "quote_verified": None, "title_only": False, "rejected": False}
            continue

        quote = item.get("quote")
        gated["quotes_checked"] += 1
        ok, reason, field = verify_quote(quote, title, abstract)
        if not ok:
            gated["quotes_rejected"] += 1
            gated["evidence_flags"].append("quote_rejected")
            gated["evidence_flags"].append(f"quote_rejected:{cid}:{reason}")
            gated["criteria"][cid] = {"state": "unknown", "quote": None, "locator": None,
                                      "quote_verified": False, "title_only": False, "rejected": True}
            continue
        if field != "abstract":
            # codebook: a title alone is never a match; all evidence must come from the abstract
            gated["criteria"][cid] = {"state": "unknown", "quote": None, "locator": None,
                                      "quote_verified": None, "title_only": True, "rejected": False}
            gated["evidence_flags"].append(f"title_only_evidence:{cid}")
            continue
        gated["criteria_from_model"] += 1
        gated["criteria"][cid] = {
            "state": state,
            "quote": quote,
            "locator": build_locator(base, "abstract", abstract, quote),
            "quote_verified": True,
            "title_only": False,
            "rejected": False,
        }

    # ---- profile ----
    raw_profile = judgment.get("profile") if has_profile else {}
    for slot in PROFILE_SLOTS:
        if slot == "year":
            continue
        item = raw_profile.get(slot) if isinstance(raw_profile, dict) else None
        if item is None:
            continue
        if isinstance(item, str):
            item = {"value": item, "quote": None}
        if not isinstance(item, dict):
            continue
        value = _as_value(item.get("value"))
        if value is None or value.lower() == "unknown":
            gated["profile"][slot] = {"value": None, "quote": None, "locator": None, "verified": True, "abstain": True}
            continue
        quote = item.get("quote")
        if not isinstance(quote, str) or not quote.strip():
            # no quote claimed -> nothing to verify -> keep the keyword value
            gated["evidence_flags"].append(f"profile_slot_no_quote:{slot}")
            continue
        gated["quotes_checked"] += 1
        ok, reason, field = verify_quote(quote, title, abstract)
        if not ok:
            gated["quotes_rejected"] += 1
            gated["evidence_flags"].append("quote_rejected")
            gated["evidence_flags"].append(f"quote_rejected:profile.{slot}:{reason}")
            gated["profile"][slot] = {"value": None, "quote": None, "locator": None, "verified": False, "abstain": False}
            continue
        if field != "abstract":
            gated["profile"][slot] = {"value": None, "quote": None, "locator": None, "verified": False, "abstain": False}
            gated["evidence_flags"].append(f"title_only_evidence:profile.{slot}")
            continue
        gated["profile"][slot] = {
            "value": value,
            "quote": quote,
            "locator": build_locator(base, "abstract", abstract, quote),
            "verified": True,
            "abstain": False,
        }

    gated["evidence_flags"] = sorted(set(gated["evidence_flags"]))
    return gated


# --------------------------------------------------------------------------
# profile merge (model values replace keyword values, slot by slot)
# --------------------------------------------------------------------------


def merge_profile(kw_profile: dict[str, Any], gated: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    """Overlay verified model slots on the keyword profile; recompute completeness."""
    profile = copy.deepcopy(kw_profile)
    slots = gated.get("profile") or {}

    pop = slots.get("population")
    if pop:
        if pop.get("abstain"):
            profile["population"] = {"text": None, "terms": [], "evidence": None,
                                     "locator": (profile.get("population") or {}).get("locator")}
        elif pop.get("verified") and pop.get("value"):
            profile["population"] = {
                "text": pop["value"],
                "terms": [pop["value"]],
                "evidence": pop.get("quote"),
                "locator": pop.get("locator") or (profile.get("population") or {}).get("locator"),
            }

    design = slots.get("design")
    if design:
        if design.get("abstain"):
            profile["design"] = {"value": "unknown", "evidence": None,
                                 "locator": (profile.get("design") or {}).get("locator")}
        elif design.get("verified") and design.get("value") in DESIGN_VALUES:
            profile["design"] = {"value": design["value"], "evidence": design.get("quote"),
                                 "locator": design.get("locator") or (profile.get("design") or {}).get("locator")}

    for slot in ("intervention", "outcome"):
        item = slots.get(slot)
        if not item:
            continue
        if item.get("abstain"):
            profile[slot] = {"terms": [], "evidence": None,
                             "locator": (profile.get(slot) or {}).get("locator")}
        elif item.get("verified") and item.get("value"):
            profile[slot] = {"terms": [item["value"]], "evidence": item.get("quote"),
                             "locator": item.get("locator") or (profile.get(slot) or {}).get("locator")}

    species = slots.get("species")
    if species:
        if species.get("abstain"):
            profile["species"] = "unknown"
        elif species.get("verified") and species.get("value") in SPECIES_VALUES:
            profile["species"] = species["value"]

    # year is record metadata; the model never overrides it
    profile["year"] = record.get("_year")

    filled = sum(
        [
            bool(profile.get("design", {}).get("value") not in (None, "", "unknown")),
            bool(profile.get("species") not in (None, "", "unknown")),
            bool(profile.get("population", {}).get("terms")),
            bool(profile.get("intervention", {}).get("terms")),
            bool(profile.get("outcome", {}).get("terms")),
            profile.get("year") is not None,
        ]
    )
    profile["profile_completeness"] = round(filled / 6.0, 2)
    return profile


# --------------------------------------------------------------------------
# coverage audit
# --------------------------------------------------------------------------


def coverage(records: list[dict[str, Any]], gated_by_doc: dict[str, dict[str, Any]], used: dict[str, str]) -> dict[str, Any]:
    model = sum(1 for r in records if used.get(r["_doc_id"]) == "model")
    fallback = sum(1 for r in records if used.get(r["_doc_id"]) != "model")
    checked = sum(g.get("quotes_checked", 0) for g in gated_by_doc.values())
    rejected = sum(g.get("quotes_rejected", 0) for g in gated_by_doc.values())
    return {
        "records": len(records),
        "model": model,
        "script_fallback": fallback,
        "quotes_checked": checked,
        "quotes_rejected": rejected,
    }
