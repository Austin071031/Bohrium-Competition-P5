# EXAMPLE task: merge two transcriptions of the same sample table

EXAMPLE fixture, not an official case. The same sample `M2` appears once in each
of two tables; the skill must read both tables and keep one row.

- `/input/case.json` — `materials.data` is a list of two CSV files.
- `/input/materials/table_a.csv`, `table_b.csv` — two transcriptions.
- `/input/materials/dictionary.json` — primary key and field semantics.
- `/input/materials/workorder.md` — prose workorder (no machine directives).

Expected: five unique records M1..M5; M2 present exactly once.
