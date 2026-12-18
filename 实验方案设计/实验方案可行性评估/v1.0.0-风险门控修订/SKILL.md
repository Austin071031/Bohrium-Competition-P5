---
name: experimental-risk-gate-revision-control
description: Control experimental-plan readiness with finite parameter-domain checks, fail-closed safety/ethics/resource gates, explicit exception recovery routes, and adjacent-version change audits. Use when comparing candidate plans or deciding go/conditional/no-go and human escalation; not for experiment execution, routine resource bookkeeping alone, statistical analysis, or claiming real approvals.
---

# Experimental risk gates and revision control

Review the supplied scientific case as a controlled decision process. The Agent interprets the actual scientific sources; the independent script checks citations, finite parameter domains, gate arithmetic, decision consistency, exception-route completeness, seven-area coverage, and adjacent-version lineage.

## Runtime and deliverables

- Read `/input/case.json`, `/input/task.md`, and every referenced source. Parse actual PDFs or images with available tools; source labels and filenames are not scientific evidence.
- Use `/app/work` for source extraction and `gate_review.json`. Use `/app/output` for final editable artifacts.
- `result.json` must retain `case_id` and **every original `output_contract` field**, and include `status`, `sources`, `uncertainty`, and `change_records`. Preserve the contract's original key names and shapes.
- The script uses only the Python 3 standard library. Resolve all Skill resources relative to the installed Skill directory.
- Produce a partial result early. Under time or source limits, improve that result rather than waiting to write at the end.

## Procedure

1. **Initialize.** Replace `<SKILL_DIR>` with the actual loaded Skill path and run:

   ```bash
   python3 <SKILL_DIR>/scripts/gate_control.py prepare --input /input --work /app/work --output /app/output
   ```

   Inspect `gate_review.template.json`, `run_manifest.json`, and `result.json`. Read the original task and case to recover all required output fields. If the contract is not machine-readable, enumerate its exact top-level keys in `contract_fields`.

2. **Bind observations to sources.** Populate `citations` with `cite_id`, `file`, `anchor`, and `verbatim`. Files must be under `/input` or `/app/work`; JSON anchors are JSON Pointers, and extracted-text anchors are `L<n>` or `L<n>-L<m>`. Include PDF page and extraction details in an optional `note`. The validator checks the exact text at the anchor. Keep observations, computed domain outcomes, reviewer interpretations, and unknowns distinct.

3. **Complete the seven-area matrix.** For each candidate version, create exactly one `dimension_reviews` row for `assumptions_variables`, `controls`, `equipment_materials`, `time_samples_cost`, `parameter_ranges`, `risks_exceptions`, and `ethics_safety`. Each row needs `state` (`pass`, `issue`, `unknown`, `not_applicable`), a specific `assessment`, and `cite_ids`. Include the hypothesis, variable roles, control purpose, resource/sample/timing implications,判读标准, and missing evidence in the assessment or original-contract result. Do not convert missing information into a pass.

4. **Evaluate finite domains, not plausibility impressions.** Each `parameter_checks` row needs `check_id`, `plan_version`, `parameter`, `value`, `unit`, `domain`, and `cite_ids`. A numeric domain declares `min` and/or `max`, optional `include_min`/`include_max`, or a finite numeric `allowed` list. An enum domain uses `type: enum` and `allowed`. Missing values and malformed domains yield `unknown`; out-of-domain values yield `fail`. Never expand an organizer-provided domain because a wider range seems scientifically plausible.

5. **Set hard and soft gates.** Each gate contains `gate_id`, `plan_version`, `category`, `observation`, `blocking`, `release_condition`, `owner`, and `cite_ids`; a parameter gate also links its `parameter_check_id`, and its observation must equal the computed domain state. Use categories for safety, ethics, sample, equipment, material, schedule, control validity, or expert review as applicable. Every failure or unknown requires an observable release condition and responsible owner. A blocking failure forces `no_go`; a blocking unknown or nonblocking failure forces `conditional_go`; `go` requires all gates to be pass/not-applicable with no release condition. A gate without evidence remains unknown.

6. **Write executable exception routes.** Every risk row needs `risk_id`, `plan_version`, `trigger`, `consequence`, `immediate_action`, `fallback`, `resume_criterion`, `human_owner`, and `cite_ids`. Cover equipment failure, material-lot variation, insufficient samples, parameter excursions, invalid controls, and approval/status uncertainty where relevant. A fallback is a distinct supported route, not “pay attention” or “repeat until successful.” If no safe fallback is supported, say `none; stop and redesign` and keep the gate closed. Do not provide unsafe operational detail beyond the sources.

7. **Control revisions.** Supply one `version_deltas` item per adjacent plan pair. Each item has `from`, `to`, `cite_ids`, and a nonempty `changes` list; each change has `path`, `before`, `after`, and `effect`. Re-evaluate all downstream gates after each change. Never inherit approval, resource sufficiency, or parameter validity from an earlier version.

8. **Finalize and repair honestly.** Put all original-contract values under `contract_results`; set `completion_claim=complete` only after review completion. Run:

   ```bash
   python3 <SKILL_DIR>/scripts/gate_control.py finalize --input /input --work /app/work --output /app/output --review /app/work/gate_review.json
   ```

   Read `validation.json`. A nonzero exit requires correcting the review or recording the unresolved limitation and rerunning. Inspect `result.json`, `gate_matrix.json`, `risk_register.json`, and `revision_report.md`. Never overwrite validator findings or claim a benchmark score.

## Status semantics and limits

`go`, `conditional_go`, `no_go`, and `unknown` describe the candidate plan under the supplied scenario. `status=complete` describes review completeness and can accompany a `no_go` decision. Missing documents, unreadable sources, incomplete output fields, or unresolvable contradictions produce `status=partial` with precise limitations. Separate missing material, inability to judge, and execution failure.

This Skill does not perform experiments, certify real approvals, create vendor/resource availability, replace responsible experts, or conduct statistical analysis. Planning contracts are prospective unless the sources explicitly establish otherwise.

## Runnable synthetic example

All bundled values are **synthetic** and are not formal-case answers. From this Skill directory:

```bash
python3 scripts/gate_control.py run \
  --input examples/synthetic/input \
  --review examples/synthetic/gate_review.json \
  --work /tmp/risk-gate-work \
  --output /tmp/risk-gate-output
```

The example exercises three versions, finite-domain rejection, fail-closed decisions, seven-area coverage, human escalation, exception recovery, and a two-link version chain. Field details are in `references/gate-and-recovery-rules.md`.
