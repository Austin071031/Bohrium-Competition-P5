# Audit rules

Reference for `scripts/run.py` and `scripts/latexlib.py`: what each error code
means, where the root cause is, what the skill may auto-repair, and how status
is decided.

## Error codes

| Code | Severity | Root cause | Auto-fixable |
| --- | --- | --- | --- |
| `E-NOCLASS` | error | main file has no `\documentclass` | no |
| `E-NOEND` | error | main file has no `\end{document}` | yes — append it |
| `E-DOC-ENV` | error | `\documentclass` present but `\begin{document}` missing | no |
| `E-CLASS-MISSING` | error | `\documentclass{X}` needs `X.cls`, absent from the tree | no |
| `E-BST-MISSING` | error | `\bibliographystyle{X}` needs `X.bst`, absent | no |
| `E-BIB-MISSING` | error | `\bibliography{X}` needs `X.bib`, absent | no |
| `E-UNCLOSED-ENV` | error | `\begin{X}` never closed | no |
| `E-ORPHAN-END` | error | `\end{X}` with no `\begin` | no |
| `E-ENV-MISMATCH` | error | `\begin{A}` closed by `\end{B}` | no |
| `E-BRACE` | error | brace depth never returns to zero, or `}` goes negative | no |
| `E-MATH-OPEN` | error | `$` / `\[` / `\(` opened, never closed | no |
| `E-UNDEF-CMD` | error | undefined control sequence (from the engine log) | no |
| `E-PKG-MISSING` | error | command needs a package loaded nowhere in the project or its class | no |
| `E-CITE-UNDEF` | error | `\cite{X}` with no `.bib` entry `X` | no |
| `E-REF-UNDEF` | error | `\ref{X}` with no `\label{X}` | no |
| `E-LABEL-DUP` | error | the same `\label` key twice | no |
| `E-GRAPHIC-MISSING` | error | `\includegraphics{X}` file absent (after `\graphicspath`) | no |
| `E-TAB-COL` | error | a table row's cell count differs from the column spec | no |
| `W-LABEL-UNUSED` | warning | `\label` never referenced | no |
| `W-CITE-UNUSED` | warning | bibliography entry never cited | no |
| `W-BIBFIELD` | warning | entry missing identity (author/title/year), or a *cited* entry missing venue/DOI | no |
| `W-DUP-PKG` | warning | package loaded more than once | no |
| `W-OVERFULL` / `W-UNDERFULL` | warning | overfull/underfull box from the engine log | no |
| `W-ENC` | warning | UTF-8 BOM or non-UTF8 bytes | yes — strip BOM, decode UTF-8 |
| `W-LONGLINE` | warning | line longer than 500 characters | no |

## What may be auto-repaired

Only edits that cannot change document meaning:

- append `\end{document}` when the main file lacks it (`E-NOEND`);
- strip a leading UTF-8 BOM (`W-ENC`).

Everything else is **reported, never rewritten**: no packages are added, no
formulas or tables are changed, no citation or reference key is guessed at. Each
finding that needs judgement is listed in `version_boundary.human_confirmation`
and repeated in `uncertainty` (with a suggested fix), so a human can act on it.

## Status decision

| Condition | status |
| --- | --- |
| a real engine produced a PDF and no blocking error remains | `success` |
| no LaTeX source was found at all | `refused` |
| blocking errors remain (engine present or not) | `partial` |
| no engine available, no blocking error found | `partial` (build unverified) |

`success` is deliberately withheld when the compile step could not run: without a
PDF there is no proof the document builds, so the honest value is `partial` with
`status_reason` naming what is unverified.

## Failure handling

| Failure | Where it lands | Behaviour |
| --- | --- | --- |
| No TeX engine on `PATH` | `compile.note`, `limits` | static analysis still runs; no PDF is claimed |
| Engine exits non-zero | `compile.rounds[].exit_code`, parsed `diagnostics` | log kept and mapped to the same codes |
| Material path missing | `uncertainty`, `version_boundary.material_gaps` | reported, not invented |
| Unreadable / non-UTF8 file | `W-ENC`, UTF-8/latin-1 fallback | parsing continues |
| Contract field undetermined | marked `draft` with the observed fact | never blank, never guessed |

## Citation and fact verification

The challenge asks two things the field checks alone do not cover: that cited
entries carry author/title/year/venue/DOI, and that numbers are traceable.

- **Cited-entry fields** — `parse_bib` records identity (author/title/year) for
  every entry; `cross_file_audit` then adds `W-BIBFIELD` for any *cited* entry
  that lacks a venue (`journal`/`booktitle`/`journaltitle`) or a DOI locator
  (`doi`/`url`/`eprint`). Uncited entries are only checked for identity, since
  they should be removed or cited anyway.
- **Numeric claims** — `numeric_claims` locates every numeric literal in the
  manuscript, tagging each `citation` (a `\cite` on the same sentence),
  `material` (the number also appears in a supplied non-TeX file), `internal`
  (the same value recurs at another locator in the manuscript, e.g. a table cell
  and the prose that quotes it), or `unattributed`. Structural spans — `\ref`/
  `\cite` keys, tabular column specs, `\documentclass` arguments — are blanked
  rather than dropping the whole line, so a real sentence that happens to cite
  still has its numbers audited. `verify_facts` summarises the counts and lists
  the unattributed numbers with locators and their sentence. No number is
  invented, removed or re-sourced; gaps are reported for a human.

Both land in `result.json` under `fact_verification`; the numeric report is also
written to `/app/output/fact_verification.json`.

## v2.2 additions

| Code | Severity | Root cause | Auto-fixable |
| --- | --- | --- | --- |
| `E-PKG-ORDER` | warning | two packages loaded in an order that breaks behaviour (`xcolor` after `tikz`, `amsmath` after `amssymb`, `hyperref` after `cleveref`) | yes — move the earlier required line up |
| `E-PKG-FILE-MISSING` | error | engine reports a `.sty`/`.cls`/`.def` file not found | no |
| `E-BST-ERROR` | error | BibTeX style/database error | no |
| `E-FONT-MISSING` | warning | font not found or not loadable | no |
| `E-ENV-MISSING` | error | `\item` outside a list environment (`! LaTeX Error: Lonely \item`) | no |
| `W-TEMPLATE-META` | warning | template metadata (`\title` or `\author`) absent | no — never invent text |
| `W-TEMPLATE-BSTYLE` | warning | `\bibliography` without `\bibliographystyle` | yes — add `\bibliographystyle{plain}` |

Bounded-heal whitelist is now: strip BOM, append `\end{document}`, inject
missing packages in safe order, reorder conflicting single-line `\usepackage`
pairs, add a missing `\bibliographystyle{plain}`, pad short table rows or
comment excess cells. Everything else is reported only.

Compile loop: `latexmk`/`tectonic` one invocation; a host engine runs pass 1,
then `bibtex` only when `.aux` has both `\bibdata` and `\citation`, then up
to two rerun passes only while the log still reports unresolved references.
CJK text or `ctex`/`xeCJK`/`fontspec` selects the XeLaTeX path.
