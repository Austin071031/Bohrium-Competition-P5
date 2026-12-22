# Integrated audit rules

1. Build a source ledger of attested mentions.
2. Merge aliases only with a same-paper definition.
3. Keep shared generic terms apart across papers.
4. Drop any node or edge that lacks source_id, paragraph_id, or quote.
5. Reject merges that lack a basis and a quote.
6. Answer queries only from the audited graph, with evidence.
7. Root metadata belongs to the first paper only.
