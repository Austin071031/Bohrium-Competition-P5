# extract-value-ledger

这道题要把文献抽取表洗成可统计、可回溯的数据。这份 Skill 先建来源账本：每一格保留原文栏目名、原值、原单位、来源和 `file:line`。字段同义名只记别名，不覆盖原单元格。缺值保持空白。

使用者少做的步骤：逐行抄原值、给同义栏目对 canonical 名、把缺值单独列出。对应主产物是 `source_ledger.json`、`cleaned_table.csv`、`pending_review.json`。
