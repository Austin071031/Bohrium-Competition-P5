# Anchor context ledger rules (v2.0.0)

## 1. Candidate sources

Order (first non-empty source wins, later sources fill what is still unmapped):

1. `candidates` / `candidate_list` / `script_candidates` / `anchors` / `items` in the case JSON.
2. `candidate_groups` in the case JSON:
   - one group = one candidate id, output once;
   - locate the paragraph by `paragraph_anchor`, else the first highlighted `members` entry;
   - `anchor_text` = present members joined with ` / `;
   - keep `reference_boundary` in the contextual function note (段内枚举不等同连续段首事件).
3. Candidate ids in highlighted Word text or native comments matching `[A-Z]{1,2}\d{2}-\d{1,3}`.
   Ids that appear only in an unhighlighted paragraph (for example an author scope note) are not
   used as anchors for that candidate.
4. Yellow highlight runs not yet mapped, numbered in document order starting at 1.

The Word manuscript is read-only. Candidate ids outside the mapped set are never added.

## 2. OOXML reading

- `word/document.xml` body walk: paragraphs in order, tables walked recursively (`in_table=true`).
- Highlight = `w:highlight` with a value other than `none`/`clear`/`white`, or `w:shd` fill not
  `auto`/`FFFFFF`/`NONE`.
- Native comments = `word/comments.xml` joined via `w:commentRangeStart` / `w:commentReference`;
  recorded in `evidence` and `context`, never applied as edits.
- `candidates.txt` line `k` = `P<n>:<full paragraph text> | highlight=...` so every locator is
  `word/document.xml#p<n>; candidates.txt:<k>` and can be re-opened.

## 3. Author scope, locks and context window

- CLI `--author-scope` / case `author_scope` / `edit_scope`, plus scope/lock sentences found in
  unhighlighted Word paragraphs (`作者编辑范围` / `编辑范围` / `锁定` / `只读` / `不得修改` …).
- A candidate is locked (`scope_locked=true`) when the scope names its candidate id, its anchor
  text, its paragraph text, or `第 N 段`; a Word scope note carries its id or paragraph number.
- Only the named candidate/paragraph is locked; the rest of the manuscript remains editable.
- Locked candidates: `应保留`, `decision_rule=scope_locked_keep`; the gate blocks a proposed `应修改`.
- Context window: `context_quote.prev/current/next`, `context_window` (two paragraphs before and
  after), `section_context` (latest outline heading or short structural label),
  `context_evidence_brief.anchor_sentence` (sentence covering the anchor).

## 4. Evidence quote verbatim check

The quote is the sentence span(s) in the current paragraph that cover the anchor offsets.
`evidence_quote_verbatim` is true only if the quote (or its whitespace-normalised form) occurs
inside the paragraph text. A mismatch sets `anchor_verified=false` and is listed in
`uncertainties`; it is never silently treated as verified.

## 5. Decision rules (baseline)

| Rule | Verdict | Trigger |
| --- | --- | --- |
| `scope_locked_keep` | 应保留 | author scope or Word lock note covers the candidate/paragraph |
| `overextended_prescription` | 应修改 | prescriptive action in an observational/correlational/limited design context without experimental support; downgrade to a hedged statement |
| `overextended_causality` | 应修改 | causal overreach (直接导致/必然导致/充分说明) in the same limited-design context; downgrade to association |
| `packaging_lead_in` | 应修改 | sentence-initial empty packaging lead-in (值得注意的是，/ 综上所述，/ 首先，…) with no protected proposition after it; only the lead-in is `revise_scope` |
| `empty_emphasis` | 应修改 | bare importance/evaluation/slogan wording with no object, evidence or number |
| `protected_function` | 应保留 | anchor or its own sentence carries a protected cue |
| `concrete_content_keep` | 应保留 | concrete number/statistic/unit in the anchor (not a packaging lead) |
| `recommendation_without_overreach` | 应保留 | prescriptive/action wording without signs of over-extrapolation |
| `hedged_causal_explanation` | 应保留 | causal wording already hedged in the surrounding context |
| `enumeration_navigation` | 应保留 | paragraph-internal ordinals / item labels; one row per group |
| `measurement_cross_validation` | 应保留 | 相互印证/互证/交叉验证/三角互证 |
| `comparison_baseline` | 应保留 | 与…相比/高于/低于/优于 carry baseline and direction |
| `logical_connective` | 应保留 | 然而/但是/因此/由于/进而 encode argument relations |
| `result_interpretation` | 应保留 | 表明/显示/提示/说明 with hedging |
| `conservative_default_keep` | 应保留 | surface trigger with no editing problem |
| `agent_conservative_keep` | 应保留 | agent decision kept a candidate the baseline would revise |

Protected cue categories (`protected_content` keys): `definitions`, `scope_limits`,
`method_steps`, `evidence_limits`, `comparison_basis`, `cross_validation`, `ethics_limits`,
`theory_frame`, `research_design`, `interpretation`, `navigation`, `chapter_role`, `entities`.

Strong protected cues for a packaging lead-in tail: `definitions`, `scope_limits`,
`method_steps`, `ethics_limits`, `theory_frame`, `research_design`.

## 6. Invariant gate (fail-closed)

| Proposal | Gate |
| --- | --- |
| `应修改` on a locked candidate/paragraph | flipped to `应保留`; note recorded |
| `应修改` on a grouped paragraph-internal enumeration | flipped to `应保留`; `protected_content=["navigation","entities"]` |
| `应修改` on an ungrouped anchor that has a protected cue (definition / scope / negation / method / evidence boundary / cross-validation / comparison / ethics / theory / research design / interpretation) | flipped to `应保留`; protected list = the detected cues |
| `应修改` on a packaging lead-in | `revise_scope` = the lead-in only; the remainder is added to `protected_content` |
| `应修改` with `改写全文` / `重写全文` | handling direction replaced with the bounded template |
| `应修改` without `保留`/`不改写` in the direction | preservation clause appended |
| `应保留` without explicit `不删除`/`不改写` | direction normalised |
| invalid verdict | `应保留` (conservative) |
| decision for an id outside the candidate list | ignored, listed in `uncertainties` |

## 7. Status

| outcome | content `status` | when |
| --- | --- | --- |
| success | 成功 | every candidate anchored and all contract fields filled |
| partial | 部分完成：… | gaps, unverified anchors, unknown ids, or invalid decision entries |
| undetermined | 无法判断：… | no candidates could be located |
| failed | 失败：… | missing or unparseable Word manuscript |

`result.json` is written in every case. No score is claimed by this skill.
