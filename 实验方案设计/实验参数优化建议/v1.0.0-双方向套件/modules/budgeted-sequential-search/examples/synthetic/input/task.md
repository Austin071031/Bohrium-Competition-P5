# SYNTHETIC coating-drying task

This is a benign fictional example for local verification only, not an organizer formal case, hidden answer, vendor quote, or real laboratory protocol.

Starting from three actual synthetic historical observations in `search_plan.json`, recommend the next sequential batch over the finite `temperature_c` and `airflow_m_s` domains.
Minimize residual solvent (`% w/w`) while maximizing pull-off adhesion (`MPa`), using the exact measurement definitions and positive weights in the normalized plan.
Do not repeat an evaluated setting unless replication is explicitly requested.
Respect the remaining cost and minute budgets, batch size, round cap, acquisition threshold, and optional target utility.
Preserve measured observations separately from predictions and retain previous round records.
Return the original `output_contract` fields with their original names and shapes, plus case_id, status, sources, uncertainty, change_records, and synthetic.
The original experiment plan must include assumptions, variables, controls, execution steps, response measurements, resources, judgement criteria, risks, exceptions, and expert confirmation.
Use deterministic IDW interpolation and normalized nearest-distance exploration as documented; do not call exploration a confidence interval or claim model convergence.
An empty next batch is acceptable when stopping is justified and validation is complete.
