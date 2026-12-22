---
name: versioned-parameter-provenance-audit
description: Review versioned experimental-plan feasibility by verifying source evidence, resource identities, prospective price/booking/sample contracts, explicit arithmetic, and JSON-Pointer-bound finite parameter domains. Use for experiment-start readiness, resource shortfall, parameter-range verification, or multi-plan comparison; not for performing experiments, statistical analysis, general literature review, or inventing laboratory/vendor/approval status.
---

# Versioned resource and evidence audit

Build an auditable answer from the **actual case**, not from domain labels or this synthetic example. The script validates structure, evidence anchors, resource dispositions, arithmetic, version coverage, and the output contract. It does not replace scientific judgment.

## Runtime contract

- Inputs: `/input/case.json`, `/input/task.md`, and all referenced material. PDFs arrive as actual PDFs; extract or render them with the provided tools before citing them. Never assume a pre-extracted answer layer.
- Work: `/app/work`. Put extracted text, the review JSON, and intermediate notes here.
- Outputs: `/app/output`. Preserve every original `output_contract` field in `result.json`, plus `case_id`, `status`, `sources`, `uncertainty`, and `change_records`. Save an honest partial result before substantive review.
- Dependencies: Python 3 standard library only. Resolve `resource_audit.py` relative to this Skill's installed directory; do not use paths from the author's machine.
- Budget: one prepare call, bounded source reading, one reviewer-authored JSON, then finalize. Do not spend requests on decorative prose.

## Required procedure

1. **Prepare and preserve the contract.** Run:

   ```bash
   python3 <SKILL_DIR>/scripts/resource_audit.py prepare --input /input --work /app/work --output /app/output
   ```

   Read the generated `source_manifest.json`, `resource_review.template.json`, and early `result.json`. Read `task.md` and the original `case.json` again for scientific and output requirements. If `output_contract` is prose rather than machine-readable fields, list its exact required top-level keys in `contract_fields`; do not silently rename them.

2. **Establish the evidence universe.** Inventory every plan version and the operative source for each resource, price, booking, sample, SOP, and approval statement. Record stable evidence IDs in `sources`. `path` is relative to `/input` or `/app/work`; `locator` is a JSON Pointer for JSON, `L<n>`/`L<n>-L<m>` for extracted text, or another nonempty locator accompanied by a verbatim quote. The validator checks that the quote occurs at the specified location. Keep PDF page numbers in the locator and cite the work-local text extraction as well as the original in the source description.

3. **Review every version across all seven dimensions.** In `/app/work/resource_review.json`, cover `assumptions_variables`, `controls`, `equipment_materials`, `time_samples_cost`, `parameter_ranges`, `risks_exceptions`, and `ethics_safety` for each plan. Use `pass`, `issue`, `unknown`, or `not_applicable`; every row needs a concrete finding and evidence IDs. Absence is `unknown` or an explicit issue after a stated search, never proof of satisfaction. Put exact hypotheses, independent/dependent/controlled variables, control purpose, step/parameter locations, and判读标准 in the corresponding contract result or finding. A conditional plan needs observable `conditions` and a responsible `owner` field.

4. **Match resources conservatively.** Create `resource_matches` with `plan_version`, `requirement`, `state`, `resource_ref`, `basis`, and `evidence_ids`. Allowed states are `available`, `outsource`, `purchase`, `unavailable`, and `unknown`. Compare model, accuracy/range, attachments, consumable specification, sample source/amount/storage, and booking window where applicable. Name equivalence alone is not capability equivalence. `available` and `outsource` require a matched record; otherwise downgrade and identify the missing attribute. Scenario prices and booking contracts are prospective inputs, not real vendor quotes or current laboratory state.

5. **Make quantities reproducible.** Add each consequential sample, volume, cost, elapsed-time, or capacity calculation to `calculations`. Use `sum`, `product`, `multiply_add` (`a*b+c`), `cost` (`unit_price*quantity+fixed`), `difference`, `maximum`, or `elapsed`; provide `operands`, `expected`, `formula`, `unit`, `plan_version`, `calculation_id`, and `evidence_ids`. Separate hands-on, equipment occupancy, waiting, assay turnaround, procurement lead time, and booking delay. Do not add durations that run in parallel: use `maximum` for the critical branch and explain the scheduling assumption. Show sample loss/reserve explicitly rather than hiding it in a guessed total.

6. **Bind parameter judgments to the original JSON.** For every finite-domain parameter in every plan version, add `parameter_checks` entries with `check_id`, `plan_version`, `parameter`, `unit`, `value_pointer`, `domain_pointer`, `reported_status`, and `evidence_ids`. Both pointers are absolute RFC 6901 JSON Pointers into `/input/case.json`: `value_pointer` identifies the actual proposed value and `domain_pointer` identifies the operative finite domain. Use `reported_status=pass` for an in-domain value, `issue` for a violation, and `unknown` for a missing value or malformed domain. The engine independently resolves both pointers and evaluates numeric bounds, endpoint inclusion, allowed numeric sets, and enum domains with `Decimal`; it rejects a false status and writes `parameter_ledger.json`. Do not manually retype the value or domain when a pointer can identify them.

7. **Audit adjacent versions.** Supply one `change_records` item for each adjacent pair, with `from`, `to`, `change`, `reason`, `impact`, and `evidence_ids`. Recalculate affected resources and timings; a changed version does not inherit feasibility from its predecessor. Distinguish observed source differences from reviewer inference.

8. **Finalize and inspect.** Put original-contract values in `contract_results`; set `completion_claim` to `complete` only after all required fields and checks are populated. Run:

   ```bash
   python3 <SKILL_DIR>/scripts/resource_audit.py finalize --input /input --work /app/work --output /app/output --review /app/work/resource_review.json
   ```

   A nonzero exit means validation failed. Read `validation.json`, correct the review or record a genuine limitation, and rerun. Never edit `validation.json` to conceal an error. Inspect `result.json`, `review.md`, `resource_ledger.json`, and `parameter_ledger.json` before finishing.

## Decision and failure rules

- `go`: all required start conditions are supported; residual nonblocking issues remain listed.
- `conditional_go`: each blocking uncertainty is paired with a verifiable release condition and responsible owner.
- `no_go`: a confirmed hard constraint is violated and no source-supported fallback removes it.
- `unknown`: evidence is insufficient even to choose a conditional route.
- Run `status` is `complete` only when the review and validation are complete; it is independent of whether a plan is feasible. Missing source files, unreadable documents, absent contract keys, or incomplete coverage produce `partial` with specific limits.
- Missing material, inability to judge, and execution failure are different states. Report which occurred and what remains usable. Do not fabricate citations, quotations, approvals, measurements, future availability, or benchmark improvements.

## Synthetic minimum example

The bundled example is entirely **synthetic** and is not a formal test answer. From the Skill directory:

```bash
python3 scripts/resource_audit.py run \
  --input examples/synthetic/input \
  --review examples/synthetic/resource_review.json \
  --work /tmp/resource-audit-work \
  --output /tmp/resource-audit-output
```

It exercises three plan versions, seven-dimension coverage, source-anchor verification, resource dispositions, adjacent-version changes, and recomputed arithmetic. See `references/evidence-resource-rules.md` for field semantics and review boundaries.
