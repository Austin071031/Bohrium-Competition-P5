---
name: academic-ppt-template
description: "Compile a paper into a supplied PowerPoint template: the Agent designs the narrative plan, the script validates it and inherits the template's master, layouts, theme fonts and colors byte-for-byte. Use when the task is 学术 PPT 模板, 格式适配, 模板套用, a template pptx plus a paper or starting deck, or /input/case.json asking for an editable pptx and a PDF/PNG preview. Do not invent measurements, stretch figures, or copy examples/mini."
---

# Academic PPT template adaptation — content compilation (v1.3.0)

The skill directory name is `academic-ppt-template`, the same as `name` above. The evaluator usually installs this skill at `/skills/weekly-skill`. `$ROOT` means that directory, then `/app/submission`, then the directory of this file.

Division of labor: **you (the Agent) design the content; the script compiles and verifies it.** `prepare` extracts every material and immediately lands a complete fallback deck. You then read the real sources and write a page-level plan (`slide_plan.json`); `compile` validates the plan (schema, verbatim numbers, resolved evidence, figure registry) and builds the deck from the template. A rejected plan never destroys the fallback deck.

`examples/mini/` is fictional and marked EXAMPLE ONLY. Never copy its numbers, titles, or colors into a real deck.

**Budget discipline: at most 12 model requests for the whole case.** One `prepare` command, one plan-writing response, one `compile` command, at most 2 repair rounds, one `finalize`. Do not add review loops.

## Workflow (numbered, run in order)

### 1. Run prepare

```bash
python3 "$ROOT/scripts/adapt_deck.py" prepare --input /input --work /app/work --output /app/output
```

If the input directory is not `/input`, pass it as `--input`. This extracts **all pages** of every PDF (`pdftotext -layout`; scanned PDFs go through full-page `tesseract` OCR under a 120 s budget), writes `/app/work/source_text.md` (full marked text), `/app/work/inventory.json` (brief, bounds, template facts, sentence list with locators, figure registry 图1..图N / Fig1..FigN), and **already writes the complete fallback deck and all records** to `/app/output` (`content_mode="autopilot"`). The deliverable exists before you spend any model request on content.

### 2. Read the real material

Read `/app/work/source_text.md`, `/app/work/inventory.json`, and the case's `brief` and `output_contract`. **Read the actual sources; never guess content from labels or file names.** Note the template's layouts, the starting deck's slides/charts/tables (if any), the sentence locators (`pN:Lm`), and the figure registry ids.

### 3. Write /app/work/slide_plan.json in one response

Design the deck, then write the whole plan in a single response (<16384 tokens). Requirements:

- Main line: 研究问题 → 方法 → 结果 → 限制 → 结论 (question → method → result → limit → close). First slide `role:"title"` (cover), last slide `role:"close"`.
- Cover title: the real paper title (authors/venue may go into notes). Every other page title is a **page-level claim**, not a role label: 「结果：处理组收率 42.0% 高于对照 17.5%」, not 「结果」. zh ≤ 40 characters, en ≤ 80 characters.
- Content pages (`question/method/result/limit/close/content`): 3–6 lines of faithful claims. `figure` pages: 0–6 lines. `title` page: 0 lines.
- **Every number in titles/lines appears verbatim in the material** (the corpus guard checks this). Never invent, round, or convert a number.
- **Every claim carries evidence**: `evidence:[{quote,path,locator}]` where `quote` is an original sentence from `inventory.sentences` (substring match), `path`/`locator` copied from that entry. Each line's numbers must appear in that page's evidence quotes. Paraphrase is allowed for wording, never for facts; correlation is not rewritten as causation.
- Figures: reference registry ids in `figure_refs` (e.g. `["图1"]`); cite the same id in the line text. Every referenced figure gets placed (or its absence is recorded); do not reference an id outside the registry.
- `notes`: speaking order,口径 (measurement definitions), transitions — not a copy of the body lines. Evidence quotes are appended to notes automatically.
- Page count satisfies `inventory.bounds` (exact/max/min). Language matches the case (`zh`/`en`). Audience decides depth (lay: fewer terms; expert: keep definitions) — **but never move content that fits off the page**; the former line cap is deleted, the brief is a design reference only.
- Starting-deck charts/tables/media are registry entries too (`kind:"chart"/"table"/"image"`); reference them by id to transplant them unchanged.

Schema: `schemas/slide_plan.schema.json`. Authoring guide with a full example: `references/plan-authoring.md`.

Inline miniature sample — **EXAMPLE ONLY, fictional, never copy into a real deck**:

```json
{
  "case_id": "example-mini-not-a-real-case",
  "language": "zh",
  "brief": {"audience": "expert", "minutes": 5, "slide_count_requested": 2},
  "slides": [
    {"index": 1, "role": "title", "title": "示例酶活比较：虚构论文标题",
     "lines": [], "figure_refs": [], "notes": ["虚构示例：封面用真实论文标题。"], "evidence": []},
    {"index": 2, "role": "result", "title": "示例结果：处理组收率 42.0% 高于对照 17.5%",
     "lines": ["处理组收率为 42.0%", "对照组为 17.5%", "图1 给出收率对照"],
     "figure_refs": ["图1"],
     "notes": ["虚构示例：先报处理组，再报对照，最后指图。"],
     "evidence": [{"quote": "处理组收率为 42.0%，对照组为 17.5%。", "path": "materials/notes.md", "locator": "L3"}]}
  ]
}
```

### 4. Run compile

```bash
python3 "$ROOT/scripts/adapt_deck.py" compile --plan /app/work/slide_plan.json --input /input --work /app/work --output /app/output
```

Exit 0: the plan passed all guards; the deck is rebuilt from the template with your titles/lines/evidence/figures, exported to PDF/PNG when the tools exist, and `result.json` carries `content_mode="model-plan"` plus `plan_validation` and `figure_registry`. Exit 2: **the plan was rejected, the script did not crash**; the fallback deck and result are untouched.

### 5. Read check_report.json and repair the plan (at most 2 rounds)

Read `/app/output/check_report.json`. If `errors` is non-empty: fix **only the plan** (each error names the page, the code, and the reason — `number_not_in_source`, `evidence_unresolved`, `number_not_grounded`, `figure_mismatch`, `page_count_out_of_bounds`, `role_missing`, `schema_violation`, …), rewrite `/app/work/slide_plan.json`, and run the same `compile` command again. **At most 2 repair rounds.** Never hand-edit deck XML, never invent a number to satisfy a guard. If the plan still fails after 2 rounds, keep the fallback deck and go to step 6.

### 6. Verify and finalize

Check `result.json` (`status`, `content_mode`, contract fields) and `render_report.json` `pages[]` coverage. Then run:

```bash
python3 "$ROOT/scripts/adapt_deck.py" finalize --input /input --work /app/work --output /app/output
```

`finalize` re-checks the deck against the verbatim-number guard (restoring `deck.base.pptx` if a hand edit introduced an unsourced number) and re-stamps an honest `content_mode`: `model-plan` when the compiled deck stands, `autopilot-fallback` when a plan was attempted but the fallback deck is final. **If the budget is nearly spent (requests or time), skip authoring/repair, keep the fallback deck, and run `finalize` — an honest partial beats a forced failure.** Do not hard-pad pages.

## Output contract

Every command writes to `/app/output`: `deck.pptx`, `result.json`, `slides.json`, `evidence_map.json`, `speaker_notes.md`, `template_report.json`, `change_log.json`, `render_report.json`, `check_report.json`; plus `deck.pdf` and `preview-*.png` when export tools exist. `result.json` carries `case_id`, `status`, `brief`, `content_mode`, and every `output_contract` field (a field with no product is `null` and explained in `uncertainty`; never leave FILL). `status`: `success` = editable deck, template bytes unchanged, sourced text, export consistent or not required; `partial` = usable deck with `limits` naming the gap; `failed` = no readable case or no deck. Export failure never changes the exit code of `run`/`prepare`/`compile` (0); only plan rejection exits 2.

## What the script enforces (engine invariants)

Rules are implemented in `scripts/adapt_deck.py` and described in `references/layout-rules.md`.

- The output package starts from the template. Theme, slide master, and slide layout parts and `p:sldSz` are not rewritten (byte-checked).
- New slides clone the template slide of the closest layout (title/body/picture); every slide keeps its layout relationship. Placeholders are replaced in place.
- Overflow ladder: line spacing first (1.35 → 1.20 → 1.05 as `a:lnSpc`), then font 90% / 80%, never below 20pt title / 14pt body. **Only lines that physically cannot fit move to notes.** The brief (audience/minutes/slide_count_requested) is measured and recorded but never deletes or moves fitting lines.
- Same-layout titles snap to the layout's title-placeholder y when drift > 20000 EMU; only slide shapes change; off-page alignment is abandoned and recorded.
- Missing body placeholder → one fallback text box with the theme's Latin + East Asian faces and the higher-contrast theme color pair; the theme part is untouched.
- Pictures contain-fit with `noChangeAspect`; no stretching, no redrawing; SVG cited, not rasterized. Starting-deck native tables (`a:tbl`) and charts transplant with rows/columns/numbers intact.
- Footer/date/slide-number placeholders stay untouched on every slide.
- Figure registry: ids 图1..图N (en Fig1..FigN) in material appearance order, starting-deck media included; `compile` resolves references to placements and records `figure_mismatch` / missing files.
- Verbatim number guard on every visible slide number against the full material corpus; `evidence_map.json` keeps `file:locator` per claim.
- Export: pptx first, then best-effort PDF/PNG; `pdffonts` (when present) lists the PDF's actual fonts and substitution is recorded in `render_report.json` (`fonts_in_pdf`) and warnings.

## Limits

Python 3.9+ standard library writes the pptx. Optional environment tools: `pdftotext`, `soffice`/`libreoffice`, `pdftoppm`, `fc-list`, `tesseract`, `pdffonts`. Missing tools: pptx still written, `limits` records the gap; a scanned PDF without OCR tooling stays empty (no invented OCR text). Full-page OCR is capped at 120 s and the coverage is recorded honestly.

Self-check (temporary fixture, not a contest case):

```bash
python3 "$ROOT/scripts/adapt_deck.py" selftest
```