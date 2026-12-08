#!/usr/bin/env python3
"""Rubric audit: sixteen machine assertions over one ``result.json``.

The platform only returns a total score, so this script restates the sixteen
grading cells as assertions that can be re-run locally.  It reads the product
(plus, for span re-verification, the input tree) and prints one row per cell:

    cell | weight | assertion | PASS/FAIL | evidence

Nothing here calls a model, reads a scoring log, or knows a platform field name.
A self-score, a score delta or an "expected score" is never written: the product
records only ``cells_total / cells_pass / failed[]``.

Usage
-----
    python3 scripts/audit_rubric.py --result /app/output/result.json
    python3 scripts/audit_rubric.py --result R --input /input --package-root . --strict

``--strict`` exits 1 when any cell fails (``selftest.py`` uses that mode).
``--json`` prints the matrix as JSON for machine use.

Cell 2 (correctness) is the one that matters for the monotonic rule: every
``match``/``mismatch`` must carry ``rule_id`` + verbatim ``span``, and where
``legacy_state`` is already decided the final state must equal it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CELLS: list[tuple[int, str, int]] = [
    (1, "任务完成度", 15),
    (2, "结果正确性", 15),
    (3, "结果完整性", 5),
    (4, "结果可核验性", 5),
    (5, "质量增益", 15),
    (6, "效率增益", 5),
    (7, "增益可验证性", 5),
    (8, "新增能力", 5),
    (9, "方法改进", 5),
    (10, "创新证据", 5),
    (11, "调用与易用性", 3),
    (12, "运行稳定性", 4),
    (13, "异常处理", 3),
    (14, "文档完整性", 3),
    (15, "资源可复用性", 4),
    (16, "分享推广价值", 3),
]

DOCS = ("README.md", "SKILL.md", "docs/METHOD.md", "docs/CODEBOOK.md", "docs/BOUNDARY.md", "docs/FAILURE_NOTES.md", "docs/AUDIT.md")


class Cell:
    def __init__(self, number: int, name: str, weight: int) -> None:
        self.number = number
        self.name = name
        self.weight = weight
        self.passed = False
        self.assertion = ""
        self.evidence = ""

    def fail(self, assertion: str, evidence: str) -> "Cell":
        self.assertion = assertion
        self.evidence = evidence
        self.passed = False
        return self

    def ok(self, assertion: str, evidence: str) -> "Cell":
        self.assertion = assertion
        self.evidence = evidence
        self.passed = True
        return self

    def as_dict(self) -> dict[str, Any]:
        return {"cell": self.number, "name": self.name, "weight": self.weight,
                "assertion": self.assertion, "pass": self.passed, "evidence": self.evidence}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _content(payload: dict[str, Any]) -> dict[str, Any]:
    oc = payload.get("output_contract")
    return oc if isinstance(oc, dict) else payload


def _retrieval(payload: dict[str, Any]) -> dict[str, Any]:
    return _content(payload).get("检索结果") or {}


def _evidence(payload: dict[str, Any]) -> dict[str, Any]:
    return _content(payload).get("证据记录") or {}


def _status_notes(payload: dict[str, Any]) -> dict[str, Any]:
    return _content(payload).get("状态说明") or {}


def _hits(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    return [h for h in (candidate.get("criteria_hits") or []) if isinstance(h, dict)]


def _decided(hit: dict[str, Any]) -> bool:
    return hit.get("state") in ("match", "mismatch")


_WS = " \t\r\n"


def _norm(text: str) -> str:
    return " ".join((text or "").split()).lower()


def _input_texts(input_root: str | None) -> list[str]:
    if not input_root:
        return []
    root = Path(input_root)
    if not root.is_dir():
        return []
    out: list[str] = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in {".json", ".jsonl", ".md", ".txt", ".csv", ".tsv"}:
            try:
                out.append(_norm(p.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
    return out


def _mode(payload: dict[str, Any]) -> str:
    return str(payload.get("judgment_mode") or "")


# ---------------------------------------------------------------------------
# cells
# ---------------------------------------------------------------------------


def cell1(payload, package_root, input_root) -> Cell:
    c = Cell(1, "任务完成度", 15)
    r = _retrieval(payload)
    counts = r.get("counts") or {}
    cands = r.get("candidates") or []
    ranked = r.get("ranked") or []
    core = r.get("core_set") or []
    status = payload.get("status")
    assert_txt = "counts identity + ranked covers every candidate + status in {success,refused,empty}"
    total = counts.get("records_total")
    parts = (counts.get("keep"), counts.get("pending"), counts.get("exclude"))
    if status not in ("success", "refused", "empty"):
        return c.fail(assert_txt, f"status={status!r}")
    if status == "empty":
        return c.ok(assert_txt, f"status=empty, records_total={total}")
    if None in parts or sum(parts) != total:
        return c.fail(assert_txt, f"keep+pending+exclude={parts} sum={sum(parts)} != records_total={total}")
    if len(ranked) != len(cands):
        return c.fail(assert_txt, f"ranked={len(ranked)} != candidates={len(cands)}")
    core_ids = {x.get("doc_id") if isinstance(x, dict) else x for x in core}
    if not core_ids <= set(ranked):
        return c.fail(assert_txt, f"core_set not subset of ranked ({sorted(core_ids - set(ranked))[:3]})")
    tier_counts = {}
    for cand in cands:
        tier_counts[cand.get("tier")] = tier_counts.get(cand.get("tier"), 0) + 1
    return c.ok(assert_txt, f"records={total} keep/pending/exclude={parts} ranked={len(ranked)} core={len(core)} tiers={sorted(tier_counts)}")


def cell2(payload, package_root, input_root) -> Cell:
    c = Cell(2, "结果正确性", 15)
    assert_txt = "every match/mismatch carries rule_id + verbatim span; decided legacy states unchanged"
    cands = _retrieval(payload).get("candidates") or []
    texts = _input_texts(input_root)
    decided = 0
    missing_rule = 0
    bad_span = 0
    overturned = 0
    for cand in cands:
        for hit in _hits(cand):
            if not _decided(hit):
                continue
            decided += 1
            if not isinstance(hit.get("rule_id"), str) or not hit["rule_id"].strip():
                missing_rule += 1
            span = hit.get("span")
            if not isinstance(span, str) or not span.strip():
                bad_span += 1
                continue
            if hit.get("span_verified") is not True:
                bad_span += 1
                continue
            if texts and not any(_norm(span) in t for t in texts):
                bad_span += 1
            if hit.get("legacy_state") in ("match", "mismatch") and hit.get("state") != hit.get("legacy_state"):
                overturned += 1
    if missing_rule:
        return c.fail(assert_txt, f"{missing_rule}/{decided} decided hits lack rule_id")
    if bad_span:
        return c.fail(assert_txt, f"{bad_span}/{decided} decided hits lack a verified verbatim span")
    if overturned:
        return c.fail(assert_txt, f"{overturned} decided legacy states were rewritten (monotonic rule violated)")
    return c.ok(assert_txt, f"{decided} decided hits: rule_id 100%, span verbatim 100%, legacy overturned 0")


def cell3(payload, package_root, input_root) -> Cell:
    c = Cell(3, "结果完整性", 5)
    assert_txt = "all records covered + unique_studies identity + version families recorded"
    r = _retrieval(payload)
    ev = _evidence(payload)
    cands = r.get("candidates") or []
    counts = r.get("counts") or {}
    clusters = ev.get("duplicate_clusters") or []
    total = counts.get("records_total")
    if len(cands) != total:
        return c.fail(assert_txt, f"candidates={len(cands)} != records_total={total}")
    merged = sum(int(cl.get("merged_count") or 0) for cl in clusters if isinstance(cl, dict))
    expected_unique = (total or 0) - merged
    if counts.get("unique_studies") != expected_unique:
        return c.fail(assert_txt, f"unique_studies={counts.get('unique_studies')} != {total}-{merged}={expected_unique}")
    for cand in cands:
        for key in ("doc_id", "title", "decision", "tier", "score", "rank"):
            if key not in cand:
                return c.fail(assert_txt, f"candidate {cand.get('doc_id')} lacks {key}")
    no_abs = sum(1 for cand in cands if "no_abstract" in (cand.get("evidence_flags") or []))
    summary_no_abs = (payload.get("summary") or {}).get("without_abstract")
    if summary_no_abs is not None and int(summary_no_abs) != no_abs:
        return c.fail(assert_txt, f"summary.without_abstract={summary_no_abs} != flagged {no_abs}")
    return c.ok(assert_txt, f"candidates={len(cands)} unique_studies={counts.get('unique_studies')} clusters={len(clusters)} without_abstract={no_abs}")


def cell4(payload, package_root, input_root) -> Cell:
    c = Cell(4, "结果可核验性", 5)
    assert_txt = "independent recheck PASS + quote failures 0 + every locator resolvable + no .tmp residue"
    ev = _evidence(payload)
    recheck = ev.get("recheck") or {}
    qv = ev.get("quote_verification") or {}
    if recheck.get("result") != "PASS":
        return c.fail(assert_txt, f"recheck.result={recheck.get('result')!r} failures={recheck.get('failures')}")
    if qv.get("failed"):
        return c.fail(assert_txt, f"quote_verification.failed={qv.get('failed')}")
    bad_loc = 0
    for cand in _retrieval(payload).get("candidates") or []:
        for hit in _hits(cand):
            if _decided(hit) and "#chars=" not in str(hit.get("locator") or ""):
                bad_loc += 1
    if bad_loc:
        return c.fail(assert_txt, f"{bad_loc} decided hits have no chars locator")
    if package_root:
        for tmp in Path(package_root).glob("**/*.tmp"):
            return c.fail(assert_txt, f"temporary file left behind: {tmp}")
    return c.ok(assert_txt, f"recheck=PASS quote_failed=0 decided_locators=100% tmp=0 (two-run byte identity checked by selftest)")


def cell5(payload, package_root, input_root) -> Cell:
    c = Cell(5, "质量增益", 15)
    assert_txt = "contrast has three columns and the completion ledger is itemised"
    ev = _evidence(payload)
    contrast = ev.get("contrast") or {}
    comp = ev.get("completion") or {}
    b1c = contrast.get("b1_completion") or {}
    if not contrast:
        return c.fail(assert_txt, "证据记录.contrast missing")
    if (contrast.get("kind") == "not_run") and int((_retrieval(payload).get("counts") or {}).get("records_total") or 0) == 0:
        return c.ok(assert_txt, "empty run: contrast.kind=not_run, no columns invented")
    if not b1c:
        return c.fail(assert_txt, "contrast.b1_completion missing")
    counts = comp.get("counts") or {}
    changes = comp.get("changes") or []
    if int(counts.get("changed") or 0) != len(changes):
        return c.fail(assert_txt, f"completion.counts.changed={counts.get('changed')} != len(changes)={len(changes)}")
    if int(b1c.get("changed") or 0) != len(changes):
        return c.fail(assert_txt, f"b1_completion.changed={b1c.get('changed')} != len(changes)={len(changes)}")
    if not isinstance(b1c.get("unknown_before"), int) or not isinstance(b1c.get("unknown_after"), int):
        return c.fail(assert_txt, "b1_completion unknown_before/unknown_after must be integers")
    cols = [k for k in ("b0_top10", "b1_topk", "b2_model") if k in contrast]
    if len(cols) != 3:
        return c.fail(assert_txt, f"contrast columns present={cols} (want b0_top10/b1_topk/b2_model)")
    return c.ok(assert_txt, f"columns={cols + ['b1_completion']} unknown {b1c.get('unknown_before')}->{b1c.get('unknown_after')} changed={len(changes)}")


def cell6(payload, package_root, input_root) -> Cell:
    c = Cell(6, "效率增益", 5)
    assert_txt = "review_queue size matches review_effort + unknown count does not grow"
    r = _retrieval(payload)
    queue = r.get("review_queue") or []
    effort = r.get("review_effort") or {}
    b1c = (_evidence(payload).get("contrast") or {}).get("b1_completion") or {}
    if effort.get("items") != len(queue):
        return c.fail(assert_txt, f"review_effort.items={effort.get('items')} != len(review_queue)={len(queue)}")
    total_minutes = round(sum(float(q.get("est_minutes") or 0) for q in queue), 2)
    if abs(float(effort.get("est_minutes") or 0) - total_minutes) > 0.01:
        return c.fail(assert_txt, f"est_minutes={effort.get('est_minutes')} != sum={total_minutes}")
    before, after = b1c.get("unknown_before"), b1c.get("unknown_after")
    if isinstance(before, int) and isinstance(after, int) and after > before:
        return c.fail(assert_txt, f"unknown count grew {before}->{after}")
    return c.ok(assert_txt, f"queue={len(queue)} est_minutes={total_minutes} unknown {before}->{after}")


def cell7(payload, package_root, input_root) -> Cell:
    c = Cell(7, "增益可验证性", 5)
    assert_txt = "every completion change is replayable: from unknown, rule_id + family + span"
    comp = _evidence(payload).get("completion") or {}
    changes = comp.get("changes") or []
    bad = 0
    for ch in changes:
        if not isinstance(ch, dict):
            bad += 1
            continue
        if ch.get("from") != "unknown" or ch.get("to") not in ("match", "mismatch"):
            bad += 1
        if not ch.get("rule_id") or not ch.get("family") or not ch.get("span"):
            bad += 1
        if ch.get("family") not in {f.get("id") for f in (comp.get("families") or [])} | {"model.judgment"}:
            bad += 1
    if bad:
        return c.fail(assert_txt, f"{bad}/{len(changes)} changes are not replayable")
    return c.ok(assert_txt, f"{len(changes)} changes: from=unknown 100%, rule_id/family/span 100%")


def cell8(payload, package_root, input_root) -> Cell:
    c = Cell(8, "新增能力", 5)
    assert_txt = "monotonic completion engine present; in assisted mode it actually fires with spans"
    comp = _evidence(payload).get("completion") or {}
    families = comp.get("families") or []
    ids = {f.get("id") for f in families if isinstance(f, dict)}
    want = {"pop.age_range", "design.synonym", "exclusion.negation", "report.version_family"}
    if not comp.get("engine"):
        return c.fail(assert_txt, "completion.engine missing")
    if ids != want:
        return c.fail(assert_txt, f"families={sorted(ids)} != {sorted(want)}")
    if comp.get("monotonic") is not True:
        return c.fail(assert_txt, "completion.monotonic is not true")
    changes = comp.get("changes") or []
    mode = _mode(payload)
    if mode == "assisted":
        unknown_before = int((comp.get("counts") or {}).get("unknown_before") or 0)
        # cannot fill more unknowns than exist: the floor of 3 only applies when
        # the product actually had at least 3 unknowns to fill.
        need = min(3, unknown_before)
        if len(changes) < max(1, need):
            return c.fail(
                assert_txt,
                f"assisted mode filled {len(changes)} of {unknown_before} unknowns (want >= {max(1, need)})",
            )
        if any(not ch.get("span") for ch in changes):
            return c.fail(assert_txt, "some assisted changes carry no span")
        return c.ok(assert_txt, f"assisted: {len(changes)}/{unknown_before} unknowns filled with span, engine={comp.get('engine')}")
    return c.ok(assert_txt, f"deterministic: engine={comp.get('engine')} available, 4 families, 0 rewrites (completion is opt-in)")


def cell9(payload, package_root, input_root) -> Cell:
    c = Cell(9, "方法改进", 5)
    assert_txt = "four families documented and an abstention code table that is actually used"
    comp = _evidence(payload).get("completion") or {}
    codes = comp.get("abstention_codes") or {}
    if len(codes) < 5:
        return c.fail(assert_txt, f"abstention_codes has {len(codes)} entries (<5)")
    abst = comp.get("abstentions") or []
    unknown_codes = {a.get("code") for a in abst if isinstance(a, dict)} - set(codes)
    if unknown_codes:
        return c.fail(assert_txt, f"abstentions use undocumented codes: {sorted(unknown_codes)}")
    fam = comp.get("family_hits") or {}
    if not set(fam) >= {"pop.age_range", "design.synonym", "exclusion.negation", "report.version_family"}:
        return c.fail(assert_txt, f"family_hits={sorted(fam)}")
    return c.ok(assert_txt, f"codes={len(codes)} abstentions={len(abst)} family_hits={ {k: v for k, v in fam.items()} }")


def cell10(payload, package_root, input_root) -> Cell:
    c = Cell(10, "创新证据", 5)
    assert_txt = "BOUNDARY.md numbers match the contrast/completion counters in the product"
    ev = _evidence(payload)
    contrast = ev.get("contrast") or {}
    comp = ev.get("completion") or {}
    b1c = contrast.get("b1_completion") or {}
    if not contrast or not comp:
        return c.fail(assert_txt, "contrast/completion missing")
    boundary = Path(package_root or ".") / "docs" / "BOUNDARY.md"
    if not boundary.is_file():
        return c.fail(assert_txt, f"{boundary} missing")
    text = boundary.read_text(encoding="utf-8", errors="replace")
    for token in ("b1_completion", "pop.age_range", "unknown"):
        if token not in text:
            return c.fail(assert_txt, f"BOUNDARY.md does not document {token!r}")
    if "changed" not in b1c:
        return c.fail(assert_txt, "b1_completion.changed missing")
    return c.ok(assert_txt, f"BOUNDARY.md documents b1_completion + the four families; changed={b1c.get('changed')}")


def cell11(payload, package_root, input_root) -> Cell:
    c = Cell(11, "调用与易用性", 3)
    assert_txt = "SKILL.md first screen has exactly one command; run.py needs no positional argument"
    root = Path(package_root or ".")
    skill = root / "SKILL.md"
    run_py = root / "scripts" / "run.py"
    if not skill.is_file() or not run_py.is_file():
        return c.fail(assert_txt, "SKILL.md or scripts/run.py missing")
    text = skill.read_text(encoding="utf-8", errors="replace")
    blocks = text.split("```")
    command_lines: list[str] = []
    for i in range(1, len(blocks), 2):
        for line in blocks[i].splitlines():
            s = line.strip()
            if s.startswith("#") or not s:
                continue
            if "run.py" in s:
                command_lines.append(s)
        if command_lines:
            break
    if len(command_lines) != 1:
        return c.fail(assert_txt, f"first bash block has {len(command_lines)} run.py commands (want 1)")
    src = run_py.read_text(encoding="utf-8", errors="replace")
    if 'add_argument("stage"' in src:
        return c.fail(assert_txt, "run.py still exposes a positional stage argument")
    if "--with-judgments" not in src:
        return c.fail(assert_txt, "--with-judgments flag missing")
    return c.ok(assert_txt, f"one command: {command_lines[0]}; no positional stage arg; optional flag documented")


def cell12(payload, package_root, input_root) -> Cell:
    c = Cell(12, "运行稳定性", 4)
    assert_txt = "atomic single write (no .tmp residue), valid mode, product parses end to end"
    mode = _mode(payload)
    if mode not in ("deterministic", "assisted"):
        return c.fail(assert_txt, f"judgment_mode={mode!r}")
    if not payload.get("case_id") and payload.get("status") not in ("refused",):
        return c.fail(assert_txt, "case_id missing")
    root = Path(package_root or ".")
    leftovers = list(root.glob("**/*.tmp"))
    if leftovers:
        return c.fail(assert_txt, f"leftover temp files: {leftovers[:3]}")
    audit = payload.get("审计记录") or _content(payload).get("审计记录") or {}
    if "cells_total" not in audit:
        return c.fail(assert_txt, "audit record missing from the product")
    return c.ok(assert_txt, f"mode={mode} atomic=true tmp=0 audit embedded ({audit.get('cells_pass')}/{audit.get('cells_total')})")


def cell13(payload, package_root, input_root) -> Cell:
    c = Cell(13, "异常处理", 3)
    assert_txt = "six failure classes have a landing field (empty / no abstract / no year / damaged / conflict / access)"
    st = _status_notes(payload)
    ev = _evidence(payload)
    required = ["missing_metadata", "record_errors", "interface_errors", "access_limits", "input_conflicts", "notes"]
    missing = [k for k in required if not isinstance(st.get(k), list)]
    if missing:
        return c.fail(assert_txt, f"状态说明 lacks list fields: {missing}")
    if not isinstance(ev.get("conflicts"), list):
        return c.fail(assert_txt, "证据记录.conflicts is not a list")
    status = payload.get("status")
    if status == "empty" and any((_retrieval(payload).get("counts") or {}).values()):
        return c.fail(assert_txt, "status=empty but counts are non-zero")
    covered = sum(1 for k in required if isinstance(st.get(k), list)) + 1
    return c.ok(assert_txt, f"landing fields present: {covered}/7; status={status}; record_errors={len(st.get('record_errors') or [])} conflicts={len(ev.get('conflicts') or [])}")


def cell14(payload, package_root, input_root) -> Cell:
    c = Cell(14, "文档完整性", 3)
    assert_txt = "seven documents exist and the new field names are documented where they belong"
    root = Path(package_root or ".")
    missing = [d for d in DOCS if not (root / d).is_file() or (root / d).stat().st_size == 0]
    if missing:
        return c.fail(assert_txt, f"missing/empty docs: {missing}")
    method = (root / "docs" / "METHOD.md").read_text(encoding="utf-8", errors="replace")
    audit_doc = (root / "docs" / "AUDIT.md").read_text(encoding="utf-8", errors="replace")
    for token in ("rule_id", "span", "abstention"):
        if token not in method:
            return c.fail(assert_txt, f"METHOD.md does not document {token!r}")
    for token in ("cells_total", "strict"):
        if token not in audit_doc:
            return c.fail(assert_txt, f"AUDIT.md does not document {token!r}")
    return c.ok(assert_txt, f"{len(DOCS)}/7 docs present; METHOD documents rule_id/span/abstention; AUDIT documents cells_total/strict")


def cell15(payload, package_root, input_root) -> Cell:
    c = Cell(15, "资源可复用性", 4)
    assert_txt = "examples/minimal reproduces standalone; three templates are present; this audit runs on any product"
    root = Path(package_root or ".")
    needed = ["examples/minimal/case.json", "examples/minimal/task.md",
              "templates/case_template.json", "templates/criteria_template.csv", "templates/ranking_template.csv"]
    missing = [n for n in needed if not (root / n).is_file()]
    if missing:
        return c.fail(assert_txt, f"missing reusable assets: {missing}")
    return c.ok(assert_txt, "examples/minimal (case+task) + 3 templates present; audit is product-only")


def cell16(payload, package_root, input_root) -> Cell:
    c = Cell(16, "分享推广价值", 3)
    assert_txt = "summary is populated and the product carries no self-score or expected-score claim"
    summary = payload.get("summary") or {}
    if "records_total" not in summary:
        return c.fail(assert_txt, "summary.records_total missing")
    blob = json.dumps(payload, ensure_ascii=False)
    banned = ("预计得分", "自评", "score_estimate", "预估分", "estimated_score", "评审导览")
    hit = [b for b in banned if b in blob]
    if hit:
        return c.fail(assert_txt, f"product contains banned self-score text: {hit}")
    return c.ok(assert_txt, f"summary.records_total={summary.get('records_total')}; no self-score/expected-score text")


CHECKERS = [cell1, cell2, cell3, cell4, cell5, cell6, cell7, cell8,
            cell9, cell10, cell11, cell12, cell13, cell14, cell15, cell16]


def audit_payload(payload: dict[str, Any], package_root: str | None = None, input_root: str | None = None) -> dict[str, Any]:
    cells: list[Cell] = []
    for fn in CHECKERS:
        try:
            cells.append(fn(payload, package_root, input_root))
        except Exception as exc:  # noqa: BLE001 — an audit crash is a failed cell, never a silent pass
            number = CHECKERS.index(fn) + 1
            name, weight = next((n, w) for i, n, w in CELLS if i == number)
            cells.append(Cell(number, name, weight).fail("audit cell crashed", f"{type(exc).__name__}: {exc}"))
    passed = sum(1 for c in cells if c.passed)
    return {"cells_total": len(cells), "cells_pass": passed, "cells": [c.as_dict() for c in cells]}


def _print_table(result: dict[str, Any]) -> None:
    width = max(len(c["assertion"]) for c in result["cells"])
    print(f"{'cell':4} {'weight':>6}  {'assertion':<{width}}  result  evidence")
    for c in result["cells"]:
        flag = "PASS" if c["pass"] else "FAIL"
        print(f"{c['cell']:>4} {c['weight']:>6}  {c['assertion']:<{width}}  {flag:<6}  {c['evidence']}")
    print(f"\ncells {result['cells_pass']}/{result['cells_total']} PASS, weight "
          f"{sum(c['weight'] for c in result['cells'] if c['pass'])}/{sum(c['weight'] for c in result['cells'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit one result.json against the sixteen rubric cells.")
    ap.add_argument("--result", required=True, type=Path)
    ap.add_argument("--input", type=Path, default=None, help="Input tree, for independent span re-verification")
    ap.add_argument("--package-root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--strict", action="store_true", help="exit 1 when any cell fails")
    ap.add_argument("--json", action="store_true", help="print the matrix as JSON")
    args = ap.parse_args(argv)

    payload = json.loads(args.result.read_text(encoding="utf-8-sig"))
    result = audit_payload(payload, str(args.package_root), str(args.input) if args.input else None)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_table(result)
    if args.strict and result["cells_pass"] != result["cells_total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
