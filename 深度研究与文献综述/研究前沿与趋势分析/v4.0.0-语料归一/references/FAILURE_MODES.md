# Failure modes

Each row is a real condition, the signal the pipeline sees, what it does, and
what the artifact says. None of them aborts the run without a `result.json`.

| Condition | Signal | Behaviour | Artifact field |
| --- | --- | --- | --- |
| No `case.json` | `load_case` finds no file | products still computed from `task.md`; `case_id` falls back to the input directory name | `case_id`, `uncertainty.material_limits` |
| Unparseable `case.json` | root is not an object | `parse_error` recorded; contract passthrough skipped; products still computed | `run_status.limits` |
| `pdftotext` missing | exit 127 on the first rung | falls to `-layout`, then `pypdf`, then reports the source unreadable | `sources[].extraction_method`, `sources[].errors` |
| Corrupt / encrypted PDF | every rung empty or error | source kept with `readable=false`; run becomes `partial`; readable sources still produce all four products | `run_status.status`, `sources[].errors` |
| Scanned PDF (image only) | all rungs return empty text | same as corrupt; no OCR is claimed | `sources[].errors` |
| A source with no datable year | no venue line on the front matter, no arXiv id, no metadata year | listed as undatable; the year is **never** guessed; a theme seen only there is `present_but_undatable` | `year_basis.unknown_year_sources`, `theme_evolution.themes[].status` |
| A year only in metadata | no quotable page states it | used for the resolved year but flagged unquotable, and the run becomes `partial` | `year_basis.sources_with_unquotable_year` |
| Theme with no matching passage | no lexicon term anywhere | `not_evidenced_in_material` with a coverage note | `theme_evolution.themes[].status` |
| Empty / off-topic retrieval | no item passes the gate | empty `evidence_matrix`; gaps become coverage results; status `failed` or `partial`; no plausible trend invented | `evidence_matrix`, `run_status` |
| Fabricated quote | not a substring after normalisation | rejected with `quote_not_verbatim`; never enters the matrix | `rejected_evidence` |
| Quote on the wrong page | verifies in the body, misses the page | repaired to the unique page that holds it and logged; ambiguous -> rejected | `evidence_matrix[].locator`, `gate_report.locator_repairs` |
| Metadata JSON offered as evidence | `searchable=false` on a metadata source | rejected as not quotable | `rejected_evidence[].gate_reason` |
| Caption read as a gap | passage `kind` is `caption`/`table` | excluded from gaps by kind and by the negative-cue list | `research_gaps.quoted_gaps` |
| Two year bases disagree | `basis_conflict` on a source | both sides kept in `conflicts`; resolved year declared | `conflicts`, `year_basis.per_source[].basis_conflict` |
| Year basis changes the conclusion | peak year differs across bases | `basis_changes_conclusion=true`; the verdict repeats it | `time_trend.basis_changes_conclusion` |
| Every source has one year | `|delta|` can never reach 2 | all changes are `flat` / `single_year_fluctuation`; no turning point is claimed | `time_trend.changes[]` |
| Material volume explodes | many sources, many passages | per-source year detection and per-theme counting are linear; no unbounded candidate search is performed | n/a (bounded by design) |
| Permission denied on a material file | `OSError` from the extractor | source recorded unreadable with the error class; run continues | `sources[].errors` |
| Unexpected exception | any other `Exception` | caught in `run.py`; honest `failed` result written; traceback to `run_report.md` | `run_status.status=failed` |
| Skill not installed where expected | `/skills/weekly-skill` and `/app/submission` absent | falls back to the directory of `SKILL.md`; if `run.py` is absent, exits 2 | stderr |

## Not handled (stated so it is not mistaken for handled)

- OCR of scanned PDFs: no OCR engine is bound; such a source is reported unreadable.
- Live database or web retrieval: the skill never goes online.
- Citation counts: the local material has none, so no citation-based selection is
  offered and none is simulated.
- Re-running a paper's experiment or re-deriving a reported metric.
- Long multi-hop reasoning across sources beyond what a theme/year/gap rule can
  express: the agent can add judgement in `theme_evolution` consumers, but the
  pipeline itself does not reason.
