# Budgeted sequential search report

**SYNTHETIC EXAMPLE — fictional data; not a formal case result.**

- case_id: `synthetic-coating-drying-001`
- result status: `complete`
- candidates generated: 12; evaluated settings excluded: 3
- surrogate: deterministic inverse-distance-weighted interpolation (power 2), with normalized nearest-distance exploration and cost penalty
- interpretation: exploration distance is a heuristic score, not a confidence interval; no model convergence is claimed

## Response measurements

- **residual_solvent_pct** (minimize), unit `% w/w`, weight 0.6: SYNTHETIC: dry a coated coupon for 20 min, cool it in a desiccator for 10 min, then measure solvent mass by the declared gravimetric loss-on-drying procedure; report percent of dry coating mass. Normalization [0, 10].
- **adhesion_mpa** (maximize), unit `MPa`, weight 0.4: SYNTHETIC: after 24 h conditioning at 23 degC, perform a pull-off adhesion test on three coupon locations and report their arithmetic mean in MPa. Normalization [1, 5].

## Historical measured observations

- `SYN-H1`: parameters `{"airflow_m_s":0.5,"temperature_c":40}`; measured responses `{"adhesion_mpa": {"unit": "MPa", "value": 4.4}, "residual_solvent_pct": {"unit": "% w/w", "value": 8.2}}`; measured utility 0.448.
- `SYN-H2`: parameters `{"airflow_m_s":1,"temperature_c":60}`; measured responses `{"adhesion_mpa": {"unit": "MPa", "value": 3.5}, "residual_solvent_pct": {"unit": "% w/w", "value": 3.1}}`; measured utility 0.664.
- `SYN-H3`: parameters `{"airflow_m_s":1.5,"temperature_c":70}`; measured responses `{"adhesion_mpa": {"unit": "MPa", "value": 2.4}, "residual_solvent_pct": {"unit": "% w/w", "value": 2}}`; measured utility 0.62.

## Candidate predictions and selected batch

- Select `{"airflow_m_s":1,"temperature_c":70}`: predicted utility 0.638724637681, base acquisition 0.651008908929, diversity-adjusted acquisition 0.651008908929. These are predictions requiring measurement.
- Select `{"airflow_m_s":1.5,"temperature_c":40}`: predicted utility 0.588418604651, base acquisition 0.64312928277, diversity-adjusted acquisition 0.622186224274. These are predictions requiring measurement.

## Selection and stopping

- Base acquisition: `predicted utility + exploration_weight * nearest normalized distance - cost_weight * per_run_cost / max_cost`.
- Greedy batch diversity adjustment: `base acquisition - diversity_penalty * (1 - nearest normalized distance to an already selected point)`; first point has zero diversity penalty.
- Acquisition threshold: 0.2; target utility: 0.98.
- Stop: `False`; reasons: `none`; best measured utility: 0.664.

## Budget

- Spent before batch: cost 30, minutes 90.
- This batch: cost 20, minutes 60.
- Remaining after batch: cost 0, minutes 0.

## Controls

- SYNTHETIC: include an uncoated coupon blank for gravimetric correction and a fixed 40 degC, 0.5 m/s reference coupon in each round.
- SYNTHETIC: hold wet film thickness, coating formulation, substrate, coupon area, drying duration, and conditioning duration constant.

## Execution steps

- SYNTHETIC: confirm the oven and airflow setpoints, prepare identical coupons, and run the reference control alongside each selected setting.
- SYNTHETIC: measure both responses exactly as specified, append actual units/cost/minutes to observations, and only then prepare the next round.
- SYNTHETIC: stop without a new batch when any declared stopping reason is active; do not substitute predictions for measurements.

## Resources

- SYNTHETIC: one programmable convection oven with calibrated temperature and airflow readouts, analytical balance, desiccator, pull-off tester, matched coupons, and timer.
- SYNTHETIC: two additional runs fit the remaining 20 cost units and 60 min; no vendor quote or real equipment availability is claimed.

## Assumptions

- SYNTHETIC: the three historical records are measured, comparable, and use the same coating and methods; all values are fictional.
- SYNTHETIC: one future run has the same declared cost and duration as a historical run; IDW is only a local ranking surrogate.
- SYNTHETIC: response normalization bounds are decision scales, not safety limits or confidence bounds.

## Risks

- SYNTHETIC: high temperature may reduce adhesion while lowering residual solvent; the opposite response directions make this trade-off explicit.
- SYNTHETIC: sparse observations can make interpolation misleading, especially far from measured points; nearest-distance exploration does not quantify statistical uncertainty.
- SYNTHETIC: gravimetric loss may include non-solvent volatiles and pull-off adhesion has coupon-to-coupon variation.

## Exceptions

- SYNTHETIC: on unit mismatch, out-of-domain observation, normalization reversal, missing response, or excessive Cartesian product, return nonzero and preserve partial outputs.
- SYNTHETIC: on instrument fault or an abnormal control, quarantine the affected record, mark it for expert review, and do not silently impute a response.
- SYNTHETIC: if no affordable candidate remains, finish with a stop decision and an empty next_batch rather than exceeding budget.

## Expert confirmation required

- SYNTHETIC: a coating scientist must confirm formulation compatibility, thermal safety, measurement suitability, and the declared normalization bounds before any real experiment.
- SYNTHETIC: a laboratory responsible person must confirm equipment calibration, operator authorization, ventilation, waste handling, and actual resource availability.
- SYNTHETIC: replication is not requested; an expert must explicitly request it before an already evaluated setting can be repeated.

## Reproducibility

See `candidate_scores.csv` for every remaining candidate, `search_trace.json` for previous and current rounds, `validation.json` for checks, and `run_manifest.json` for hashes.
