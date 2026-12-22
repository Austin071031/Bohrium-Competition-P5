---
name: provenance-anomaly-audit
description: Interpret experimental or computational results through full-source profiling, source-bound observations, reproducible trends and paired estimator comparisons, robust anomaly decisions, falsifiable causes, and executable follow-up plans. Use for batches of raw traces, multi-sheet workbooks, MATLAB files, multi-split computational experiments, and paper–workbook discrepancies. Not for inventing measurements, automatic causal diagnosis, generic literature review, or figure-only rendering.
---

# Provenance Anomaly Audit

## 责任与边界

把实际实验或计算结果转化为趋势、异常、原因候选、复核步骤和后续实验五段可检查结论。Agent 负责阅读原题、运行必要计算并形成科学解释；脚本负责全源盘点、表格/轨迹剖面、来源绑定、声明式复算、覆盖对账、合同投影和干净复验。脚本通过只证明声明与来源及复算一致，不证明机理因果。

适用于原始曲线、样本工作簿、设备日志、MAT 变量、多划分估计器结果和论文—工作簿对账。不适用于凭文件名补造数据、把共现直接升级为因果、代替安全/伦理审查，或只做图形美化。最近邻的非触发任务是单纯重绘图形而没有结果解释与异常归因。

## 运行契约与预算

正式输入为 `/input/case.json`、`/input/task.md` 及实际材料。先读原题、输出合同、`environment/resources.yaml` 和全部材料，再读 `references/interpretation-guide.md` 与 `references/analysis-schema.md`。原案例和任务书优先于本说明及合成示例；不得按文件名、领域标签或示例猜正式答案。

所有中间文件写入 `/app/work`，最终结果写入 `/app/output`。从本 Skill 所在位置解析脚本，官方安装根通常为 `/skills/weekly-skill`。在 900 秒和 64 次模型请求内，不为每条轨迹单独发起模型调用；先用批量剖面落盘，再集中解释候选事实。先保存可用 `partial`，再提高覆盖和复算深度。

### 1. 保存早期结果并生成全源剖面

```bash
ROOT=/skills/weekly-skill
python3 "$ROOT/scripts/provenance_audit.py" prepare \
  --input /input --case /input/case.json \
  --work /app/work --output /app/output
python3 "$ROOT/scripts/source_profile.py" \
  --input /input --work /app/work --output /app/output
```

`prepare` 生成 SHA-256 盘点、分析模板和合同完整的早期 `partial`。`source_profile.py` 另外生成：

- `source_profile.json`：每个 CSV/TSV 的表头、预览、数值列摘要和物理行；每个 XLSX 工作表的缓存值、公式和带坐标全量导出；MAT 的真实阅读器状态、变量结构和限制；其他文件的 parsed/failed/unread 状态。
- `trace_features.csv`：原始行上的端点差、极值、最大相邻变化、可选 OLS 描述量及源单元格锚点。它们只是候选特征，不自动等于拐点、平台期或异常。
- `/app/work/exports/*.jsonl`：逐工作表逐行完整值、公式和缓存值。所有数值列均有摘要；每条表最多默认生成 8 个 y 列的轨迹特征，任务需要更多列时提高 `--max-trace-y`，不得把该截断误报为全指标覆盖。

PDF 用实际可用解析器读取；有 `pdftotext` 时先执行 `pdftotext -layout <原PDF> /app/work/paper.txt`，再以 `work_text_line` 锚点同时记录原 PDF 相对路径、提取文件路径和文本行，并另记原 PDF 页码。MAT 只有 `source_profile` 显示真实阅读成功时才可声明变量内容；否则保留未读限制。公式缓存值不等于已重算公式。

### 2. 建立覆盖矩阵与分析账

将 `/app/work/analysis.template.json` 复制为 `/app/work/analysis.json`，依据真实材料填写。先写 `coverage`，再写结论：

- 每条覆盖记录含 `id`、`expected`、`accounted`、`unit`、`basis` 和 `unresolved`。`complete` 要求期望数与已解释数相等且没有未解决项；parsed、failed、excluded 必须分别计数并说明原因，不能只报成功子集。
- 原始轨迹案按实际任务要求对账全部轨迹、样本映射和工作表；Iris 案对账全部 split×estimator 组合及同划分配对；Cefixime 案对账全部工作表及论文对应位置。题面披露的数量是核对预期，不是可跳过实际读取的答案。
- 每个 `measured` 观察的 `value` 必须与至少一个数值来源锚点的实际值一致。均值、斜率、模型分数等派生值必须设 `derived: true`，并在 `derivation` 写明输入、公式/算法、参数和实际运行记录；不得把派生值伪装成原始单元格。
- 缺失、饱和、超量程和非数值分别编码，不以 0、均值或量程限值替代精确读数。只有 `measured` 进入定量基线、趋势和配对差。
- 所有原 `output_contract` 字段放在 `deliverable` 同名键中；主结果至少涵盖五段结论，不能只把科学内容放在附属审计文件。原因、复核、后续实验和设计字段必须是已审计记录的一致投影，可省略细节但不得替换或新增未审计结论。解析失败输入存在时不得请求 `complete`。

### 3. 按数据形态完成必要分析

完整规则见 `references/interpretation-guide.md`。不可省略的最低要求如下。

**批量弯曲轨迹、样本工作簿与 MATLAB**：保持轨迹—样本—试次—批次—通道映射。轨迹级异常定位到轨迹和区间；样本级结论以样本为独立单位并定位到工作簿单元格。不能把同一样本的多条轨迹当作独立样本重复。最大相邻变化只用于筛查；声明拐点、平台期或拟合优度时须另给实际算法、区间、参数和不确定性。不得由曲线外观直接推断材料机理或设备原因。

**明确的 5 划分×2 估计器 Iris 计算实验**：严格使用任务给定的数据版本、五个新划分、两个估计器、随机种子和指标公式，不能替换成默认随机划分或自选模型。读取 `references/iris-protocol.md`，把协议显式转写为 `/app/work/iris_protocol.json`；准确率任务优先运行 `scripts/iris_protocol.py`，实际执行并保存逐样本预测、10 行 `iris_scores.csv`、5 个配对差和可合并的 analysis fragment，把 fragment 的 observations、coverage、paired_checks、protocol_runs 和 deliverable.trends 按 ID 追加合并进主 `analysis.json`，不得覆盖已有记录；审计器机器核对恰好 10 个唯一组合和 5 个唯一同划分配对。每个派生分数以 `work_csv_cell` 绑定生成表中的实际 accuracy 单元格，用 `paired_checks` 复算并投影。`verify` 会独立重跑当前协议并比较预测与分数；含随机性的估计器须按题面显式固定随机状态。执行失败则保留未解决项并走 partial，不换模型或猜参数；其他指标按任务实际公式另算。分别报告逐划分方向、配对差分布和异常组合，不能混合划分差异与估计器差异。只有 5 对时不得宣称已证明普遍优越或统计显著。后续建议限于协议核对、独立划分/种子和计算复跑，不补造湿实验设备、试剂或安全操作。

**Cefixime 主 12 工作表与全文论文**：按任务声明的主来源优先级处理。逐表读取 `source_profile` 的工作表导出，盘点样本、条件、单位、空白、对照、公式/缓存和汇总关系；论文用于方法语境与图表对应，不能静默覆写主工作簿。每项差异同时保留工作簿单元格和论文页/文本行，分别检验单位、样本子集、时间点、公式和转录解释；未解释差异保留为未解决，不生成新的测量、重复或机制因果。

### 4. 形成异常—原因—复核闭环

异常须绑定对象、比较集合、偏离、阈值和排除规则。留一法中位数/MAD 是筛查而非因果证明；基线 ID 不得重复，基线与目标必须同指标、同单位。多轨迹、多指标和多时间点筛查须说明多重比较与探索性范围。

每个原因候选按证据强度和可检验性排序，写明支持、削弱/排除证据、未检验假设和最小判别动作。`cause.verification_step_ids` 与 `step.cause_ids` 必须双向一致。复核动作定位具体文件、字段/行/单元格/页/变量及预期区分结果；后续实验对应证据缺口，写明单次变更、对照、独立重复单位、重复数依据、读数、判定规则、时间成本、风险与停止条件。

若完整检查后没有异常，`deliverable.anomalies` 使用唯一记录：

```json
{"id":"NONE_DETECTED","status":"none_detected","method":"实际规则与阈值","scope":"已覆盖对象及未解释限制"}
```

它不能与任何复算异常或其他异常记录并存，且必须有确定的定量筛查判定；基线不足或其他不可判定状态不能写成无异常。空数组也合法，但显式记录更便于他人理解；不得为填字段硬凑异常。

### 5. 复算、保存并干净复验

```bash
python3 "$ROOT/scripts/provenance_audit.py" run \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work --output /app/output
python3 "$ROOT/scripts/provenance_audit.py" verify \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work --output /app/output
```

`run` 退出 0 表示合同、覆盖、来源和声明式复算通过；退出 2 表示存在错误，结果保持或降级为 `partial`。修复实际分析后重跑，不手改状态。`verify` 不覆盖被验结果，在临时目录重算并逐字节比较 7 个核心文本产物；只有原结果为 `complete`、复算退出 0 且全部一致才通过。

## 输出

- `source_inventory.json`、`source_profile.json`、`trace_features.csv`：实际输入、结构、解析覆盖和候选事实。
- `anomaly_calculations.csv`：基线 n、中位数、MAD、偏差、稳健 z、实际判定阈值、排除原因和判定。
- `cause_matrix.csv`：原因排序、证据计数、因果范围和复核链接。
- `provenance_audit.json`：覆盖对账、来源锚点、趋势、配对差、异常复算、错误与警告。
- `result.json`：原样 `case_id`、原合同全部顶层字段、诚实状态、来源、不确定性、变化记录和摘要。
- `review.md`：五段结论及假设、变量、对照、参数、资源、时间成本、风险和确认项。
- `analysis_manifest.json`：案例、分析、输入和核心产物哈希。

## 最终自查与失败恢复

确认趋势方向、区间和幅度与原读数一致；异常落在正确对象且阈值可复算；全部指标、对照、重复和边界均有交代；原因未越过相关—因果边界；复核与后续实验可执行。安全、伦理、设备可用性或专家批准未决时，只能写成待确认建议。

关键材料不可读、覆盖无法对账或复算失败时保留 `partial` 和精确错误，已生成产物不得删除。缺料、无法判断和运行失败分别记录；不能把“脚本未运行”写成“没有异常”，也不能把“缓存值已读”写成“公式已重算”。

## 最小示例与回归测试

`examples/synthetic/` 是明确标注的合成数据，含 12 个读数、1 个设备事件、完整分析账和故意改错来源期望值的负例，不代表正式案例或真实发现。

```bash
python3 scripts/provenance_audit.py run \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-example-work --output /tmp/provenance-example-output
python3 scripts/provenance_audit.py verify \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-example-work --output /tmp/provenance-example-output
python3 scripts/selftest.py
```

`selftest.py` 覆盖源值错配、非法基线、非定量趋势、配对差、双向链接、覆盖不足、无异常、零 MAD 阈值、轨迹剖面及构造 XLSX 公式/缓存导出。所有测试只证明机制，不冒充正式三案例得分或相对基础 Agent 的增益。
