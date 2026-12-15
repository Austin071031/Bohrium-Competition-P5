# Runtime contract (xrd-data-truth-audit)

## Paths

| Role | Path | Notes |
| --- | --- | --- |
| Input package | `/input` | `figure.svg`, `data.json` required; `figure.png`, `tools/svg2png.py` when provided |
| Work | `/app/work` | scratch space; nothing required to persist |
| Output | `/app/output` | all four deliverables below |

Entry point (fixed by the challenge statement):

```bash
python3 <skill>/fix_figure.py <package_dir> <output_dir>
```

Exit code is 0 for every handled case, including honest degradation. Exit 2
only for a malformed command line.

## Deliverables in the output directory

| File | Content |
| --- | --- |
| `figure.svg` | repaired vector figure; every byte outside a targeted repair span is identical to the input |
| `figure.png` | rasterisation of the repaired `figure.svg`, produced by the package's `tools/svg2png.py` when available |
| `issues.json` | per-element ledger: id, element (id/tag/x/y), category, found, expected, verdict, evidence (data.json JSON pointer + binding), action (`fixed` / `reported_only`); plus summary, coverage, preservation, export |
| `result.json` | unified contract (below) |
| `run.log` | execution log (extra, harmless) |

## result.json shape

```json
{
  "case_id": "<from data.json case_id/id, else package dir name>",
  "status": "success | partial",
  "skill": "xrd-data-truth-audit",
  "outputs": {"figure.svg": "<abs path>", "figure.png": "...", "issues.json": "..."},
  "output_contract": {"<every field declared in data.json output_contract>": "<artifact path or null>"},
  "summary": {"slots_ok": 0, "issues_total": 0, "issues_fixed": 0, "issues_reported_only": 0, "categories": []},
  "preservation_ok": true,
  "export_consistent": true,
  "uncertainty": ["<honest reasons; empty only when fully verified>"],
  "run": {"script": "fix_figure.py", "exit_code": 0, "exporter": "provided_tool|internal_fallback|null", "png_written": true, "panels_calibrated": 2, "python": "3.x"}
}
```

Rules:

- `case_id` is always present and never invented beyond the documented
  fallback (package directory name, disclosed in `uncertainty`).
- If `data.json` declares an `output_contract` (object, list of names, or
  list of `{name}` objects), EVERY declared field appears in
  `result.json.output_contract`. Fields with a real artifact get its path;
  unknown fields get `null` plus a reason in `uncertainty`. No placeholders.
- `status = success` requires: all adjudicated mismatches fixed, zero
  preservation violations, curve geometry identical, PNG exported by the
  provided tool, zero ambiguous slots. Anything less is `partial` with
  reasons — partial is a legitimate, honest outcome, not a failure to hide.

## Degradation matrix

| Condition | Behaviour |
| --- | --- |
| `data.json` missing/unparseable | figure copied untouched, PNG still re-exported, `status=partial`, reason recorded, no fabricated issues |
| `figure.svg` missing | structured `result.json` + `issues.json` with `status=partial` |
| axis calibration fails | geometry-bound checks degrade to report-only; `status=partial` |
| `tools/svg2png.py` missing/fails | internal Pillow fallback renders the PNG; `exporter=internal_fallback` disclosed; `export_consistent=false` |
| unexpected exception | caught; degraded outputs written; traceback in `run.log`; exit 0 |

## Environment

Python ≥ 3.10, standard library only on the main path. Pillow is used only
by the fallback rasteriser and by the synthetic example tool; its absence
degrades the fallback honestly. No network, no model requests, no
credentials.
