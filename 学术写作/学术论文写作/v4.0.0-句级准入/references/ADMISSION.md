# Admission rules

The manuscript is a projection of the ledger. The ledger is the record of what
was allowed in at sentence granularity.

- A table cell is copied as text. The gate never presents a computed mean,
  standard deviation or correlation as a source fact; any recomputed value is
  listed in `consistency_report.json` with its basis.
- Two numeric values for the same id and column stay side by side under
  `[CONFLICT]`. Neither is selected and nothing is averaged.
- A draft sentence is a candidate. It is held when it adds a number the sources
  do not contain, a citation absent from the local bibliography, or causal
  wording that is not itself a source sentence.
- A source sentence is admitted verbatim unless it carries an unresolved
  conflicting value or an unresolvable citation.
- Sentence-level decisions mean a paragraph is not discarded wholesale: good
  sentences stay, offending sentences are held individually.
- Deduplication prefers the non-draft span when the same sentence appears in
  both a draft and a source file.
- A required section with no admitted sentence is filled only by extractive
  reuse of already-admitted material sentences (tagged `derived_extractive`),
  or marked `[MISSING]`. No section is invented.
- References are rendered from the local bibliography (author, year, title,
  journal/booktitle, volume/issue, pages, DOI) with cited/not-cited status and
  incomplete-field flags; raw BibTeX is not dumped into the manuscript.
- Figure/table captions and tables keep stable numbering and source locators.
  Body references to a missing figure/table are reported as dangling.
- PDF text, when read, comes from `pdftotext` on the actual file. There is no
  pre-extracted answer layer.
- Section headings are read line by line: Markdown, numbered, plain-text and
  DOCX heading styles all start sections; a heading without a trailing blank
  line does not swallow the next paragraph.
- Citations are checked in parenthetical groups, narrative forms, and LaTeX
  `\cite{key}` forms. Table/figure labels, ratios, DOIs, URLs and locators are
  not treated as bare numbers.
- `verify_report.json` audits an agent-written manuscript against the same
  rules without rewriting it.
