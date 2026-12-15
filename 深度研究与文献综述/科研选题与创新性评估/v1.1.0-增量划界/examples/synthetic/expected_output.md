# Expected output for `examples/synthetic` - EXAMPLE, not a platform result

Kept so a reader can tell a working install from a broken one. Every prior work,
axis value and contribution in this example is fabricated.

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
```

Expected stdout:

```
DONE: /tmp/o/result.json  decision=revise  works=4  contributions=5
```

## Expected decision

| Field | Value |
| --- | --- |
| `decision.decision` | `revise` |
| `decision.nearest_work` | `W3` |
| `decision.nearest_delta` | `5` |
| `decision.must_revise` | `C1`, `C2`, `C4`, `C5` |
| `metrics.works_total` | `4` |
| `metrics.idea_axes_stated` | `5` |
| `run_status.status` | `success` |

## Expected comparison matrix

| work | task | method | data | eval | conclusion | delta |
| --- | --- | --- | --- | --- | --- | --- |
| W1 patching for long-horizon forecasting | differs | differs | differs | same | differs | 4 |
| W2 linear baselines revisited | differs | differs | differs | same | differs | 4 |
| W3 irregular clinical imputation | differs | differs | differs | differs | differs | 5 |
| W4 patch encoders on clinical vitals | same | differs | differs | same | differs | 3 |

## Expected coverage

| claim | type | axis | status | by |
| --- | --- | --- | --- | --- |
| C1 mask-conditioned patch encoder | method | method | partially_covered | W1 |
| C2 new multi-site vitals corpus | data | data | partially_covered | W4 |
| C3 patching shortens the attended sequence | method | method | not_covered | - |
| C4 patching lowers long-horizon error | conclusion | conclusion | partially_covered | W1 |
| C5 first application to clinical vitals | scenario | task | partially_covered | W4 |

The point of this example is C5: the idea claims first application to clinical
vitals, but **W4 already does patch encoding on clinical vitals**, so the
scenario claim is only partially new. The decision is `revise`, not `go`, and the
work that blocks the claim is named.
