# Acquisition, diversity, and stopping method

All calculations use Python `Decimal` at precision 50. No random sampling, external package, fitted black-box model, or hidden objective is used. JSON numeric displays are rounded to at most 12 decimal places; CSV uses the same deterministic decimal formatting. Ties are resolved by canonical, key-sorted parameter JSON.

## 1. Candidate generation and measured history

For finite domains `D_1 ... D_P`, the candidate set is the full Cartesian product `D_1 × ... × D_P`. Its size is checked before generation against both the plan cap and the absolute cap of 50,000.

A candidate whose exact canonical setting occurs in historical observations is excluded unless `replication_requested: true`. Historical observations retain measured response values, units, costs, minutes, and round identifiers. Candidate values are always labelled predictions.

## 2. Normalized parameter distance

For numeric parameter `j`, normalize an allowed value `x_j` over the finite numeric domain's minimum and maximum:

`z_j = (x_j - min(D_j)) / (max(D_j) - min(D_j))`.

For an enum, `z_j = index(x_j) / (|D_j| - 1)`, using declared enum order. A singleton domain contributes zero. The normalized distance between candidate `x` and observation `h_i` is:

`d_i(x) = sqrt((1/P) * sum_j (z_j(x) - z_j(h_i))^2)`.

Exploration is the nearest historical distance:

`E(x) = min_i d_i(x)`.

`E` is a deterministic geometric heuristic. It is **not** a variance, posterior standard deviation, confidence interval, or calibrated uncertainty estimate.

## 3. IDW response predictions

For each response `r`, historical measured value `y_ir` receives inverse-square weight:

`w_i(x) = 1 / d_i(x)^2`.

The deterministic inverse-distance-weighted interpolation prediction is:

`ŷ_r(x) = sum_i(w_i(x) * y_ir) / sum_i(w_i(x))`.

At an exact historical setting (possible when replication is explicitly requested), the prediction is instead the arithmetic mean of measured replicates at that setting; this avoids division by zero. Historical observations are never replaced by these predictions.

IDW is a disclosed surrogate ranking rule, not a claim that the physical response surface follows this formula. The tool has no convergence test and makes no model-convergence claim.

## 4. Multi-response utility

For response normalization bounds `L_r, U_r`, calculate clipped normalized response utility:

- maximize: `u_r = clip((ŷ_r - L_r)/(U_r - L_r), 0, 1)`;
- minimize: `u_r = clip((U_r - ŷ_r)/(U_r - L_r), 0, 1)`.

With positive response weights `a_r`, predicted utility is:

`U(x) = sum_r(a_r * u_r(x)) / sum_r(a_r)`.

The same formula is applied to actual measured response values when calculating historical measured utility. In particular, target attainment is based on measured history, not an optimistic candidate prediction.

## 5. Cost penalty and base acquisition

The per-run cost fraction is:

`C = per_run_cost / max_cost`.

It is zero when both are zero. A positive per-run cost with zero max cost is invalid. For every remaining candidate:

`A(x) = U(x) + exploration_weight * E(x) - cost_weight * C`.

Candidates are sorted by descending `A`, then canonical parameter JSON ascending. The score table includes every remaining candidate, including unselected ones.

## 6. Diverse affordable greedy batch

The first selected point maximizes base acquisition. For each subsequent slot, let `S` be the points already selected in this batch and:

`D_S(x) = min_s∈S d(x,s)`
`A_diverse(x) = A(x) - diversity_penalty * (1 - D_S(x))`.

Thus close points receive a larger penalty, distant points a smaller one; the first point has zero diversity penalty. Select the maximum `A_diverse`, again breaking ties by canonical parameter JSON. This greedy procedure is deterministic but is not claimed to solve a global batch-combinatorial optimum.

Before every addition, strict cumulative checks must pass:

`spent_cost + selected_count * per_run_cost <= max_cost`
`spent_minutes + selected_count * per_run_minutes <= max_minutes`.

At most `batch_size` points are selected. A smaller batch is permitted if the next run would violate either cap. If any stop reason is active, `next_batch` is empty regardless of acquisition ranking.

## 7. Stopping state

The tool evaluates all applicable reasons and records a sorted, deduplicated list:

- `target_reached`: optional target utility is no greater than the best measured historical utility;
- `exhausted_candidates`: no unevaluated candidate remains (with replication off);
- `max_rounds`: `rounds_run >= max_rounds`;
- `insufficient_budget`: remaining cost or minutes cannot fund one run, or greedy selection cannot add any run; and
- `low_acquisition`: the best remaining base acquisition is strictly below `acquisition_threshold` (equality passes).

These conditions are review rules, not statistical stopping proofs. If no reason is active, the selected batch proceeds as a proposal subject to expert confirmation. If a reason is active, the output can still have `status: complete`: domains, observations, scores, budgets, contract fields, and the stop decision were all successfully reviewed.

## 8. Round update and audit

After selected experiments are actually performed, append their measured records; never use predicted values as observations. Update actual spent resources and `rounds_run`, move the prior decision into `previous_rounds`, and rerun. `search_trace.json` retains previous rounds verbatim and adds current scores/selection events. `run_manifest.json` records input, plan, implementation, and artifact SHA-256 hashes so the local arithmetic can be checked exactly.
