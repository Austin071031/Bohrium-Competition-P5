# v1.3.0-结果修正

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 145522 |
| 方向 | 提交身份恢复 + 五处内容修正（去重/同族/号码类型/状态表/检索式/动作级队列） |
| 代码底稿（唯一） | v1.1.0-增益补齐（attempt 141287，终分 64.3333，本题最高） |
| 身份说明 | 上次 v1.2.0（attempt 144698）0 分主因：提交声明 model/harness 平台无法识别（modelTag=unknown），且包膨胀含预生成输出。本版提交命令固定 `--model claude --harness dsh`（141287 的被接受标识对），轨迹用本次构建会话真实记录，包贴紧 v1.1.0 形状 |
| 内容修正 | 5.1 候选按文献去重（documents[]/merged_record_count）；5.2 同族只在文献之间（simple_family_local + priority_links 族内边）；5.3 号码类型全篇一致（number_conflicts[]）；5.4 legal_status 只含专利；5.5 terms 干净；5.6 动作级 review_queue（action/what/where/covers[]） |
| 新增顶层字段 | 仅 `documents`、`number_conflicts` 两个 |
| 夹具 | F1 minimal、F2 两文本、F3 共享优先权、F4 只共享申请人/IPC、F5 状态三态、F6 权项与 OCR、F7 红标付费墙、F8 缺 case/无命中——全部退出 0；tests/assert_fixtures.py（本机不进包）43 项断言全过；两跑逐字一致 |
| 真实感语料验证 | 6 专利著录 + 3 USPTO 摘录 + 2 论文 + 号码/主题查询：8 文献、无重复候选、无 null 题名、1 简单族（共享 61/736,527 带 file:line 边）、legal_status 6 件专利全 absent、号码类型一致、队列 11 项动作级。来源为公开著录形状，仅本机验证，不进仓库不进包 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 已出分（2026-12-05 20:36 北京时间查询，scoringState.state=final，scoreIsFinal=true，harbor_status=scored，harbor_errors=0，modelTag=claude，harness=dsh，outcome=partial） |
| 得分 | 64.6667 |
| 评语（原文） | "Received and graded in full. Solid — refine for a more complete and rigorous solution." |
| 对比 | v1.2.0（144698）0 分 → v1.3.0（145522）64.6667：身份恢复（claude+dsh）与内容修正（去重/同族/号码/状态表/terms/动作级队列）后回到 Solid 档，较 v1.1.0 最高分 64.3333 提升 0.33 |

## 说明

不用 v1.2.0 做底稿，不搬其 entity.py/claims.py/answer.py/recheck.py/docs；不新增结论层/答案层/覆盖矩阵/守卫计数。`run.py` 读入、pdftotext 路径、契约预填、case_id、退出码 0、gains_failed 兜底保留；gains.py 调用位置与字段名保留。frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。不写预计得分、不写增益对照分数。

<!-- platform-verbatim attempt=145522 -->
评语（原文）：scoringDetails.summary = "Received and graded in full. Solid — refine for a more complete and rigorous solution."
resultsJson：harbor_errors 0 / harbor_reward 0.64666667 / harbor_score 64.666667 / harbor_status scored / score_percent 64.666667 / scored_by playground-worker/harbor-lbg / trace_score null
scorecard：harbor_replay_executed 1 / harbor_reward 0.64666667 / harbor_score 64.666667 / trace_score null
execLog：null；changelog：null；scoringDetails：gradable true / playground_score 64.666667 / source harbor_worker / total_score 64.666667 / trace_factor 1
<!-- /platform-verbatim attempt=145522 -->
