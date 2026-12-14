# Defensive-wording taxonomy and routing rules

Vocabulary for `scripts/run.py` (`build_ledger`). Every sentence of the
finished discussion is routed to exactly one disposition. The default when the
ground test is inconclusive is **KEEP** — the skill removes wording only when a
material line shows it is unsupported.

## Dispositions

| Disposition | Meaning | Action |
| --- | --- | --- |
| `fact` | A reported result, number or comparison object present in the record | KEEP verbatim |
| `necessary_limit` | A design boundary or real limitation the study reports | KEEP verbatim |
| `negative_result` | A reported finding that was not significant / not lower / not supported | KEEP verbatim |
| `recommendation` | The authors' own stated future work | KEEP verbatim |
| `set_up_then_deny` | An over-broad claim immediately denied ("applies in all situations; however we cannot claim...") | REMOVE the overclaim+denial pair |
| `unfounded_doubt` | A doubt pinned on a factor the materials never report as a studied defect | REMOVE |
| `empty_caveat` | A generic caution with no material basis ("interpret with caution", "remain skeptical") | REMOVE |
| `unclassified` | Cannot be decided from the materials | KEEP (conservative) |

## Trigger phrases (start here, not a word-count rule)

- **Set-up-then-deny**: `may reasonably be taken to apply`, `applies in all`,
  `we cannot actually claim`, `cannot claim such universal`, `普遍适用`,
  `所有情况都适用`, `无需……然而`.
- **Unfounded doubt** markers: `might still overturn`, `could still reverse`,
  `unmeasured`, `which the study did not report`, `readers should remain
  broadly skeptical`, `尚难排除`, `可能推翻`, `未报告的干扰因素`.
- **Empty caveat**: `should be interpreted with caution`, `remain broadly
  skeptical`, `有待进一步研究`, `需谨慎解读`, `不能排除`.

A trigger only routes a sentence as a *candidate*. The **ground test** decides:

1. Strip a sentence to its salient content tokens (numbers, distinct nouns).
2. If every distinctive token also appears in the research record or the
   editorial requirements → the sentence is grounded and **kept**.
3. `unfounded_doubt` requires positively that the named factor **is absent**
   from the record. Otherwise fall back to `empty_caveat`, and if the phrase is
   not in the trigger list, `unclassified`.
4. `necessary_limit` requires the limit wording (or its numbers) in the record.
   Never delete a limit that passes this test, even if it "reads defensive".

## Non-negotiables

- Numbers, comparison objects, negative results and author limits are never
  deleted by this skill.
- No sentence is invented; the revised text is a subsequence of the source
  sentences in original order.
- Deletion counts are not a score. A clean draft returns unchanged with
  `outcome=success` and an empty removal list.
