# Canonical plan schema

The top level is a JSON object. `case_id` in the original case is authoritative;
the renderer takes identity from that case rather than trusting a copied value.

```json
{
  "synthetic": false,
  "objective": "Specific research objective and scope.",
  "hypotheses": [
    {
      "id": "H1",
      "statement": "Testable comparison, response, and direction or decision boundary.",
      "independent_variable_id": "V-EXPOSURE",
      "dependent_variable_id": "V-RESPONSE",
      "control_ids": ["C1"],
      "comparison": "Actual exposure levels/groups and the role of each linked control.",
      "effect_rule": "Prespecified statistic, direction/threshold when applicable, and whether each threshold is supplied or proposed.",
      "null_rule": "Scientifically valid no-detected-effect outcome; do not equate it with technical failure or equivalence.",
      "inconclusive_rule": "Quality-control or missing-data conditions that prevent a scientific decision.",
      "exclusion_rule": "Prespecified exclusion/repeat handling and reporting of exclusions by group.",
      "scope": "Population, material, conditions, and conclusion boundary."
    }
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

Every hypothesis must resolve `independent_variable_id` and
`dependent_variable_id` to distinct declared variables with roles `independent`
and `dependent`, respectively. Both linked variables need explicit units; the
independent variable needs levels/value and the dependent variable needs a
`measurement` definition. `control_ids` must be a non-empty list of declared
control IDs. `comparison`, `effect_rule`, `null_rule`, `inconclusive_rule`,
`exclusion_rule`, and `scope` are required non-empty strings. These checks enforce
traceability and precommitment; they do not decide whether a threshold or control
is scientifically appropriate. A missing effect threshold must remain explicit,
not be invented to satisfy the schema.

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
