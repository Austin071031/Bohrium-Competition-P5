# Runtime contract (curve-data-metrology)

## Paths

| Role | Path | Notes |
| --- | --- | --- |
| Input | `/input` | curve image (`*.png`/`*.jpg`) + `meta.json` |
| Work | `/app/work` | scratch; nothing required to persist |
| Output | `/app/output` | deliverables below |

Entry point (fixed by the challenge): `python3 <skill>/digitize.py <image> <meta.json> <output_dir>`.
Exit 0 for every handled case (including honest partial); exit 2 only for a
malformed command line.

## Deliverables

| File | Content |
| --- | --- |
| `data.csv` | header exactly `series,x,y`; one row per recovered line point / bar |
| `figure.svg` | editable `<text>` + real `<polyline>`/`<rect>`; no `<image>`/base64 |
| `result.json` | unified contract (below) |
| `metrology.json` | calibration evidence, series assignment, per-point sigma, re-projection fidelity |
| `run.log` | execution log |

## result.json shape

```json
{
  "case_id": "<meta case_id/id, else file stem>",
  "status": "success | partial",
  "skill": "curve-data-metrology",
  "outputs": {"data.csv": "<path>", "figure.svg": "<path>", "result.json": "<path>"},
  "output_contract": {"<every declared field>": "<artifact path or null>"},
  "summary": {"series": {}, "mean_reprojection_coverage": 0.0, "fidelity": {},
              "xcal_confidence": "high", "ycal_confidence": "high"},
  "uncertainty": ["<honest reasons; empty only when fully verified>"],
  "run": {"script": "digitize.py", "exit_code": 0, "python": "3.x", "numpy": "..."}
}
```

Rules:

- `case_id` always present, never invented beyond the documented fallback.
- If meta declares `output_contract`, EVERY field appears; real artifact -> path,
  unknown -> `null` + reason in `uncertainty`. No placeholders.
- `status=success` requires: both axes calibrate (high/medium), every declared
  series yields >=1 point/bar, mean re-projection coverage >= 0.6. Anything less
  is `partial` with reasons.

## Degradation matrix

| Condition | Behaviour |
| --- | --- |
| meta missing/unparseable | header-only `data.csv`, `partial`, reason, exit 0 |
| image unreadable | header-only `data.csv`, `partial`, reason, exit 0 |
| axis calibration fails | `partial`, calibration evidence recorded, exit 0 |
| a series yields nothing | that series reported in `uncertainty`, `partial` |
| low re-projection coverage | `partial` with coverage reason |
| unexpected exception | caught, degraded outputs, traceback in `run.log`, exit 0 |

## Environment

Python >= 3.10, numpy + Pillow on the main path; stdlib PNG decoder fallback
when Pillow is absent (PNG only). No network, no model requests, no credentials.
