---
name: latex-template-heal
description: >
  Diagnose, auto-heal and verify a LaTeX manuscript against its journal
  template class: resolve package load-order conflicts (xcolor before tikz,
  amsmath before amssymb, hyperref before cleveref), inject missing packages
  that the class does not provide, add a missing bibliography style, audit
  template metadata, compile with a real engine (latexmk / pdflatex / xelatex /
  lualatex / tectonic) using an adaptive round count that runs bibtex only when
  the .aux actually requests it, map the engine log to stable file:line error
  codes, and prefill /app/output/result.json with case_id, every
  output_contract field, a package graph, template compliance, a fact-to-source
  map, a cross-reference report, a completeness metric, next_actions, and a
  reproducibility manifest (engine, class, package and font versions, sha256).
  Use when the task is LaTeX compilation, template adaptation, or fixing a
  manuscript that must compile under a given .cls. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent numbers,
  citations, author names or scientific values that are not in the materials.
---

# LaTeX template heal

One command repairs the three things that make a manuscript fail to build under
a journal template, then proves what happened:

| Failure class | What the skill does |
| --- | --- |
| 宏包与加载顺序 | detects a command used without its package, injects the missing `\usepackage` in a safe order (class `\RequirePackage` is credited, `kpsewhich` confirms installed files), and reorders conflicting loads |
| 模板适配 | flags missing template metadata (`\title`, `\author`, `\bibliographystyle`) without inventing text; adds `\bibliographystyle{plain}` when `\bibliography` has none |
| 编译回合与日志 | runs the real engine with `-file-line-error`, no `-halt-on-error`; runs bibtex only when the `.aux` has `\bibdata` and `\citation`; maps `file:line:` and `!` messages onto the same taxonomy as the static audit |

Install path on Harbor: `/skills/weekly-skill`. One command, no flags:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths (what a local fixture uses):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

Always writes `/app/output/result.json`, plus `diagnostics.json`,
`cross_references.json`, `fact_verification.json`, `reproducibility.json`,
`next_actions.json`, and the editable tree under `/app/output/artifacts`.
Stop only after `result.json` exists. Stdlib only (Python 3.8+).

Self-check (builds throwaway fixtures, no official case, no engine required):

```bash
python3 /skills/weekly-skill/scripts/selftest.py
```

## Pipeline (one process, no model calls)

1. **Classify**: read `case.json` / `task.md`, resolve declared paths, scan the
   input tree, pick the main `.tex` (a file with `\documentclass`, named
   `main`/`paper`/`ms` preferred).
2. **Parse the full tree**: preamble, `\usepackage`, `\begin`/`\end` stack,
   cross-line brace depth, math delimiters, `\label`/`\ref`/`\cite`/`\includegraphics`,
   table column specs, `.cls`/`.sty` `\RequirePackage`, `.bib` entries.
3. **Audit across files**: unresolved refs/cites, duplicate labels, missing
   graphics (honouring `\graphicspath`), uncited entries, bibliography fields
   (author/title/year always; venue/DOI for every cited entry), missing
   commands' packages, package **load-order conflicts** (`E-PKG-ORDER`),
   template metadata gaps (`W-TEMPLATE-META`, `W-TEMPLATE-BSTYLE`), table
   cell-count mismatches, and build inputs absent from both the tree and the
   installed TeX distribution (`kpsewhich`).
4. **Bounded heal** (artifact copy only, every step logged in `heal_changes`):
   strip BOM, append missing `\end{document}`, inject a missing package only
   when `kpsewhich` finds its `.sty` (`E-PKG-MISSING`; an uninstalled package
   is reported and left untouched), reorder conflicting single-line
   `\usepackage` pairs (`E-PKG-ORDER`), add `\bibliographystyle{plainnat}`
   when natbib is in use otherwise `{plain}` before a `\bibliography` that
   has none (skip biblatex; skip when the `.bst` is not installed), pad short
   table rows / comment excess cells (`E-TAB-COL`). Nothing semantic is ever
   edited: no formula, no numeric cell, no citation key, no author name.
   The skill bundle ships no `.cls`/`.sty`/`.bst`; those files are read from
   the case input when the platform provides them.
5. **Compile-verify loop**: `latexmk`/`tectonic` run once; a host engine runs
   pass 1, then `bibtex` **only if** the `.aux` contains `\bibdata` and
   `\citation`, then up to two extra passes only while the log still asks for
   a rerun or reports unresolved references. `-file-line-error` makes the log
   name `file:line`, parsed into the same error codes; `LaTeX Warning:
   Reference/Citation ... undefined` and `! Undefined control sequence` map to
   `E-REF-UNDEF` / `E-CITE-UNDEF` / `E-UNDEF-CMD`. CJK text or
   `ctex`/`xeCJK`/`fontspec` selects the XeLaTeX/LuaLaTeX path automatically.
6. **Re-audit and prefill**: the healed tree is re-parsed; `post_heal_audit`
   counts found/repaired/residual, `completeness` reports the numbers,
   `next_actions.json` lists each residual blocker with close-match candidates
   (never auto-applied), and every `output_contract` field is filled and
   verified.

## Outputs

| File | Meaning |
| --- | --- |
| `result.json` | `case_id`, all `output_contract` fields, `status`, `status_reason`, `sources`, `uncertainty`, `change_records`, `diagnostics`, `diagnostics_post_heal`, `post_heal_audit`, `error_taxonomy`, `cross_references`, `fact_verification`, `package_graph`, `template_compliance`, `completeness`, `task_checklist`, `compile`, `reproducibility_manifest`, `heal_changes` |
| `diagnostics.json` | flat list: code, severity, `file:line`, message, bounded fix |
| `cross_references.json` | labels, unresolved refs/cites, orphan entries, resolved ratios, close-match candidates |
| `fact_verification.json` | every numeric claim with locator and source class |
| `reproducibility.json` | per-input sha256, engine path+version, template class version, package versions, fonts seen in the log, Python version |
| `next_actions.json` | residual blocking findings with locator, fix and candidates |
| `artifacts/` | editable project tree (relative layout preserved) + `compile.log` + PDF when an engine ran |

## Status rules

- `success`: a real engine produced a PDF and no blocking error remains in the
  delivered tree.
- `partial`: blocking errors remain, or no engine was available to confirm the
  build (no PDF is claimed).
- `refused`: no `.tex`/`.ltx` source found.
- Missing engine, missing package file, missing font, non-UTF8 bytes, malformed
  `case.json` are recorded honestly in `compile.note`, `limits` and diagnostics;
  the run still writes `result.json` when the input is unreadable.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write `result.json` first.

`examples/synthetic/` is a synthetic example (NOT an official case, NOT a
prepared answer). From the skill directory, `python3 scripts/selftest.py`
checks the behaviours, and the command in `examples/synthetic/README.md` runs
the example.
