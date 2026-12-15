# Admission rules

The manuscript is a projection of the ledger. The ledger is the record of what was allowed in.

- A table cell is copied as text. This script does not compute a mean, a standard deviation, or a correlation.
- Two numeric values for the same id and column stay side by side under `[CONFLICT]`. The script does not pick one.
- A draft sentence is a candidate. It is held when it adds a number the sources do not contain, a citation the local bibliography does not contain, or a causal clause that is not itself a source sentence.
- A required section with nothing admitted is marked `[MISSING]`. The script does not invent the section.
- PDF text, when read, comes from `pdftotext` on the real file. There is no pre-extracted answer layer in this skill.
