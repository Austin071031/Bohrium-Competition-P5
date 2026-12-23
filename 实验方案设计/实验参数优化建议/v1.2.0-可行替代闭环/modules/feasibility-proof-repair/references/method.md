# Method: exact feasibility proof and bounded repair audit

## Scope and invariant

The unit of work is the organizer's fixed set of three candidate versions. The engine normalizes and checks supplied constraints; it does not generate a response model, choose acquisition points, or turn a failed candidate into an adopted repair. Feasibility means only that the declared values satisfy the declared scalar domains, linear constraints, resource accounting, and budgets. It is not evidence of efficacy, causality, equipment availability, ethics, or safety.

## Provenance before arithmetic

1. Read actual case/task/source files. Inventory every regular input file by relative path, byte size, and SHA-256. The partial result is written before detailed validation.
2. Normalize each fact without silently filling missing scientific data. Preserve case id, synthetic status, units, inclusivity, version ids, and original output-contract names/shapes.
3. Resolve each citation to an actual input/work file and compare verbatim text with the addressed JSON value or exact line range. Duplicate ids, unresolved pointers, changed input hashes, and text mismatches are validation failures.
4. Check finite domains and explicit unit maps before evaluating candidates. Keep bounds and resource values as Decimal values; do not round to make a candidate pass.

## Per-plan certificate

For each of v1/v2/v3 (or their source-provided ids), compute:

1. **Scalar checks:** range bounds with inclusivity, finite allowed-set membership, and exact step/origin divisibility. Enum values have no numeric nearest-neighbor assumption.
2. **Linear checks:** for every declared row, `lhs = sum(coefficient_i * parameter_i)` and the exact comparison to `rhs`. Record LHS, sense, RHS, signed difference, converted accounting unit, and an explicit reason.
3. **Resources:** apply per-resource quantity, unit cost, setup cost only when used, minutes per unit, and fixed minutes. Check exact total cost, total minutes, and resource-specific ceilings.
4. **State:** any known scalar/linear/budget violation means `infeasible`; with no known violation, declared unresolved facts mean `unknown`; otherwise `feasible`.

All infeasible candidates is a valid scientific outcome, not an execution failure. Selection first honors a computed-feasible request. A requested infeasible/unknown plan is explicitly rejected at plan level without invalidating the other complete evaluations; the engine then certifies the latest feasible plan in the source's oldest-to-newest array, or the sole feasible plan. The result records requested disposition, selection basis, fallback flag, and all feasible ids. A null request follows the same rule. No feasible declared candidate retains a null selection. The fallback never adopts a repair, resolves an unknown, or asserts response superiority. Schema, evidence, contract-shape, and projection errors still fail validation.

## Nearest scalar repair, without adoption

When enabled, each failed numeric scalar check may produce a nearest candidate from:

- finite allowed values;
- reachable step-grid points adjacent to the current value and range boundaries;
- range boundaries when no step is declared.

Candidates are filtered through the **entire** scalar domain, including open bounds, allowed sets, and step. The minimum exact absolute distance is chosen deterministically, with numeric value as tie-breaker. For an open bound without a discrete allowed/step point, a greatest-lower-bound need not be an attainable nearest point; the engine reports repair unavailable rather than inventing an epsilon.

A successful repair is labeled `proposed_not_adopted` and `scalar_domain_certified: true`. The engine then changes only that one parameter in a what-if copy and separately recomputes every linear cross constraint. It does not claim that other scalar violations disappeared, alter resource quantities, change the selected plan, or create a fourth version. Enum repairs are not ordered by an arbitrary distance.

## Version comparison and contract interpretation

Declared transitions are compared with computed parameter differences. Omitted changes, wrong target values, unknown endpoints, and duplicate versions fail validation. Cost/minute differences help compare resource consequences but are not a surrogate objective or proof of response superiority. A feasible selected candidate is not asserted globally optimal beyond the declared three-version comparison.

The response contract remains agent-authored. It must explain variables, parameters and units, response measurement definitions and validation, controls, fixed-search/stopping rule, resources/cost accounting, assumptions, uncertainty, risks/exceptions, and human confirmation. Every response states objective direction or `not_declared`, a source-grounded acceptance criterion, and parameter relationships classified as measured, source-qualitative, hypothesis, or unknown. Candidate values are measured, predicted, or `not_available`; no relationship is inferred from feasibility or cost. Every explicit prospective resource/price/booking hard clause enters a supported deterministic check or the affected plan's `unknowns`. Exact arithmetic cannot validate the scientific truth of prose or prices; checked provenance and human review remain essential.

Computed facts are not left only in `feasibility_certificate.json`. Reserved slots project the same certificate into the original summary, parameter, cost, and search-strategy fields, including request rejection and fallback selection. This projection is additive and does not rewrite response definitions, controls, assumptions, risks, or confirmations. The independent projection verifier compares the main result against the certificate and rejects stale or manually altered values.

## Failure taxonomy and reproducibility

- `missing_material`: required source input is absent or the normalized review was not supplied.
- `cannot_judge`: malformed schema, bad domains/units/ids, failed citations, changed input, incomplete required fields, an unknown requested plan id, or an explicitly limited review. A known but infeasible/unknown requested plan instead follows selection recovery.
- `execution_failure`: unexpected runtime or IO exception.

Validation failures return exit code 2; unexpected execution failures return 3. Both attempt to preserve `result.json` and an honest `validation.json`. Normal successful certification returns 0, including a fully reviewed no-feasible-candidate outcome. Declared non-complete reviews also return 0 only when their limitation/null-selection contract is valid.

Outputs are deterministic UTF-8 text: JSON is key-sorted and indented, CSV uses LF, no timestamps or machine-specific checkout paths are embedded, and the manifest hashes inputs, normalized audit, and generated artifacts. Rerun after any source or audit change; never reuse a certificate against different hashes.

## Self-checks

Before delivery or use, verify:

- v1's scalar failure, v2's cross-parameter interlock failure, and v3's feasible selection are visible in the synthetic certificate;
- the synthetic cost/minute arithmetic and resource ceilings agree with the certificate;
- every citation was checked and all original contract fields are present and shape-correct;
- the nearest repair is labeled proposed, its separate interlock recheck is visible, and no repair was adopted;
- changing the requested selection to infeasible v1 preserves the complete audit, rejects v1, certifies feasible v3 with a warning, and leaves candidate arithmetic unchanged;
- a null request recovers the feasible declared alternative, while all-unknown plans retain a null selection;
- altering the projected request disposition or fallback basis makes the independent projection verifier exit 2;
- no formal-case answer, platform score, credential, binary, cache, or symlink is included in the Skill bundle.
