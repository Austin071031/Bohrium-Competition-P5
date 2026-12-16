# SYNTHETIC EXAMPLE — what the pipeline produces

This is a **synthetic** example, not a formal case result. Running

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
```

produces `/tmp/o/result.json` with:

- 3 resolved sources: `m1` venue 2023, `m2` arXiv first posting 2021, `m3` venue 2022.
- `time_trend.counts = {2021: 1, 2022: 1, 2023: 1}`; `counts_by_basis` and
  `peaks_by_basis` show that `venue_year` peaks at 2022 while the other bases peak at 2021,
  so `basis_changes_conclusion = true` and a conflict note is recorded.
- 3 themes (patching, series decomposition, frequency blocks), each with accepted quotes.
- 1 term drift (`decomposition`: preprocessing step vs inner block, both quoted from S03).
- 3 representative works with rule and quote; coverage = all three years.
- 2 research gaps, each with retrieval range and exclusion conditions.
- 1 conflict (`attention is removed` vs `attention is revisited`), both sides quoted.
- 1 synthesis conclusion linked to 3 evidence ids.
- `uncertainty.rejected_claims = []`; `annotation_mode = agent_annotations`;
  `run_status.status = partial` because the year-basis peak changes.
