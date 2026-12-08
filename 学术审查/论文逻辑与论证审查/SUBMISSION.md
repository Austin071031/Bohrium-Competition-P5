# 论文逻辑与论证审查

- 赛道：学术审查
- 挑战 ID：`challenge-16d4414d`
- 题目链接：https://play.bohrium.com/challenge/challenge-16d4414d

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-论证链 | 学术审查/论文逻辑与论证审查/v1.0.0-论证链 | 150538 | submitted/queued |  | 一条 prepare→判读→check→finalize 论证审查链：分层队列、立场六态与推理链七型、逐字引文/立场防线/三判据严重度/截断诚实闸门；21 文件、selftest 0、四类退化输入均写出 result.json |

## 提交提示词

- 第一次提交：`第一次提交提示词.md`，落地版本目录 `v1.0.0-论证链`。方向是 `prepare → 判读 → check → finalize` 一条论证审查链：prepare 建主张/承诺/锚点分层队列并做截断检测，模型按立场六态与推理链七型逐批判读并写四态结果状态，check 做逐字引文、立场防线、严重度三判据与截断诚实的 fail-closed 闸门，finalize 按 `output_contract` 透传写 `result.json` 与 `review_report.md`。
