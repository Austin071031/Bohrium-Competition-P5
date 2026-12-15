# 来源准入闸门

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `163863` |
| 状态 | submitted（`scoreIsFinal: false`，`state: queued`） |
| 得分 | 待出分（返回的 score 0 是排队占位） |
| 提交时间（北京时间） | 2026-12-15 14:06 |
| 查询时间（北京时间） | 2026-12-15 14:10 |
| 查询命令 | `playground status --attempt-id 163863 --json` |

## 好任务

学术写作里，基础 Agent 会在初稿里补上材料没有的数字和因果。这道题要的是一份还能改的章节稿，同时每个数字和引用都能回到给定材料。本题只做准入：没通过的句子不进正文。

## 好作品

`scripts/admit.py` 读取 `/input/case.json`、`task.md` 和材料。表的单元格原样抄写，不计算均值或相关。同一记录的两个数值写成 `[CONFLICT]`，不选边。初稿里的新数字、材料外的因果句、本地题录对不上的引用记为 hold，不写入正文。缺章节写 `[MISSING]`。`/app/output/result.json` 带 `case_id` 和 `output_contract` 的全部字段，未完成时 `status` 为 `partial`。

## 好效果

合成示例（不是正式案例）里，初稿写了 180 mAh/g 和 “caused”。跑完后的 `manuscript.md` 不含这两处；`results.csv` 的 151 与 149 同时出现在冲突行里。对照是同一份合成初稿，不是平台白板。
