# Expected output for `examples/synthetic` - EXAMPLE, not a platform result

This is the output of the shipped synthetic example, kept so a reader can tell a
working install from a broken one at a glance. The material under
`examples/synthetic/materials/` is fabricated for this demo; nothing here is a
real paper or a real platform case.

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
```

Expected stdout:

```
DONE: /tmp/o/result.json  verdict=blocked  premises=14  supported=10
```

## Expected verdict

| Field | Value |
| --- | --- |
| `feasibility_verdict.verdict` | `blocked` |
| `blocked_by` | `P8` |
| `remaining_assumptions` | `P3`, `P4`, `P6` |
| `quality_metrics.quote_veracity` | `1.0` |
| `quality_metrics.locator_veracity` | `1.0` |
| `run_status.status` | `success` |

## Expected premise states

| Premise | State | Why |
| --- | --- | --- |
| P1 records figure | `supported` | `41,208 records` occurs verbatim at 1:9 |
| P2 compute budget | `supported` | `600 GPU-hours` at 1:12 |
| P3 site access | `assumption_unverified` | material says no agreement is signed; a restatement is not support |
| P4 annotator hiring | `assumption_unverified` | planned in month 2 and unfunded; nothing disposes of it |
| P5 no licence needed | `supported` | the extract's terms state research use without restriction |
| P6 withdrawn projects | `assumption_unverified` | the plan assumes no correction; the material only describes the defect |
| P7 calibration budget | `supported` | operators calibrate; no project budget needed |
| P8 correction size | `refuted` | the pilot says `15 percent`; the premise says `8 percent` |

P8 is the case that matters: a figure conflict on a shared noun blocks the
verdict, and the report names it instead of averaging it away.
