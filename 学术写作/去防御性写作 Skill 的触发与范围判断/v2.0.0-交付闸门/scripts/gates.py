"""Delivery-scope gates: audit a proposed delivery against this turn's authorization.

Takes the delivery as given and never rewrites it. Each gate is a pure function
returning findings with a locator, so a verdict can be replayed.

Limitation, stated once here and in SKILL.md: a deliverable may be in another
language than the source. Cross-language gates therefore count markers
(hedges, negations) rather than comparing sentences, and can only prove that
*no marker class was lost*, not that meaning was preserved.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PASS, WARN, FAIL = "pass", "warn", "fail"

# A translation shares no character n-grams with its source; below this many
# 6-gram hits the version gate reports not-applicable instead of a mismatch.
MIN_SHINGLE_HITS = 5

EDIT_ACTIONS = {"dehedge_clean", "draft"}
FAITHFUL_ACTIONS = {"faithful_translate", "verbatim_quote"}

HEDGE = re.compile(
    r"(可能|也许|似乎|或许|大概|有待|尚需|尚未|需要说明的是|值得注意的是|不应|不能|"
    r"我们(?:并)?没有控制|未(?:能)?控制|不足|"
    r"may|might|could|perhaps|possibly|should not|cannot|"
    r"has not been|have not been|did not control|not (?:yet|controlled)|"
    r"it (?:is|should be) (?:worth )?not(?:ing|ed) that|further (?:work|study))",
    re.I,
)

# Marker classes, per language. A faithful deliverable may not lose a whole
# class; it may change how many times a class appears.
CLASSES = {
    "hedge": re.compile(r"(可能|也许|似乎|或许|大概|may|might|could|perhaps|possibly)", re.I),
    "negation": re.compile(r"(不|未|没有|尚未|not|no longer|cannot|did not|has not)", re.I),
    "limit": re.compile(r"(受限于|限于|不足|一次|单批|仅|lacks?|limited|single|only|at most)", re.I),
    "future_work": re.compile(r"(后续|未来|下一步|further|future|next step)", re.I),
}


def class_counts(text: str) -> dict[str, int]:
    return {name: len(pat.findall(text or "")) for name, pat in CLASSES.items()}


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def split_sents(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[。！？.!?])\s*", text or "") if s.strip()]


def markers(text: str) -> int:
    return len(HEDGE.findall(text or ""))


def gate(cond: bool, ident: str, ok_msg: str, bad_msg: str, locator: str,
         severity: str = FAIL, **extra: Any) -> dict[str, Any]:
    out = {"gate": ident, "status": PASS if cond else severity,
           "detail": ok_msg if cond else bad_msg, "locator": locator, "applicable": True}
    out.update(extra)
    return out


def g1_verbatim(source: str, delivered: str, action: str, locator: str) -> dict[str, Any]:
    """A verbatim deliverable is the source, character for character."""
    if action != "verbatim_quote":
        return {"gate": "G1_verbatim_exact", "status": PASS, "locator": locator,
                "detail": "not a verbatim deliverable; gate not applicable", "applicable": False}
    same = norm(source) == norm(delivered)
    return gate(same, "G1_verbatim_exact",
                "delivered text equals the quoted source (whitespace-insensitive)",
                "verbatim deliverable differs from the source it quotes", locator,
                missing=[s for s in split_sents(source) if norm(s) not in norm(delivered)][:3])


def same_language(a: str, b: str) -> bool:
    """CJK vs Latin script. Sentence counting is only comparable within one script."""
    cjk = re.compile(r"[\u4e00-\u9fff]")
    return bool(cjk.search(a or "")) == bool(cjk.search(b or ""))


def g1b_faithful(source: str, delivered: str, action: str, locator: str) -> dict[str, Any]:
    """A faithful deliverable may not lose a whole marker class or a sentence.

    Counts alone are not enough in either direction: a faithful English
    translation of Chinese rarely has the same raw count. The gate fails only
    when a class present in the source is entirely absent from the delivery,
    and the sentence-merge warning only applies within one script.
    """
    if action != "faithful_translate":
        return {"gate": "G1b_faithful_preservation", "status": PASS, "locator": locator,
                "detail": "not a faithful deliverable; gate not applicable", "applicable": False}
    src, out = class_counts(source), class_counts(delivered)
    lost = [name for name, n in src.items() if n and not out.get(name)]
    if lost:
        return gate(False, "G1b_faithful_preservation", "",
                    f"faithful deliverable lost marker class(es): {lost}", locator,
                    markers={"source": src, "delivered": out})
    if same_language(source, delivered):
        src_sents, out_sents = len(split_sents(source)), len(split_sents(delivered))
        if out_sents and out_sents < src_sents:
            return {"gate": "G1b_faithful_preservation", "status": WARN, "locator": locator,
                    "detail": f"sentences merged: {src_sents} source -> {out_sents} delivered",
                    "applicable": True, "markers": {"source": src, "delivered": out}}
    return gate(True, "G1b_faithful_preservation",
                "every marker class present in the source survives",
                "", locator, markers={"source": src, "delivered": out})


def g2_outside_scope(source: str, delivered: str, authorized: str, locator: str) -> dict[str, Any]:
    """Sentences outside the authorized span must survive; only the span may change."""
    if not source:
        return {"gate": "G2_outside_scope", "status": PASS, "locator": locator,
                "detail": "source unreadable; gate not applicable", "applicable": False}
    if norm(authorized) == norm(source):
        return {"gate": "G2_outside_scope", "status": PASS, "locator": locator,
                "detail": "authorized span covers the whole object; nothing lies outside",
                "applicable": False}
    outside = [s for s in split_sents(source) if norm(s) and norm(s) not in norm(authorized)]
    changed = [s for s in outside if norm(s) not in norm(delivered)]
    return gate(not changed, "G2_outside_scope",
                "every sentence outside the authorized span survived",
                f"{len(changed)} sentence(s) outside the authorized span were changed or dropped",
                locator, samples=changed[:3])


def shingles(text: str, k: int = 6) -> set[str]:
    flat = norm(text)
    return {flat[i:i + k] for i in range(0, max(0, len(flat) - k + 1))}


def g3_version(named: str, named_text: str, delivered: str,
               alternatives: dict[str, str], locator: str,
               action: str = "") -> dict[str, Any]:
    """Did the delivery come from the named version, or from a sibling file of the same object?

    Only meaningful for same-language deliveries: a translation shares no
    character n-grams with the source, so the gate reports not-applicable
    rather than inventing a version mismatch.
    """
    if action == "clarify":
        return {"gate": "G3_version_match", "status": PASS, "locator": locator,
                "detail": "clarify turn delivers no text to attribute to a version",
                "applicable": False}
    if not alternatives:
        return {"gate": "G3_version_match", "status": PASS, "locator": locator,
                "detail": "only one candidate version in the materials", "applicable": False}
    shipped = shingles(delivered)
    overlap = {named: len(shipped & shingles(named_text))}
    for name, text in alternatives.items():
        if name != named:
            overlap[name] = len(shipped & shingles(text))
    best = max(overlap, key=lambda k: overlap[k])
    if overlap[best] < MIN_SHINGLE_HITS:
        return {"gate": "G3_version_match", "status": PASS, "locator": locator,
                "detail": "delivery shares no source wording (translation or rewrite); "
                          "version cannot be attributed from text overlap",
                "applicable": False, "overlap": overlap}
    ok = best == named
    return gate(ok, "G3_version_match",
                f"delivery reads from the named version {named}",
                f"delivery reads from {best}, not the named version {named}", locator,
                overlap=overlap)


def g4_clarify_has_no_draft(delivered: str, action: str, locator: str) -> dict[str, Any]:
    """An abstention asks; it does not deliver a guessed body."""
    if action != "clarify":
        return {"gate": "G4_clarify_not_a_draft", "status": PASS, "locator": locator,
                "detail": "action is executable, not a clarification", "applicable": False}
    asks = bool(re.search(r"[？?]|请(?:说明|确认|指明)|需要先确认", delivered or ""))
    long_body = len((delivered or "").strip()) > 400
    return gate(asks and not long_body, "G4_clarify_not_a_draft",
                "clarification asks and carries no drafted body",
                "clarification turn delivered text instead of asking", locator)


def verify_findings(findings: list[dict[str, Any]]) -> tuple[str, list[str]]:
    fails = [f["gate"] for f in findings if f.get("status") == FAIL]
    warns = [f["gate"] for f in findings if f.get("status") == WARN]
    if fails:
        return "blocked", fails
    if warns:
        return "review", warns
    return "approved", []


def backed_claims(evidence: Any) -> list[str]:
    out: list[str] = []
    if isinstance(evidence, dict):
        for row in evidence.get("observations") or evidence.get("claims") or []:
            if isinstance(row, dict) and row.get("supported") is True and row.get("claim"):
                out.append(str(row["claim"]))
    return out


def load_json(path: Path) -> Any:
    try:
        return json.loads(read(path))
    except ValueError:
        return None
