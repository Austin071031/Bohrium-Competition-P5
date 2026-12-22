# Verification gate

A `within_tolerance` conclusion is accepted only when all three hold:

1. The paper claim has a `file:line` locator.
2. The measured number came from an actual method run.
3. `abs(measured - claimed) <= declared tolerance`, recomputed here.

Failed gates stay in `audit.json`. Missing original materials stay listed.
