# Verdict reference

One row per claim. The verdict is decided from the material, never from how the
draft describes itself.

| Verdict | Rule | Severity in `findings` |
| --- | --- | --- |
| `supported` | normalised quote is a substring of the recorded page's text | — (not a finding) |
| `locator_mismatch` | quote verbatim on some page, not the recorded one; `locator_recovered` names the real page | major |
| `quote_not_verbatim` | quote absent from every page of the named source | blocking |
| `quantitative_mismatch` | quote verifies, but the claim states a number the quote does not contain | major |
| `source_missing` | named source is not in the material set | blocking |
| `unsupported_no_quote` | claim has no quote field | blocking |
| `source_not_quotable` | source exists but has no extractable text (scanned PDF, metadata JSON) | counted in `uncertainty.undecidable` |

## Matching rule

`normalise()` applies, in order: NFKC, ligature unfolding (ﬁ→fi, ﬀ→ff, …),
de-hyphenation of words wrapped across a line break, smart-quote folding,
whitespace collapse. `fold()` then lowercases and drops every non-alphanumeric
character. A quote matches when the folded quote is a substring of the folded
page text. This tolerates line breaks, spacing and ligature differences a human
would never call a mismatch, and tolerates nothing else — a reworded quote does
not match.

## Rates

- `support_rate` = fully supported claims / all claims (a wrong number counts against it).
- `quote_veracity` = claims whose quote is verbatim somewhere / claims that cite a quote at all.
- `locator_veracity` = verbatim claims whose page is correct / verbatim claims.
- `consistency_rate` = Jaccard agreement between recomputed and declared inclusion sets.

A rate is `null` when its denominator is zero — never reported as 1.0 by default.

## Overall band

| Band | Condition |
| --- | --- |
| `defensible` | support_rate ≥ 0.90, quote_veracity ≥ 0.95, locator_veracity ≥ 0.95, consistency_rate ≥ 0.90, PRISMA arithmetic ok, criteria decidable |
| `needs_repair` | quote_veracity ≥ 0.80 but some other condition above failed |
| `not_defensible` | quote_veracity < 0.80 |
| `unauditable` | no claims could be audited |
