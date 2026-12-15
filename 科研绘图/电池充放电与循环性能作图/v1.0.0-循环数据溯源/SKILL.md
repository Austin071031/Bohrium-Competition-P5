---
name: battery-cycle-provenance
description: >
  Build a battery charge-discharge and cycling-performance figure from a raw
  cycler CSV plus a JSON requirements/case file, with an auditable provenance
  ledger. It resolves column aliases and units, identifies charge/discharge
  steps and cycles with explicit evidence, converts active mass to specific
  capacity, computes Coulombic efficiency and capacity retention strictly from
  the configured basis, refuses to interpolate missing records, and writes
  figure.svg + result.json (case_id and every output_contract field). Use for
  battery cycler CSVs with voltage/capacity/time series or per-cycle summary
  tables, including missing cycles, missing voltage rows and Ah/mAh/mAh per g
  and mg/g/ug mass variants. Do NOT use it for XRD, microscopy, general
  statistical charts, proprietary binary cycler files, or for drawing a
  multi-cell comparison figure; it reports the measured record, not a
  scientific explanation of degradation.
---

# Battery cycle provenance

The skill directory is `battery-cycle-provenance`, the same as `name`.
The evaluator installs it at `/skills/weekly-skill`; the submission landing
path is `/app/submission/SKILL.md`. `$SKILL` below means that directory,
falling back to the directory of this file.

## Do this first (one command)

```bash
SKILL=${SKILL_DIR:-/skills/weekly-skill}
python3 "$SKILL/scripts/plot_cycles.py" <data.csv> <requirements.json> /app/output
```

If the caller has not yet resolved the file names, inspect `/input` and pass
the real paths; with no arguments the script searches `/input` for a CSV and a
requirements/case JSON. An explicitly named but missing input is an error (and
the script records a `blocked` result) rather than a reason to pick another
file. The root wrapper `plot_cycles.py` forwards to the same implementation.

One run writes `figure.svg`, `result.json`, `cycle_metrics.csv`, `summary.json`,
`caption.txt`, `data_audit.json`, `step_ledger.csv`, `figure_manifest.json` and
`notes.md`. Do not hand-edit the SVG afterwards; fix the input or the config
and rerun.

## Runtime contract

| Item | Contract |
| --- | --- |
| Input | `/input/case.json` and `/input/task.md`; the CSV and requirements JSON they name |
| Work directory | `/app/work` (not required for intermediate files; no writes are needed there) |
| Output directory | `/app/output` |
| Required outputs | `figure.svg` and `result.json` |
| Result metadata | `case_id` and every field named by the case `output_contract`, at the top level and under `output_contract` |
| Status | `success`, `partial` or `blocked`, with the reason and the evidence in `result.json` |
| Missing data | never interpolated; nulls carry a reason |

The script also accepts `--data`, `--requirements`, `--output`, `--case` and
`--quiet`. It is standard-library Python 3 only, so it runs in the supplied
science image without pandas, scipy or matplotlib.

## What it reads

- a CSV anywhere under the supplied CSV path (or `/input`), including a
  preamble before the header, comma/semicolon/tab/pipe delimiters, UTF-8 or
  GB18030 text, a units row, Chinese or English headers, and the column roles
  `cycle`, `phase`/`branch`, `step_id`, `voltage`, `capacity`,
  `charge_capacity`, `discharge_capacity`, `current`, `time`, `cell`,
  `sequence`, `complete`, `ce`, `retention`;
- a requirements JSON or `case.json`, including a nested `config`,
  `requirements`, `settings`, `plot` or `params` object; a sibling `case.json`
  supplies `case_id` and `output_contract` when the requirements file does not.

The exact alias, unit and configuration vocabulary is in
`references/data-contract.md`, `references/unit-and-metrics.md` and
`references/step-evidence.md`.

## What the pipeline does

1. **Resolve the record.** Detect the header and column roles, read units from
   the header/units row/config, and record every mapping with its header text.
2. **Resolve steps and cycles.** Find charge/discharge/rest groups; resolve the
   branch by explicit label, branch-capacity column, declared current convention,
   voltage trend, default current sign or, last, step order. The chosen evidence
   is written to `step_ledger.csv` and `data_audit.json`. Group boundaries,
   observed cycles, absent cycles and incomplete cycles are all recorded.
3. **Reconstruct capacity.** Interpret reset, global/lifetime, incremental and
   current-integration counters; split a summary row that carries both branch
   columns; never divide an already-specific capacity by mass again.
4. **Apply the configured metric meanings.** Cycle charge/discharge capacity,
   active-mass specific capacity, the configured capacity branch, the configured
   CE numerator/denominator, the configured retention reference branch/cycle,
   and the configured target/profile cycles.
5. **Handle gaps honestly.** Missing capacity rows are omitted; missing voltage
   rows break the profile line; absent cycles are not bridged; CE/retention are
   null when a required branch or positive denominator is missing.
6. **Render and verify.** Export an editable SVG with three measured panels
   (charge-discharge profiles, cycling capacity + CE, retention) and a
   provenance strip. Read the SVG back (XML, width, text/no-image check) and
   write the verification into `figure_manifest.json` and `result.json`.
7. **Fill the contract.** Map every `output_contract` field to a computed value
   or a produced artifact; unknown fields stay `null` with a reason in
   `contract_map`; never write `<FILL>`.

## Hard rules

- The configuration is authoritative for capacity branch, retention basis, CE
  definition and target/profile cycles. Never silently switch to a different
  basis to make a chart look complete.
- Never invent a cycle, a charge/discharge branch, a zero baseline, a missing
  endpoint, a mass of 1 g or a "clean" missing-data gap. Record it and use
  `partial` when a required quantity is unavailable.
- A column that is already in `mAh/g` is not divided by mass. A generic
  capacity column with no direction is not used as both charge and discharge.
- Active mass, capacity unit, phase inference and any fallback assumption are
  written to `assumptions` / `warnings` / `data_audit.json`, not hidden.
- Report `blocked` with the concrete reason if the cycle role or the capacity /
  current-time roles cannot be identified; still write `result.json` and a
  minimal figure so the caller sees what failed.
- Do not write credentials, tokens or fabricated scores anywhere.

## Verify before finishing

1. `result.json` parses (JSON), has `case_id`, a status and every contract field.
2. `figure.svg` parses as XML, has real `<text>` elements and no `<image>`; its
   `width` equals the requested target.
3. `cycle_metrics.csv` and `data_audit.json` agree with `result.json` on
   per-cycle values; `step_ledger.csv` names the evidence for each branch.
4. `missing` / `warnings` / `assumptions` explain every null or low-confidence
   inference.
5. Offline self-test:

```bash
python3 "$SKILL/scripts/selftest.py"
```

The self-test uses temporary directories and prints `ALL ... SELFTESTS PASSED
(6/6)`. It never writes inside the submitted skill tree.

## Limits and failure modes

- One cell per CSV is the supported scope. A `cell` column is carried through
  the data model, but the summary and figure are one cell; split a multi-cell
  export per cell first.
- The script does not parse proprietary binary cycler formats, PDFs or images,
  and does not produce a PNG by default (`figure.svg` is the deliverable).
- If the cycle column cannot be found the run is `blocked`; if the capacity
  cannot be read but current and time are present, it integrates; if neither is
  available, it reports `blocked` rather than drawing an empty claim.
- The figure is a record of the supplied rows. It makes no scientific claim
  about the cause of capacity fade or the quality of one material over another.
