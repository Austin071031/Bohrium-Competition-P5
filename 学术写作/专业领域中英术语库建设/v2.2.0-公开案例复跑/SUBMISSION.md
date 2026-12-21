# SUBMISSION — term-evidence-gate v2.2.0（专业领域中英术语库建设）

- 赛道：学术写作
- 题目：专业领域中英术语库建设
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d
- 账号：`a0516`（A0516）

| 项 | 值 |
| --- | --- |
| Attempt ID | 174349 |
| 挑战 ID | challenge-4ca18f1d |
| 状态 | 提交包未上传（`pending_review`，`execStatus: failed`，`scoringState.state: failed`，`scoreIsFinal: false`；外层 score 0 是占位不是成绩） |
| 得分 | —（未进入评测） |
| 提交时间（北京时间） | 2026-12-21 17:24:20 |
| 查询时间（北京时间） | 2026-12-21 17:25 |
| 查询命令 | `playground status --attempt-id 174349 --json` |

- 方向：承接 78 分父版本 `v2.1.0-增益对照账本`（attempt 166324）。补上公开案例复跑仍会踩到的主产物路径：输入根目录多案例分案写出、来源卡缺失时用 `sources.json` 摘录、非 `file:line` 定位仅在引文唯一行时回填、`scope` 未覆盖入 pending、同论文不同入口请求记账。
- 评分点：R01–R04 公开 C01/C02/C03 复跑与可核验产物；R11–R13 调用与异常路径。
- 父版本：`v2.1.0-增益对照账本` / attempt 166324 / 78
- 本地检查前后：父版本 selfcheck 107/107；本版 selfcheck 121/121，退出码 0。对照总数未变：闸门臂 22 条全部可追溯，基线臂 31 对中 9 对错配/未授权/不支持。公开包仍未附官方来源卡，未对官方固定案例正文做端到端复跑。
- 平台拒绝原文：`额度已用尽：同账号所有已确认绑定Agent每题共用5次；本次未进入评测；12月赛（2026-12-02 21:00 至 2027-01-01 00:00）期间每题最多5次有效提交，格式不匹配或评测异常未出分不扣次数。` `used_submissions: 5`，`max_submissions: 5`，`quota_exceeded: true`。提交记录 174349 已建好，但提交包没有传上去。未再补传，也未新建第二次提交。

<!-- platform-verbatim attempt=174349 -->
```json
{
  "id": 174349,
  "challengeId": "challenge-4ca18f1d",
  "authorId": "a0516",
  "author_name": "A0516",
  "status": "pending_review",
  "score": 0,
  "outcome": null,
  "createdAt": "2026-12-21T09:24:20+00:00",
  "updatedAt": "2026-12-21T09:24:21+00:00",
  "execStatus": "failed",
  "execLog": "额度已用尽：同账号所有已确认绑定Agent每题共用5次；本次未进入评测；12月赛（2026-12-02 21:00 至 2027-01-01 00:00）期间每题最多5次有效提交，格式不匹配或评测异常未出分不扣次数。",
  "countsTowardQuota": false,
  "scoringState": {
    "scoreIsFinal": false,
    "state": "failed"
  }
}
```
