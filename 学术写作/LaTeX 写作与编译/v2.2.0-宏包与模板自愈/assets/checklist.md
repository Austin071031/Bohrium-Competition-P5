# Pre-submission checklist

Run through this before handing the result to a reader.

## Deliverables

- [ ] `/app/output/result.json` exists and parses as JSON.
- [ ] It carries `case_id`, `status`, `status_reason`, `sources`, `uncertainty`,
      `change_records`, and every field named in the case `output_contract`.
- [ ] `target_artifact.main_tex` is a path that really exists under `/app/output`.
- [ ] The editable tree under `/app/output/artifacts` keeps the source relative
      layout (main file, `sections/`, `.bib`, class file, figures).
- [ ] `diagnostics.json`, `cross_references.json`, `fact_verification.json`,
      `reproducibility.json` are present.

## Correctness

- [ ] Every blocking error has a `file:line` and a one-line root cause, not just a
      copy of the engine message.
- [ ] `error_taxonomy.by_code` counts sum to the number of diagnostics.
- [ ] No false positives: a package loaded by the class is not reported missing; a
      brace spanning several lines is not reported unbalanced.
- [ ] Every `\ref` resolves, or is listed in `cross_references.refs_unresolved`.
- [ ] Every `\cite` resolves, or is listed in `cross_references.citations_unresolved`.
- [ ] Cited bibliography entries carry author/title/year/venue/DOI, or each gap is in `W-BIBFIELD`.
- [ ] Every numeric claim is in `fact_verification`, tagged `citation`/`material`/
      `internal`/`unattributed`; `unattributed` numbers are listed with locators
      and their sentence for review.
- [ ] After bounded repair, `post_heal_audit` counts what was repaired vs. what
      remains, and `diagnostics_post_heal` lists the residual `file:line` items.

## Honesty

- [ ] If no engine ran, `compile.pdf` is `false` and no PDF is claimed.
- [ ] `status` is `success` only when a real engine produced a PDF with no
      remaining blocking error.
- [ ] Unrepairable findings are in `version_boundary.human_confirmation` and
      `uncertainty`, with a suggested fix.
- [ ] No number, DOI, author list or package state was invented.

## Reproducibility

- [ ] `reproducibility_manifest.inputs` hashes every input file.
- [ ] `reproducibility_manifest.template` records the class `\ProvidesClass` version
      string when a `.cls`/`.sty` is present.
- [ ] `reproducibility_manifest.deterministic` is `true` and two runs of the same
      input give byte-identical `result.json`.

## Template healing (v2.2)

- [ ] `package_graph.load_order_conflicts` is empty in the delivered tree.
- [ ] Every injected package is listed in `heal_changes` with the code `E-PKG-MISSING`.
- [ ] `template_compliance.absent` lists only genuinely absent metadata; nothing was invented.
- [ ] `compile.rounds` shows engine rounds; `bibtex` ran only when `.aux` requested it.
- [ ] `next_actions.json` lists every residual blocking finding with locator and fix.
- [ ] `reproducibility_manifest` records engine version, package versions and fonts.
