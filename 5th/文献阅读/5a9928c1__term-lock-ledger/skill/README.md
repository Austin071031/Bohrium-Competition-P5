# term-lock-ledger

这道题要解决的是科研翻译里的术语漂移：同一英文术语在标题、摘要、图注和结论里被译成不同中文，后文无法按术语检索。

这份 Skill 让使用者少做的步骤：

- 不用手工通读全文建术语表，`term_table` 从真实原文抽出并计数。
- 不用逐段检查译名是否统一，锁定译名会回填到每一处出现。
- 不用自己猜出处，每段带 `para_id`、页码和原文摘录。

运行：`python3 scripts/run.py`。输入是 `/input/case.json` 与真实论文。输出是 `/app/output/result.json` 与 `term_ledger.json`。

合成示例：`python3 scripts/selfcheck.py`。示例不是正式案例。
