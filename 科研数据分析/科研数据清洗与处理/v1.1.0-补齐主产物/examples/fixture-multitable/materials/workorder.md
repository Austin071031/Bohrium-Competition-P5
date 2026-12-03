# EXAMPLE cleaning workorder (prose, no machine directives)

1. Read both transcriptions.
2. Deduplicate on record_id + site + sampled_on + analyte, keep first.
3. Convert value to the analyte canonical unit (nitrate -> mg/L).
