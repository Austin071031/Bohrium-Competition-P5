# Minimal self-check example (not an evaluation case)

A tiny declared relation graph with two deliberate faults to correct:

- `mek -> erk` is declared `direction: reverse` with meaning `inhibits`, so the
  drawn arrow `mek -> erk` must become `erk -| mek` (an inhibition tee).
- `EGF -> RAF` is a misconnected edge (spurious: not declared); it must be
  dropped.

Target orientation is **vertical** (top-to-bottom), so the layer order must run
down the page and every forward edge must point downward.

Run:

```bash
python3 scripts/run.py --input examples/minimal --output /tmp/out --work /tmp/work
```

Expected: `status: success`, 6 nodes, 5 relations, arrowhead of `erk-|mek` is a
tee, orientation `vertical`, 0 overlapping nodes, `modification_notes.json`
listing the reversed and spurious changes.
