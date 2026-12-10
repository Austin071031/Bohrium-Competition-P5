#!/usr/bin/env python3
"""Score two real review runs against the challenge's five scoring dimensions.

This is the comparison evidence the task statement asks for ("是否通过公平对照
证明质量或效率改善"). It reads two `result.json` files produced by two agents on
byte-identical inputs and reports, per platform dimension, whether the skill arm
did at least as well as the base arm.

It never invents a platform score. It counts only fields the two deliverables
actually contain, so a second person can recompute every number.

Run:
    python3 compare_runs.py --base out/base_result.json --skill out/skill_result.json \
        --base-input base/input --skill-input skill/input --out out/comparison.json
Exit 0 when the skill arm passes every gate; 1 otherwise; 2 on a bad input.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SIX = ("fact", "citation_support", "method", "statistics", "argument", "norms")
LINK = ("promise_delivery", "abstract_body", "figure_text", "cross_numbers")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def input_sha(d):
    """Sorted name:sha256 of every file in the dir. The two arms must match."""
    d = Path(d)
    rows = []
    for p in sorted(x for x in d.rglob("*") if x.is_file()):
        rows.append("%s:%s" % (p.relative_to(d),
                               hashlib.sha256(p.read_bytes()).hexdigest()))
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def manuscript_lines(input_dir):
    """{filename: [lines]} for every non-json/md text file, so a locator's
    filename prefix resolves to the real manuscript."""
    out = {}
    for p in Path(input_dir).rglob("*"):
        if p.is_file() and p.suffix.lower() not in (".json", ".md"):
            try:
                out[p.name] = p.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                pass
    return out


def loc_lines(loc):
    """Line numbers from a locator, including range end: ':L357-L362' -> [357,362]."""
    nums = [int(x) for x in re.findall(r":L(\d+)", str(loc or ""))]
    m = re.search(r":L(\d+)\s*-\s*L?(\d+)", str(loc or ""))
    if m:
        nums += [int(m.group(1)), int(m.group(2))]
    return sorted(set(nums))


def quote_lands(f, docs, pad=0):
    """A finding is verifiable when its quote is an exact (whitespace-normalized)
    substring of the cited line range — the same rule `check_evidence.py` enforces.
    The locator's filename prefix is resolved against the real manuscript, so an
    off-by-N line fails."""
    ls = loc_lines(f.get("locator"))
    q = norm(f.get("quote"))
    if not ls or not q:
        return False
    name = str(f.get("locator")).split(":")[0]
    lines = docs.get(name)
    if not lines:
        return False
    lo, hi = min(ls), max(ls)
    window = norm(" ".join(lines[max(0, lo - 1 - pad):hi + pad]))
    return q in window

def manual_hunting(d):
    """Findings a human must still open the paper to locate: section-only or
    missing locators. This is the task's 效率增益 cost — 减少逐句定位. A verified
    finding is cheaper to confirm, so it does not count here."""
    n = 0
    for f in d.get("findings") or []:
        loc = str(f.get("locator") or "")
        if not re.search(r":L\d|:p\d|:r\d+|\u8868\d|\u56fe\d", loc) or not str(f.get("quote") or "").strip():
            n += 1
    return n


def profile(d, docs=None):
    fs = d.get("findings") or []
    clean = ((d.get("evidence") or {}).get("checked_clean") or [])
    cov = d.get("coverage") or {}
    cats = cov.get("categories") or {}
    link = cov.get("linkage") or {}
    reqs = d.get("requirements") or []
    docs = docs or {}
    verified = [f for f in fs if quote_lands(f, docs)] if docs else \
        [f for f in fs if f.get("locator") and f.get("quote")]
    return {
        "findings": len(fs),
        "verified": len(verified),
        "ungrounded": len(fs) - len(verified),
        "veracity": round(len(verified) / len(fs), 3) if fs else 0.0,
        "clean": len(clean),
        # 效率增益: findings the reviewer must still open the paper to locate.
        "items_to_review_by_hand": manual_hunting(d),
        "categories_covered": sum(1 for v in cats.values()
                                  if v not in (None, "", "not_checked")),
        "linkage_covered": sum(1 for v in link.values()
                               if v not in (None, "", "not_checked")),
        "requirements_stated": len(reqs),
        "requirements_resolved": sum(1 for r in reqs
                                     if r.get("state") in ("pass", "issue", "to_recheck")),
        "has_claim_alignment": bool((d.get("evidence") or {}).get("claim_alignment")),
        "status": d.get("status"),
    }


def compare(base, skill):
    """Per-dimension verdicts, using only fields present in both deliverables."""
    dims = []
    checks = [
        # 实际效果: task completion, completeness, verifiability.
        ("实际效果-完整性", "categories_covered", 6, "技能臂覆盖六类不少于基础臂"),
        ("实际效果-可核验", "veracity", 1.0, "带定位+引文且引文落在定位行的比例不低于基础臂，且为 1.0"),
        ("实际效果-衔接", "linkage_covered", 4, "跨节衔接覆盖不少于基础臂"),
        # 使用增益: quality (grounded findings), efficiency, verifiability.
        ("使用增益-质量", "verified", None, "可核验的问题条数不少于基础臂"),
        ("使用增益-效率", "items_to_review_by_hand", None,
         "人工需打开核对的条目数不高于基础臂"),
        ("创新增益-新能力", "has_claim_alignment", True, "技能臂产出主张—证据对齐证据"),
    ]
    for name, key, floor, why in checks:
        b, s = base[key], skill[key]
        if key == "items_to_review_by_hand":
            ok = s <= b  # lower is better
        elif key == "veracity":
            ok = s >= b and s >= 1.0
        elif isinstance(floor, (int, float)):
            ok = s >= b and s >= floor
        else:
            ok = s >= b
        dims.append({"dimension": name, "key": key, "base": b, "skill": s,
                     "rule": why, "pass": bool(ok)})
    # 任务完成度 is about the skill arm delivering a state for every stated
    # requirement; the base arm's unresolved count is context, not a gate.

    skill_ok = skill["requirements_resolved"] >= skill["requirements_stated"] and \
        skill["requirements_stated"] > 0
    dims.append({"dimension": "实际效果-任务要求", "key": "requirements_resolved",
                 "base": "%d/%d" % (base["requirements_resolved"], base["requirements_stated"]),
                 "skill": "%d/%d" % (skill["requirements_resolved"], skill["requirements_stated"]),
                 "rule": "技能臂对每条要求都给出了状态", "pass": bool(skill_ok)})
    return dims


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--skill", required=True)
    ap.add_argument("--base-input", required=True)
    ap.add_argument("--skill-input", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    bsha, ssha = input_sha(args.base_input), input_sha(args.skill_input)
    if bsha != ssha:
        print("ABORT: the two arms did not receive byte-identical inputs "
              "(base=%s skill=%s)" % (bsha[:12], ssha[:12]), file=sys.stderr)
        return 2
    base_prof = profile(read_json(args.base), manuscript_lines(args.base_input))
    skill_prof = profile(read_json(args.skill), manuscript_lines(args.skill_input))
    dims = compare(base_prof, skill_prof)
    verdict = all(d["pass"] for d in dims)
    out = {"input_sha256": bsha, "base": base_prof, "skill": skill_prof,
           "dimensions": dims, "verdict": "pass" if verdict else "fail"}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
