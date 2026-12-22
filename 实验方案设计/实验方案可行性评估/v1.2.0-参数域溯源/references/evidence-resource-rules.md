# Evidence and resource review rules

## Evidence states

Use a separate evidence ID for each independently checkable source object. A valid anchor contains `evidence_id`, `path`, `locator`, and `quote`; add `source_version`, `page`, or `extraction_method` when relevant. Quotes must be verbatim and short enough to identify the operative statement. A filename alone is not evidence.

- **Observed:** directly present in the supplied source and anchored.
- **Computed:** deterministic arithmetic from anchored operands; list the formula and unit.
- **Inferred:** reviewer reasoning from identified observations; state the reasoning and do not relabel it as observed.
- **Unknown:** the necessary source, attribute, or judgment is unavailable. Record the searched scope and the exact missing item.

A statement that a plan omits information must identify the sections or records searched. Do not turn an omitted safety statement into evidence that the procedure is safe.

## Resource matching

Compare each requirement against the strongest available source in this order: operative organizer contract, explicit resource record, equipment/SOP document, then reviewer inference. Keep source priority explicit when records disagree.

| State | Minimum support | Required consequence |
|---|---|---|
| `available` | Identity and all consequential capabilities match; availability window is compatible | Cite the matched resource and any residual scheduling condition |
| `outsource` | An identified external route and its capability/turnaround are in the input | State transfer, turnaround, and confirmation conditions |
| `purchase` | A concrete procurement need and prospective price/lead-time basis exist | Recalculate cost and earliest compatible schedule |
| `unavailable` | A source establishes that no compatible route satisfies the requirement | Block affected versions or identify a separately supported redesign |
| `unknown` | Identity, capability, quantity, timing, or approval evidence is incomplete | Name the missing attribute and owner; do not infer availability |

Precision, range, attachments, sample compatibility, and consumable format are independent attributes. A matching model name does not prove that the required configuration is present. Prospective prices and booking scenarios must retain that qualification.

## Arithmetic ledger

Use decimal-compatible JSON numbers and stable calculation IDs. The script accepts:

- `sum` and `elapsed`: sum all operands;
- `product`: multiply all operands;
- `multiply_add`: three operands interpreted as `a*b+c`;
- `cost`: three operands interpreted as `unit_price*quantity+fixed_cost`;
- `difference`: two operands interpreted as `a-b`;
- `maximum`: the maximum operand, useful for parallel critical-path branches.

Report both operands and expected result. The validator recomputes with `Decimal` and rejects non-finite values or mismatches. Include unit conversions as separate calculations. Sample totals should expose group count, replicates, per-sample use, loss, and reserve. Costs must state whether fixed fees are included. Time totals must distinguish elapsed time from labor and equipment occupancy.

## Finite parameter provenance

Each parameter check resolves its proposed value and finite domain directly from `case.json` through separate JSON Pointers. Numeric domains accept `min`/`max` with `minimum`/`maximum` aliases, explicit endpoint inclusion, finite `allowed` sets, and enum domains. The engine uses `Decimal`, rejects booleans and non-finite numbers, maps a domain failure to `issue`, and compares that result with `reported_status`. A plausible value outside the organizer's domain remains an issue; do not silently expand the contract. Invalid pointers, missing version coverage, absent checks despite a declared domain, and unit conflicts are validation errors. `parameter_ledger.json` retains the resolved value, domain, pointers, computed state, and explanation for independent replay.

## Version and completion checks

Review all supplied versions, not only the preferred one. Each adjacent pair needs a change record, and every changed resource or parameter must lead to a new judgment. `completion_claim=complete` means the review process is complete; it does not mean all versions are feasible. Validation errors make the run partial and return a nonzero exit code.

This Skill does not execute wet-lab work, choose unsafe parameters, certify ethics/safety approval, perform statistical analysis, or replace domain-expert sign-off.
