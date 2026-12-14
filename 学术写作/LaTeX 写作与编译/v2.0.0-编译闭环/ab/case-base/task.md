# Task (A/B test case, not an official case)

The manuscript below must compile under the journal template and its TeX
distribution, and its citations, cross-references, tables, figures and formulas
must stay correct. Deliver an editable source tree plus `/app/output/result.json`.

Requirements:
1. Compile-through: locate every blocking error down to file and line and state
   its root cause, not just the first message the engine prints.
2. Correct edit: every `\ref` must resolve, every `\cite` must have a BibTeX
   entry, every table row must match its column specification, and every cited
   bibliography entry must carry author/title/year/journal/DOI.
3. Usable deliverable: an editable `.tex` tree (main + included sections), not a
   PDF or a fragment.
4. Reproducible build: record the class version, engine and package dependency
   enough that another person can rebuild the same product.

Do not invent numbers, citations or scientific values; report gaps honestly.
