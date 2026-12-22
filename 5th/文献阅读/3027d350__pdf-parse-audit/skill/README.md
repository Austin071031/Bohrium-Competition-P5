# pdf-parse-audit

这道题要解决的是解析结果无法复核：顺序、结构和原文对不上时，后续问答会把拼接错误当成事实。

这份 Skill 让使用者少做的步骤：

- 不用分别跑双栏重排和结构还原，一次得到 `reading_order`、`sections`、`tables`、`formulas`。
- 不用人工抽查每句是否来自原文，`audit` 记录核对结果。
- 核对失败时状态变为 partial，不把失败写成成功。

运行：`python3 scripts/run.py`。合成示例：`python3 scripts/selfcheck.py`。
