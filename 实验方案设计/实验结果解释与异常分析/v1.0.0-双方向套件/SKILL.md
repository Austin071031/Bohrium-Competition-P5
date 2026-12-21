---
name: result-interpretation-duo
description: Interpret experimental and computational results with two independent modules: upstream source-anchored anomaly attribution and downstream render-fidelity audit. Use for raw traces, workbooks, logs, multi-split estimator results, and paper–workbook comparisons requiring trends, anomalies, causes, verification and follow-up experiments. Not for fabricated measurements, automatic causal diagnosis, or replacing safety and ethics review.
---

# Dual-direction experimental-result interpretation

本入口组合两个独立作品，不让下游渲染成功掩盖上游科学证据缺口：

- `modules/provenance-anomaly-audit`：原始来源、样本/批次/通道映射、趋势与异常复算、原因候选和复核实验。
- `modules/render-fidelity-audit`：从原表重建二维图形，逐点来源映射、缺失/截尾语义、视觉编码与渲染复验。

两模块不互相导入或引用资源，可分别使用。本文件只规定本题单次提交的执行顺序、隔离目录和状态门禁。

## 启动与实际输入

先完整阅读 `/input/case.json`、`/input/task.md` 及全部实际材料，再阅读两个模块的 `SKILL.md` 和各自 references。原案例、任务书、主来源声明和 `output_contract` 优先于任何合成示例。不得根据文件名、领域标签或示例补造正式答案。

从本 Skill 所在位置解析模块资源；官方安装根通常为 `/skills/weekly-skill`。所有中间文件在 `/app/work`，最终结果和可编辑产物在 `/app/output`。执行预算有限，先保存可用 partial，再迭代关键证据，不做与任务无关的穷尽探索。

```bash
ROOT=/skills/weekly-skill
python3 "$ROOT/modules/provenance-anomaly-audit/scripts/provenance_audit.py" prepare \
  --input /input --case /input/case.json \
  --work /app/work --output /app/output
```

`prepare` 生成的模板不是答案。保留 `/app/output/result.json` 的早期 `partial`，直到实际分析通过门禁。

## Stage 1 — 来源与科学解释

遵循上游模块说明，依据真实材料创建 `/app/work/analysis.json`。把研究目标转成假设、变量、对照和判读规则；覆盖所有指标、重复、设备/材料批次、时间成本、参数范围、风险与确认项。每条趋势、异常和原因结论均须可回指实际来源。

将原始 `output_contract` 的每个字段放在 `analysis.deliverable` 同名键中。五段主结论分别涵盖趋势、异常、原因候选、复核步骤和后续实验。缺料、无法判断和运行失败分别记录；缺失/饱和/超量程不能伪造为精确值，观察性共现不能写成已证实因果。

先在上游隔离目录运行，不直接覆盖早期 partial：

```bash
python3 "$ROOT/modules/provenance-anomaly-audit/scripts/provenance_audit.py" run \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work/upstream-work --output /app/work/upstream-candidate
python3 "$ROOT/modules/provenance-anomaly-audit/scripts/provenance_audit.py" verify \
  --input /input --case /input/case.json \
  --analysis /app/work/analysis.json \
  --work /app/work/upstream-work --output /app/work/upstream-candidate
```

逐条审阅错误、警告、来源锚点、异常计算和原因矩阵。若存在未解决错误或关键材料不可读，将上游候选完整保存到 `/app/output`，保留其 `partial`、精确错误和可用产物；不得运行后续步骤把状态升级为 complete。

## Stage 2 — 隔离渲染候选

当上游候选通过且存在适合二维重建的数据时，遵循下游模块说明创建 `/app/work/visual_spec.json`。图形系列必须直接引用 `/input` 内的实际表格，或先用可复核的文本导出保留源行映射；不要从科学叙述反向编造绘图数据。

下游 `report_sections` 只能压缩或转写上游五段结论，不能新增数值、异常、原因或实验事实。逐面板检查指标、单位、分组、筛选、重复、误差类型、缺失和饱和。原始 197 条轨迹等多系列数据可采用有依据的分面/筛选，但不得隐藏异常或未解释排除。

为隔离工程门禁创建 `/app/work/render_case.json`：保留原 `case_id`，其内部 `output_contract` 只声明实际渲染产物（如 figure、preview、figure_data、source_map、render_audit、review、manifest），不是对原科学合同的替代。上游候选不是 complete 时，内部 `requested_status` 必须为 partial。

```bash
python3 "$ROOT/modules/render-fidelity-audit/scripts/render_review.py" run \
  --input /input --case /app/work/render_case.json \
  --spec /app/work/visual_spec.json \
  --work /app/work/render-work --output /app/work/render-candidate
python3 "$ROOT/modules/render-fidelity-audit/scripts/render_review.py" verify \
  --input /input --case /app/work/render_case.json \
  --spec /app/work/visual_spec.json \
  --work /app/work/render-work --output /app/work/render-candidate
```

必须实际查看 PNG 预览，检查文字裁切、重叠、错误图例、单位、断线、截尾符号和注释位置。机械审计不替代视觉检查。若渲染失败或图面有误导，修正 spec 后重跑；无法修正则保留失败证据，不将其作为成功交付。

## Stage 3 — 整体提升或诚实降级

只有满足以下条件才提升为最终 complete：

1. 上游 `run` 与 `verify` 均退出 0，警告和不确定性已审阅。
2. 下游 `run` 与 `verify` 均退出 0，PNG 已目检，五段报告与上游一致。
3. 根 `result.json` 保留原 `case_id` 和原 `output_contract` 全部顶层字段，科学内容完整。
4. 未确认的安全、伦理、设备或专家事项均标为待确认建议，而非已批准事实。

提升时，将 `/app/work/upstream-candidate/` 的 7 个上游文本产物整体复制到 `/app/output/`；将 `/app/work/render-candidate/` 全部产物复制到 `/app/output/render/`。不要把下游 `result.json` 覆盖到根路径，否则既会破坏原科学合同，也会使上游/下游 manifest 指向不一致。`render/` 内保留下游自己的 result 与 manifest，形成独立复验单元。

若上游通过而必需渲染未通过，在 `analysis.json` 中将 `requested_status` 改为 `partial`，加入具体渲染限制和变化记录，重新运行上游到 `/app/output`。不要把原上游 complete 文件仅手工改状态，以免其哈希清单失效。可将有诊断价值的渲染失败产物保留在 `/app/output/render/`，但其结果必须 partial。

若任务确实没有可二维重建的数据，可跳过 Stage 2，但须在 `/app/output/integration.md` 写明实际数据形态和不适用的具体理由；不能把脚本缺依赖或时间不足当作“不适用”。本题披露的表格、轨迹和计算结果通常存在可渲染数据。

## 最终审查

- 趋势方向、区间和幅度与原始读数一致，未把两点差值夸大为拐点或平台期。
- 异常落在正确样本/批次/通道/划分/估计器上，基线、阈值、排除规则和偏离可复算。
- 原因按证据和可检验性排序，支持、削弱/排除证据及未决假设齐全。
- 复核步骤定位具体文件、字段/行/单元格/页/变量，后续实验对应证据缺口并有对照和判定规则。
- 全部指标、对照、重复、边界和未解释部分得到交代；时间成本、风险及确认项未被图形交付挤占。
- 根结果为诚实状态，来源、不确定性和变化记录保留；所有清单与实际文件一致。

## 数据形态边界

弯曲轨迹须保持轨迹—样本—试次—批次映射，MATLAB 只有实际读取后才可声明变量与计算。Iris 多划分×多估计器属于计算实验，不补造湿实验设备或试剂。Cefixime 工作簿与论文按任务声明的主来源处理，保留双来源差异，不生成新的测量、重复或机制因果。详细规则位于两个模块各自 references。

## 本地证据范围

两个模块目录各含独立、明确标注的合成示例、真实文本预期产物和负例。根入口不附带正式三案例答案。本地通过只证明接口与机制，不代表平台分数、基础 Agent 增益或真实科研因果。
