# Ledger rules

- A node exists only if the label appears in that paper's metadata or paragraph text.
- Root DOI, title, and authors belong to the first paper only.
- `material.json` is an aggregate index, not a third paper.
- `secondary-publisher.xml` is a check file for the second paper.
- Locators are JATS paragraph IDs. Do not invent PDF page numbers.
- Citation cues mark `cited_other`. They are not authorship of the citing paper.
- Numeric results stay inside the paper that reported them.
