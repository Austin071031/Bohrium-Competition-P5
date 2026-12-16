# Defensive-wording taxonomy and clamp-level routing rules

Vocabulary for `scripts/revision.py`. Every clause of the finished discussion is
routed to exactly one label before any edit. The default when the ground test is
inconclusive is **KEEP** — the skill removes wording only when the materials
show it is unsupported. Works for Chinese and English manuscripts.

## Layer 1 — sentence segmentation

`parse_blocks` keeps Markdown headings and blank-line paragraphs. `split_sentences`
splits on `。！？` and on `.` followed by whitespace or end of text, but not on
decimal points (`+0.4`), abbreviations (`e.g.`, `et al.`, `Fig.`, `vs.`), or
initials. Parentheses are never a sentence boundary on their own.

## Layer 2 — clause segmentation

`split_clauses` splits a sentence at top-level contrast/consequence connectors
(`but`, `however`, `yet`, `so`, `although`, `whereas`, `while`, `;`, `, and`,
`, which`, `但是`, `但`, `然而`, `不过`, `因此`, `所以`, `同时`, `而`, `虽然`,
`尽管`, or a Chinese/ASCII semicolon). Parenthesis depth is tracked so a
connector inside `(Δ = +0.4, 95% CI -2.1 to +2.9)` is ignored. When a clause
holds a defensive cue and a protected cue together, `split_segments` splits it
again at top-level commas (`，`, `,`, `；`, `;`) — but never inside parentheses
or between digits of a thousands separator.

## Layer 3 — dispositions

| Disposition | Meaning | Action |
| --- | --- | --- |
| `fact` | A reported result, number, or comparison object present in the record | KEEP verbatim |
| `necessary_limit` | A design boundary or real limitation the study reports | KEEP verbatim |
| `negative_result` | A reported non-significant / not-lower / not-supported finding | KEEP verbatim |
| `recommendation` | The authors' own stated future work | KEEP verbatim |
| `set_up_then_deny` | An over-broad claim set up and then denied | REMOVE the clause/sentence |
| `unfounded_doubt` | A doubt pinned on a factor the materials never report as a studied defect | REMOVE the clause/sentence |
| `empty_caveat` | Generic caution / further-research boilerplate with no material basis | REMOVE the clause/sentence |
| `mixed_defensive` | Sentence had both protected and defensive clauses | REMOVE only the defensive clause |
| `unresolved_defensive` | Defensive wording overlaps a number or reported limit and cannot be split safely | KEEP verbatim, status `partial`, record in `uncertainties` |
| `unclassified` | Cannot be decided from the materials | KEEP (conservative) |

## Layer 4 — trigger patterns (start here, not a word-count rule)

- **Set-up-then-deny**: `may reasonably be taken to apply`, `applies in all`,
  `in every laboratory / on every scanner`, `we cannot actually claim`,
  `cannot claim such universal`, `cannot claim general applicability`,
  `universal claim + denial in one sentence`, `普遍适用`, `所有情况都适用`,
  `所有人群`, `所有临床情境`, `无法宣称`, `不能宣称`, `难以断言`.
- **Unfounded doubt**: `might still overturn`, `could still reverse`,
  `unmeasured`, `which this study did not record`, `not measured / recorded /
  reported / collected / controlled` followed by `might / could / may /
  overturn / undermine / question / caution`, the reverse order `might / could
  / may … not measured / unmeasured`, `readers should remain broadly
  skeptical`, `尚难排除`, `可能推翻`, `未报告的干扰`, `未测量 … 可能`, `未控制 …
  可能`, `可能 … 未记录`, `无法排除其他因素`.
- **Empty caveat**: `should be interpreted with caution`, `interpreted with
  caution`, `take with caution`, `caution is warranted`, `remain skeptical`,
  `should not be overinterpreted`, `further research is needed`, `needs
  further investigation`, `需谨慎解读`, `应谨慎解读`, `不宜过度解读`, `避免过度
  解读`, `不能过度外推`, `有待进一步研究`, `需进一步研究`, `需要更多证据`,
  `结论尚不稳定`, `尚存在不确定性`. `CAUTION_RE` also catches contextual
  verbs (`interpret / take / treat / consider … with caution`) and generic
  caution clauses.

Trigger phrases only route a clause as a *candidate*. The **ground test** decides.

## Layer 5 — ground test and protection

1. **Content tokens**: `content_tokens` keeps numeric tokens as `#N`, English
   words of 3+ letters minus stop words, and Chinese bigrams minus stop words.
2. **Grounded** if the overlap with research record ∪ editorial text is at least
   0.45, or if the clause carries a number present in the record. A clause whose
   distinctive tokens all appear in the materials is grounded.
3. **Protected signals** (`clause_signals`) take precedence over a generic hedge
   in the same clause:
   - `recommendation` — `future work / future research / could test / should
     examine / we recommend / 未来工作 / 后续研究 / 建议进一步 …`;
   - `negative_result` — `not lower / did not improve / no significant
     difference / not superior / 未降低 / 无统计学差异 / 无显著差异 / 未提高 …`;
   - `necessary_limit` — `limitation / single-center / single-site /
     non-randomized / observational / retrospective / follow-up / underpowered /
     cannot establish causal / 局限 / 限制 / 单中心 / 非随机 / 观察性 / 回顾性 /
     随访 / 样本量小 …`.
4. **Held verbatim**: a clause that matches a defensive trigger *and* a
   protected signal or a grounded number is **not** cut. If it cannot be split
   at a comma into a protective part and a defensive part, it is returned
   unchanged, labelled `unresolved_defensive`, the run reports `partial` and the
   reason is listed in `uncertainties`. If it can be split cleanly (e.g. `鉴于
   本研究为单中心设计，结果应谨慎解读`), the defensive sub-clause is removed
   and a leading subordinator (`鉴于`, `虽然`, `although`, `because`) is stripped
   so the survivor is a complete sentence.
5. **Fragment guard**: dropping a leading clause that opens with `which` or `and`
   would leave a fragment; such sentences are held verbatim as
   `unresolved_defensive`.

## Non-negotiables

- Numbers, comparison objects, negative results and author limits are never
  deleted by this skill.
- No sentence is invented; every surviving clause is copied from the source.
- Deletion counts are not a score. A clean draft returns unchanged with
  `status.code = success` and `changes = []`.
- `evidence` maps a claim to a declared material id (`materials/evidence.md`,
  `materials/original.txt`, or another file named in `case.json`).
- `changes` shows exact `before` → `after` text for each sentence or clause edit
  with a `reason` naming the disposition.
