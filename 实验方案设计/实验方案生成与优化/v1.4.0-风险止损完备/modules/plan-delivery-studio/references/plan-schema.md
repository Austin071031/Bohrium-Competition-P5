# Canonical plan schema

The top level is a JSON object. `case_id` in the original case is authoritative;
the renderer takes identity from that case rather than trusting a copied value.

```json
{
  "synthetic": false,
  "objective": "Specific research objective and scope.",
  "hypotheses": [
    {"id": "H1", "statement": "Comparison, response, and direction or decision boundary."}
  ],
  "variables": [
    {
      "id": "V1",
      "name": "variable name",
      "role": "independent|dependent|controlled|confounder",
      "value": "level, target, or operational definition",
      "unit": "explicit unit or dimensionless",
      "measurement": "instrument/assay, timing, aggregation",
      "notes": "range, assignment, or confounding rationale"
    }
  ],
  "controls": [
    {"id": "C1", "name": "control", "value": "level", "unit": "unit", "notes": "alternative explanation excluded"}
  ],
  "steps": [
    {
      "id": "S1",
      "title": "short title",
      "description": "executable action and decision criterion",
      "duration_minutes": 20,
      "depends_on": [],
      "parameters": [
        {"id": "P1", "name": "parameter", "value": 20, "unit": "unit", "notes": "basis and allowed range"}
      ]
    }
  ],
  "resources": [
    {
      "id": "R1",
      "name": "resource",
      "quantity": 1,
      "unit": "item",
      "unit_price": 10,
      "currency": "CNY",
      "notes": "supplied price basis, specification, availability"
    }
  ],
  "risks": [
    {
      "id": "K1",
      "description": "failure mode",
      "trigger": "observable condition",
      "likelihood": "qualitative or supplied estimate",
      "impact": "affected step/output/conclusion",
      "mitigation": "preventive action",
      "stop_criterion": "condition that stops work",
      "diagnostic": "branch used to identify cause",
      "contingency": "recovery or narrowed delivery",
      "owner": "responsible role or confirmation item",
      "status": "open|monitored|resolved"
    }
  ],
  "sources": [
    {
      "id": "SRC1",
      "title": "actual supplied source",
      "locator": "page/section/field",
      "verification_status": "verified|unverified|inaccessible|not_applicable",
      "notes": "scope and read limitation"
    }
  ],
  "uncertainty": ["Explicit unresolved item and its consequence."],
  "change_records": [
    {"version": "actual candidate ID", "change": "before/after", "reason": "evidence or constraint", "effect": "scope/feasibility effect"}
  ],
  "deliverable_bindings": [
    {"from": "/hypotheses", "to": "/experiment_plan/hypotheses"},
    {"from": "/variables", "to": "/experiment_plan/variables"},
    {"from": "/controls", "to": "/experiment_plan/controls"},
    {"from": "/steps", "to": "/experiment_plan/steps"},
    {"from": "/resources", "to": "/experiment_plan/resources"},
    {"from": "/risks", "to": "/risk_register"}
  ],
  "deliverable": {
    "exact_original_contract_field": "value",
    "output_contract": "optional exact copy; original case remains authoritative"
  }
}
```

All nine canonical list sections shown in `SKILL.md` are required: hypotheses,
variables, controls, steps, resources, risks, sources, uncertainty, and
change_records. Empty lists generate warnings for review; malformed sections
generate errors.

Every risk record must carry a non-empty `description`, `trigger`, `mitigation`,
`stop_criterion`, `diagnostic`, `contingency`, and `owner`: the failure mode
itself, its observable trigger, containment, the stop criterion, the diagnostic
branch, the fallback path, and the responsible role or confirmation item. An
empty failure-mode field is a renderer error (`RISK_FIELD_REQUIRED`), not a
gap to be filled with invented text, and the independent verifier reports the
same omission from `risk-register.csv` (`RISK_REGISTER_FIELD`).

`deliverable_bindings` is also required. It must project each non-empty core list
(`hypotheses`, `variables`, `controls`, `steps`, `resources`, and `risks`) exactly
once into the original contract payload. `from` resolves against the canonical
plan; `to` resolves beneath `deliverable` and its first key must be an original
`output_contract` field. Use JSON Pointer escaping (`~0`, `~1`) where needed.
Destinations traverse object keys, not array indices. The renderer deep-copies
the canonical value into both the top-level scored field and `result.deliverable`;
the independent verifier requires deep equality at both locations. Missing,
empty, duplicate, out-of-contract, or mismatched projections are errors. Narrative
summary keys may remain alongside the projected full records.

The schema is a normalization interface, not a replacement for the case's own
output contract.

Use stable IDs and avoid absolute machine-specific paths in deliverable values.
`unit_price: null` denotes unknown and produces a partial result. Do not use a
numeric-looking placeholder for an unknown quantity. The source status defaults
to `unverified` with a warning; an unrecognized status is preserved in
`original_verification_status` and normalized to `unverified` with an error.
