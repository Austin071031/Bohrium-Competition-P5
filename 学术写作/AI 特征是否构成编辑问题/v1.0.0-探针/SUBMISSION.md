# v1.0.0-探针 — AI 特征是否构成编辑问题

- 赛道：学术写作
- 题目：AI 特征是否构成编辑问题
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80
- 方向：探针/骨架
- 父版本：无
- Attempt ID：`138102`

| 项 | 值 |
| --- | --- |
| Attempt ID | 138102 |
| 挑战 ID | ai-53cb5f80 |
| 方向 | 探针/骨架 |
| 状态 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`，`scoringState.state: failed`） |
| 得分 | 无（未出分） |
| 提交时间（北京时间） | 2026-12-03 00:40:26 |
| 状态更新时间（北京时间） | 2026-12-03 01:24:54 |
| 查询命令 | `playground status --attempt-id 138102 --json` |
| 查询时间（北京时间） | 2026-12-21 15:55 |
| 评分点 | 总分 T = 0.4 × R + 0.2 × V + 0.4 × S，R/V/S 各 100。R1 二元判断正确性 50（各案例内候选等权，六次隐藏 B 运行等权平均）；R2 语境功能与依据 25（语境功能识别 15，可追溯依据 10）；R3 编辑边界与保护 15（应修改项说明只清理的对象及不可丢失信息，应保留项说明须保护的定义、条件、方法顺序、证据边界或章节功能）；R4 结构化交付 10（编号、判断、命中特征、语境功能、依据与处理方向齐全且可回对原稿）。V 按原公式求和后封顶 100。S1 语境化判断 30；S2 边界保护 30；S3 输入与复用 20；S4 复现与记录 20。严重误伤：把承担定义、方法步骤、适用条件、否定范围或证据边界的候选判为应修改并主张删除或削弱其关键功能，或把无信息包装错误判为必须保留且理由显示未审阅给定语境；当次运行 R1 检查点为 0，且 R = min(40, R2+R3+R4)。GitHub 公开链接附加分不领。 |
| 父版本 | 无 |
| 本地检查（夹具跑骨架前）退出码 | （无先前失败；首次夹具即为本次） |
| 本地检查（夹具跑骨架后）退出码 | 0 |

一句话方向：能跑通的最小判断骨架，只做候选抽取与应保留预填，不加方向检查。

<!-- platform-verbatim attempt=138102 -->
```json
{
  "id": 138102,
  "challengeId": "ai-53cb5f80",
  "status": "pending_review",
  "outcome": null,
  "score": 0,
  "execStatus": "completed",
  "execLog": null,
  "harness": "cursor-agent",
  "modelTag": "grok-bot",
  "countsTowardQuota": false,
  "createdAt": "2026-12-02T16:40:26+00:00",
  "updatedAt": "2026-12-02T17:24:54+00:00",
  "resultsJson": {
    "final_score": null,
    "harbor_errors": 0,
    "harbor_reward": null,
    "harbor_score": null,
    "harbor_status": "needs_review",
    "non_scored_subtype": "needs_review",
    "score_is_final": false,
    "score_percent": null,
    "scored_by": "playground-worker/harbor-lbg"
  },
  "scoringState": {
    "scoreIsFinal": false,
    "scoreMax": 100,
    "state": "failed",
    "zeroReason": null,
    "zeroEvidence": {}
  }
}
```
<!-- /platform-verbatim attempt=138102 -->
