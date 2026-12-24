# Term lock rules

1. A term enters the ledger only if it occurs in the actual source text.
2. The locked Chinese form comes from `glossary.json` or from `/input/glossary.json`.
3. After translation, every paragraph whose source contains the term must contain the locked Chinese form.
4. Acronyms without a glossary row stay verbatim and are marked `kept_verbatim`.
5. Numbers, units, citation markers, and formulas are protected before translation and restored afterwards.
