# 实验计划交付：Synthetic recycled-paper abrasion delivery

> 本文件是结构化计划的确定性渲染；机检只证明交付结构与内部一致性，不证明科学真实性、来源真实性或可执行安全性。

- case_id：`SYN-DELIVERY-001`
- 交付状态：`success`
- 合成示例：`true`

## Objective

Deliver a synthetic within-scenario comparison of one versus three abrasion passes on recycled-paper strip mass change.

## Hypotheses

- Within this synthetic setup, three passes change strip mass relative to one pass; report direction and dispersion without external generalization.

## Variables

| ID | Name | Role | Value | Unit |
| --- | --- | --- | --- | --- |
| V-PASSES | abrasion passes | independent | 1 and 3 | passes |
| V-MASS | conditioned strip mass change | dependent | post-pre mass difference | mg |
| V-LOAD | applied mass | controlled | 100 | g |

## Controls

| ID | Name | Value | Unit | Notes |
| --- | --- | --- | --- | --- |
| C-BASE | unabraded baseline strips | 0 | passes | Separates conditioning and handling change from abrasion exposure. |

## Steps and dependency schedule

1. **Prepare and baseline** (`S-PREP`)：Condition strips, record baseline mass, randomize allocation, and reserve unabraded controls.
2. **Expose strips** (`S-EXPOSE`)：Apply one or three passes under the same confirmed mass; retain baseline strips unabraded.
3. **Measure and summarize** (`S-MEASURE`)：Condition and reweigh strips, calculate mass change, and summarize by level with baseline and dispersion.

| step_id | title | depends_on | duration_minutes | earliest_start_minutes | earliest_end_minutes | schedule_status |
| --- | --- | --- | --- | --- | --- | --- |
| S-PREP | Prepare and baseline |  | 20 | 0 | 20 | scheduled |
| S-EXPOSE | Expose strips | S-PREP | 30 | 20 | 50 | scheduled |
| S-MEASURE | Measure and summarize | S-EXPOSE | 15 | 50 | 65 | scheduled |

## Resources and budget

| row_type | resource_id | name | quantity | unit | unit_price | currency | line_total | status | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| item | R-STRIPS | synthetic test strip pack | 2 | pack | 7.5 | CNY | 15 | priced | Prospective synthetic scenario price, not a vendor quote. |
| item | R-TIMER | supplied timer | 1 | item | 0 | CNY | 0 | priced | Zero incremental cost is explicitly supplied. |
| currency_total |  | Currency subtotal |  |  |  | CNY | 15 | complete | No currency conversion |

## Parameter register

| category | item_id | name | role | value | unit | step_id | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| variable | V-PASSES | abrasion passes | independent | 1 and 3 | passes |  | Two explicit levels. |
| variable | V-MASS | conditioned strip mass change | dependent | post-pre mass difference | mg |  | No empirical values supplied. |
| variable | V-LOAD | applied mass | controlled | 100 | g |  | Exact synthetic scenario input. |
| control | C-BASE | unabraded baseline strips |  | 0 | passes |  | Separates conditioning and handling change from abrasion exposure. |
| step_parameter | P-N | strips per exposed level | parameter | 3 | strips | S-PREP | Synthetic task input. |
| step_parameter | P-PASSES | abrasion levels | parameter | 1;3 | passes | S-EXPOSE | Do not add levels. |
| step_parameter | P-OUTCOME | outcome | parameter | post-pre | mg | S-MEASURE | Blank values are not measurements. |

## Risk register

| risk_id | description | trigger | likelihood | impact | mitigation | stop_criterion | diagnostic | contingency | owner | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K-MASS | Incorrect common mass setting. | Setup differs from the supplied 100 g mass. | unknown | Exposure cannot be reproduced. | Record the 100 g setting in the setup checklist. | Do not expose strips until the 100 g setting is confirmed. | Inspect the setup record and supplied mass. | Pause execution and correct the setting before exposure. | equipment operator | monitored |
| K-STRIP | Strip damage outside the test region. | Visible tear or handling damage. | unknown | Mass change may not represent abrasion. | Handle strips by marked edges. | Flag the affected strip before measurement. | Compare handling log and baseline record. | Retain the flag and narrow inference; do not invent a replacement measurement. | operator | monitored |

## Sources（保留声明，不自动核实）

- `SRC-TASK` **Synthetic recycled-paper task** — `verified`；task.md lines 3-10；Read synthetic scenario only; no external performance claim.

## Uncertainty

- No measured mass change is supplied; the plan does not claim an observed material effect.

## Change records

- {"change":"Added an unabraded baseline and explicit exposure dependency.","effect":"Conditioning/handling effects are separated more clearly; schedule makespan is 65 minutes.","reason":"The task requires baseline interpretation and ordered steps.","version":"synthetic-draft"}

## Deliverable / output_contract

```json
[
  "experiment_plan",
  "schedule_summary",
  "budget_summary",
  "risk_summary"
]
```
