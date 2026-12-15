---
name: latex-compile-loop
description: >
  Diagnose, repair and verify a LaTeX project tree the way a journal compile
  requires: parse the whole tree (main file plus \input/\include sections,
  .bib, .cls/.sty), report every blocking error with file:line and a root cause
  instead of only the first engine message, apply only bounded whitelisted
  repairs, optionally run a real TeX engine in a compile-verify loop, and prefill
  /app/output/result.json with case_id, output_contract fields, a fact-to-source
  map, a cross-reference report, a reproducibility manifest, status and
  uncertainty. Use when the task is LaTeX writing, compilation, or compile-error
  repair and the input is case.json, task.md and a .tex project. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Do not invent numbers,
  citations, package states, or scientific values that are not in the materials.
---

# LaTeX compile loop

Answers the challenge's four graded questions for **LaTeX 写作与编译**:

| Question | What the skill delivers |
| --- | --- |
| 编译得通 compile-through | every blocking error with `file:line` and a root cause, plus a bounded repair and a compile-verify loop |
| 改得对 correct edit | cross-file audit of `\ref`/`\cite`/`\label`/`\includegraphics`/table columns against the real `.bib`, `.cls` and sibling files, plus the challenge's cited-entry field rule (author/title/year/venue/DOI) |
| 交得可用 usable deliverable | an editable `.tex` project tree under `/app/output/artifacts`, relative layout preserved |
| 复现得了 reproducible build | engine, class-version and per-file sha256 evidence in `reproducibility.json` |
| 事实与引用核验 fact & citation verification | every numeric literal located and tagged `citation`/`material`/`internal`/`unattributed`, so nothing is invented and gaps are listed for a human; cited entries must carry author/title/year/venue/DOI |

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths (and what a local fixture uses):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The command always writes `/app/output/result.json`, plus `diagnostics.json`,
`cross_references.json` and `reproducibility.json`, and the editable tree under
`/app/output/artifacts`. Stop only after `result.json` exists. Stdlib only
(Python 3.8+); a TeX engine (`latexmk`/`pdflatex`/`xelatex`/`lualatex`/`tectonic`)
is used only if it is already on `PATH`.

Self-check (builds its own throwaway fixture, no official case, no engine needed):

```bash
python3 /skills/weekly-skill/scripts/selftest.py
```

## Why root cause, not the first message

A TeX log stops at the first fatal error but usually hides the cause. A single
missing `\end{document}` reports "environment document ended by \end{document}";
an unmatched brace inside a multi-line `\caption` reports "File ended while
scanning use of \caption"; a 3-cell row in a 4-column table reports
"Extra alignment tab has been changed to \cr". The skill therefore reports from
**two independent evidence sources** and merges them:

1. **Static tree analysis** (`latexlib.py`) — authoritative for the *cause*:
   environment stack, line-spanning brace depth, math delimiters, table
   row/cell counts, and cross-file references. It names the file and line where
   the defect is, which the log rarely does.
2. **Engine log parsing** (`parse_compile_log`) — authoritative for what the
   engine actually saw, mapped onto the *same* error codes so the two agree.

The result is one `error_taxonomy` with a stable code per finding, its severity,
a one-line root cause, and a bounded suggested fix — never a single chain of
messages.

## Pipeline (one process, no model calls)

1. **Classify** the case: read `case.json` and `task.md`, resolve material paths
   (files or directories), fall back to scanning the input tree, and pick the
   main file (prefers a `.tex` with `\documentclass`, named `main`/`paper`/`ms`).
2. **Parse** the whole tree into a structural model per file: preamble,
   `\usepackage`, `\begin`/`\end` stack, brace depth across lines, math
   delimiters, `\label`/`\ref`/`\cite`/`\includegraphics`, and table column
   specifications.
3. **Audit across files**: `\ref` with no `\label`, duplicated `\label`,
   `\cite` with no `.bib` entry, uncited entries, bibliography entries missing
   author/title/year and — for every *cited* entry — the challenge's required
   venue (`journal`/`booktitle`) and DOI, `\includegraphics` whose file is absent
   (honouring `\graphicspath`), a command whose package is loaded nowhere in the
   project *or its template class* (`.cls`/`.sty` `\RequirePackage` is read too),
   and table rows whose cell count disagrees with the column spec. The same
   pass flags `&` outside an alignment, `\left` without `\right`, a caption
   outside a float, a label before its caption, and any section or command
   named on a `Required sections` / `必填章节` or `Required commands` /
   `必填命令` line. Those are reported, not rewritten.
4. **Bounded heal** (`bounded_heal`): apply only meaning-preserving fixes inside
   the artifact copy — append a missing `\end{document}`, strip a UTF-8 BOM.
   Every other finding is reported, not silently rewritten. Nothing semantic is
   ever edited: no new packages, no rewritten formulas, no restructured tables.
5. **Compile-verify loop** (`run_engine`): if an engine is present, run the
   recorded recipe. A `\bibliography` project is `pdflatex`, `bibtex`,
   `pdflatex`, `pdflatex` (biber when the file uses biblatex). `latexmk` and
   `tectonic` stay one invocation because they own that loop. There is no
   `-halt-on-error`, so the first pass can still write the aux file. Each
   round's command and exit code is kept. If `bibtex`/`biber` is not on `PATH`,
   that round is skipped and named. If no engine is present, the recipe is
   still written and no PDF is claimed.
6. **Prefill** every `output_contract` field, then **verify** delivery (JSON
   parses, every required field present, `target_artifact.main_tex` really on
   disk) before writing.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, all `output_contract` fields, `status`, `sources`, `uncertainty`, `change_records`, `diagnostics`, `error_taxonomy`, `cross_references`, `fact_verification`, `compile`, `reproducibility_manifest` |
| `/app/output/diagnostics.json` | the flat diagnostic list, each with code, severity, `file:line`, message, root cause and bounded fix |
| `/app/output/cross_references.json` | labels, unresolved refs, unresolved citations, orphan bibliography entries, resolved ratios |
| `/app/output/fact_verification.json` | every numeric claim with its locator and source class (`citation`/`material`/`internal`/`unattributed`) |
| `/app/output/reproducibility.json` | per-input sha256, engine path, Python version, determinism flag |
| `/app/output/artifacts/` | the editable project tree (main + sections + `.bib` + class), relative layout preserved; plus `compile.log` and the PDF when an engine ran |

## Rules

- Read `case.json`, `task.md` and the actual `.tex`/`.bib`/`.cls` files. Do not
  assume content from a domain label and do not use a pre-extracted answer layer.
- The fact-to-source map uses `file:line` locators taken from the real files.
- A repair is applied only when it cannot change document meaning; everything
  else is listed under `version_boundary.human_confirmation` and `uncertainty`.
- `success` requires a PDF from a real engine with no remaining blocking error.
  Otherwise the status is `partial` (or `refused` when no LaTeX source exists),
  and `status_reason` states exactly what is unresolved.

## Limits and failures

| Failure | Where it lands | What the run does |
| --- | --- | --- |
| No TeX engine on `PATH` | `compile.note`, `limits` | static analysis still runs; no PDF is claimed |
| Engine exits non-zero | `compile.rounds[].exit_code`, parsed `diagnostics` | the log is kept and mapped onto the same error codes |
| A material path is missing | `uncertainty`, `version_boundary.material_gaps` | reported, not invented |
| Unreadable / non-UTF8 file | `W-ENC` warning, UTF-8 fallback | parsing continues |
| Contract field cannot be determined | marked `draft` with the observed fact | never left blank, never guessed |

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write `result.json` first, then
improve only if time remains.

`examples/synthetic/` is a synthetic example, not a hidden case and not a
prepared answer. From this skill directory, `python3 scripts/selftest.py`
checks the fixture, and the command in `examples/synthetic/README.md` runs
that example.
