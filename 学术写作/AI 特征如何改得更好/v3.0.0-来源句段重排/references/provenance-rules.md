# Provenance rules

A replacement is a copy of source clauses from the same numbered paragraph. The script does not invent wording.

1. Peel a leading `E0n` label and put it back unchanged.
2. Text outside a yellow highlight, or outside `[[...]]`, is copied through and never reordered.
3. Drop a second clause only when its normalized text repeats an earlier clause and every number and citation in it still appears in the kept text.
4. Strip a closed lead-in (`It is important to note that`, `值得注意的是`, `综上所述`, `总而言之`, `众所周知`, `In conclusion`, `Overall`, and the same forms with a comma) only when that lead-in itself has no number, citation, negation, or status word.
5. Move one later clause to the front only when the current first clause has no number, citation, negation, or status word, and the moved clause has a number but no negation and no citation.
6. If the assembled words are not a multiset subset of the source words, or a source number or citation disappears, write the original paragraph back and mark `reverted_novel_token` or `reverted_protected_token`.
7. Word comments are copied into `evidence` and are not executed as edits.
8. Unnumbered paragraphs are listed as locked and are not rewritten.
