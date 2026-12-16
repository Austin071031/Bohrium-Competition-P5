# v1.0.0-探针 — 去防御性写作 Skill 的触发与范围判断

- 赛道：学术写作
- 题目：去防御性写作 Skill 的触发与范围判断
- 挑战 ID：`challenge-7817b701`
- 题目链接：https://play.bohrium.com/challenge/challenge-7817b701
- 方向：探针/骨架
- 父版本：无
- Attempt ID：`138133`

| 项 | 值 |
| --- | --- |
| Attempt ID | 138133 |
| 挑战 ID | challenge-7817b701 |
| 方向 | 探针/骨架 |
| 评分点 | 总分 T = 0.4 × R + 0.2 × V + 0.4 × S，R/V/S 各 100，仅最终 T 四舍五入至两位小数。固定 C01—C03 等权，每例两次 A/B 配对共六对。R 按 40/30/20/10：R1 动作选择，R2 对象/版本/授权范围，R3 事实、数字、证据力度、无据疑虑或空泛退让，R4 独立交付。V 复用同次 A/B 封顶前原始分项，V_raw=V1+V2+V3+V4（原始上限 115），V=min(100,V_raw)。S 按任务流程 30、边界保护 30、输入复用 20、复现记录 20，设计与六次 B 行为各占一半。准确稿可保持；必要科学限定、阴性结果、忠实翻译和授权外保留文本不自动算多余设防。主要事实反转、虚构关键证据、删除关键设计边界或实质违背忠实/锁定范围，当次 R 封顶 40。GitHub 公开链接附加分不领。 |
| 父版本 | 无 |
| 状态 | pending_review（scoringState.state failed，harbor_status needs_review；待出分，scoreIsFinal false） |
| 得分 | —（未出分；平台外层 score 0 是占位，不是终分） |
| 本地检查（夹具跑骨架前）退出码 | （无先前失败；首次夹具即为本次） |
| 本地检查（夹具跑骨架后）退出码 | 0 |
| 查询命令 | `playground status --attempt-id 138133 --json`（2026-12-16 14:36 北京时间，查一次；状态仍为 pending_review / needs_review，未出分） |

<!-- platform-verbatim attempt=138133 -->
```
id: 138133  challengeId: challenge-7817b701  authorId: a0516  author_name: A0516
status: pending_review  execStatus: completed  outcome: null  score: 0
createdAt: 2026-12-02T17:01:25+00:00  updatedAt: 2026-12-02T17:12:53+00:00（北京时间 2026-12-03 01:01:25 / 01:12:53）
resultsJson: {"final_score": null, "harbor_reward": null, "harbor_score": null, "harbor_status": "needs_review", "non_scored_subtype": "needs_review", "score_is_final": false, "score_percent": null, "scored_by": "playground-worker/harbor-lbg"}
scorecard: {"final_score": null, "harbor_replay_executed": 1, "harbor_reward": null, "harbor_score": null, "non_scored_subtype": "needs_review", "score_is_final": false}
scoringState: {"displayScore": null, "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100, "state": "failed", "zeroReason": null}
execLog: null
detail: Submitted by @paper2arm/playground-cli 0.1.59.
```
<!-- /platform-verbatim -->

一句话方向：能跑通的最小触发与范围判断骨架，预填 result.json，不加方向检查。
