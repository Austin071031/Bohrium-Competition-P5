# Series figures: asset reuse and style unification (self-check example)

This is a **local self-check fixture**, not an official case and not a submitted result.
The material is a real slice of KEGG `hsa04010` (12 entries, 9 relations, verbatim gene
symbols) so the parser is exercised on genuine pathway markup.

Two figures must end up in one visual system:

- Same font everywhere: DejaVu Sans, node text 10 px, title 16 px.
- Palette: gene `#CFE3F5`, compound `#F9E3C8`.
- Canvas 900x600 for both figures.
- Keep every node label and every relation exactly as given; do not drop or merge nodes.
- Figure B names two gene entries in `objects`: both must be present and are
  drawn with the heavier stroke width; the other entries are **not** dropped.
- Deliver editable SVG per figure, `style.json`, `asset_map.json`, `result.json`.

## Expected

- `fig_example_a.svg` and `fig_example_b.svg` — both carry all 12 entries of the
  slice and all 9 relations; figure B marks the 2 named objects `data-in-scope="1"`,
  and both figures get their PNG previews.
- `style.json` with `token_source: derived:case+task`.
- `asset_map.json` accounting for both declared assets (`gene`, `compound`).
- `result.json` with `case_id: example-minimal-001` and 19/19 consistency checks,
  including `content.declared_objects_present` passing for figure B.

Run it:

```bash
python3 ../../scripts/run.py --input . --output /tmp/example-out
```
