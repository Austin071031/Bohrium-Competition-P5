---
name: local-edit-version-guard
description: >
  Make one precise local edit to an existing scientific figure and prove nothing
  else moved. Reads /input/case.json plus task.md for four things the case always
  states: which base version to edit, which object or region to change, what the
  change is (colour, material, shape, or a replacement asset), and which area
  must stay untouched. Resolves the named base against a version ledger anchored
  by sha256, patches only the target element as text so every other byte of the
  source is carried over unchanged, re-reads the produced file with an
  independent parser to verify the edit landed and the protected region is
  byte-identical, appends a ledger entry so the next round starts from the
  version that was actually confirmed, and writes /app/output/result.json plus
  the edit log and a before/after comparison. Use when the task is a local
  figure edit with a protected region or a chain of successive revisions. Do NOT
  use it for whole-figure restyling, re-layout, relation correction, batch
  captions or bilingual typesetting, or for inventing detail the source never
  had.
---

# Local edit with version guard

The skill directory is `local-edit-version-guard`, the same as `name` above.
The evaluator installs it at `/skills/weekly-skill`; the submission landing path
is `/app/submission/SKILL.md`. `$SKILL` means that directory, falling back to
the directory of this file.

## Do this first (one command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

That one run does the whole job: read → resolve base → resolve mask → patch →
verify → ledger → contract → compare. Optional flags: `--input DIR --output DIR
--work DIR --no-compare`.

If the run reports `status: blocked`, read `exceptions`: it names the base
version candidates and what did not match. Fix the input, never guess a base.

## The four things every case states

The task statement is explicit that "每一轮修改基于哪一版底图、改哪里、怎么改、哪些区域不能动，均由输入明确指定." So the skill never decides science, never re-derives style, and never picks a base by recency.

| Concept | Read from (aliases) |
| --- | --- |
| base version | `base`/`base_version`/`from`/`from_version`/`based_on`/`parent`/`source_version`, or the round's own `base` |
| target | `object`/`target`/`id`/`object_id`/`node`/`element`/`name`/`label`, or a `region` |
| change | `change`/`set`/`to`/`properties`/`attrs`, or `attribute`+`value`/`to`, plus flat `color`/`fill`/`shape`/`material`/`asset` |
| protection | `protected`/`protect`/`keep`/`untouched`/`must_not_change`/`frozen` |

Rounds are read from `rounds`/`round`/`steps`/`iterations` when present, else the
top-level fields are treated as a single round. Both shapes work in one run: a
whole chain in one call, or one call per round against a ledger that is already
on disk (`--work` keeps it).

## What it writes to `/app/output`

| File | Contents |
| --- | --- |
| `<contract figure name>` | the edited figure, `edited.svg` by default |
| `edit_log.json` | one entry per edit: object, attribute, old value, new value, basis, region, verified |
| `version_ledger.json` | per round: version, parent, base sha256, edits, protected set, output sha256, confirmed |
| `comparison.svg` | before and after panels side by side, labelled |
| `result.json` | `case_id`, status, artifacts, verification table, prefilled contract |

If the base is a raster image, the pipeline edits pixels inside the resolved
mask, verifies that pixels outside it are unchanged, and writes `edited.png` +
`comparison.png` instead. The SVG path never rasterises; the raster path never
guesses geometry it cannot see.

## How the work is decided

1. **Only the named element is rewritten.** The source file is kept as text and
   the patch is applied to that element's opening tag (or to its replacement
   element). Everything outside the target span is carried through verbatim:
   attribute order, quoting, self-closing style, number formatting, whitespace.
   Re-serialising the whole document would look equivalent and would still fail
   the "nothing else may change" dimension, because `70` becomes `70.0` and `'`
   becomes `"`. Observation is a check; construction is a guarantee.
2. **The base is resolved, never assumed.** The named base must map to exactly
   one ledger entry or exactly one file, and its sha256 must match what the
   ledger recorded. "Newest file in the folder" and "the one with the closest
   name" are exactly the failure this task is about, so an unresolved or
   ambiguous base stops the run as `blocked` with the candidates listed.
3. **The mask is resolved and printed before editing.** Object lists, regions
   (bbox / polygon / circle) and "everything except X" all normalise to one
   structure of element indices plus geometry. A mask that resolves to no
   element, or that would leave the target inside the protected area, stops the
   run instead of editing the whole figure.
4. **Only the attributes the case names change.** The four attribute families
   are colour, material, shape and replacement asset. `fill` alone never drags
   `stroke`, and a new stroke width is sampled from sibling elements of the same
   role rather than invented, so the edited object still belongs to the figure.
5. **Verification re-reads the output from zero.** A separate parser reads the
   produced file and the base file and compares: element set, canvas, every
   non-target element's raw text, every text node, and each requested attribute
   on each target. Protected-area violations are reported with the offending
   element ids. `status` is `success` only when every check passes.
6. **The ledger is what the next round trusts.** Each entry records the base
   sha256 and the output sha256, so a later round can prove it started from the
   confirmed version and can replay earlier edits as assertions.

## If the script cannot resolve the case

Stop and say so instead of drawing something plausible. The script writes
`status: partial` with the unresolved field names. In that state the agent may
edit by hand, but the same rules bind it: patch the named element only, carry
every other byte through, and record the same edit log. `references/predicates.md`
is the checklist a hand edit must satisfy before it counts as done.

## When the base is a raster image

The command above is the SVG path. If it prints `blocked` or
`raster_base_unsupported`, and `output_contract` names a PNG (the public case
shape is `figure.png`, `before_after.png`, `changes.md`):

1. Read `versions.json` when it is in the input. The base is the version that
   file names. Do not open `current.png` just because it is the newest file.
2. Change only the region the case names. Every other pixel is copied from
   that base. Do not invent detail the base does not show.
3. Write those contract filenames, not `edited.svg`. `result.json` keeps
   `case_id` and those paths. `changes.md` lists each change and the base
   version id.
4. A `{type, value}` contract field means the filename is `value`. The script
   does not rewrite a `.png` value into `edited.svg`, and it does not write
   SVG text into a PNG name.

## Honesty rules

- Nothing is invented. No detail that the source never contained is drawn back
  in, and no bitmap content is recovered into vector text.
- An attribute the case asks for but the source cannot express is reported as
  unresolved in `edit_log.json` and `uncertainty`, never approximated silently.
- A raster backend that is missing is reported as `comparison_unavailable` with
  the reason; the SVG stays the deliverable.
- A contract field with no measured value stays `null` with a stated reason. No
  `<FILL>` placeholder ever reaches `result.json`.
- Text grouping and bilingual typesetting are out of scope by the task's own
  boundary statement; the skill records them as out of scope rather than
  restyling them.

## Limits

- The SVG reader handles the element and attribute subset SVG itself defines,
  including nested groups, `<use>`, inline `<style>` blocks and `url(#id)`
  references. Namespaced attributes are preserved but not interpreted.
- Elements located only by a `label` match are matched case-insensitively on the
  text content or `data-label`; if two elements carry the same label the run
  reports the ambiguity instead of picking one.
- A raster base is not edited by this script. Use the section above: the
  version named by `versions.json`, contract filenames unchanged.
- Geometry conversions (`rect` → `circle`/`diamond`/… ) derive from the target's
  own bounding box, so a rotated target keeps its box, not its rotation.
