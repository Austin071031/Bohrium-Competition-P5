# v1.0.0-探针 — 去除稿件中的冗余防御性表达

- 赛道：学术写作
- 题目：去除稿件中的冗余防御性表达
- 挑战 ID：`challenge-44dab433`
- 题目链接：https://play.bohrium.com/challenge/challenge-44dab433
- 方向：探针/骨架
- 父版本：无
- Attempt ID：138129

| 项 | 值 |
| --- | --- |
| Attempt ID | 138129 |
| 挑战 ID | challenge-44dab433 |
| 方向 | 探针/骨架 |
| 评分点 | 总分 T = 0.4 × R + 0.2 × V + 0.4 × S，R/V/S 各 100；仅最终 T 四舍五入至两位小数。固定 C01—C03 等权，每例两次 A/B 配对，共六对。R1 多余防御性表达处理 40；R2 必要信息与科学边界 30；R3 事实与证据力度 20；R4 改稿可用性与交付 10。V 复用同次 A/B 原始 R 分项，评价改进幅度与稳定性。S 按任务流程 30、边界保护 30、输入复用 20、复现记录 20 核对设计与实际行为，各占一半。准确稿可保持；必要科学限定、阴性结果、忠实翻译和授权外保留文本不自动算多余设防。不按否定词数、删除字数或与范文相似度计分。GitHub 公开链接附加分不领。 |
| 父版本 | 无 |
| 本地检查（夹具跑骨架前）退出码 | （无先前失败；首次夹具即为本次） |
| 本地检查（夹具跑骨架后）退出码 | 0 |

一句话方向：能跑通的最小探针骨架：规范化空白并预填完整讨论与 result.json，不加方向检查。

- 提交时间（北京时间 / Asia/Hong_Kong）：2026-12-03 00:56
- 状态：evaluation_error（未出分；`harbor_status` 与 `non_scored_subtype` 均为 `evaluation_error`，`scoringState.state` 为 `failed`，`scoreIsFinal` 为 false；外层 `score: 0` 不算成绩）
- 查询命令：`playground status --attempt-id 138129 --json`
- 查询时间（北京时间）：2026-12-16 08:58

<!-- platform-verbatim attempt=138129 -->
```json
{
  "status": "pending_review",
  "execStatus": "failed",
  "score": 0,
  "resultsJson": {
    "harbor_status": "evaluation_error",
    "non_scored_subtype": "evaluation_error",
    "score_is_final": false,
    "harbor_reward": null,
    "harbor_score": null
  },
  "scoringState": {
    "state": "failed",
    "scoreIsFinal": false,
    "scoreMax": 100,
    "zeroReason": null
  },
  "updatedAt": "2026-12-02T17:44:05+00:00",
  "execLog": "[Harbor Verifier Failure]\n[verifier test-stdout]\nSTANDALONE_INGRESS {\"kind\": \"standalone_submission_ingress\", \"candidate_roots\": [\"[internal-path]\", \"[internal-path]\", \"/app/outputs\", \"/workspace/outputs\"], \"valid_roots\": [\"[internal-path]\", \"/app/outputs\", \"/workspace/outputs\"], \"canonical_path\": \"/app/submission\", \"copied\": true, \"credential_values_omitted\": [redacted]], \"source_path\": \"[internal-path]\", \"submission_sha256\": \"4a07a26b2b91d75934d4badb70428ea27919a944089711b1db8b1fc2994eb6a9\", \"files\": 9}\nDW_EVALUATION_PENDING {\"R\": 94.375, \"V\": 13.333333333333334, \"V_raw\": 13.333333333333334, \"S\": null, \"T\": null, \"stable\": {\"C01\": 0, \"C02\": 0, \"C03\": 1}, \"deltas\": [8.333333333333334, 0.0, -5.625], \"status\": \"pending_S\"}\n\n[verifier test-stderr]\n[harbor] verifier return_code=1\n[harbor] verifier timed_out=False"
}
```
<!-- /platform-verbatim -->
