# Runtime contract (curve-svg-render-contract)

## Paths

| Role | Path | Notes |
| --- | --- | --- |
| Input | `/input` | curve image (`*.png`/`*.jpg`) + `meta.json` |
| Work | `/app/work` | scratch |
| Output | `/app/output` | deliverables below |

Entry point: `python3 <skill>/digitize.py <image> <meta.json> <output_dir>`.
Exit 0 for handled cases (incl. partial); exit 2 for a bad command line.

## Deliverables

| File | Content |
| --- | --- |
| `data.csv` | header exactly `series,x,y` |
| `figure.svg` | structured editable SVG; real `<text>` + polyline/rect; no raster |
| `result.json` | unified contract (below) |
| `render_contract.json` | compiled contract (axes/ticks/series/legend) |
| `audit.json` | gate results + round-trip metrics |
| `run.log` | execution log |

## result.json shape

```json
{
  "case_id": "<meta case_id/id, else file stem>",
  "status": "success | partial",
  "skill": "curve-svg-render-contract",
  "outputs": {"data.csv": "<path>", "figure.svg": "<path>", "result.json": "<path>"},
  "output_contract": {"<every declared field>": "<artifact path or null>"},
  "summary": {"series": {}, "audit_passed": true, "gates": {}, "roundtrip": {}},
  "uncertainty": ["<honest reasons / failed gate names>"],
  "run": {"script": "digitize.py", "exit_code": 0, "python": "3.x", "numpy": "..."}
}
```

Rules:

- `case_id` always present, never invented beyond the documented fallback.
- Every declared `output_contract` field appears (path or `null` + reason).
- `status=success` requires `audit.passed == true` AND every series non-empty.
  Any failed gate -> `partial` with gate names in `uncertainty`.

## Degradation matrix

| Condition | Behaviour |
| --- | --- |
| meta missing/unparseable | header-only data.csv, partial, reason, exit 0 |
| image unreadable | header-only data.csv, partial, reason, exit 0 |
| plot box undetected | partial, box recorded, exit 0 |
| a series empty | reported in uncertainty, partial |
| any audit gate fails | partial with failed gate names |
| unexpected exception | caught, degraded outputs, traceback in run.log, exit 0 |

## Environment

Python >= 3.10, numpy + Pillow main path; stdlib PNG fallback (PNG only). No
network, no model requests, no credentials.
