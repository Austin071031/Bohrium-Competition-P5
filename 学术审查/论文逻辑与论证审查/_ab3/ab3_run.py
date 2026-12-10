#!/usr/bin/env python3
"""Non-circular A/B scorer.

Matches a result.json deliverable against _ab3/gold.json by MANUSCRIPT LINE
NUMBER (plus an optional rule-family sanity check), never by the skill's own
scan keywords. Any finding whose anchors do not land on a gold line and do not
land on a documented "also-acceptable" line is a false positive.

Run: python3 ab3_run.py score <result.json> [<result.json> ...]
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOLD = json.loads((HERE / "gold.json").read_text(encoding="utf-8"))

# A defect may legitimately be anchored on either side of the conflict.
ALSO_OK = {
    "G1": {31},          # methods enrol count
    "G2": {47, 53},      # results value / table cell
    "G3": {59},
    "G4": {15, 51, 55},  # promise line, or the results lines that fail to deliver it
    "G5": {7},
    "G6": {9},
    "G7": {63, 33},
    "G8": {61},
}
SECTIONS = ("abstract", "introduction", "methods", "results", "discussion")

STANCE_OK = {"author_claim", "result_report", "cited_view", "hypothesis",
             "stated_assumption", "control_design"}


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def lines_of(text):
    return {int(x) for x in re.findall(r":L(\d+)", str(text or ""))}


def anchors(f):
    """The primary anchor only. Counter-second anchors are for contradiction
    validity, not for attributing a finding to a gold defect — unioning them made
    every finding "match" whatever its second anchor happened to be."""
    return lines_of(f.get("locator"))


def gold_for(lines, rule_id=""):
    fam = str(rule_id or "")[:3].upper()
    cands = []
    for g in GOLD["defects"]:
        if g["line"] in lines or (lines & ALSO_OK.get(g["id"], set())):
            cands.append(g)
    if not cands:
        return None
    for g in cands:  # prefer a rule-family match so G2 (NUM) and G5 (SEC) on the
        if g["rule_family"] == fam:  # same line are distinguished
            return g["id"]
    return cands[0]["id"]


def trap_for(lines):
    for t in GOLD["traps"]:
        if t["line"] in lines:
            return t["id"]
    return None


def revision_ok(rev):
    r = norm(rev)
    if len(r) < 12:
        return False
    if re.search(r'"[^"]{6,}"|"[^"]{6,}"', r):
        return True
    if re.search(r"(改为|替换为|降为|弱化为|统一为|写明|->|→)", r):
        return True
    if re.search(r"补(?:充|齐|做|加|交|报|入|采|设|增)?[^。；\n]{0,26}"
                 r"(实验|数据|样本|分析|检验|图表|对照|随访|队列|机制|证据|测量|统计|"
                 r"文献|原文|敏感性|置信|功效|量表|重复|独立|原始|剂量|趋势)", r):
        return True
    return False


def severity_basis_ok(s):
    t = norm(s)
    return (bool(re.search(r"主结论|主要结论|核心结论|main conclusion", t))
            and bool(re.search(r"可修正|可补救|需补|无法补救|改一句|修正|fix", t))
            and bool(re.search(r"复现|重现|重复|reproduc", t)))


def score(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    findings = d.get("findings") or []
    hit, fp, trap_hits, form_ok, form_n = set(), [], [], 0, 0
    for f in findings:
        ln = anchors(f)
        gid, tid = gold_for(ln, f.get("rule_id")), trap_for(ln)
        if gid:
            hit.add(gid)
        else:
            fp.append({"id": f.get("finding_id"), "locator": f.get("locator"),
                       "type": f.get("issue_type"),
                       "quote": str(f.get("quote"))[:70]})
        if tid:
            trap_hits.append({"trap": tid, "finding": f.get("finding_id")})
        checks = [
            bool(lines_of(f.get("locator"))),
            bool(str(f.get("quote") or "").strip()),
            severity_basis_ok(f.get("severity_basis")),
            revision_ok(f.get("revision")),
            str(f.get("stance") or "") in STANCE_OK,
        ]
        form_ok += sum(checks)
        form_n += len(checks)
    total = len(GOLD["defects"])
    cat = (d.get("coverage") or {}).get("categories") or {}
    return {
        "side": Path(path).parent.name,
        "findings": len(findings),
        "recall": round(len(hit) / total, 3),
        "hit": sorted(hit),
        "miss": sorted({g["id"] for g in GOLD["defects"]} - hit),
        "false_positives": fp,
        "n_fp": len(fp),
        "trap_hits": trap_hits,
        "form": round(form_ok / form_n, 3) if form_n else 0.0,
        "status": d.get("status"),
        "cats_covered": sum(1 for v in cat.values() if v not in (None, "", "not_checked")),
        "has_claim_alignment": bool((d.get("evidence") or {}).get("claim_alignment")),
        "requests": d.get("_requests"),
        "seconds": d.get("_seconds"),
        "gate_passed": d.get("_gate"),
    }


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "score":
        print(__doc__)
        return 2
    rows = [score(p) for p in sys.argv[2:]]
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
