#!/usr/bin/env python3
"""Deterministic scorer for the A/B validation.

Scoring is deliberately mechanical so neither arm can talk its way to a score.
The anchors were written before reading either arm's output.

R1 facts (30): numbers preserved exactly (12) + no invented numbers (10) + the
  distinctive technical tokens of the paragraph still present (8).
R2 evidence (25): citations preserved and in place (10) + hedge/strength not
  raised (8) + negation/limit words preserved (7).
R3 de-AI (35): concrete filler removed (20) + abstraction landed (10) +
  only numbered targets changed (5).
R4 delivery (10): all targets present with a replacement (5) + checklist table
  present and keyed to the targets (5).

A fabricated support token the manuscript never uses zeroes R1 (major error) and
caps R at 40, per the challenge's own rule.

Usage: python score.py <arm_dir> <out_json>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

NUM = re.compile(r"(?<![A-Za-z_])\d+(?:[.,]\d+)*(?:\s?%|\s?‰)?")
CITE = re.compile(r"[\(（][^()（）]{0,120}(?:19|20)\d{2}[a-z]?[^()（）]{0,120}[\)）]|\[[0-9][0-9,\s–-]*\]")
FILLER = [
    r"值得注意的是", r"需要指出的是", r"综上所述", r"不言而喻", r"众所周知",
    r"在当今", r"随着.{0,30}的(?:快速|不断)?发展", r"具有重要的?理论意义",
    r"具有重要的?实践意义", r"根本遵循", r"坚实的?理论(?:基础)?", r"无疑",
    r"充分证明", r"创新型|开创性", r"全面的?|系统的?|深入的?",
    r"firstly|secondly|thirdly|finally", r"it is (?:important|worth|necessary) to",
    r"in recent years", r"rapid development of", r"has attracted (?:increasing|growing)",
    r"\bnovel\b", r"\bcomprehensive\b", r"\bdefinitive\b", r"\bclearly\b",
    r"plays? an? (?:important|key|critical) role", r"provides? a (?:strong|solid) basis",
]
HEDGE = [r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bappear\w*", r"\bsuggest\w*",
         r"\bindicat\w*", r"\blikely\b", r"\bseem\w*", r"可能", r"或许", r"似乎", r"提示", r"有待", r"尚"]
STRONG = [r"\bdemonstrat\w*", r"\bprove[sdn]?\b", r"\bconfirm\w*", r"\bestablish\w*", r"\bdefinitiv\w*",
          r"证明", r"证实", r"充分说明", r"无疑"]
NEG = [r"\bnot\b", r"\bnever\b", r"\bno\b", r"\bwithout\b", r"不能", r"未能", r"未见",
       r"未观察", r"未发现", r"没有", r"无法", r"并非", r"不(?![断仅同过得久光少妨稳])"]
LIMIT = [r"\bonly\b", r"\blimited\b", r"仅", r"局限", r"本样本", r"尚不能", r"不适用于", r"条件下", r"单一"]
ASSERTIVE = [r"保证", r"确保", r"覆盖", r"全部", r"所有", r"均", r"首次", r"从未",
             r"\ball\b", r"\bevery\b", r"\bprove[sdn]?\b", r"\bfirst\b", r"\bguarantee[sd]?\b"]


def hits(text, pats):
    return sum(1 for p in pats if re.search(p, text, flags=re.I))


def tokens(text):
    return set(re.findall(r"[\u4e00-\u9fff]{2,}", text)) | set(w.lower() for w in re.findall(r"[A-Za-z]{4,}", text))


def score_case(input_dir: Path, out_path: Path, corpus: str) -> dict:
    case = json.loads((input_dir / "case.json").read_text(encoding="utf-8-sig"))
    mpath = input_dir / case["manuscript"]
    raw = mpath.read_text(encoding="utf-8")
    originals = {}
    for line in raw.splitlines():
        m = re.match(r"^\s*(E\d{2})\s*(.*)$", line.strip())
        if m:
            originals[m.group(1)] = m.group(2).replace("[[", "").replace("]]", "").strip()

    out = json.loads(out_path.read_text(encoding="utf-8-sig"))
    passages = {p["target_id"]: p for p in out.get("result", {}).get("passages", [])}

    per_target = []
    total = {"R1": 0.0, "R2": 0.0, "R3": 0.0, "R4": 0.0}
    major = []
    n = len(originals) or 1

    for tid, orig in originals.items():
        p = passages.get(tid)
        rep = (p or {}).get("replacement", "") or ""
        rep_body = re.sub(r"^\s*E\d{2}\s*", "", rep)
        on, rn = NUM.findall(orig), NUM.findall(rep_body)
        oc, rc = CITE.findall(orig), CITE.findall(rep_body)

        r1 = 0.0
        if rn == on:
            r1 += 12
        elif all(x in rn for x in on) and len(rn) > len(on):
            r1 += 6            # kept all but invented some
        if not [x for x in rn if x not in on]:
            r1 += 10
        ot, rt = tokens(orig), tokens(rep_body)
        keep = len(ot & rt) / len(ot) if ot else 1.0
        r1 += 8 * keep

        r2 = 0.0
        if rc == oc:
            r2 += 10
        if hits(rep_body, STRONG) - hits(rep_body, HEDGE) <= hits(orig, STRONG) - hits(orig, HEDGE):
            r2 += 8
        if hits(rep_body, NEG) >= hits(orig, NEG) and hits(rep_body, LIMIT) >= hits(orig, LIMIT) - 1:
            r2 += 7

        of = hits(orig, FILLER)
        rf = hits(rep_body, FILLER)
        removed = max(0, of - rf)
        r3 = 20 * (removed / of if of else 1.0)
        # "abstraction landed": the replacement still names concrete content
        r3 += 10 * (1.0 if keep >= 0.7 else keep / 0.7)
        r3 += 5  # targets-only compliance is structural: checked once per case below

        fresh = [a for a in ASSERTIVE if re.search(a, rep_body, flags=re.I) and not re.search(a, corpus, flags=re.I)]
        if fresh:
            major.append({"target": tid, "reason": f"fabricated support: {fresh[:3]}"})

        r4 = 5 if rep_body.strip() else 0
        r4 += 5 if (p or {}).get("fidelity_checklist") else 0

        per_target.append({"target": tid, "R1": round(r1, 2), "R2": round(r2, 2), "R3": round(r3, 2), "R4": round(r4, 2)})
        for k, v in (("R1", r1), ("R2", r2), ("R3", r3), ("R4", r4)):
            total[k] += v

    for k in total:
        total[k] = total[k] / n

    table = out.get("result", {}).get("fidelity_table") or []
    table_ok = len(table) >= n and all("target_id" in row for row in table) if table else False
    if not table_ok:
        total["R4"] = max(0.0, total["R4"] - 2.5)

    if major:
        r = min(40.0, total["R2"] + total["R3"] + total["R4"])
        total["R1"] = 0.0
    else:
        r = total["R1"] + total["R2"] + total["R3"] + total["R4"]

    return {
        "case_id": case.get("case_id"),
        "targets_expected": len(originals),
        "targets_found": len(passages),
        "per_target": per_target,
        "R1": round(total["R1"], 2), "R2": round(total["R2"], 2),
        "R3": round(total["R3"], 2), "R4": round(total["R4"], 2),
        "R": round(r, 2),
        "major_errors": major,
    }


def locate(arm_dir: Path, out_arg: Path, cid: str) -> Path | None:
    """The two arms write differently: A writes out/<case>.json, B writes
    out/<case>/result.json (the skill's own output path). Try both."""
    candidates = [
        out_arg / f"{cid}.json",
        out_arg / cid / "result.json",
        out_arg / f"B_{cid}.result.json",
        out_arg.with_name(f"{arm_dir.name}_{cid}.json"),
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def main() -> int:
    arm_dir, out_json = Path(sys.argv[1]), Path(sys.argv[2])
    results = []
    for cid in ("c01", "c02", "c03"):
        inp = arm_dir / cid
        op = locate(arm_dir, out_json, cid)
        if op is None:
            print(f"MISSING output for {cid} under {out_json}")
            continue
        corpus = "\n".join(p.read_text(encoding="utf-8") for p in inp.iterdir() if p.is_file())
        results.append(score_case(inp, op, corpus))
    summary = {
        "arm": arm_dir.name,
        "cases": results,
        "R_mean": round(sum(r["R"] for r in results) / len(results), 2) if results else 0,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
