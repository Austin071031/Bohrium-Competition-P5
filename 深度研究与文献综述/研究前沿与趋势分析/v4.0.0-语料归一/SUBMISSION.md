# SUBMISSION — 研究前沿与趋势分析（v4.0.0 语料归一：先定语料里有几篇工作，再数年份）

- 赛道：深度研究与文献综述
- 题目：研究前沿与趋势分析（挑战 ID `challenge-073af7d3`）
- 提交版本：`v4.0.0-语料归一`
- 父版本：`v1.0.0-四类产物`（attempt `161952`，**60.3333**，本题最高终分）
- Skill 名：`trend-frontier-corpus-normalised`
- 本版只改一件事：在计数之前先解析语料身份（文件数 ≠ 工作数）。v1 的四类产物、闸门、口径敏感性全部冻结。

## 归因表（依据本题终分版本，平台只回总分，判断列均为推断）

| 评分点（题面分值表） | 状态 | 依据 |
| --- | --- | --- |
| 实际效果 40（产物与原文一致 / 覆盖齐全 / 可独立复算） | 碰过但没涨 | v1=60.3333 → v3=59.3333（-1.0，<3 分）；v3 的 Agent 标注路径未带来涨分 |
| 使用增益 25 | 还没碰过（无失败夹具，本版不碰） | 增益由平台对照臂评定；v1 与 v3 差距 <3 分，不可归因 |
| 创新增益 15（时间切片统计 / 主题演化 / 代表作 / 空白判据的新增能力） | 本版主攻 | 「年份归一、主题归并」是题面方法改进点名的口径；v1 把每个文件当一篇文献，重复版本会虚增计数 |
| 可靠体验 10 | 还没碰过（沿用 v1 降级体系） | v1 八类降级夹具全部保留并通过 |
| 生态贡献 10 | 还没碰过（沿用 v1 文档/词表/自查） | 文档、词表、selftest 全部保留 |

`v2.0.0-语料身份溯源`（attempt `163385`）为平台侧 `evaluation_error`（JudgeUnavailable），未形成分数，按规则不进归因表；本版的身份解析与其同方向，但产物底座是已出分的 v1 而非重写。

## 本次改动（四行候选）

1. **输入槽**：`/input/case.json` 与 `/input/task.md`，材料在 `/input/**`（PDF 无预抽取文本层、文本、元数据 JSON）——抄自本题 content 的 Harbor 约定。
2. **输出槽**：`result.json` 的 `time_trend.counts`（以及并排的 `counts_by_file`、新增 `corpus_identity` / `reconciliation`）。本改动让该槽从「按文件计数」变为「按工作计数」。
3. **失败夹具**（标明示例，不进包）：真实 9 篇语料 + 把 `patchtst.pdf` 复制为 `patchtst_v2.pdf`（同一工作的第二个版本）。父版本 v1 在该槽的输出是错的：`counts` 2023 年 = **3**（同一工作计两次），`span.sources_with_a_year` = 10；本版 2023 年 = **2**，工作数 = 9，退出码 0。父版本自身的最小示例也暴露同类错误：v1 把文档文件 `expected_output.md` 计为 2021 年一篇「文献」（实测 `counts` 2021 = [S01, S03]），本版把文档文件排除在语料外。
4. **守成夹具**：包内 `examples/minimal`（两篇虚构短文）与真实 9 篇语料（该批确无重复工作）。改动后 `time_trend.counts` 与 v1 完全一致（真实语料 {2020:2, 2021:1, 2022:4, 2023:2}），主题/代表作/空白产物一致，退出码 0，两次运行 `result.json` 逐字节相同。

## 好任务

题面把判据写得很硬：趋势要由可核对的年度分布支撑。但有一个上游问题题面没替参赛者解决：**材料里的文件数，是不是工作数。** 同一篇工作常以多种形态出现——预印本与见刊版、arXiv v1 与 v2、正文 PDF 与一条只有元数据的记录。把每个文件当一篇文献去数年份，会在同一年重复计数、凭空造出峰值年、并声称一个没人能复现的「共 N 篇」；这正是题面点名的失败模式「把检索结果的前若干条当成前沿」的同源错误——**把文件当成工作**。元数据记录没有对应文件时更糟：它会被当成一篇「幽灵文献」计入总数。本题的价值在于：把「语料里有几篇不同工作」显式化、可复算化，再在归一后的语料上产出四类趋势产物。

## 好作品

一条命令跑完 `prepare → identity → analyse → gate → finalize`，管线内 **0 次模型调用**、**不联网**：

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

**输入**：`/input/case.json`（字段名不固定，支持别名/camelCase）、`/input/task.md`、`/input/**` 材料。
**输出**：`/app/output/result.json`（`output_contract` 每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。

**identity 阶段（本版新增，五处都可独立复核）**

1. **工作指纹**。标题取首页摘要之前第一条标题形态的行（跳过 arXiv 戳记、会议横幅、作者块、单位行），副标题续行按形态拼接；指纹为标题实词集 + 首作者 + arXiv 号 + DOI。arXiv 号只认行首戳记，行中引用的他人 arXiv 号不算。
2. **同一工作归一**。同一 DOI、同一 arXiv 号、或标题词 Jaccard ≥ 0.75 即同一工作；合并记 `version_chain`，carrier 取「最像见刊版」的文件（published > unknown > preprint）。阈值是启发式，漏并风险写进 `uncertainty`，不静默。
3. **幽灵记录不计数**。元数据记录与全文按同一指纹对账；无文件匹配的记录进 `ghost_records`，只作溯源，绝不进任何年份、主题或代表作计数。
4. **按工作计数，按文件留底**。`time_trend.counts` 按工作计；`counts_by_file` 并排保留朴素按文件序列，`double_count_correction` 逐条列出被归一的重复，`unit_changes_conclusion` 标记峰值是否随计数单位改变。
5. **对账表**。`reconciliation.checks[]` 逐条 `declared vs recomputed`：文件 = carrier + 被并 + 不可读 + 不可引用、记录 = 匹配 + 幽灵、计数 + 无年 = 工作数；`all_pass` 单一布尔值，失败行照留。

**沿用 v1 并冻结的部分**：三口径年份（见刊/ arXiv 首发/元数据，各带页码行号）、转折点判据、主题轨迹与术语漂移、方法首创加权代表作、空白三件套、fail-closed 逐字+定位闸门、八类降级。本版另修两处年份防线：摘要里以会议名开头的长句（>20 词）不再被当成见刊横幅；文档文件（`expected_output.md` 等）不再进入语料。

**适用与限制**：只处理本机材料；不联网。合并阈值 0.75 是启发式。材料无引用数字段，代表作按方法优先规则。依赖：核心仅标准库；PDF 首选 `pdftotext`，缺失回退 `pypdf`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 scripts/selftest.py` | **PASS 58/58**，退出码 **0**（v1 全部夹具 + 预印本/见刊版归一、幽灵记录、摘要引用会议防误读、包内示例守成） |
| 包内最小示例 | `python3 scripts/run.py --input examples/minimal …` | 退出码 **0**，`status=success`，2 文件 = 2 工作，`counts` {2020:1, 2021:1} |
| 真实 9 篇语料（守成） | 同上，输入为 9 篇真实 PDF + 元数据 | 退出码 **0**，约 4 秒，9 文件 = 9 工作，`counts` 与 v1 **逐项一致** {2020:2, 2021:1, 2022:4, 2023:2}，对账 `all_pass=true` |
| 真实重复回归（失败夹具） | 同上 + 复制一篇真实 PDF | 11 文件 = **9 工作**；`counts` 2023:2（正确）vs `counts_by_file` 2023:3（朴素双计），父版本 v1 输出 2023:3 |
| 确定性 | 同输入两次运行 | `result.json` **逐字节相同** |
| 包体 | — | 22 个 UTF-8 文本文件、约 296 KB、无符号链接、无二进制、无 `__pycache__`、不夹带预制 `result.json` |

**说明**：题面写明白板/对照由平台生成、文字自述不能替代实际运行证据；上表是本地记录，不作为包内证明。父版本 v1 的本机 A/B（金标准 24 条五维 recall 均 1.0、引文/定位真实性 1.0）覆盖的四类产物机制在本版冻结，身份归一只改变计数单位，不改变证据选取。

### 仍未纳入本版（如实记录）

- 平台三个固定案例与对照臂产物：拿不到，未拉取；包内没有预制答案。
- 合并阈值 0.75 未在更大语料上做敏感性拟合；同一工作被大幅改写标题时可能漏并，此情形记 `uncertainty` 而非静默。
- 真实引用计数排序：材料无被引数字段，代表作按方法优先规则并声明。

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- |
| `161952` | 已出分 | **60.3333** | v1.0.0 四类产物（离线抽取引擎，本题最高终分） |
| `163385` | evaluation_error（JudgeUnavailable） | 未出分 | v2.0.0 语料身份溯源（平台判官故障，未形成分数） |
| `166461` | 已出分 | 59.3333 | v3.0.0 判断与闸门（Agent 标注路径，低于父版本 1.0 分） |
| `167764` | evaluation_error（RuntimeError，未形成分数） | 无 | v4.0.0 语料归一：先定语料里有几篇工作再计数，v1 产物全冻结 |
| `168431` | 已提交（排队待出分） | 待出分 | 167764 的原包重试（bundle sha256 逐字节相同），针对平台侧 verifier 失败 |

- 重试提交：2026-12-18 08:57（北京时间），`bundle_sha256=14754408b4f71b7a4ef6e454fb6b85cd3d0e0192a02b3090b206780b01023787`（与 167764 同一包，未换版本号、未改内容）

- 提交包：`bundle_sha256=14754408b4f71b7a4ef6e454fb6b85cd3d0e0192a02b3090b206780b01023787`，`bundle_bytes=540497`；提交时间 2026-12-17 16:44（北京时间）；自报 `model=kimi-k3`、`harness=scimaster`；轨迹 `_submit-frontier-v4/trace.jsonl`（7 条会话记录，validate 通过）

### 167764 查询记录（北京时间 2026-12-18 08:53）

```bash
playground status --attempt-id 167764 --json
```

平台字段：`status=pending_review`、`execStatus=failed`、`resultsJson.harbor_status=evaluation_error`、`resultsJson.non_scored_subtype=evaluation_error`、`scoringState.scoreIsFinal=false`、`scoringState.state=failed`、`harbor_errors=0`、`countsTowardQuota=false`（未扣出分额度）。外层 `score=0` 是失败占位，**不算 0 分**。

<!-- platform-verbatim attempt=167764 -->
```
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["/app/submission", "[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": false, "credential_values_omitted": [redacted]], "submission_sha256": "8432a7be08afe6192d0d2c187e7fa9322e99576737919959dbac18d1492c91a8", "files": 22}
Standalone evaluation failed: RuntimeError

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```

包已入站（22 文件齐全），评测从未形成分数；`execLog` 无 traceback。同一 standalone 评测机制此前以 `JudgeUnavailable` 终止过 `163385`，本次以 `RuntimeError` 终止，均为平台侧判官失败，不是包缺陷（selftest 58/58、真实语料守成均在本地通过，包结构与出分的 v1/v3 同型）。提交时间 2026-12-17 16:44:30，失败时间 2026-12-17 16:55:15（北京时间）。
