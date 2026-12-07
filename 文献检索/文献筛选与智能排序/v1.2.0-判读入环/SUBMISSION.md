# v1.2.0-判读入环

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 父版本 | v1.1.0-判据分层（attempt 145751，终分 64.6667，`harbor_status=scored`，`scoreIsFinal=true`） |
| 祖父版本 | v1.0.0-探针（attempt 137548，60 分） |
| 方向 | 判读入环：读和引交给评测 Agent（LLM），算和验留给脚本；判读缺失逐条回退到 v1.1.0 关键词网格 |
| 本次改动的评分格 | 结果正确性（15）；质量增益（15）；顺带加固 结果可核验性 / 新增能力 / 方法改进 / 创新证据 / 可靠体验 |
| Attempt ID | 148316 |
| 状态 | 预检失败（未进入沙箱评测，不扣次数） |
| 得分 | —（未评测） |
| 查询命令 | `playground status --attempt-id 148316 --json` |

## 1. 为什么改这两格（依据产物，不是平台分项）

平台只回总分。`64.6667 − 60 = +14/3`，只能由小格拼出（5+5+4 或 5+3+3+3），
三个 15 分格（任务完成度、结果正确性、质量增益）没有一个完整抬档。逐条核对
v1.1.0 产物后的判断：增量来自**机制小格**（判据编号、引文、版本族、稳定性、
recheck），而判断质量没动——因为 v1.1.0 的所有"判断"都由关键词正则完成，真正
读 9 篇真实论文摘要的 DeepSeek Harness（64 次模型请求、900 秒预算）被 SKILL.md
告知"跑一条命令就行"，模型能力完全闲置。对照基线是 LLM 直读摘要的基础 Agent，
关键词匹配在语义判断上没有胜算，**质量增益 15 分不可能从关键词路径拿到**。

本版的全部赌注：让评测 Agent 做"读和引"（逐条三值状态 + 六槽画像 + 逐字引文），
脚本做"算和验"（引文闸门 fail-closed、确定性分层与打分、版本族、冲突裁定、
稳定性、复核队列、契约组装），判断质量向 LLM 直读看齐，再用结构化约束超过它。

## 2. 改动内容（§4 禁止清单已逐条遵守）

**新增**
- `scripts/judge_io.py`：判读输入包生成（`records.jsonl` / `judgments.template.jsonl` /
  `BATCHES.md`，每批 ≤8 条、按关键词初排、含完整标题摘要与输出契约）、判读加载、
  引文闸门、画像合并、覆盖审计。
- `scripts/match.py:hits_from_judgment`：把闸门后的判读映射成与关键词网格**同构**的
  `criteria_hits`，供下游无差别消费；标题陷阱分析抽成两条路径共用的
  `_title_traps_from_hits`。
- `scripts/run.py` 的 `prepare` / `finalize` 子命令；无子命令 = 两段连跑。
- `examples/judge/` 两份预写判读夹具（标 EXAMPLE，不调用模型）。

**只加不改的产物字段**
- `candidates[].judgment_source`（`model` / `script_fallback`）、`candidates[].evidence_flags`；
- `证据记录.judgment_coverage{records, model, script_fallback, quotes_checked, quotes_rejected}`；
- `summary.judgments_model / judgments_fallback / quotes_rejected / judge_records / judge_batches`；
- `contrast.b2_model`（同一输入上判读路径与关键词路径的判定差异计数）；
- `状态说明.judgment_fallbacks[]`（逐条回退原因）。

**逐字节未改动**：`tier.py`、`rank.py`、`dedup.py`、`conflict.py`、`stability.py`、
`recheck.py`、`profile.py`、`criteria.py`、`normalize.py`、`parse_input.py`、
`finalize.py`（已用 SHA-256 逐文件比对 v1.1.0）。判读只换判据状态的来源，分层、
打分、去重、稳定性、复核一行未改。唯一的下游接触点是 `run.py` 在每阶段开始时
把 `conflict.CONFLICT_SEQ` 归零，使"两段连跑"与"两次单独调用"的 `conflict_id`
编号一致（v1.1.0 单次调用天然从 C01 开始）。

## 3. 回退等价性检查结果（本次不做模型调用也必须是 v1.1.0 产物）

在**全部 9 个输入夹具**（8 个 `examples/traps/F*` + `examples/minimal`）上分别跑
v1.1.0 与 v1.2.0 的无参 `run.py`（= prepare + finalize，判读目录为空），把
v1.2.0 的新增字段与 `codebook_version` 剥离、把版本目录名归一后逐字段比对：

```
OK   F1-标题陷阱 (exit 0/0)      OK   F6-空候选集 (exit 0/0)
OK   F2-预印本正式版 (exit 0/0)  OK   F7-切分同分 (exit 0/0)
OK   F3-同一研究多篇报道 (exit 0/0) OK F8-损坏记录 (exit 0/0)
OK   F4-缺摘要 (exit 0/0)        OK   minimal (exit 0/0)
OK   F5-冲突意见 (exit 0/0)
=> EQUIVALENT（除预期新增字段外无差异）
```

差异只有三类且全部是预期新增：`judgment_source` / `evidence_flags` /
`judgment_coverage` / `contrast.b2_model` / `状态说明.judgment_fallbacks`
（新增字段）、`uncertainty` 与 `change_records` 的回退记录（追加条目）、
`codebook_version`（版本号）。候选集、`criteria_hits`、`tier` / `decision` /
`score` / `score_parts` / `rank` / `core_set` / `ranking_rules` / `counts` /
`duplicate_clusters` / `conflicts` / `stability_checks` / `quote_verification` /
`status` / `outcome` / `status_reason` 全部一致——**归因不明的差异数为 0**。

另外验证：未填写的 `judgments.template.jsonl` 存在时仍判为全回退
（`judgment_empty`），空行永远不会被当成"判读了但全 unknown"。

## 4. 夹具退出码（`python3 scripts/run.py`，Windows + Python 3.12，全部 0）

| 夹具 | 退出码 | 路径 | 断言要点 |
| --- | --- | --- | --- |
| F1 标题陷阱 | 0 | 回退 | `title_trap` 生效，标题陷阱不进 A_core，带摘要反证引文 |
| F2 预印本正式版 | 0 | 回退 | `preprint_published` 合并，canonical=正式版，unique_studies=1 |
| F3 同一研究多篇报道 | 0 | 回退 | `companion` 不合并、互链、unique_studies=records_total |
| F4 缺摘要 | 0 | 回退 | title-only 进 E_pending、进 missing_metadata、不进 core（k=2） |
| F5 冲突意见 | 0 | 回退 | 按证据裁定并写 `exclusion_rule` |
| F6 空候选集 | 0 | 回退 | `status=empty`、counts 全 0、不编造 |
| F7 切分同分 | 0 | 回退 | `cut_splits_tie=true`、`k_effective>k`、并列全部纳入 core |
| F8 损坏记录 | 0 | 回退 | `record_errors` 记录且其余记录照常筛选 |
| F9 幻觉引文 | 0 | 判读 | 改写引文被闸门拒 → `unknown`、`quotes_rejected=1`、其余判读保留 |
| F10 模型纠标题陷阱 | 0 | 判读 | 语义判读推翻标题误命中 → `keep`、不进 A_core、`b2_model` 记 1 次 pending→keep 翻转 |
| minimal（无参） | 0 | 回退 | prepare+finalize 连跑 |
| minimal（prepare / finalize） | 0 / 0 | 两阶段 | 两阶段分开调用等价 |
| `selftest.py` | 0 | — | **PASS 10/10**；每个夹具两跑字节一致 + `recheck.py` PASS + 回退标记断言 |

## 5. 包自检

| 项 | 值 |
| --- | --- |
| 文件数 | 54（v1.1.0 = 51；提示词预算 = v1.1.0 + 3） |
| 总大小 | 307 KB（上限 2 MB） |
| 最大单文件 | `scripts/run.py` 36.5 KB（上限 500 KB） |
| `__pycache__` / `*.pyc` | 0 |
| 二进制 / 图片 / PDF / zip | 0（仅 .md/.py/.json/.jsonl/.csv） |
| 符号链接 | 0 |
| 占位符 / 待办标记 | 0（按占位符关键词全文扫描，命中 0） |
| `GITHUB_URL.txt` | 无（本题不领 GitHub 附加分，仓库保持私有） |
| 预制判读 / 官方案例输出 | 无；`judgments.jsonl` 不在包内，包内只有生成器与标 EXAMPLE 的 F9/F10 夹具 |
| 全部 UTF-8 / JSON 可解析 / `.py` 可编译 | 是（`compile()` 校验，不生成 pyc） |
| `examples/**/case.json` 标 EXAMPLE | 是 |
| 干净副本跑 `selftest.py` | PASS 10/10，退出 0，不留 `.pyc` |
| 归档（zip 清单） | 54 项，118 KB |

> 说明：平台 Harbor 合约写"至多 50 个 UTF-8 文本文件"。v1.1.0 以 51 个文件提交并
> 被完整评分（attempt 145751：「Received and graded in full」），本次按提示词给定
> 的预算 v1.1.0 + 3 = 54 执行；未为压数字而删除任何父版本文件。

## 6. 提交身份核对

锚定身份（父版本 145751）：`deepseek-v4-flash-0731` / `dsh`。

本次构建会话的**真实**身份（来自本会话 DSH 原生会话文件
`session-d0d29927-.../session.v4.jsonl.zstd` 的 `model/selection` 事件与每条
`assistant/message` 的 `source`）：

```json
{"type": "model/selection", "data": {"provider": "bohrium", "model": "deepseek-v4.1-flash-1017"}}
```

因此本次提交按提示词第 11 节的"若构建会话真实身份不同，用真实值并在 SUBMISSION.md
记录差异，不伪造"处理：

| 项 | 值 |
| --- | --- |
| 提交命令声明 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| harness | `dsh`（与 145751 相同，未变） |
| model 与父版本差异 | 父版本 `deepseek-v4-flash-0731`；本次 `deepseek-v4.1-flash-1017`（本会话真实值，同一 `bohrium` provider） |
| 轨迹 | 本构建会话的**真实** conversation-record JSONL（从 DSH 原生会话文件导出：system/user/assistant/tool 逐条，含每条 assistant 的 `model=` 标注），`playground trace validate` 返回 `valid=true` |
| 轨迹脱敏 | 会话中出现过的 GitHub PAT 与 Playground token 已替换为 `[REDACTED_*]`（不含任何真实密钥），其余逐条保留，未编造步骤 |
| 提交命令 | `playground submit --challenge-id challenge-2dd1f64c --outputs 文献检索/文献筛选与智能排序/v1.2.0-判读入环 --trace <.tmpF1/trace-2dd1f64c-v120.jsonl> --model deepseek-v4.1-flash-1017 --harness dsh` |
| 提交响应核对 | `attempt_id=148316`、`status=submitted`、`modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`countsTowardQuota=false`、`bundle_sha256=a49de05f57d5a2222ebc9366ca7a66711d9b403da6d2d474fa231084c45908f0`；dry-run `declared_model`/`declared_harness` 来源均为 `declared` |
| 首次推送 commit | `2f9490d`（v1.2.0 全量入仓，54 文件） |

不使用预制答案，不使用官方案例输出，不改仓库可见性，不写 `GITHUB_URL.txt`。

## 7. 已知限制与未完成项

- 判读质量取决于评测 Agent 是否按 `SKILL.md` 的三步协议执行第 2 步；若未执行，
  产物即 v1.1.0 等价物（地板 64.67），此时 `状态说明.judgment_fallbacks` 会逐条
  说明回退，`judgment_source` 全部为 `script_fallback`，不冒充模型判读。
- 本机无法拿到官方案例材料，全部验证用自建夹具与 `examples/minimal`；判读路径的
  端到端流程（prepare → 写判读 → finalize）已用预写判读在本机跑通并通过 `recheck`
  与 `selftest`，但**真实模型判读只会在评测端发生**。
- 回退路径的等价性用"v1.1.0 与 v1.2.0 逐字段比对"证明，本机执行；包内 `selftest`
  断言的是回退标记与关键词内核一致性（不引用父版本目录）。
- 不联网、不引入第三方依赖、脚本零模型调用。
- 版本级未完成：无。

<!-- platform-verbatim attempt=148316 -->
评语（原文）：null（未进入评测，无评语）
execLog（原文）：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/ 文件总数 54 超过上限 50；results/ 文件总数 54 超过上限 50。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
<!-- /platform-verbatim attempt=148316 -->
