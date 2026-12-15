# SLR integrity audit

- case: `synthetic-demo-001`
- scope: `full_draft`
- run status: `partial`
- overall: **needs_repair**

| metric | value |
| --- | --- |
| claims | 7 |
| supported_claims | 2 |
| support_rate | 0.2857 |
| quote_veracity | 0.8 |
| locator_veracity | 0.5 |
| consistency_rate | 0.4 |
| prisma_arithmetic_ok | False |
| criteria_decidable | False |

## Findings

- **blocking** (claims): C5: source_missing - source not present in material
- **blocking** (claims): C6: unsupported_no_quote - claim carries no quote
- **blocking** (claims): C7: quote_not_verbatim - quote not found in any page of the source
- **blocking** (screening/criteria): declared_missing_included - screening includes these but the draft does not: S5
- **blocking** (screening/criteria): declared_extra_included - draft includes these but screening does not: S3, S4
- **major** (claims): C3: quantitative_mismatch - claim states 41% not present in the quote
- **major** (claims): C4: locator_mismatch - quote verbatim on page 2, not the recorded page
- **major** (screening/criteria): unknown_clause - exclusion cites an undeclared clause: S5
- **major** (screening/criteria): criteria_incomplete - no priority_order among clauses
- **major** (screening/criteria): criteria_incomplete - no conflict_handling rule
- **major** (prisma): included == assessed - excluded_full_text failed (4 vs 10 - 7)
- **major** (prisma): included == recomputed inclusion failed (4 vs 3)

## Uncertainty

- 1 claim(s) quote real text but cite the wrong page; locator_recovered names the page that actually holds the quote.
- The audit verifies the draft against the material; it does not judge whether the study design was appropriate for the question.

<!-- SYNTHETIC EXAMPLE OUTPUT. Produced by scripts/run.py on this folder. Every source and count here is fabricated; it is not a platform result. -->
