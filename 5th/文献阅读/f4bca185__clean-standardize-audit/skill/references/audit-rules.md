# Audit rules

| Id | Action |
| --- | --- |
| A01 | Map a known synonym field. Keep the original name. |
| A02 | Convert a known unit and write the formula. |
| A03 | Normalize superficial number format. |
| A04 | Keep missing values empty. |
| A05 | Unknown units go to pending. |
| A06 | Same identity and same converted value: flag duplicate extraction. |
| A07 | Same identity and different values: keep both. |

Every change needs a rule id and a `file:line` locator. Different sources or conditions are never merged.
