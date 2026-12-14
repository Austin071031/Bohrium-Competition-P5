# Routing rules — source-status vocabulary

Every outline item is routed by its **declared source status** first, then by
whether the same wording appears in the research record. Never route by tone or
by a word count.

| Declared status (en / zh) | Route | How the draft states it |
| --- | --- | --- |
| established, fact, verified, recorded, finding, reported, 研究事实, 已确认, 观察 | `fact` | Asserted directly. No added hedge. |
| design_boundary, boundary, limitation, constraint, 设计边界, 真实限制, 限制 | `boundary` | Kept as a stated scope limit with any condition it names. |
| negative_result, negative, null_result, 阴性结果 | `negative` | Kept as a reported negative finding. |
| unverified, to_verify, hypothesis, question, pending, 待核实, 假设 | `unverified` | Written as an open question. **Never** as a defect of the study. |
| future, future_work, recommendation, 建议 | `future` | Written as future work / a next step. |
| *(none)* | `fact` **iff** the same wording is in the record, else `unverified` | — |

## Two failure modes this prevents

1. **Defect inflation** — an outline line like “会不会还有别的因素” (an open
   question) must not become “本研究未控制其他因素” (a stated flaw). The
   unverified route forces a question form.
2. **Unsupported hedging** — a sentence like “结果可能受未知因素影响” that
   appears nowhere in the materials is not added at all. The draft only carries
   wording the ledger traced to a material line.

## What is *not* redundant defense

Do **not** strip, and do not reformulate into less-committal language:

- design boundaries and real limitations stated in the record;
- negative or null results;
- faithful translation of a source sentence;
- any text the outline explicitly authorizes keeping.

A claim may keep its original strength. Do not lower a claim to be “safe”.
