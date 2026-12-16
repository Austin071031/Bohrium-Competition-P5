# Annotation schema (`work/annotations.json`)

Every evidence object has three fields: `source` (a `source_id` from the digest, or a
file path), `page` (1-based page from the digest), `quote` (a verbatim slice of that
page). Quote matching is whitespace-, ligature- and soft-hyphen-normalised; a quote is
accepted only if it occurs on the cited page (a unique other page repairs the locator
and is recorded as `repaired: true`).

```json
{
  "time_trend": {"year_basis": "resolved"},
  "themes": [
    {"name": "decomposition", "definition": "moving decomposition inside the model",
     "status": "rising",
     "evidence": [{"source": "S01", "page": 3, "quote": "<verbatim sentence>"}]}
  ],
  "term_drift": [
    {"term": "decomposition",
     "sense_a": {"meaning": "a preprocessing step", "source": "S01", "page": 3, "quote": "..."},
     "sense_b": {"meaning": "an inner block", "source": "S01", "page": 1, "quote": "..."}}
  ],
  "representative_works": [
    {"source": "S01", "page": 3, "quote": "...", "stage": "decomposition",
     "rule": "first to make decomposition a builtin block in this corpus"}
  ],
  "research_gaps": [
    {"statement": "long-horizon forecasting remains difficult", "source": "S08", "page": 1,
     "quote": "...", "retrieval_range": "this local corpus (9 sources)",
     "exclusion": "only stated unresolved claims; not 'not found'", "repeated_in": ["S08"],
     "type": "unresolved_question"}
  ],
  "conflicts": [
    {"topic": "are Transformers effective", "status": "unresolved", "strength": "direct_contradiction",
     "scope": "this local corpus only",
     "side_a": {"claim": "...", "source": "S03", "page": 2, "quote": "..."},
     "side_b": {"claim": "...", "source": "S04", "page": 2, "quote": "..."}}
  ],
  "synthesis": [
    {"conclusion": "...", "evidence": [{"source": "S01", "page": 1, "quote": "..."}]}
  ]
}
```

Gates:
- a theme needs >= 1 valid verdict quote; otherwise rejected (`theme_without_valid_quote`)
- a gap without `retrieval_range` or `exclusion` is rejected
- a drift term needs two valid senses; otherwise rejected
- a conflict needs two valid sides; otherwise rejected
- a synthesis conclusion without a valid quote is rejected
- evidence rows carry `comparison_fields` (`year`, `theme`, `stage`, `metric`,
  `reported_value`) filled from the quote object when provided and from the resolved
  source year; `inclusion_reason` is the given reason or the gate's admission reason
