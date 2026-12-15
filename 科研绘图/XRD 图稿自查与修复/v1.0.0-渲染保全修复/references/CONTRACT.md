# Runtime contract (xrd-render-guard-repair)

## Paths and entry

| Role | Path |
| --- | --- |
| Input package | `/input` (`figure.svg`, `data.json` required; `figure.png`, `tools/svg2png.py` when provided) |
| Work | `/app/work` |
| Output | `/app/output` |

```bash
python3 <skill>/fix_figure.py <package_dir> <output_dir>
```

Exit 0 for every handled case including honest degradation; exit 2 only
for a malformed command line.

## Deliverables

| File | Content |
| --- | --- |
| `figure.svg` | repaired vector; every byte outside a change-order span identical to input |
| `figure.png` | raster of the repaired SVG via the package's own converter |
| `issues.json` | change-order ledger + reported-only entries + verification metrics + preservation proof + export gate + reconciliation |
| `result.json` | unified contract (below) |
| `run.log` | execution log (extra) |

## result.json shape

```json
{
  "case_id": "<data.json case_id/id, else package dir name (disclosed)>",
  "status": "success | partial",
  "skill": "xrd-render-guard-repair",
  "outputs": {"figure.svg": "<abs>", "figure.png": "<abs>", "issues.json": "<abs>"},
  "output_contract": {"<every declared field>": "<artifact path or null>"},
  "summary": {"orders_total": 0, "orders_applied": 0, "orders_rejected": 0, "reported_only": 0, "categories": []},
  "preservation_ok": true,
  "export_consistent": true,
  "reconciliation_ok": true,
  "uncertainty": ["<honest reasons>"],
  "run": {"script": "fix_figure.py", "exit_code": 0, "exporter": "provided_tool|internal_fallback|null", "png_written": true, "panels_calibrated": 2, "gate_pass": true, "python": "3.x"}
}
```

- Every field of a declared `output_contract` (object / name list /
  `{name}` list) appears; unknown fields are `null` with a reason in
  `uncertainty`. No placeholders.
- `status = success` requires ALL of: every order applied, zero
  preservation violations, curve geometry identical, reconciliation ok,
  export gate pass, zero reported-only entries, PNG from the provided
  tool. Anything less is `partial` with reasons.

## Degradation matrix

| Condition | Behaviour |
| --- | --- |
| `data.json` missing/unparseable | figure untouched, PNG still exported, `partial`, reason recorded |
| `figure.svg` missing | structured `partial` outputs |
| calibration fails for a panel | its geometry checks degrade to reported-only; `partial` |
| converter missing/fails | stdlib fallback raster (geometry only, no text), disclosed, `partial` |
| gate fails | measurements reported; `partial` |
| unexpected exception | caught; degraded outputs + traceback in run.log; exit 0 |

## Environment

Python ≥ 3.10. Main path and the PNG codec/gates are standard library only.
The synthetic example converter uses matplotlib; the real package ships its
own converter, which is called as-is. No network, no model requests, no
credentials.
