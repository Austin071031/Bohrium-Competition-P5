# Run and compare rules

- Execute the scripts that exist in `/input`. Do not invent author code.
- Prefer files named `method*.py` before other `.py` helpers.
- Tolerance comes from the paper text before the comparison.
- A failed `--data/--out` invocation is retried without flags.
- Environment fields are measured from the current interpreter.
- Paper-explicit parameters and code defaults stay in one table. A conflict keeps both values.
- Missing original repositories or datasets are registered with a locator.
- Attribution cites the run log and the claim locator.
- The conclusion grade is `reproducible` only when both methods are inside tolerance and no missing material or parameter conflict remains.
