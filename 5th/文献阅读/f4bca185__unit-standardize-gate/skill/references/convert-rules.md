# Conversion rules

| Id | Action |
| --- | --- |
| U02 | Convert a known unit. Keep original value and write `canonical = original * factor`. |
| U03 | Normalize superficial number format, including decimal comma. |
| U04 | Keep missing values empty. |
| U05 | Unknown units go to pending. Do not invent a conversion. |

Rows are not merged. Range endpoints convert separately.
