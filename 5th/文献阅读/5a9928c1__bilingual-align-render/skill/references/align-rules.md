# Alignment rules

1. One source paragraph gets exactly one `para_id` and one translation slot.
2. Headings and figure or table captions are separate slots.
3. Sentence boundaries inside a paragraph are kept in `source_sentences` and `translation_sentences`.
4. Coverage fails if any slot is missing, extra, duplicated, empty, or out of order.
5. Locators use `p.<page> P<id>`.
