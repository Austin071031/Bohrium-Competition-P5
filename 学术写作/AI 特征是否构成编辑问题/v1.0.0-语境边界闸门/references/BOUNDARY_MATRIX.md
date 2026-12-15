# Context boundary matrix and invariants

## 1. Candidate intake (downstream)

The candidate set is fixed input, never guessed from free text:

1. Explicit list keys: `candidates`, `candidate_list`, `script_candidates`, `anchors`, `items`.
2. `candidate_groups`: one id per group; `anchor_text` = present `members` joined by ` / `; the
   `reference_boundary` note (段内枚举不等同连续段首事件) is kept in the group metadata.
3. Yellow-highlight paragraphs not already claimed by 1 or 2, numbered sequentially in document
   order with the case prefix.
4. If none of the above yields a candidate, `status` = `无法判断`, nothing is invented.

## 2. Context window

For each candidate the skill reads: the current paragraph text, the previous paragraph, the next
paragraph, and any native Word comment attached to the paragraph. `expression_features` is a
surface observation, and the word 形式触发 never implies a false hit or a revise verdict.

## 3. Role assignment (priority order)

1. Sentence-initial packaging lead-in → `empty_packaging` (应修改; only the lead-in is edited).
2. Bare importance/evaluation claim with no object/evidence/number → `empty_emphasis` (应修改).
3. Prescriptive wording + action in an observational/correlational/limited design context (no
   randomized/interventional design nearby) → `overextended_prescription` (应修改; downgraded).
4. Definition (`定义为`/`是指`/`界定为`), scope (`仅适用于`/`条件下`), negation (`尚未`/`不能`/`未达到`) →
   `definition_scope` (应保留).
5. Method order (`依次`/`第一步`/`按…顺序`) → `method_constraint` (应保留).
6. Evidence/sample/statistical/extrapolation boundary → `evidence_boundary` (应保留).
7. Cross-validation or comparison baseline (`相互印证`/`与…相比`) → `measurement_support` (应保留).
8. Paragraph-internal ordinals (其一/第一/首先) → `navigation` (应保留).
9. Connective (然而/因此/由于/尽管) → `logical_link` (应保留).
10. Otherwise → `plain_academic` (应保留, conservative default).

A candidate that also carries a connective or comparison word still gets the strongest protected
boundary found in steps 4–6.

## 4. Invariant table

| Id | Rule | Trigger | Effect |
| --- | --- | --- | --- |
| INV-1 | protected function is uneditable | override proposes `应修改` for a role whose matrix verdict is `应保留` | flipped to `应保留`; note recorded |
| INV-2 | revise scope ⊆ anchor | scope empty / broader than anchor / not equal to edit_scope | reset or narrowed to `edit_scope` |
| INV-3 | lead-in remainder protected | `empty_packaging` anchor has text after the lead-in | remainder appended to `protected_content` |
| INV-4 | bounded handling direction | direction missing, or contains `改写全文` / `重写全文` / `整段重写`, or lacks preservation clause | template used or preservation clause appended |
| INV-5 | keep direction explicit | `应保留` direction lacks `不删除`/`不改写`/`不得删` | normalised template |
| SCOPE | never expand candidates | override has an id not in the candidate list | ignored + `uncertainties` entry + `status` `部分完成` |

## 5. Status

| outcome | content `status` | when |
| --- | --- | --- |
| success | 成功 | all candidates adjudicated, all fields filled, all anchors verified |
| partial | 部分完成：… | anchor missing, field gaps, unknown ids, or unreadable override file |
| undetermined | 无法判断：… | no candidates given |
| failed | 失败：… | missing or unparseable Word manuscript |

`result.json` is written in every case. This skill never claims a platform score.
