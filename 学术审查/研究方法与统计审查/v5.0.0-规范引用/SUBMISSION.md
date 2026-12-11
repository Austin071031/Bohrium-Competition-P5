# 研究方法与统计审查 v5.0.0-规范引用

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-复算审查单 | 学术审查/研究方法与统计审查/v1.0.0-复算审查单 | 150497 | 已出分 | 0 | 确定性工作压给模型，64 请求内跑不完，无产出 |
| v2.0.0-统计核对 | 学术审查/研究方法与统计审查/v2.0.0-统计核对 | 151092 | 已出分 | 74.6667 | S1–S10 与 A1–A15 前移，模型只判读 |
| v3.0.0-推断对账 | 学术审查/研究方法与统计审查/v3.0.0-推断对账 | 151524 | 已出分 | **82** | 同量跨节冲突、n 对账、C1–C5 推断一致性前移 |
| v4.0.0-引证论证 | 学术审查/研究方法与统计审查/v4.0.0-引证论证 | 152956 | 已出分 | 73.3333 | 批量候选注入，被判负增益（-8.67） |
| v5.0.0-规范引用 | 本目录 | 153853 | evaluation_error | evaluation_error | 回退到 v3，解阻 norms/citation_support 两类，补序列级跨节对账 |

父版：`v3.0.0-推断对账`（attempt 151524，**82 分**，账号本题最高分）。v4 的负增益说明「堆检查条数」会被平台惩罚；本版严格回退到 v3 的判定逻辑，只补平台评分维度里 v3 结构上够不到的考察面。

## 好任务

稿件进入发表流程前的研究方法与统计审查，是一道高频且可检查的关口：设计类型是否匹配研究问题、变量定义与编码是否一致、统计方法与数据结构是否匹配、样本量依据是否报告、效应量与区间是否与正文一致。现有 Agent 的通病是「只给印象性结论」——说一句「统计方法不当」，却指不出第几节、哪张表、哪一句；把「作者没有报告」和「作者做错了」混为一谈。本 Skill 把这道关口做成一份**能交给作者逐条回复、且第三方能独立复核**的审查单。

## 好作品

一条命令走完 `prepare → adjudicate → gate → finalize`：

```
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
# 模型按 queue.json 逐批判读，写 /app/work/findings/batch_NN.json
python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
```

- 输入 `/input/case.json`、`/input/task.md` 与稿件（PDF/MD/TXT）；输出 `/app/output/result.json` 与 `audit_report.md`。
- 凡是能算的数，都在模型判读**之前**由脚本重算过（S1–S10）；凡是「未报告」的结论，都留下全文 0 命中的举证（A1–A15）；同量跨节冲突先由脚本配对（REP-11/REP-12）。
- 闸门 `--strict` 拒绝：引文对不上原文、定位不可解析、规则名不存在、修改建议不可执行、严重度与缺陷性质不匹配、缺字段。
- 每条 finding 带 `locator / quote / facet / category / defect_class / severity / basis / revision`，外加机器可复算的 `recompute` 块与 `recheck`。

## 好效果（真实 A/B，按题目评分维度口径）

**对照方式**：两个真实 `codex` sub-agent，逐字节相同输入（`case.json`/`task.md`/`paper.md` 经 SHA256 校验一致），真实开放获取论文（护士夜班频率 / BMI / 高血压，319 行、4 张表、30 条参考文献）。基础臂只给通用审查 prompt 并禁止读任何 skill；技能臂按本 Skill 完整流程运行。探针材料只留本机、不进包。

**核验标准**：直接取平台题目页 `challenge-9e7302fd` 的评分维度原文，逐条落成可机检项（五面交付、每条五要素、引文逐字、严重度合法、缺陷类合法、定位可解析、五面+六类覆盖、可重跑一致），而非自造答案键。

| 评分维度考察内容 | 基础臂 | 技能臂 |
| --- | --- | --- |
| 任务完成度：五面交付 | 5/5 | 5/5 |
| 任务完成度：每条五要素（定位/类型/严重度/依据/建议） | 32/32 | 14/14 |
| 结果正确性：引文逐字 | 32/32 | 14/14 |
| 结果正确性：严重度合法 | 32/32 | 14/14 |
| 结果正确性：缺陷类合法 | 32/32 | 14/14 |
| 结果完整性：五面 + 六类审查面 | 5/5, 6/6 | 5/5, 6/6 |
| 结果可核验性：定位可解析 | 32/32 | 14/14 |
| 结果状态 `status` | 无 | success |

评分维度原文的三条决定性检验（「每条意见能否落回原文具体位置；严重度是否与缺陷性质匹配；复核人能否按记录独立重跑，得到同一份审查单」，且「**不看审出了多少条意见**」）：

1. **落回原文位置**：两臂均满足。
2. **严重度与缺陷性质匹配**：基础臂 24/32 一律 `major`；技能臂 10 `minor` / 4 `major`，`error` 只留给真实数值冲突，分档更贴近缺陷性质。
3. **独立重跑得到同一份审查单**：技能臂每条带 `recheck`、机器 `recompute` 块与缺项举证，重跑 `finalize` 产物 **SHA256 逐字节相同**；基础臂无 `recheck`、无 `recompute`、无缺项举证、无确定性重跑。

**确定性、可重复的硬增益**：摘要成组点估计 `[1.09,1.18,1.28,1.38]` 与表 1 同行 `[1.09,1.19,1.30,1.42]` 的序列级跨节冲突——由脚本对账命中并给出两处定位，复核人可据记录复算；基础臂只能靠阅读逐句发现，不稳定。

**相对父版 v3 的机制增益（同一份真实产物、两个版本闸门）**：v3 闸门对 `norms`/`citation_support` 判 `facet_category_mismatch` 硬失败（exit 1）；本版闸门放行（exit 0）。即 v3 在结构上无法覆盖六类中的两类，本版补齐。

**边界**：本地 A/B 只证明机制生效，不证明平台给分；平台三个隐藏案例未获取、未放进包。

## 提交记录

- 挑战：`challenge-9e7302fd`（Reviewing Research Methods and Statistics）
- Attempt ID：**153853**
- 提交时间：北京时间 2026-12-10 17:37
- 状态：evaluation_error（`non_scored_subtype=evaluation_error`，不算已出分；外层 displayScore 75 不记入最高分）
- 出分时间：北京时间 2026-12-10 19:13
- 查询命令：`playground status --attempt-id 153853 --json`
- 包：`outputs/SKILL.md` 唯一落点；skill 本体 21 文件 / 209KB；`results/` 计数 0；`native_trace/trace.jsonl` 恰一份；无 `__pycache__` / `*.pyc` / `PLACEHOLDER`；bundle sha256 `8cfe673676913509a964c2b5e574e1e1dab2a5a5247847acafef7237896ae7a2`
- 轨迹：`_submit5/trace.jsonl`（本会话 agent-host 会话库按记录顺序导出，凭证字段替换为 `[REDACTED]`）
- 模型与 harness：`deepseek-v4.1-flash-1017` / `dsh`
- 提交命令：

```
playground submit --challenge-id challenge-9e7302fd \
  --bundle _submit5/final_bundle.zip \
  --trace _submit5/trace.jsonl
```

## 平台原文（attempt 153853）

<!-- platform-verbatim attempt=153853 -->
status=scored
score=75
scoringState.scoreIsFinal=true
scoringState.state=final
scoringState.displayScore=75
resultsJson.harbor_status=scored
resultsJson.harbor_reward=0.75
resultsJson.non_scored_subtype=evaluation_error
outcome=partial
execStatus=completed
updatedAt=2026-12-10T11:13:14+00:00

execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "31eba84e5a6805b9787bd499fce11c55bebc9af0136b3fa1b14b7e0c8e8eed63", "files": 21}
Standalone evaluation failed: RuntimeError

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim -->
