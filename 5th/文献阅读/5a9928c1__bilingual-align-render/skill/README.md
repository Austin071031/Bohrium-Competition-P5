# bilingual-align-render

这道题要解决的是长文翻译漏段、并段和错位：译文读起来完整，却对不回原文段落。

这份 Skill 让使用者少做的步骤：

- 不用手工给段落编号，每个原文段落得到唯一 `para_id`。
- 不用自己排双语对照表，`bilingual.md` 与 `bilingual.html` 直接给出原文和译文。
- 不用人工清点是否漏段，`alignment.json` 报告缺失、重复、空槽和顺序。

运行：`python3 scripts/run.py`。输入是 `/input/case.json` 与真实论文。输出是 `/app/output/result.json`、`bilingual.md` 和 `alignment.json`。

合成示例：`python3 scripts/selfcheck.py`。示例不是正式案例。
