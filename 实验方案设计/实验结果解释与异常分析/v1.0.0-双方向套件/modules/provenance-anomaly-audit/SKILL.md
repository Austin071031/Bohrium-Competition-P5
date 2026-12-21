---
name: provenance-anomaly-audit
description: Interpret experimental or computational results through source-anchored observations, reproducible trend deltas, leave-one-out robust anomaly decisions, ranked falsifiable cause hypotheses, and executable verification plans. Use for raw traces, workbooks, device logs, multi-split estimator results, or paper–workbook discrepancies. Not for inventing missing measurements, automatic causal diagnosis, generic literature review, or figure-only rendering.
---

# Provenance Anomaly Audit

## 责任与边界

本 Skill 处理上游数据真实性、来源定位、定量异常复算和证据约束的异常归因。Agent 负责阅读实际材料并形成科学解释；脚本负责输入盘点、来源锚点核对、声明式统计复算、合同投影和可复跑验证。脚本通过不等于科学结论为真。

适用于实验读数、原始曲线、样本工作簿、设备日志、计算实验及其混合来源。不适用于凭文件名补造数据、把相关直接升级为因果、代替安全/伦理审查，或仅靠图形外观作定量判断。

## 必须遵守的运行契约

正式输入为 `/input/case.json`、`/input/task.md` 及实际材料。先读原题和全部材料，再读本 Skill 的 `references/interpretation-guide.md` 与 `references/analysis-schema.md`。原始案例和任务说明优先于合成示例；不要根据文件名或领域标签猜内容。

所有中间文件写入 `/app/work`，最终结果写入 `/app/output`。从本 Skill 所在位置解析脚本，不依赖当前工作目录。官方安装位置通常为 `/skills/weekly-skill`。

### 1. 保存早期可恢复结果

```bash
ROOT=/skills/weekly-skill
python3 "$ROOT/scripts/provenance_audit.py" prepare \
  --input /input --case /input/case.json \
  --work /app/work --output /app/output
```

该步生成输入 SHA-256 盘点、`/app/work/analysis.template.json`，并在尚无结果时保存合同完整的 `partial`。不得把模板当成答案。

### 2. 阅读来源并填写分析账

把模板复制为 `/app/work/analysis.json`，依据实际材料填写。每条定量观察至少有一个来源锚点；每条异常须绑定样本/批次/通道/时间点等对象、基线、偏离和阈值；每个原因候选须有支持/排除证据、可证伪测试和复核动作。

- 缺失、饱和、超量程与非数值读数分别编码，不以 0、均值或量程上限代替精确定量值。
- PDF 页和 MAT 变量可在实际阅读后使用 `agent_checked` 锚点；没有实际读取就写 `partial`，不得声称已核验。
- XLSX 脚本只读缓存单元格，不计算公式、不解释 Excel 日期、宏或外部链接。公式逻辑和未缓存值须另行核查。
- 所有原 `output_contract` 字段放在 `deliverable` 同名键中。缺证据的字段保留空值或空数组并说明限制，不能为结构完整而编造。

### 3. 复算、审查并保存

```bash
python3 "$ROOT/scripts/provenance_audit.py" run \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work --output /app/output
```

退出 0 表示声明的来源与复算一致；退出 2 表示存在合同、来源、统计或原因链错误。无论成败均尽量保留 `result.json`、审计与可用中间产物。修复实际分析后重跑，不要手改状态掩盖错误。

### 4. 干净目录复验

```bash
python3 "$ROOT/scripts/provenance_audit.py" verify \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work --output /app/output
```

`verify` 不覆盖被验结果，在 `/app/work` 的临时目录重算并比较 7 个文本产物。只有原结果为 `complete`、复算退出 0 且所有文本逐字节一致才通过。

## 输出

- `source_inventory.json`：实际输入路径、大小、SHA-256、表格/工作簿结构与解析限制。
- `anomaly_calculations.csv`：每个规则×观察的基线 n、中位数、MAD、偏差、稳健 z、阈值、排除原因与判定。
- `cause_matrix.csv`：原因排序、证据计数、因果范围、可证伪测试和复核步骤链接。
- `provenance_audit.json`：来源锚点逐项结果、趋势复算、异常复算、错误与警告。
- `result.json`：原样 `case_id`、全部原 `output_contract` 顶层字段、诚实状态、来源、不确定性、变化记录与摘要。
- `review.md`：趋势、异常、原因、复核、后续实验及执行边界。
- `analysis_manifest.json`：案例、分析、输入和文本产物哈希。

## 状态纪律

`requested_status=complete` 且审计无错误时才输出 `complete`；任何错误或请求 partial 均输出 `partial`。警告必须逐项审阅；基线不足、MAD=0 且无显式绝对阈值、读数被排除、来源只能由 Agent 阅读等限制须进入不确定性。安全、伦理、设备可用性或专家批准未决时，不得把后续建议写成已获批准的操作事实。

## 最小合成示例

`examples/synthetic/` 是明确标注的合成数据，含 12 个读数、1 个设备事件、完整分析账及故意改错来源期望值的负例。正例演示留一法异常定位；负例演示审计拒绝。示例不代表正式案例或真实科学发现。

在本 Skill 目录中运行：

```bash
python3 scripts/provenance_audit.py run \
  --input examples/synthetic/input \
  --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-example-work --output /tmp/provenance-example-output
python3 scripts/provenance_audit.py verify \
  --input examples/synthetic/input \
  --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-example-work --output /tmp/provenance-example-output
```

预期文本产物见 `examples/synthetic/expected/`；完整说明见 `examples/synthetic/README.md`。
