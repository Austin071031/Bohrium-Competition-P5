# Task (EXAMPLE fixture — illustrative only)

A lab logged compressive strength of concrete cylinders under three curing regimes
over 28 days. The transcription has problems: some cells say `N/A` or `-`, one
column mixes MPa values with a few kPa-scaled entries, `water_cement` was written
as a ratio in some rows and a percentage in others, the specimen ids repeat for
one duplicated row, and one `curing_temp_c` reading is far outside the physical
range stated in the data dictionary.

Do the following on the actual files and keep the calculation basis:

1. Read the data dictionary first and align the columns to its field names; report
   the mapping you used.
2. Clean the table with explicit rules: state how many rows each rule touched, never
   drop a row silently, and never impute a missing value.
3. Compare the three curing regimes on `strength_28d_mpa`, choosing the test from the
   data and saying why; report effect size.
4. Produce figures whose numbers come from the same cleaned table.
5. Write a short report a group meeting could paste, plus `result.json` carrying every
   `output_contract` field with honest status, sources, uncertainty and change records.
