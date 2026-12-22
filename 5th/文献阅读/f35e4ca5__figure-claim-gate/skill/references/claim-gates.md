# Claim gates

1. Evidence quote must occur in the source corpus or be an existing image path.
2. Every number in the claim text must already occur in the source corpus.
3. A free-text number that is not a table cell is a conflict, not a measurement.
4. Axis claims need axis evidence. Photos without axes stay `not_applicable`.
5. Failed gates lower status to `partial` and remain visible.
