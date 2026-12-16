# v3.0.0-来源句段重排 — AI 特征如何改得更好

- 赛道：学术写作
- 题目：AI 特征如何改得更好
- 挑战 ID：`ai-e194e609`
- 方向：来源句段重排（替换稿只由同一段已有子句复制、删除或前移）
- 父版本：无（不沿用 v1 探针、v2 护栏或 v2 两段式改写）
- Attempt ID：163947

| 项 | 值 |
| --- | --- |
| Attempt ID | 163947 |
| 挑战 ID | ai-e194e609 |
| 方向 | 来源句段重排 |
| 父版本 | 无 |
| 状态 | evaluation_error（`non_scored_subtype: evaluation_error`；`status: scored`、`harbor_status: scored`、`state: final`、`scoreIsFinal: true`，按字段口径不算已出分） |
| 得分 | —（外层 `score: 47` 不记为终分） |
| 评语 | Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution. |
| 提交时间（北京时间） | 2026-12-15 14:55 |
| 出分时间（北京时间） | 2026-12-15 16:02 |
| 查询时间（北京时间） | 2026-12-16 10:50 |
| 查询命令 | `playground status --attempt-id 163947 --json` |

## 好任务

适用对象是编辑已经用 E01…E0n 和黄色高亮圈定的科研段落。典型输入是一份 Word 或带 `[[ ]]` 的 Markdown，外加 `case.json`。期望产出是每段可直接粘贴的替换稿，以及一张来源核对表：每个子句来自原段的哪一句、做了哪一种动作。

不处理未编号段落，不根据批注改写，不补写原稿没有的事实、数字或引文，也不把计划、构造示例或解释写成已完成研究。

值得做，是因为先前几版的重心是先改写再过保真闸。闸门拦不住“新写出来的顺句”，也帮不上“这段本来就该只重排已有信息”。本题要求重组句内信息、压缩无效重复，同时保住事实和论断力度。只允许搬动来源子句，新词直接退回，这条边界比事后闸门窄。

## 好作品

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口：只跑 `scripts/assemble.py`，禁止释义 |
| `scripts/assemble.py` | 读稿、切子句、复制/删除/前移、写 `result.json` |
| `scripts/selftest.py` | 合成示例、缺稿、最小 docx 黄标锁定 |
| `references/provenance-rules.md` | 八条来源规则 |
| `examples/synthetic/` | 合成示例，不是官方案例 |

判断规则见 `references/provenance-rules.md`。换一份 `case.json` 和稿件即可复用。Word 走 OOXML 文本层和批注层；Markdown 用 `[[ ]]` 标可编辑片段。

## 好效果

`python3 scripts/selftest.py` 退出码 0。合成示例 `SYNTHETIC-PROVENANCE-01` 的 `status` 为 `成功`，五段都有替换稿：

- E01 原样保留（已写明 12 台、2.0 MW、尚未开展）。
- E02 锁定头尾不动，套话前缀删除，`The planned check covers 12 turbines.` 移到可编辑片段前面。
- E03 第二句完全重复的 `12%` 删除，`12%` 仍保留一次。
- E04 去掉「值得注意的是」，留下 `3 mm` 和「尚未」。
- E05 引文 `(Smith, 2019)` 留在原句，只去掉句首 `Overall`。

缺稿时 `status` 为 `失败`，仍写出 `result.json`。最小 docx 里未高亮的 `LOCKED-TAIL.` 原样保留，高亮套话被去掉，批注 `author note kept` 只出现在 `evidence`。

仍会失败或做不到的地方：不会换近义词，所以句子可以仍然生硬；套话里夹着数字或否定时不会删；带引文或否定的子句不会前移；小数点不再当句号，但 `e.g.` 这类缩写仍可能被切开。没有在 C01–C03 的官方 Word 上跑过，不报分数。

<!-- platform-verbatim attempt=163947
status: scored
execStatus: completed
resultsJson.harbor_status: scored
resultsJson.non_scored_subtype: evaluation_error
resultsJson.harbor_reward: 0.47
resultsJson.harbor_score: 47
scoringState.state: final
scoringState.scoreIsFinal: true
score: 47
outcome: partial
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
execLog: null
createdAt: 2026-12-15T06:55:48+00:00
updatedAt: 2026-12-15T08:02:50+00:00
-->
