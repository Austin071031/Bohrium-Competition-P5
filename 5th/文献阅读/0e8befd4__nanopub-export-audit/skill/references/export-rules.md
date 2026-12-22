# Export rules

- Split compound clauses before gating.
- Accept a clause only when quote, locator, subject, mapped relation, and provenance all pass.
- Duplicate folded clause text is rejected.
- JSON-LD `@graph` length must equal accepted assertion count.
- TriG graphs contain only accepted assertion ids.
