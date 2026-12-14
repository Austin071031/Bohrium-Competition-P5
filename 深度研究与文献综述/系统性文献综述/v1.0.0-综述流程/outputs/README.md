# 系统性文献综述 Skill

把一条文献综述问题做成一条**可由他人复跑的流程**：先把问题拆成可检索的概念与检索式，写死纳排标准，做题录与全文两轮筛选并逐条留痕，对纳入研究做质量评价，最后综合出每条论断都能回链到原文位置、并说明边界与空白的综述结论。

一条命令跑完 `prepare → screen → adjudicate → gate → finalize`，管线内 **0 次模型调用**、**不联网**；真实 9 篇全文约 5 秒出产物。

## 快速开始

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

路径可显式映射：`--input <输入> --work <工作> --output <输出>`；`--stage prepare|finalize` 可分步。

- **输入**：`/input/case.json`（字段名不固定，支持别名/camelCase/嵌套）、`/input/task.md`、`/input/**` 材料（PDF 全文、文本、元数据 JSON）。
- **输出**：`/app/output/result.json`（题面 `output_contract` 的每个键 + `case_id`）、`evidence_matrix.csv`、`run_report.md`。

## 关键流程

1. **prepare** — schema 无关读入；PDF 走「阅读顺序 → layout 表格 → pypdf」三路阶梯；切出带页/行定位的句子级片段；构建**综述协议**（概念块 + 检索式 + 纳排条款）；把综述问题拆成十个方面子问题。
2. **screen** — 两轮筛选：题录轮（标题/摘要）与全文轮；每条记录给出结论、条款、理由、判定人与依据定位；另跑一个独立筛选人复核并标分歧；输出 PRISMA 式计数。
3. **appraise** — 用 `SLR-MQ` 五维量表给每篇纳入研究逐维判断（含依据定位）并给总体等级，说明该等级如何约束结论。
4. **adjudicate** — 确定性自动判读铺底；Agent 按模板写 `judgments/<SQn>.json`，并逐来源通读补头条主张。单调合并，Agent 条目不被覆盖。
5. **gate** — fail-closed：引文须逐字存在于命名来源、须落在记录的页上；唯一可修复则修复留痕，否则拒绝并写明理由。
6. **finalize** — 契约透传，并写冲突、综合结论、`research_verdict`、研究空白、`uncertainty`、`degradation_log`、`comparison_record`、`run_status.status_breakdown`。

## 输出对应评分维度

| 评分维度 | 落地的字段/行为 |
| --- | --- |
| 实际效果 40 | `review_protocol`（检索式原文/字段/布尔/同义词/限制/意图）、`eligibility_criteria`、`screening`（两轮逐条）、`appraisal`、`evidence_matrix`、`conflicts`、`synthesis`/`research_verdict`、`research_gaps`、`reproducibility` |
| 使用增益 25 | `quality_metrics`（纳排记录量、回链率、复跑一致 `screening_consistency`）、`comparison_record`（同输入对照条件与可重算量） |
| 创新增益 15 | `dual_screening`（双筛选人分歧标记）、条款版本 + 判定留痕、证据自动回链、冲突矩阵 |
| 可靠体验 10 | `run_status.status_breakdown`（材料缺失/无法判断/运行失败 分述）、`degradation_log`（空检索/超时/全文不可得/术语歧义/条款冲突/证据矛盾/权限） |
| 生态贡献 10 | `references/`、`schema/result.schema.json`、`templates/judgment_template.json`、`examples/minimal/` |

## 降级（任何情况都落主产物）

| 情形 | 行为 |
| --- | --- |
| 无 case.json / 不可解析 | 写出 `status=failed` 的 `result.json`，不编造 |
| PDF 不可读 | 来源标 `readable=false`，运行降为 `partial`，可读来源仍出证据 |
| 检索为空 / 离题材料 | 证据矩阵为空，逐子问题写证据缺口，不编造候选 |
| 全部 PDF 不可读 | 元数据 JSON 只作溯源，证据矩阵为空，绝不以 JSON 片段冒充引文 |
| 纳排条款冲突 | 按 `priority_order` 判定并标 `clause_conflict` |
| 引文伪造 | 闸门以 `quote_not_verbatim` 拒绝，通过条目的引文真实性保持 1.0 |

## 自查

```bash
python3 scripts/selftest.py     # PASS 65/65，退出码 0/1
```

覆盖：正常夹具、离题、损坏 PDF、全 PDF 不可读（metadata-only）、损坏判读 + 伪造引文、空输入、确定性复跑。

## 依赖与来源

- 核心管线仅标准库。
- PDF 首选外部 `pdftotext`（poppler-utils）；缺失时回退可选 `pypdf`。二者都缺失时走降级，不猜内容。
- 不联网、不调用数据库、不调用模型。
- 维护：字段与限额以本目录 `references/CONTRACT.md`、`references/METHOD.md`、`references/FAILURE_MODES.md` 为准。

## 适用范围与配置

**适用**：本机固定语料（PDF 全文 / 纯文本 / 元数据 JSON）上的系统性文献综述；输入含 `case.json` 的综述问题与 `task.md`。**不适用**：联网检索、单篇逐句精读或翻译、写作润色、重跑论文实验。无参数时约定 `/input`、`/app/work`、`/app/output`；也支持 `--input/--work/--output/--stage`。示例见 `examples/minimal/`（含 `case.json`、`task.md`、`materials/`、`expected_output.md`，并明确标注为示例、非答案）。

## 纳排标准与质量量表（可读定义）

- **纳排条款**：纳入 `I1` 命中综述问题任一核心概念块（P/I/O/S）且报告长时域预测基准结果；`I2` 为可读全文；`I3` 覆盖 Transformer 或非 Transformer 基线之一；`I4` 落在时间范围。排除 `E1` 无基准结果、`E2` 重复来源、`E3` 仅元数据无可引证据。条款冲突按 `priority_order` 判定并标 `clause_conflict`。
- **质量量表 `SLR-MQ`（五维，逐维 yes/partial/no + 依据定位）**：`D1` 研究问题清晰、`D2` 数据可溯源、`D3` 方法可复现、`D4` 结果完整、`D5` 局限与偏倚讨论。总体等级 `high`（≥4 维 yes）/`moderate`（2–3 维 yes）/`low`（≤1 维 yes），该等级决定该研究能支撑多强的结论。

## 限制

只处理本机固定语料；不做联网检索、不做单篇逐句精读与翻译、不做写作润色、不重跑论文实验。arXiv 等外部标识只作为材料自身文本的一部分，本 skill 不据其补造数据。
