---
name: render-fidelity-audit
description: 从 case.json、visual_spec.json 与原始表格重建可复现科学图形，保留逐点来源定位，审计视觉编码、缺失、截尾、误差棒与注释，并验证干净目录重跑的一致性。
---

# Render Fidelity Audit

## 目标与边界

本 Skill 用于下游科学结果的可视化重建与渲染工程审计。它把声明式 `visual_spec.json` 投影为图形、逐点来源表、审计、哈希清单和五段复核报告；不会从图形反推未提供的科学结论，也不会声称正式案例结果或平台增益。

适用：多面板/多系列二维线图，CSV 列筛选，误差棒，缺失值，上/下限截尾，以及绑定源行的注释。不适用：三维图、图像分割、统计模型拟合、自动病因诊断或自由文本科学推断。

## 运行契约

容器默认路径固定为 `/input`、`/app/work`、`/app/output`：

```bash
python3 scripts/render_review.py run \
  --input /input --case /input/case.json --spec /app/work/visual_spec.json \
  --work /app/work --output /app/output
python3 scripts/render_review.py verify \
  --input /input --case /input/case.json --spec /app/work/visual_spec.json \
  --work /app/work --output /app/output
```

`/input` 含原始 `case.json`、`task.md` 及 spec 引用的源表；Agent 根据实际材料在 `/app/work/visual_spec.json` 创建渲染规范，不改写原始输入。`--case` 与 `--spec` 支持上述分离路径；仅在示例中二者可默认位于 `/input`。`run` 只写固定输出名；`verify` 不覆盖被验证输出，而在 `/app/work` 下创建并清理独立临时重跑目录。成功退出 0；输入、审计、哈希、映射或重跑不一致均退出非零。失败时尽量写出诚实的 `partial` 结果、失败审计和清单。

依赖仅为 Python 标准库与 Matplotlib；不需要 `openpyxl` 或 `scipy`。所有规范、映射和报告文本使用 UTF-8。

## 输入规范

`case.json`：

- `case_id`：非空字符串，原样进入 `result.json` 顶层。
- `requested_status`：可在 `visual_spec.json` 或案例中声明 `complete`/`partial`，spec 优先，缺省为 `complete`；渲染不会把 partial 升级。
- `output_contract`：非空对象。其全部字段名都保留在结果顶层；`case_id` 与 `status` 是保留名，不能作为合同字段。

`visual_spec.json` 的关键字段：

- `title`、`sources`、`panels`、`result_projection`、`report_sections`。
- `sources.<id>`：`path` 为相对 `/input` 的规范化路径；`format` 为 `csv`、`tsv`、`txt`、`delimited`、`json` 或 `xlsx`。XLSX 可另给 `sheet`，缺省读取第一个工作表。
- `panels[]`：全局唯一的面板 `id`、`title`、显式 `x/y.label` 与 `x/y.unit`、`legend.show`，以及非空 `series`。
- `series[]`：全局唯一 `id`、面板内唯一 `label`、`source`、可选 `filter`、x/y 列、可选误差列和质控列，以及 `linestyle`、`marker`、六位十六进制 `color`。
- `filter`：`{"column":"sample_id","equals":"A"}`；按文本标量精确匹配，缺省不过滤。
- `annotations[]`：`id`、`text`、`target.series`、`target.source_row` 和两个数值组成的 `offset_points`。目标必须在本面板中唯一解析到可绘制行。
- `result_projection`：键只能来自 `case.output_contract`，值只能是实际支持的固定输出名。未投影或不可用的字段写 `null`，不会编造交付物。
- `report_sections`：严格包含 `trend`、`anomalies`、`cause_candidates`、`verification_steps`、`followup_experiments` 五个非空字符串数组。`review.md` 只渲染这些文本。

完整字段、行号语义和示例见 [references/spec-schema.md](references/spec-schema.md)。审计规则见 [references/audit-rules.md](references/audit-rules.md)。

## 输出

- `figure.svg`、`figure.png`、`figure.pdf`：同一数据的三种格式；使用固定元数据、`SOURCE_DATE_EPOCH=0` 和固定 SVG salt。
- `figure-data.csv`：每个面板/系列/源行一条记录，含 source path、sheet、row、x/y/error/status/censor 列定位、数值状态及是否精确定量。
- `source-map.json`：源表头、格式、行号语义和与 CSV 对应的记录。
- `render_audit.json`：检查项、失败详情、各系列与总计的缺失/饱和计数。
- `render_manifest.json`：输入与产物 SHA-256、字节数、固定元数据和需重跑比较的文本清单。
- `result.json`：顶层含 `case_id`、合同全部字段、`status`、`audit_status`、实际来源、不确定性、变化记录与 `errors`。
- `review.md`：趋势、异常、原因候选、复核步骤、后续实验五段，仅来自 spec。

## 必守审计规则

1. 缺失点不插值，精确值折线在任何非精确点处断开。
2. 饱和/截尾值仅以空心三角形标在报告限值处，排除于精确折线与误差棒之外；审计分别计数，`is_quantitative=false`。
3. 同一面板不同系列必须具有不同 `linestyle/marker` 组合；颜色不是唯一区分手段。`^`、`v` 保留给截尾。
4. 轴标签和单位不得为空；图例标签不得为空或在面板内重复。
5. 配置误差列时必须显式声明 `error_type`；精确点的误差须为有限非负数。饱和点误差不得解释为精确定量不确定度。
6. 注释不得悬空、跨面板、匹配多行或指向无坐标的缺失行。
7. 审计失败只能产生 `partial`；`requested_status=partial` 不能升级为 `complete`。

## 验证与失败处理

`verify` 依次重算输入/产物哈希、检查清单路径集合、从原表重建映射并逐字节比较 `figure-data.csv` 与 `source-map.json`，随后在干净目录重跑并比较全部文本产物（含 SVG）。它同时检查 PNG/PDF 等清单哈希，但不把跨环境的二进制逐字节一致作为唯一复现依据。

常见非零退出：单位缺失、非法注释目标、未知质控状态、重复视觉编码、过滤后无数据、误差列未声明类型、源列不存在、合同未完整投影、源文件或产物被篡改。失败结果仍是 `partial`；不要人工把状态改回 `complete`。

## 最小合成示例

示例是明确标注的合成吸光度动力学，含一个缺失读数与一个上限饱和读数，不代表正式案例。`examples/synthetic/input` 含独立运行所需的全部文本输入；调用说明、spec 副本与文本预期产物位于同一示例目录。开发交付树另在 `inputs/synthetic` 保留同一输入；真实 PNG/PDF 仅位于 `outputs/synthetic-run`，不进入 Skill 提交包。

在本 Skill 目录中直接运行：

```bash
python3 scripts/render_review.py run \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --spec examples/synthetic/input/visual_spec.json \
  --work /app/work --output /app/output
python3 scripts/render_review.py verify \
  --input examples/synthetic/input --case examples/synthetic/input/case.json \
  --spec examples/synthetic/input/visual_spec.json \
  --work /app/work --output /app/output
```

本地等价调用及预期文本哈希见 `examples/synthetic/README.md` 和 `expected/render_manifest.json`。
