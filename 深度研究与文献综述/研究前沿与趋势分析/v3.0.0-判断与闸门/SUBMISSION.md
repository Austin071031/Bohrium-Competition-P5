# SUBMISSION — 研究前沿与趋势分析（方向三：Agent 判断 + 逐字闸门 + 独立复算）

- 赛道：深度研究与文献综述
- 题目：研究前沿与趋势分析（挑战 ID `challenge-073af7d3`）
- 提交版本：`v3.0.0-判断与闸门`
- 父版本：`v1.0.0-四类产物`（attempt `161952`，60.3333 分；本题最高终分）
- 上一版 `v2.0.0-语料身份溯源`（attempt `163385`）为平台侧 `evaluation_error`（JudgeUnavailable），未形成分数，不进归因表
- Skill 名：`trend-frontier-dossier`

## 一、和第一次提交的错位（为什么是"完全不同"）

| | v1.0.0（60.3333） | v3.0.0（本版） |
| --- | --- | --- |
| 重心 | **离线抽取引擎**：脚本自己靠硬编码线索词表从 PDF 里"抽"出四类产物 | **Agent 做语义判断 + 脚本做硬校验**：脚本只干可验证的事（取证、计数、闸门），主题/漂移/代表作/空白/冲突由 Agent 读摘要后写，逐条过引文闸门 |
| 判断来源 | 关键词表（领域相关，换一个领域就基本失效） | 调用方 Agent 的阅读判断（领域无关；脚本里没有任何主题词表参与最终产物） |
| 统计来源 | 脚本统计，**不校验**文字结论是否与证据一致 | 统计由脚本**独立复算**，Agent 标注里的数字一概不信任 |
| 失败时 | 引文不成立则丢弃，产出一个"看起来完整"的自动结果 | 拒收即**显式记录**到 `uncertainty.rejected_claims`，并说明 `partial_supports` 仍支持什么 |
| 两种运行模式 | 无 | `agent_annotations`（正常路径）与 `auto_fallback`（无 Agent 标注时的诚实降级，明写限制） |

两份 bundle 相互独立、**零共享文件**（模块名 `tcommon / tdossier / tenumerate` 与 v1/v2 完全不同，目录也无重叠）。

## 二、好任务

题面（`challenge-073af7d3`）真正难的不是"把 PDF 里的年份数出来"，而是三件相互拉扯的事：

1. **每一条趋势/主题/代表作/空白都要能回到逐字引文与页码**，不能改写、不能凭印象概括；
2. **统计必须能被独立复算**，年份还分见刊年 / arXiv 首发年 / 元数据年三种口径，峰值随口径变化时不能只报一个；
3. **语义判断必须真的来自阅读材料**，而不是关键词表——关键词表会在下一个领域（换一批论文）上系统性失灵。

现成 Agent 的典型失败恰好卡在这三处：要么纯脚本抽取（能跑但语义浅、换领域就崩），要么让模型自由写综述（读起来漂亮，但引文常是改写的、页码常错、数字常与材料对不上）。本版把这两半拆开：**判断交给 Agent，真伪交给闸门，数字交给复算**。

## 三、好作品

一条流程，两个模式，零模型调用、不联网：

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }

python3 "$SKILL/scripts/run.py" --prep   # 1) 解析来源 + 逐页取文 + 写紧凑 digest (~9k tokens/9 篇)
#    Agent 读 /app/work/digest.json，写 /app/work/annotations.json（每条带逐字引文+来源+页码）
python3 "$SKILL/scripts/run.py"          # 2) 过闸门 + 独立复算 + 写 /app/output/result.json
```

**输入**：`/input/case.json`（字段名不固定，支持别名/camelCase/列表契约）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON；PDF 无预抽取文本层，实际读取 PDF）。
**输出**：`/app/output/result.json`（`output_contract` 每个键 + `case_id`，缺项显式 `null` 不省略）、`dossier.md`、`evidence_matrix.csv`。

**Agent 写什么（`work/annotations.json`）**：`themes[]`、`term_drift[]`、`representative_works[]`、`research_gaps[]`、`conflicts[]`、`synthesis[]`，每个证据对象是 `{"source","page","quote"}`。

**闸门与复算（脚本的硬部分）**

| 能力 | 实现 | 落点字段 |
| --- | --- | --- |
| 引文逐字校验 | NFKC/连字/断行连字符归一后做子串匹配，长度 ≥ 8；必须命中声称的页 | `evidence_matrix[].verbatim_ok` |
| 页码修复 | 引文不在声称页、但在同来源唯一另一页命中 → 接受并记录 `repaired: true` | `evidence_matrix[].repaired` |
| 拒收显式化 | 改写/不在来源/多页歧义/未知来源/空白缺范围 → 全部写入 rejected | `uncertainty.rejected_claims[].reason` |
| 年份三口径 + 页码 | 见刊页眉（短行、年份须邻近日历词、排除 arXiv 戳记行）→ 元数据年 → arXiv 首发 `YYMM`（首页） | `sources[].year_keys[]`、`time_trend.source_years[]` |
| 峰值随口径翻转 | 所有口径并排算峰值；不一致则 `basis_changes_conclusion=true` 并追加冲突注记 | `time_trend.counts_by_basis` / `peaks_by_basis` |
| 转折点判据 | `|delta| >= 2 且后一年 >= 2` 判为转折点，否则单年波动；规则随行写出 | `time_trend.changes[]` |
| 统计独立复算 | 计数/峰值/主题年份/阶段覆盖全部由来源年键或已接受证据复算，**不读**标注里的数字 | `time_trend.counts`、`theme_evolution.terms_per_year`、`stage_coverage` |
| 术语漂移 | 需两个逐字义项；同一来源内同名异义单独标 `together_in_same_source` | `theme_evolution.term_drift[]` |
| 代表作选择 | 方法首创优先（材料无被引数字，明写 `selection_rule`，不按被引排序） | `representative_works.stages[]` + `coverage_ratio` |
| 空白准入 | 必须同时有逐字未解陈述 + `retrieval_range` + `exclusion`；缺一拒收 | `research_gaps.quoted_gaps[]` |
| 冲突裁决 | 两个逐字对立面 + `strength` + `scope`；年份口径冲突也进 conflicts | `conflicts[]`、`uncertainty.conflicts` |
| 诚实降级 | 材料缺失 / 不可判 / 运行失败三分离；空语料、坏 `case.json`、无文本层、无标注分别落位 | `run_status.status_breakdown`、`limits`、`partial_supports` |
| 字段透传 | 证据行带 `comparison_fields`（year/theme/stage/metric/reported_value）与 `inclusion_reason` | `evidence_matrix[]` |

**适用与限制**：只处理本机材料；不联网。语义质量取决于调用方 Agent 的标注质量——但被拒收的标注不会被伪装成通过，限制会写在 `run_status.limits`。`auto_fallback` 只报逐字能证明的东西（年份、来源自述、候选主题/空白），不编造术语漂移与综合结论。依赖：核心仅标准库；PDF 取文阶梯 `pdftotext`（默认阅读顺序，避免 `-layout` 把双栏拼行）→ `pdftotext -layout` → 可选 `pypdf` → 记为不可读。

## 四、好效果

### 1) 自查与示例（本地真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 scripts/selfcheck.py` | **SELFCHECK PASS 38/38**，退出码 **0** |
| 合成示例（`examples/synthetic/`，标明合成） | `python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o` | 退出码 **0**；`sources=3`、`evidence=16`、`rejected=0`、`themes=3`、`term_drift=1`、`representative=3`、`gaps=2`、`conflicts=1`、`synthesis=1`；`basis_changes_conclusion=true`（见刊峰值 2022 vs 其他口径 2021） |
| 真实 9 篇压测 · auto 回退（本机，示例） | `python3 scripts/run.py --input <本地 9 篇> …` | 退出码 **0**，约 6 秒；`sources=9`、`evidence=69`、`themes=12`（语料自导候选，非固定词表）、`reps=9`、`gaps=6`、`conflicts=0`、`synthesis=1`、`mode=auto_fallback` |
| 真实 9 篇压测 · Agent 标注路径（本机，示例） | 手写真实引文标注后重跑 | 退出码 **0**；`evidence=20`、`rejected=0`、`themes=4`、`drift=1`、`reps=5`（覆盖 2020–2023 全部年份）、`gaps=1`、`conflicts=1`、`synthesis=1` |

**失败夹具 → 修复**（selfcheck 中已固化为断言，退出码 0）：
- 改写引文 `"patching is the only way forward"` → 被拒收（`quote_not_verbatim`），主题名不进产物；逐字原句被接受（`verbatim_theme_kept`）。
- 页码写错成第 9 页 → 同来源唯一命中第 1 页，接受并 `repaired=true`。
- arXiv 戳记行 `arXiv:2012.07436v3 ... 28 Mar 2021` → 修复前误判见刊年 2012；修复后见刊年 `None`，arXiv 首发年正确为 2020。
- 摘要里引用他人会议的行 → 不再被误判为见刊年（长句/年份不邻近日历词则跳过）。
- 双栏 PDF 用 `-layout` 串栏 → 改默认阅读顺序后引文不再跨栏。
- 空白缺 `retrieval_range`/`exclusion` → 拒收；`drift` 缺第二个义项 → 拒收；冲突缺一侧 → 拒收。
- 空语料 / 坏 `case.json` / 不可读 PDF → 均退出码 0 并落 `partial` 与对应 `status_breakdown`。
- 同输入两次运行 `result.json` 逐字节一致（`deterministic_result`）。

**守成夹具**：合成示例上 `rejected=[]`、`source` 数=3、年份计数 `{2021:1,2022:1,2023:1}` 在改动前后保持不变（`test_synthetic_example_e2e`）；`selfcheck` 内 `years_resolved` 守成见刊 2023 / arXiv 2021 的解析结果。

**说明**：`auto_fallback` 的主题候选改为从当前语料标题/摘要词频导出、并逐条锚定到逐字句（无固定主题词表）；找不到可引用句时不报主题。题面写明白板/对照由平台生成、文字自述不能替代实际运行证据；上表是本地记录，不作为包内证明。包内只有本 Skill 与合成示例。

### 2) 仍未纳入本版（如实记录）

- 平台三个固定案例与对照臂产物：拿不到，未拉取；包内没有预制答案。
- 术语漂移 / 语义综合的自动质量：无 Agent 标注时 `auto_fallback` 明确不产出它们，不冒充通过。
- 真实引用计数排序：材料无被引数字段，代表作按方法优先规则，并在产物里声明。

## 五、版本与提交记录

| Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- |
| `161952` | 已出分 | 60.3333 | v1.0.0 四类产物（离线抽取引擎） |
| `163385` | evaluation_error（JudgeUnavailable） | 未出分 | v2.0.0 语料身份溯源 |
| `166461` | 已出分（scored / final） | **59.3333** | v3.0.0 判断与闸门：Agent 语义标注 + 逐字/页码闸门 + 独立复算 + 拒收显式化 |

- 提交包：`bundle_sha256=1e1c1f7ab2c7b0915e8d145d90bc7a7e30aa3fe286cca2ed64ecbd59462c9f84`，`bundle_bytes=243752`；提交时间 2026-12-16 17:52（北京时间）

### 166461 查询与出分记录（北京时间 2026-12-17 15:16）

```bash
playground status --attempt-id 166461 --json
```

平台字段：`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final`、`score=59.3333`、`scoringDetails.total_score=59.333333`、`outcome=partial`、`parentAttemptId=null`。提交时间 2026-12-16 17:59:27（`createdAt=2026-12-16T09:59:27+00:00`），出分时间 2026-12-17 09:04:09（`updatedAt=2026-12-17T01:04:09+00:00`）。

<!-- platform-verbatim attempt=166461 -->
```
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
resultsJson: harbor_errors=0, harbor_reward=0.59333333, harbor_score=59.333333, harbor_status=scored, scored_by=playground-worker/harbor-lbg
scorecard: harbor_replay_executed=1, harbor_reward=0.59333333, harbor_score=59.333333
scoringState: scoreIsFinal=true, state=final, scoreMax=100, actionNeeded=false, overrideInEffect=false
status=scored, outcome=partial, execStatus=completed, countsTowardQuota=false, authorId=a0516
createdAt=2026-12-16T09:59:27+00:00, updatedAt=2026-12-17T01:04:09+00:00
execLog: 无「未进入沙箱评测」「不扣次数」「unsupported Skill resource」「未收到提交包」「已被后续提交取代」任一记录；本题无 github_reason。
```
