# Plan authoring guide (reusable)

How to write `/app/work/slide_plan.json` so `compile` accepts it on the first pass. The schema is `schemas/slide_plan.schema.json`; the guards below are exactly what `validate_plan` checks. Everything here is independent of this skill's engine — the rules can be reused for any evidence-grounded deck planner.

## 1. Main line and page types

Order the deck as a narrative, not as a sentence dump:

```
title (cover) → question → method → result(s) → figure(s) → limit → close
```

- First slide `role:"title"`, last slide `role:"close"` — both required (error `role_missing` if absent).
- `question/method/result/limit` missing only warns, but a deck without them reads as incomplete; keep the four-part main line.
- Page count must satisfy `inventory.bounds`: `exact` → equal; `max` → ≤; `min` → ≥. Plan the count **before** writing lines; do not pad with empty pages.
- Extra roles: `figure` for a page whose substance is a placed figure; `content` for a legitimate page that does not fit the four parts (e.g. 讨论/展望).

## 2. Claim titles (not role labels)

A title states what the page proves. Pattern: `角色词：主张` or a full sentence.

| Bad (rejected: role label) | Good (claim) |
| --- | --- |
| 结果 | 结果：处理组收率 42.0% 高于对照 17.5% |
| 方法 | 方法：双盲随机对照，每组重复 3 次 |
| Results | Results: yield rises from 17.5% to 42.0% |
| 结论 | 结论：催化剂 X 有效，但样本限制外推 |

Limits: zh ≤ 40 characters, en ≤ 80 characters. The cover title is the **real paper title** from the material (authors/venue go to notes). Bare labels like 问题/方法/结果/图表/限制/结论/背景/讨论 (and English equivalents) are rejected.

## 3. Lines

- `title` page: 0 lines. `figure` page: 0–6 lines. Every other role: **3–6 lines**.
- Each line is one faithful claim. Paraphrasing wording is allowed; changing facts is not. Correlation stays correlation (do not write 导致/因为 unless the source says so).
- **Every number in a line must appear verbatim in the material corpus AND in one of that page's evidence quotes.** Do not round, convert units, sum, or invent numbers. If a number is worth showing, quote the sentence that contains it into `evidence`.
- Lines that physically fit stay on the page. The brief (audience/minutes) guides depth and wording, never line deletion.

## 4. Evidence

Each non-title page needs ≥1 evidence item:

```json
{"quote": "处理组收率为 42.0%，对照组为 17.5%。", "path": "paper.md", "locator": "p4:L12"}
```

- `quote` must be an original sentence from `inventory.sentences` — copy it exactly (whitespace differences are tolerated; wording differences are not). Substring match both ways is accepted, so a long sentence may be quoted in full.
- `path`/`locator`: copy from the same inventory entry. Material locators are `pN:Lm` (PDF page N, line m) or `Lm`; starting-deck sentences use `slide N`.
- One evidence sentence can ground several lines; several evidence items can share a page. The union of the page's evidence numbers must cover every line number (`number_not_grounded` otherwise).
- Evidence quotes are appended to speaker notes automatically with `[path:locator]`; `notes` should add speaking order/口径/transitions, not repeat the body.

## 5. Figures

- `inventory.figures` is the registry: ids 图1..图N (en Fig1..FigN) in material appearance order, including starting-deck media/charts/tables.
- Reference by id: `"figure_refs": ["图1"]`, and cite the same id in the line text (「图1 显示…」). Unknown id → `figure_mismatch`; text citation without a registry entry → warning.
- A referenced figure with a file gets placed (contain-fit, `noChangeAspect`); a referenced figure without a file is recorded missing — never draw a replacement.
- Starting-deck entries: `kind:"chart"` transplants the native chart, `kind:"table"` the native `a:tbl` (rows/columns/numbers intact), `kind:"image"` the media bytes. Reference them the same way.
- Optional explicit `images:[{"path","figure"}]` must agree with the registry (`figure` = id, `path` = registry path).

## 6. Audience and language

- `language` must equal the case language (`zh`/`en`).
- Lay audience (科普/公众): fewer terms, plain claims, define jargon in notes. Expert audience (组会/同行): keep measurement definitions and口径. Depth changes wording, not facts, and never moves fitting content off-page.
- `brief.minutes`/`slide_count_requested` help pace the narrative (roughly one claim-cluster per page); they are recorded, not enforced as line caps.

## 7. Worked example — EXAMPLE ONLY (fictional, never copy into a real deck)

Input: `materials/notes.md` contains 「处理组收率为 42.0%，对照组为 17.5%。」 at `L3` and 「图1 给出收率对照。」 at `L5`; registry has 图1 → `fig1.png`; bounds exact=2.

```json
{
  "case_id": "example-mini-not-a-real-case",
  "language": "zh",
  "brief": {"audience": "expert", "minutes": 5, "slide_count_requested": 2},
  "slides": [
    {"index": 1, "role": "title", "title": "示例酶活比较（虚构标题）", "lines": [],
     "figure_refs": [], "notes": ["虚构示例。真实案例封面用论文原标题。"], "evidence": []},
    {"index": 2, "role": "result", "title": "示例结果：处理组 42.0% 高于对照 17.5%",
     "lines": ["处理组收率为 42.0%", "对照组为 17.5%", "图1 给出收率对照"],
     "figure_refs": ["图1"],
     "notes": ["先处理组后对照，最后指图；口径见证据原句。"],
     "evidence": [
       {"quote": "处理组收率为 42.0%，对照组为 17.5%。", "path": "materials/notes.md", "locator": "L3"},
       {"quote": "图1 给出收率对照。", "path": "materials/notes.md", "locator": "L5"}
     ]}
  ]
}
```

## 8. Repair loop

`compile` exit 2 = plan rejected (not a crash). Read `check_report.json` `errors[]`; each item names the page and the exact reason. Fix only the plan, re-run compile — **at most 2 rounds**. Never edit deck XML by hand, never fabricate a number to pass a guard. If still rejected, keep the fallback deck and run `finalize` (honest `autopilot-fallback`).