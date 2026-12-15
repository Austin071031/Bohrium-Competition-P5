# SUBMISSION — 系统性文献综述 Skill

- 赛道：深度研究与文献综述
- 题目：系统性文献综述（挑战 ID `challenge-51977f9b`）
- 提交版本：`v1.0.0-综述流程`
- 父版本：无（首版）
- 本次覆盖维度：全部五个维度（实际效果 40 / 使用增益 25 / 创新增益 15 / 可靠体验 10 / 生态贡献 10）
- 作品位置：本目录（提交包根）。入口 `SKILL.md`；运行入口 `scripts/run.py`；自查 `scripts/selftest.py`

## 好任务

系统性文献综述不是"一次检索加一段总结"，而是一条别人能沿着走一遍的流程：把研究问题拆成可检索的结构，写出检索式并说明数据库、字段、时间与语言限制；用事先定好的纳排标准逐条筛选，留下题录与全文两轮记录和每一条排除理由；对纳入研究做质量评价；再从证据表综合出结论，指出冲突与研究空白。

这道题暴露的是同一类病：检索式退化成一个关键词串，纳排标准在筛选途中被悄悄放宽，排除理由缺失或前后矛盾，质量评价只剩一句"质量较高"，综述论断找不到回链原文，任务中断后无法定位在哪一步出错。结果是文档看起来像综述，却进不了真实科研流程。

题面把判断标准写得很清楚：不看综述写了多少字、引了多少篇，而看三件事——**纳入与排除的每一篇是否都有可查的理由、每条论断能否回链到具体证据、换一个人拿同样输入能否复跑出基本一致的纳入集与结论**。题面同时写明"文字自述不能替代实际运行证据"，所以本 Skill 把每一步都落成 `result.json` 里可观察、可重算的字段。

## 好作品

一条命令跑完 `prepare → screen → adjudicate → gate → finalize`，把综述问题与本机材料做成结构化综述产物。管线内 **0 次模型调用**、**不联网**，真实 9 篇全文约 5 秒出产物。

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found; expected /skills/weekly-skill or /app/submission" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

**输入**：`/input/case.json`（字段名不固定，支持别名/camelCase/嵌套）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON）。
**输出**：`/app/output/result.json`（题面 `output_contract` 的每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。

**关键流程**

1. **prepare** — schema 无关读入；PDF 走「阅读顺序 → layout 表格 → pypdf」三路阶梯；切出带页/行定位的句子级片段；构建**综述协议**：概念块（人群/干预/结局/研究类型/限制）+ 三条检索式（宽检索 / 题名窄检索 / 摘要全文补充，各写数据库、字段、布尔、同义词、限制与意图）+ 条款化纳排（I1–I4 / E1–E3，含 `priority_order` 与 `conflict_handling`）；把综述问题恒拆成十个方面子问题。
2. **screen** — 两轮筛选（题录轮 + 全文轮），逐条给结论、条款、理由、判定人与依据定位；另跑独立第二筛选人复核并标分歧；输出 PRISMA 式计数。
3. **adjudicate** — 确定性判读铺底；Agent 可按模板写 `judgments/*.json` 补头条主张，单调合并、Agent 条目不被覆盖；每个来源另补一条**最强主张**候选与一条**对立面**候选，保证每篇研究都进入证据矩阵、且纯管线运行也能成立冲突矩阵。
4. **appraise** — `SLR-MQ` 五维量表（问题清晰 / 数据可溯源 / 方法可复现 / 结果完整 / 局限与偏倚）逐维判断（含依据定位）并给总体等级，说明该等级如何约束结论。
5. **gate** — fail-closed：引文须逐字存在于命名来源、须落在记录的页上；唯一可修复则修复留痕，否则拒绝并写明理由。
6. **finalize** — 契约透传，并写冲突（两侧逐字）、综合结论（逐条 `evidence_ids`）、`research_verdict`、研究空白（带依据）、`uncertainty`、`degradation_log`、`comparison_record`、`run_status.status_breakdown`。

**适用与限制**：只处理本机材料；不做联网检索、不做单篇逐句精读与翻译、不做写作润色、不重跑论文实验。材料缺失、无法判断、运行失败在 `run_status.status_breakdown` 里分三类陈述；任何情况都仍写出 `result.json`。依赖：核心管线仅标准库；PDF 首选外部 `pdftotext`（poppler-utils），缺失时回退可选 `pypdf`。

## 好效果

### 自查与复现（真实退出码）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 技能自查 | `python3 "$SKILL/scripts/selftest.py"` | **PASS 65/65**，退出码 **0**（正常 / 缺失输入 / 空输入 / 损坏 PDF / 离题材料 / metadata-only / 伪造引文 / 确定性复跑） |
| 真实 9 篇全文 | `python3 "$SKILL/scripts/run.py" --input … --work … --output …` | 退出码 **0**，约 5 秒，`status=success`，纳入 9 篇，证据 24 行，引文/定位真实性 1.0，六方面 6/6，冲突 2 组 |
| 脚本可编译 / JSON 可解析 | `python3 -m py_compile scripts/*.py`、逐个 `json.load` | 全部通过 |

### 与基础 Agent 的 A/B（本机真实材料，示例，**不进提交包**）

9 篇真实公开全文 + 真实元数据；两条臂输入逐字节相同（sha256 一致）。金标准有两套：题面五维考察内容（`gold/rubric_gold.json`，逐字抄自 `content`）与材料级发现（`gold/gold_standard.json`，独立从真实 PDF 构建）。打分脚本 `score_ab.py` 只读两条臂真实产物，退出码 **0**，`pass=true`，结果在包外 `_ab-real-slr/out/verdict.json`。

| 指标 | 基础臂 | 技能臂 | 门限 |
| --- | --- | --- | --- |
| 题面考察内容行为召回（五维） | 0.231 | **1.000** | 不低于基础臂且全维覆盖 ✅ |
| 字段覆盖（五维） | 0.460 | **1.000** | 全维覆盖 ✅ |
| precision（报出条目引文逐字可核实） | 1.000 | **1.000** | 不低于基础臂 ✅ |
| quote / locator veracity | 1.000 | **1.000** | = 1.0 ✅ |
| 材料级发现召回（12 条） | 0.833 | **0.833** | 补充指标（句子级匹配，持平） |
| run_status | `complete_partial_answer` | `success` | — |

逐维（考察内容行为召回 / 字段覆盖，基础 → 技能）：实际效果 0.00→1.00 / 0.75→1.00；使用增益 0.00→1.00 / 0.11→1.00；创新增益 0.67→1.00 / 0.20→1.00；可靠体验 0.33→1.00 / 0.43→1.00；生态贡献（包级）1.00 / 1.00。

**说明**：题面写明白板/对照由平台生成、文字自述不能替代实际运行证据，因此上表是本地对照记录，不作为包内证明，也不当作平台分数。本包不声称已完成包内对照。

### 仍未纳入本版（如实记录，不当作已完成）

- **包内对照臂产物**：包内只有本技能自身产物，没有对照臂产物，故"增益可验证性"依赖平台对照。
- **多数据库真实检索**：题面固定案例只给本机材料，本 Skill 诚实写明"数据库=本机文件集"，检索设计（概念块/布尔/限制）可迁移，但未在真实在线数据库上执行。
- **`GITHUB_URL.txt`**：本包未放（本会话不领 GitHub 附加分，仓库保持私有）。

<!-- platform-verbatim attempt=162002 -->
`playground status --attempt-id 162002 --json` 原文关键字段（2026-12-15 09:15 北京时间查询）：

```json
"status": "scored",
"outcome": "partial",
"execStatus": "completed",
"score": 59,
"countsTowardQuota": false,
"resultsJson": {"harbor_errors": 0, "harbor_reward": 0.59, "harbor_score": 59,
                "harbor_status": "scored", "score_percent": 59,
                "scored_by": "playground-worker/harbor-lbg"},
"scoringState": {"displayScore": 59, "scoreIsFinal": true, "scoreMax": 100,
                 "state": "final", "zeroReason": null},
"scoringDetails": {"gradable": true, "harbor_reward": 0.59, "playground_score": 59,
                   "source": "harbor_worker", "total_score": 59, "trace_factor": 1,
                   "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution."}
```

execLog 为空（无预检失败 / 缺包 / 被取代记录）。

<!-- platform-verbatim-end attempt=162002 -->

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | 一句话方向 |
| --- | --- | --- | --- | --- |
| 162002 | scored / final | **59 / 100** | 五维全部 | v1.0.0 综述流程：一条命令出检索式/两轮筛选/质量评价/证据回链/冲突/空白/不确定性 |

提交时间：北京时间 2026-12-14 17:49；出分时间：北京时间 2026-12-15 01:11（`updatedAt` 2026-12-14T17:11:53Z）；通道 `--bundle`；bundle sha256 `2e5b194188aed6e13349b3b7e9a99243358d6c566039feb92916736ae1928d94`（36 文件）；`countsTowardQuota=false`、额度已用 1/5。本包未放 `GITHUB_URL.txt`（仓库私有，不领公开链接 5 分）。

查询命令：`playground status --attempt-id 162002 --json`（本次仅查一次，未轮询）。`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final`、`harbor_reward=0.59`、`harbor_errors=0`、`execStatus=completed`、`outcome=partial`。

**本地 A/B verdict 摘要**（脚本退出码 **0**，`pass=true`，完整见包外 `_ab-real-slr/out/verdict.json`）：题面五维考察内容行为召回 1.000 vs 基础 0.231、字段覆盖 1.000 vs 0.460、precision 1.000、quote/locator veracity 1.000、材料级发现召回 0.833 持平；六条门限全 true。

<!-- platform-verbatim 占位：本轮出分后按平台原文回填，未出分前此处留空 -->
