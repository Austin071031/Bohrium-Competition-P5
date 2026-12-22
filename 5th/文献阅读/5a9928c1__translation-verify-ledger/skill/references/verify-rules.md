# Verification rules

1. Every number or unit span in the source paragraph must appear in the translation.
2. Every citation marker such as `[3]` must appear unchanged.
3. Every formula span delimited by `$...$` must appear unchanged.
4. If the source has `not/no/never/cannot/without`, the translation must contain a Chinese negation marker.
5. A missing span is restored from the source when possible. Otherwise the item enters `review_queue` and status is `partial`.
6. Term lock and paragraph alignment run before these checks.
