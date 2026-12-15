# Step, cycle and counter evidence

The audit ledger is the deliverable that distinguishes this skill. The figure is
always traceable to a row range and to a named inference.

## Grouping

Rows keep their acquisition order. A new group starts when the cell, cycle,
step identifier or resolved phase changes. When there is no step identifier, a
change in the current sign or in the populated branch-capacity column starts a
new group; this exposes alternating charge and discharge branches in a single
step column.

Rest steps are identified from labels such as `Rest`, `OCV`, `Pause`, `静置` or
`搁置` and are excluded from capacity and efficiency, but counted in the audit.
A branch-specific capacity column populated without the other branch is strong
evidence for that branch.

## Phase inference order

For each group the strongest available signal wins; the signal is written to
`step_ledger.csv` and `data_audit.json`.

1. an explicit direction label (`Charge`, `CC_Chg`, `Discharge`, `DChg`,
   `充电`, `放电`, `静置` ...);
2. a populated `charge_capacity` or `discharge_capacity` column while the other
   branch column is empty;
3. a declared current-sign convention (`positive_current_branch`,
   `charge_current_sign`, ...);
4. the voltage trend inside the group: charge raises voltage, discharge lowers
   it; at least two voltage values and a clear change are required;
5. the default current sign (positive = charge), explicitly reported as an
   assumption;
6. step order inside a cycle: for two unresolved non-rest branches the first is
   charge and the second discharge; otherwise alternation from a resolved
   neighbour. This is marked low confidence and added to `assumptions`.

The current-sign default is never silently presented as a declared convention.
If an explicit label conflicts with a voltage trend, the label is retained (it
is the user's declaration) and the conflicting evidence is still visible in the
ledger.

## Cycle numbers

The cycle column is authoritative. Non-integer values are rounded and flagged.
A gap between the minimum and maximum observed cycle is an absent cycle: it is
listed in `missing_cycles`, the line is broken at the gap, and no point is
created for it. A cycle with only one branch is listed in
`incomplete_cycles`; its CE and configured-branch capacity are null.

## Capacity counter modes

Each group is assigned a counter mode from the data and configuration:

| mode | reading | group capacity |
| --- | --- | --- |
| `reset` | counter starts again in every step/cycle; first sample may itself be an increment | last absolute reading (or last minus first when `counter_origin` says the first sample is the origin) |
| `counter` | one counter continues across groups | last minus first reading in the group (or delta from the previous group's end for one-row summary tables) |
| `incremental` | each row is an increment | sum of absolute increments |
| `integrated_current` | no capacity column; current and time are measured | trapezoidal integral of absolute current over time inside the group |
| `single` | one summary row per cycle/step | the recorded value |

Automatic detection uses monotonicity, continuity against the previous group's
end, the first-sample-to-step ratio, and units in the header. A column whose
name says `cumulative`, `total`, `lifetime` or `counter` is treated as a counter
mode; a resetting counter is still detected and reported. Ambiguity is recorded
in `uncertainty`.

For a one-row summary table with a lifetime counter, the counter is differenced
against the previous cycle of the same capacity column before any mass
normalisation. For long-form rows, the previous group is the previous step of
the same counter column.

## Unit evidence

Every capacity role gets a resolved unit, a factor to mAh and a
`already_specific` flag. `mAh` is already absolute; `Ah` multiplies by 1000;
`uAh` multiplies by 0.001; `mAh/g` is already specific and is never divided by
mass again. `mV` multiplies by 0.001 to V. The units row and the parenthesised
or slash unit in the header both count. Missing units are inferred only with an
explicit assumption; the conversion is written to `data_audit.json`.

## What the skill refuses to do

- invent a zero baseline row or a missing endpoint;
- fill a missing cycle by interpolation;
- use cycle number 1 when the configured reference is a specific absent cycle;
- use a generic capacity column as if it were both charge and discharge;
- assume a mass of 1 g when absolute capacity cannot be converted;
- treat a signed/discharge capacity as negative energy.

Every refusal is written as a warning or a null plus a reason, not hidden in a
plausible-looking curve.
