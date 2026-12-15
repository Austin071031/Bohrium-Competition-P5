# Screening, PRISMA and criteria rules

## Recomputed inclusion set

A record id is included only when it has an `include` at **both** the
title/abstract stage and the full-text stage.

- `exclude` at either stage → excluded at that stage.
- title/abstract `include` but no full-text decision → `no full-text decision recorded`.
- full-text `include` with no title/abstract include → `no title/abstract include recorded`.
- Stage labels accepted: `title`, `title_abstract`, `ta`, `abstract` → title/abstract;
  `full`, `full_text`, `ft` → full text. A row with no stage is treated as the
  full-text gate, because that is the gate every included study must clear.

The recomputed set is diffed against the set the draft declares
(`draft.included` / `draft.included_ids` / `draft.included_studies`):

| Issue | Severity | Meaning |
| --- | --- | --- |
| `declared_missing_included` | blocking | screening includes a study the draft drops |
| `declared_extra_included` | blocking | draft includes a study screening excludes |
| `screening_records_missing` | major | nothing to recompute from |

## PRISMA arithmetic

Each identity is a separate check row with its own pass/fail, so a reviewer sees
*which* number is wrong rather than a single "counts inconsistent".

| Check | Identity |
| --- | --- |
| `identified >= after_duplicates` | records found ≥ records after de-duplication |
| `after_duplicates >= screened` | de-duplicated ≥ actually screened |
| `included == assessed - excluded_full_text` | the flow must close |
| `included == recomputed inclusion` | the declared total matches the per-record recompute |
| `prisma_present` | counts were declared at all |

A missing operand fails its check; it is not skipped.

## Criteria decidability

| Issue | Severity | Meaning |
| --- | --- | --- |
| `unknown_clause` | major | an exclusion cites a clause id the protocol never declared |
| `reason_missing` | blocking | an excluded record has no reason |
| `criteria_incomplete` | major | no `priority_order`, no `conflict_handling`, or criteria absent |

`unknown_clause` is the signature of a protocol relaxed mid-screening: a record
was excluded under a rule that does not exist in the published criteria.
