---
name: academic-ppt-template
description: "Apply a supplied PowerPoint template's master, layouts, theme fonts, and colors to an academic deck, and keep every slide tied to a source sentence. Use when the task is 学术 PPT 模板, 格式适配, a template pptx plus a paper or starting deck, or /input/case.json asking for an editable pptx and a PDF/PNG preview. Do not invent measurements, stretch figures, or copy examples/mini."
---

# Academic PPT template adaptation

The skill directory name is `academic-ppt-template`, the same as `name` above. The evaluator usually installs this skill at `/skills/weekly-skill`. `$ROOT` means that directory, then `/app/submission`, then the directory of this file.

`examples/mini/` is fictional and marked EXAMPLE ONLY. Never copy its numbers, title, or colors into a real deck.

## First command

Do not draft slides yourself. Run:

```bash
python3 "$ROOT/scripts/adapt_deck.py" run --input /input --work /app/work --output /app/output
```

If the input directory is not `/input`, pass that directory as `--input`. The command reads the case, the template, and the source material, then writes:

- `deck.pptx` — editable slides whose theme, slide master, and layouts are the template's own parts
- `template_report.json` — master, layout, theme fonts and colors, and whether those parts are byte-for-byte unchanged
- `slides.json` — page role, title, lines, and the measured brief
- `evidence_map.json` — each claim with `file:locator`
- `speaker_notes.md` — notes, including lines that did not fit
- `change_log.json` — font steps, spacing steps, title alignment, and overflow
- `render_report.json` — source hashes, fonts, PDF/PNG, per-page text coverage, or the reason a preview is missing
- `check_report.json`
- `result.json` — `case_id`, `status`, `brief`, and every `output_contract` field

A contract field that maps to a file is a relative path. A field with no product is `null`. `case_id` is the value read from the case, never an empty string and never the field's description.

## After the command

Read `/app/output/check_report.json`. If `errors` is empty, stop. Do not rewrite claims, numbers, colors, or the theme.

If `errors` is not empty, run:

```bash
python3 "$ROOT/scripts/adapt_deck.py" finalize --input /input --work /app/work --output /app/output
```

`finalize` restores `/app/work/deck.base.pptx` when a slide contains a number that is not in the material. Do not type a number that is not in a source quote.

`success` means the deck is editable, the template master, layouts, and theme bytes are unchanged, slide text is sourced, and the export either matches or was not required. `partial` means the deck is editable and `limits` names the gap. `failed` means there was no readable case or no deck.

## What the script enforces

Rules are implemented in `scripts/adapt_deck.py` and described in `references/layout-rules.md`.

- The output package starts from the template. Theme, slide master, and slide layout parts are not rewritten.
- New slides are clones of a template slide for the closest layout: title, body, or picture. Every shown slide keeps that layout relationship.
- Placeholder text is replaced in place. Font size changes only when the placeholder box cannot hold the text. Line spacing is tightened first (1.35 → 1.20 → 1.05 as `a:lnSpc`), then the font ladder 90%, 80% of the original size, and never below 20pt for a title or 14pt for body. Lines that still do not fit move to the notes. A shape that already fits keeps its original size and spacing.
- When `case.json`/`task.md` give minutes and a page count, the body line count per slide is capped at `max(2, min(6, round(minutes / pages * 2)))`. A lay audience (科普/非专业/public) lowers the cap by one, minimum 2; an expert audience (组会/同行/expert) keeps it. Lines past the cap move to the notes unchanged. No minutes and no audience means no capping. The measured `brief` (audience, minutes, slide_count_requested, lines_per_slide_cap) is written to `slides.json` and `result.json`.
- Slide titles that share a layout are snapped to that layout's title-placeholder y when they drift by more than 20000 EMU. Only slide shapes are edited; layout, master, and theme parts stay byte-identical. A title that would land off-page is left in place and recorded in `change_log.json`.
- A missing body placeholder becomes one fallback text box. That box uses the theme's Latin and East Asian faces separately, and the theme color pair with the higher contrast. The theme part itself is not edited.
- Pictures and charts are fitted inside the placeholder with `contain` and `noChangeAspect`. They are not stretched and not redrawn. A missing image or an incomplete chart is recorded, not replaced with a new plot. SVG is cited and not rasterized.
- Native tables (`a:tbl`) in the starting deck are transplanted into the template slide with their rows, columns, and numbers intact. A table is not flattened into text and not redrawn.
- Footer, date, and slide-number placeholders are left as they are, on every slide.
- Sentences on a slide are contiguous source text. Two different numbers for the same measure both stay. Correlation is not rewritten as causation.

## Limits

Python 3.9+ and the standard library are enough to write the pptx. Optional tools already in the environment: `pdftotext`, `soffice` or `libreoffice`, `pdftoppm`, `fc-list`, and `tesseract`. If one is missing, the pptx is still written and `limits` records the gap. A scanned PDF without text stays empty; the script does not invent OCR text when `tesseract` is absent.

Self-check, using a temporary fixture rather than a contest case:

```bash
python3 "$ROOT/scripts/adapt_deck.py" selftest
```
