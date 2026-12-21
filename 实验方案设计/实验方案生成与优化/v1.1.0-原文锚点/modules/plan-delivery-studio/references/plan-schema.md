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
  "deliverable": {
    "exact_original_contract_field": "value",
    "output_contract": "optional exact copy; original case remains authoritative"
  }
}
```

All nine canonical list sections shown in `SKILL.md` are required: hypotheses,
variables, controls, steps, resources, risks, sources, uncertainty, and
change_records. Empty lists generate warnings for review; malformed sections
generate errors. The schema is a normalization interface, not a replacement for
the case's own output contract.

Use stable IDs and avoid absolute machine-specific paths in deliverable values.
`unit_price: null` denotes unknown and produces a partial result. Do not use a
numeric-looking placeholder for an unknown quantity. The source status defaults
to `unverified` with a warning; an unrecognized status is preserved in
`original_verification_status` and normalized to `unverified` with an error.
