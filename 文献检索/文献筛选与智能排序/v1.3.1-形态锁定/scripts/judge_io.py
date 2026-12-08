#!/usr/bin/env python3
"""Judgment in the loop: prepare the reading pack, gate quotes, audit coverage.

Division of labour (docs/METHOD.md §11):

  * the evaluator Agent (the LLM that runs this Skill) reads each candidate's
    title + abstract and reports, per criterion, a three-value state plus a
    six-slot profile -- always with a **verbatim** quote;
  * this module never calls a model.  It only (a) writes the reading pack,
    (b) verifies every quote against the raw field, fail-closed, and
    (c) counts what survived.  Tiers, scores, k, ties and dedup stay
    deterministic and stay in tier.py / rank.py / dedup.py.

Everything the Agent writes lives in ``<work>/judge/judgments.jsonl``.  A record
with no usable judgment is handled by the unchanged v1.1.0 keyword grid, so
``run.py`` always lands a complete ``result.json`` -- with or without a model.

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
judgments.jsonl always produces the same result.json.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from normalize import ABSTRACT_KEYS, TITLE_KEYS, norm_ws, text_of
from profile import DESIGN_ORDER

JUDGE_DIRNAME = "judge"
RECORDS_FILE = "records.jsonl"
TEMPLATE_FILE = "judgments.template.jsonl"
BATCHES_FILE = "BATCHES.md"
JUDGMENTS_FILE = "judgments.jsonl"
BATCH_SIZE = 8

STATES = ("match", "mismatch", "unknown")
PROFILE_SLOTS = ("population", "design", "intervention", "outcome", "year", "species")
SPECIES_VALUES = ("human", "animal", "cell", "material", "unknown")
DESIGN_VALUES = tuple(DESIGN_ORDER)
FIXTURE_LABEL = "EXAMPLE fixture only - not an official contest case and not a formal answer"

_EVIDENCE_STATES = ("match", "mismatch")


class JudgeInputError(Exception):
    """Raised when the judge directory cannot be written."""


# --------------------------------------------------------------------------
# paths
# --------------------------------------------------------------------------


def judge_dir(work: Path) -> Path:
    return Path(work) / JUDGE_DIRNAME


def records_path(work: Path) -> Path:
    return judge_dir(work) / RECORDS_FILE


def template_path(work: Path) -> Path:
    return judge_dir(work) / TEMPLATE_FILE


def batches_path(work: Path) -> Path:
    return judge_dir(work) / BATCHES_FILE


def judgments_path(work: Path) -> Path:
    return judge_dir(work) / JUDGMENTS_FILE


# --------------------------------------------------------------------------
# stage 1: prepare the reading pack
# --------------------------------------------------------------------------


def record_pack(rec: dict[str, Any], criteria: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "doc_id": rec["_doc_id"],
        "title": text_of(rec, *TITLE_KEYS),
        "abstract": text_of(rec, *ABSTRACT_KEYS),
        "year": rec.get("_year"),
        "venue": rec.get("_venue") or "",
        "doi": rec.get("_doi") or "",
        "source": rec.get("_base_locator") or "",
        "criteria": [
            {
                "id": c["id"],
                "facet": c.get("facet"),
                "text": c.get("text"),
                "type": c.get("type"),
                "required": bool(c.get("required")),
            }
            for c in criteria
        ],
    }


def empty_judgment(doc_id: str, criteria: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "doc_id": doc_id,
        "profile": {
            "population": {"value": None, "quote": None},
            "design": {"value": None, "quote": None},
            "intervention": {"value": None, "quote": None},
            "outcome": {"value": None, "quote": None},
            "year": None,
            "species": None,
        },
        "criteria_hits": [{"id": c["id"], "state": None, "quote": None} for c in criteria],
        "note": "",
    }


def _jsonl_line(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _keyword_order(records: list[dict[str, Any]], order: dict[str, int] | None) -> list[dict[str, Any]]:
    """Most-likely-core first, so an exhausted budget costs the least."""
    if not order:
        return list(records)
    return sorted(records, key=lambda r: (order.get(r["_doc_id"], 10**6), r["_doc_id"]))


def _batches_markdown(records: list[dict[str, Any]], criteria: list[dict[str, Any]], case_id: str) -> str:
    lines: list[str] = []
    lines.append(f"# Judgment batches - case `{case_id or 'unknown'}`")
    lines.append("")
    lines.append(f"{len(records)} candidate record(s), batched {BATCH_SIZE} at a time "
                 f"({max(1, -(-len(records) // BATCH_SIZE))} batch(es)).")
    lines.append("Read the title and abstract below, then answer every criterion from the")
    lines.append("evidence actually present. Batches are ordered so the records most likely to")
    lines.append("reach the core set come first: if the budget runs out, the unjudged tail falls")
    lines.append("back to the keyword grid and the loss is smallest.")
    lines.append("")

    lines.append("## Criteria (fixed; do not add or drop any)")
    lines.append("")
    lines.append("| id | facet | type | required | text |")
    lines.append("| --- | --- | --- | --- | --- |")
    for c in criteria:
        text = str(c.get("text") or "").replace("|", "/")
        lines.append(f"| {c['id']} | {c.get('facet')} | {c.get('type')} | {str(bool(c.get('required'))).lower()} | {text} |")
    lines.append("")

    lines.append("## Profile value enums")
    lines.append("")
    lines.append(f"- `design`: {', '.join(DESIGN_VALUES)}")
    lines.append(f"- `species`: {', '.join(SPECIES_VALUES)}")
    lines.append("- `population` / `intervention` / `outcome`: a short noun phrase copied from the")
    lines.append("  abstract, or `unknown` when the abstract does not say. `year` is taken from the")
    lines.append("  record metadata, never guessed.")
    lines.append("")

    lines.append("## Output contract for every record")
    lines.append("")
    lines.append("One JSON object per line, appended to `judgments.jsonl`, fields exactly:")
    lines.append("")
    lines.append("```json")
    lines.append('{"doc_id": "<as given>",')
    lines.append(' "profile": {"population": {"value": "...", "quote": "..."},')
    lines.append('             "design": {"value": "...", "quote": "..."},')
    lines.append('             "intervention": {"value": "...", "quote": "..."},')
    lines.append('             "outcome": {"value": "...", "quote": "..."},')
    lines.append('             "year": 2021, "species": {"value": "human", "quote": "..."}},')
    lines.append(' "criteria_hits": [{"id": "I1", "state": "match", "quote": "..."},')
    lines.append('                   {"id": "E1", "state": "unknown", "quote": null}],')
    lines.append(' "note": "one line, optional"}')
    lines.append("```")
    lines.append("")
    lines.append("Every profile slot is `{value, quote}`; `year` is a bare integer copied from the")
    lines.append("record. A slot value without a verbatim quote is ignored (the keyword value is")
    lines.append("kept), so a quote is required for the model to override anything.")
    lines.append("")
    lines.append("Three disciplines, enforced by the script afterwards:")
    lines.append("")
    lines.append("1. **No evidence -> `unknown`.** Never infer a state the abstract does not state.")
    lines.append("2. **`mismatch` needs positive counter-evidence** in the abstract (population or")
    lines.append("   design contradicts the criterion). \"Not found\" is `unknown`, not `mismatch`.")
    lines.append("3. **Quotes are verbatim.** Copy them character for character out of the abstract")
    lines.append("   below (same case, punctuation and wording). A quote that is not found in the")
    lines.append("   abstract is dropped and the criterion falls back to `unknown`. A title quote is")
    lines.append("   never a match.")
    lines.append("")

    for i in range(0, len(records), BATCH_SIZE):
        batch = records[i : i + BATCH_SIZE]
        idx = i // BATCH_SIZE + 1
        lines.append(f"## Batch {idx} - {len(batch)} record(s)")
        lines.append("")
        for rec in batch:
            lines.append(f"### `{rec['_doc_id']}`")
            lines.append("")
            lines.append(f"- title: {rec.get('_title') or '(missing)'}")
            lines.append(f"- abstract: {rec.get('_abstract') or '(missing)'}")
            lines.append(f"- year: {rec.get('_year') if rec.get('_year') is not None else '(missing)'}"
                         f" | venue: {rec.get('_venue') or '(missing)'} | doi: {rec.get('_doi') or '(missing)'}")
            missing = [c["id"] for c in criteria]
            lines.append(f"- criteria to answer: {', '.join(missing) if missing else '(none - report profile only)'}")
            lines.append("")
    lines.append("## Budget")
    lines.append("")
    lines.append("One reply per batch. If time is short, judge the batches in the printed order")
    lines.append("and stop; `finalize` falls back per record for anything left unjudged.")
    lines.append("")
    return "\n".join(lines)


def prepare(
    work: Path,
    records: list[dict[str, Any]],
    criteria: list[dict[str, Any]],
    case_id: str,
    order: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Write records.jsonl / judgments.template.jsonl / BATCHES.md. Idempotent."""
    directory = judge_dir(work)
    directory.mkdir(parents=True, exist_ok=True)
    ordered = _keyword_order(records, order)

    with records_path(work).open("w", encoding="utf-8", newline="\n") as fh:
        for rec in ordered:
            fh.write(_jsonl_line(record_pack(rec, criteria)) + "\n")
    with template_path(work).open("w", encoding="utf-8", newline="\n") as fh:
        for rec in ordered:
            fh.write(_jsonl_line(empty_judgment(rec["_doc_id"], criteria)) + "\n")
    batches_path(work).write_text(_batches_markdown(ordered, criteria, case_id), encoding="utf-8", newline="\n")

    batches = max(1, -(-len(ordered) // BATCH_SIZE)) if ordered else 0
    return {
        "judge_dir": str(directory),
        "records_file": str(records_path(work)),
        "template_file": str(template_path(work)),
        "batches_file": str(batches_path(work)),
        "records": len(ordered),
        "batches": batches,
        "judgments_file": str(judgments_path(work)),
    }


# --------------------------------------------------------------------------
# stage 2: load the Agent's judgments
# --------------------------------------------------------------------------


def judgment_files(work: Path) -> list[Path]:
    """`judgments.jsonl` plus any `judgments*.jsonl`.

    The untouched template is scanned too, so an Agent that fills the template
    in place is still read; an all-empty entry is rejected as `judgment_empty`
    by gate_record, so a pristine template can never masquerade as a judgment.
    `judgments.jsonl` sorts first, so it wins on a duplicate doc_id.
    """
    directory = judge_dir(work)
    if not directory.is_dir():
        return []
    return sorted(directory.glob("judgments*.jsonl"))


def load_judgments(work: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Return ({doc_id: judgment}, errors). Malformed lines are reported, never fatal."""
    judgments: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, Any]] = []
    for path in judgment_files(work):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            errors.append({"path": str(path), "kind": "judgment_io", "detail": f"{type(exc).__name__}: {exc}"})
            continue
        for lineno, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"line {lineno}: {exc.msg}"})
                continue
            if not isinstance(obj, dict):
                errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"line {lineno}: not a JSON object"})
                continue
            doc_id = obj.get("doc_id")
            if not isinstance(doc_id, str) or not doc_id.strip():
                errors.append({"path": str(path), "kind": "judgment_parse", "detail": f"line {lineno}: missing doc_id"})
                continue
            if doc_id in judgments:
                errors.append({"path": str(path), "kind": "judgment_duplicate", "detail": f"line {lineno}: duplicate doc_id {doc_id}"})
                continue
            judgments[doc_id] = obj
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
