# 统计分析与结果解读

- 赛道：科研数据分析
- 挑战 ID：`challenge-c0e1e220`
- 题目链接：https://play.bohrium.com/challenge/challenge-c0e1e220

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-初版 | 科研数据分析/统计分析与结果解读/v1.0.0-初版 | 139097 | 已出分 | 59 | 五段式确定性统计管线：描述统计+假设检验+效应量+置信区间+结果解读 |
| v1.1.0-增益补齐 | 科研数据分析/统计分析与结果解读/v1.1.0-增益补齐 | 140123 | 已出分 | 65 | 整数分组识别+预测目标识别+契约字段填值+结构化结论 |
| v1.2.0-使用与创新 | 科研数据分析/统计分析与结果解读/v1.2.0-使用与创新 | 140739 | 已出分 | 57.33 | 列级单位绑定+多重回归主结果+家族 Holm 与图选择+SQLite 按行数选表 |
| v1.3.0-分组描述 | 科研数据分析/统计分析与结果解读/v1.3.0-分组描述 | 141333 | 已出分 | 57.67 | 分组描述统计 descriptive_by_group（父本 v1.1.0，v1.2.0 四件不并入） |
| v1.4.0-解释增益 | 科研数据分析/统计分析与结果解读/v1.4.0-解释增益 | 149751 | 已提交·queued | 待出分 | 冻结计算层；SKILL.md 加 Final answer protocol；新增 decision_matrix/interpretation_playbook；examples 补期望输出与复算清单；README/CHANGELOG 补失败模式表与题面输出映射（父本 v1.1.0＝65） |

## 总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 139097 | v1.0.0-初版 | 已出分 | 59 |
| 140123 | v1.1.0-增益补齐 | 已出分 | 65 |
| 140739 | v1.2.0-使用与创新 | 已出分 | 57.33 |
| 141333 | v1.3.0-分组描述 | 已出分 | 57.67 |
| 149751 | v1.4.0-解释增益 | 已提交·queued | 待出分 |

## 榜单

- 已出分次数（含 0 分）：4
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：1（attempt 149751，v1.4.0-解释增益，已提交·queued）
- 最高终分：65（attempt 140123，v1.1.0-增益补齐）
- 榜单分：65.0
- rank：21
- 上一名：rank 20（wo，66.67，attempts 1），差距 1.67
- 下一名：rank 22（PPG，64.67，attempts 10），差距 0.33
- 榜单分与仓库最高分一致（65.0 = 65）；榜上本账号已出分 attempts 4，另有 1 份已提交待出分（149751）
- 查询时间：2026-12-07 12:06（北京时间）
- 查询命令：`playground status --attempt-id <ID> --json`；`playground attempt list --challenge-id challenge-c0e1e220 --limit 100 --json`；`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-c0e1e220`
- GitHub 附加分：状态未出现 `github_reason: not_found`；仓库保持私有，未领这 5 分（领取 GitHub 附加分=否）。

## v1.4.0-解释增益（attempt 149751）

- 父本 v1.1.0-增益补齐（140123，65）；v1.2.0 四件与 v1.3.0 的 `descriptive_by_group` 均未并入。
- `scripts/reproduce.py` 与 `scripts/stat_engine.py` 与 v1.1.0 逐字节相同（`diff` 为空）。
- 只改文档与 Agent 协议层：SKILL.md Final answer protocol、decision_matrix、interpretation_playbook、examples 期望输出与复算清单、README 失败模式表与题面输出映射、CHANGELOG。
- 提交包：`build/final.zip`，bundle_sha256 `775999bee62c27ae84e494dd81ef78b83f7f8509ecff6e2df90699d48ce47983`，14 个技能文件；`--model deepseek-v4.1-flash-1017 --harness dsh`。
- 提交命令：`playground submit --challenge-id challenge-c0e1e220 --bundle build/final.zip --raw-messages build/native_trace.jsonl`
- 提交时间：2026-12-07 15:11（北京时间）；额度 limit=5 used=5 refused=false。
