# SYNTHETIC feasibility certificate report

Case: `synthetic-ec02b694-feasibility-001`

This is an exact constraint audit, not a sequential surrogate optimizer. Repairs are proposals only and are never adopted automatically.

| Plan | Version | State | Exact cost | Exact minutes | Reasons |
|---|---:|---|---:|---:|---|
| v1 | 1.0 | infeasible | 149.00 SYN | 265 min | scalar:temperature_C:above inclusive maximum 65<br>linear:synthetic_thermal_interlock:106.0<=90 load_unit |
| v2 | 2.0 | infeasible | 149.00 SYN | 265 min | linear:synthetic_thermal_interlock:99.6<=90 load_unit |
| v3 | 3.0 | feasible | 118.00 SYN | 200 min | all scalar domains, linear constraints, and resource budgets pass |

Certified selected_plan: `v3`
Selection basis: `requested_plan_is_feasible`.

## Linear constraints

### v1
- `synthetic_thermal_interlock`: 106.0 <= 90 load_unit — **fail**.

### v2
- `synthetic_thermal_interlock`: 99.6 <= 90 load_unit — **fail**.

### v3
- `synthetic_thermal_interlock`: 89.6 <= 90 load_unit — **pass**.

## Version comparison

- `v1` → `v2`: infeasible → infeasible; cost change 0.00; minutes change 0. Scalar-domain correction only; flow remains 10 mL/min.
- `v2` → `v3`: infeasible → feasible; cost change -31.00; minutes change -65. Interlock-load reduction and declared mixer-head change.

## Proposed scalar repairs (not adopted)

- `v1` / `temperature_C`: 70 → **proposed** 65 degC; distance 5; scalar certificate pass; separate cross-constraint recheck: **infeasible**.

Human confirmation remains required for source provenance, equipment availability, controls, response measurement definitions, safety/ethics, and any proposed repair.
