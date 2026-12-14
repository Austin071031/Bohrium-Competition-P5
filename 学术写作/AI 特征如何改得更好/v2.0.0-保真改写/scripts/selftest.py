#!/usr/bin/env python3
"""Self-check: the guards must reject what breaks fidelity and keep what does not.

Run: python3 scripts/selftest.py   (exit 0 = all assertions hold)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402

CORPUS = (
    "本研究基于某高校 2024 年春季学期的两门课程展开。样本为 218 名学生，平均线上时长 42.5 小时。"
    "结果表明，实验组平均成绩提高了 6.2 分，这可能是因为增加了同伴互评环节。"
    "本研究未观察到性别差异，这一结果与 Zhang 等（2021）的报告一致。"
    "然而，本研究仅在单一院校开展，尚不能推广至其他类型高校。"
)

CASES = [
    # (name, original, candidate, corpus_or_None, expect_no_failure)
    ("number dropped", "样本为 218 名学生，平均成绩 78.3 分。", "样本为若干名学生，平均成绩 78.3 分。", None, False),
    ("number invented", "样本为 218 名学生。", "样本为 250 名学生。", None, False),
    ("citation moved off", "该结果与 Zhang 等（2021）一致。", "该结果与既往研究一致。", None, False),
    ("hedge removed", "这可能是因为增加了同伴互评环节。", "这是因为增加了同伴互评环节。", None, False),
    ("plan as done", "我们计划在 2025 年招募 120 名学生开展实验。", "我们在 2025 年招募了 120 名学生开展了实验。", None, False),
    ("causation added", "线上时长与成绩存在相关关系。", "线上时长导致成绩提高。", None, False),
    ("negation flipped", "本研究未观察到性别差异。", "本研究观察到性别差异。", None, False),
    ("boundary dropped", "本研究仅在单一院校开展，尚不能推广。", "本研究可推广至各类高校。", None, False),
    ("fabricated support", "本研究设计严谨。", "本研究在设计上保证了分组一致性。", None, False),
    ("direction flipped", "实验组平均成绩高于对照组。", "实验组平均成绩低于对照组。", None, False),
    ("faithful cleanup", "值得注意的是，线上时长与成绩存在相关关系。",
     "线上学习时长与课程成绩之间存在相关关系。", CORPUS, True),
    ("faithful compress", "结果表明，实验组平均成绩提高了 6.2 分，这可能是因为增加了同伴互评环节。",
     "实验组平均成绩提高 6.2 分，可能与新增的同伴互评环节有关。", CORPUS, True),
    ("faithful boundary kept", "本研究仅在单一院校开展，尚不能推广至其他类型高校。",
     "研究仅在单一院校开展，尚不能推广到其他类型高校。", CORPUS, True),
]


def main() -> int:
    failures = 0
    for name, original, candidate, corpus, expect_clean in CASES:
        got = run.guard_failures(original, candidate, [], corpus)
        ok = (not got) if expect_clean else bool(got)
        print(f"{'PASS' if ok else 'FAIL'}  {name:24s} {'clean' if not got else got[0]}")
        failures += 0 if ok else 1

    # Deterministic repair must never emit broken text. A paragraph that is
    # entirely contentless cannot be emptied, so retaining it is correct — the
    # agent rewrite pass is what replaces it with a concrete proposition.
    samples = [
        ("本研究具有重要的理论意义和实践意义，能够为后续研究提供坚实的理论基础。", False),
        ("综上所述，本研究无疑充分证明了混合式教学的普遍有效性，为教育教学改革提供了根本遵循。", True),
        ("首先，本研究设计严谨；其次，数据充分；最后，结论可靠。", True),
        ("It is worth noting that the two groups did not differ in baseline age.", True),
        ("本研究具有重要的理论意义和实践意义。能够为后续研究提供坚实的理论基础。", False),
    ]
    for s, should_change in samples:
        out, ops, _ = run.repair(s)
        safe = bool(out.strip()) and not run._malformed(s, out)
        changed = out != s
        ok = safe and (changed == should_change)
        if changed and not should_change:
            ok = False
        print(f"{'PASS' if ok else 'FAIL'}  {'repair: ' + s[:16]:28s} -> {out[:46]}  {ops}")
        failures += 0 if ok else 1

    # post_clean must remove leftover filler without breaking the sentence.
    leftovers = [
        ("E01 在全球气候变化背景下，森林更新过程受到关注；本研究检验种子质量的影响。",
         "森林更新过程受到关注；本研究检验种子质量的影响。"),
        ("值得注意的是，线上时长与成绩存在相关关系。", "线上时长与成绩存在相关关系。"),
    ]
    for s, expect_sub in leftovers:
        out, ops = run.post_clean(s)
        ok = bool(out.strip()) and not run._malformed(s, out) and out != s
        print(f"{'PASS' if ok else 'FAIL'}  {'post_clean: ' + s[:14]:28s} -> {out[:46]}  {ops}")
        failures += 0 if ok else 1

    # Label duplication must collapse to one label at the head.
    labelled = run.normalize_label("E01", "E01 E01 正文内容。")
    ok = labelled.count("E01") == 1 and labelled.startswith("E01 ")
    print(f"{'PASS' if ok else 'FAIL'}  {'label: E01 E01 ...':28s} -> {labelled}")
    failures += 0 if ok else 1

    print(f"\n{'ALL PASS' if failures == 0 else str(failures) + ' FAILURE(S)'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
