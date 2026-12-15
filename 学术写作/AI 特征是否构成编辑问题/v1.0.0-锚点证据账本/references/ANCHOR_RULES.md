# Anchor evidence ledger rules

## 1. Candidate sources

Order (first non-empty source wins, later sources fill what is still unmapped):

1. `candidates` / `candidate_list` / `script_candidates` / `anchors` / `items` in the case JSON.
2. `candidate_groups` in the case JSON:
   - one group = one candidate id, output once;
   - locate the paragraph by `paragraph_anchor`, else the first highlighted `members` entry;
   - `anchor_text` = present members joined with ` / `;
   - keep `reference_boundary` in the contextual function note (段内枚举不等同连续段首事件).
3. Candidate ids in Word text or native comments matching `[A-Z]{1,2}\d{2}-\d{1,3}`.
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

## 3. Evidence quote verbatim check

The quote is the sentence span(s) in the current paragraph that cover the anchor offsets.
`evidence_quote_verbatim` is true only if the quote (or its whitespace-normalised form) occurs
inside the paragraph text. A mismatch sets `anchor_verified=false` and is listed in
`uncertainties`; it is never silently treated as verified.

## 4. Invariant gate (fail-closed)

| Proposal | Gate |
| --- | --- |
| `应修改` on an anchor that has a protected cue (definition / scope / negation / method / evidence boundary / cross-validation / comparison / interpretation) | flipped to `应保留`; protected list = the detected cues |
| `应修改` on a packaging lead-in | `revise_scope` = the lead-in only; the remainder is added to `protected_content` |
| `应修改` with `改写全文` / `重写全文` | handling direction replaced with the bounded template |
| `应修改` without `保留`/`不改写` in the direction | preservation clause appended |
| `应保留` without explicit `不删除`/`不改写` | direction normalised |
| invalid verdict | `应保留` (conservative) |
| decision for an id outside the candidate list | ignored, listed in `uncertainties` |

## 5. Status

| outcome | content `status` | when |
| --- | --- | --- |
| success | 成功 | every candidate anchored and all contract fields filled |
| partial | 部分完成：… | gaps, unverified anchors, unknown ids, or invalid decision entries |
| undetermined | 无法判断：… | no candidates could be located |
| failed | 失败：… | missing or unparseable Word manuscript |

`result.json` is written in every case. No score is claimed by this skill.
