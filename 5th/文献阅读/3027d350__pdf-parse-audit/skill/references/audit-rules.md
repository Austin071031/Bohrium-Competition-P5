# Audit rules

- The page vocabulary is the concatenation of extracted word-box tokens.
- A reading line, table cell, or formula passes when its alphanumeric
  tokens occur in that vocabulary.
- A failed item stays in `audit.items` with `ok: false`. Status becomes
  `partial`. The quote is not rewritten.
- Header and footer lines are recorded on the page object and kept out of
  body reading order when they sit in the top or bottom 8% band.
