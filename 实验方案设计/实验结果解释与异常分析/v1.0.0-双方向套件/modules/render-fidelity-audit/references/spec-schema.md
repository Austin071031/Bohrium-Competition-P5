# visual_spec 与运行数据规范

## 1. 最小骨架

```json
{
  "schema_version": "1.0",
  "title": "Figure title",
  "sources": {
    "main": {"path": "measurements.csv", "format": "csv"}
  },
  "panels": [
    {
      "id": "p1",
      "title": "Panel title",
      "x": {"label": "Time", "unit": "s"},
      "y": {"label": "Absorbance", "unit": "AU"},
      "legend": {"show": true, "location": "best"},
      "series": [
        {
          "id": "s1",
          "label": "Sample",
          "source": "main",
          "x_column": "time_s",
          "y_column": "absorbance_au",
          "linestyle": "-",
          "marker": "o",
          "color": "#0072B2"
        }
      ],
      "annotations": []
    }
  ],
  "result_projection": {"figure": "figure.svg"},
  "report_sections": {
    "trend": ["由案例作者提供。"],
    "anomalies": ["由案例作者提供。"],
    "cause_candidates": ["由案例作者提供。"],
    "verification_steps": ["由案例作者提供。"],
    "followup_experiments": ["由案例作者提供。"]
  }
}
```

对应 `case.json` 至少为：

```json
{
  "case_id": "example-001",
  "requested_status": "complete",
  "output_contract": {"figure": "figure contract entry"}
}
```

`requested_status` 可放在 `visual_spec.json` 顶层（优先）或 `case.json`，取 `complete`/`partial`。正式运行时 spec 由 Agent 写在 `/app/work`，通过 `--spec /app/work/visual_spec.json` 传入；`--case /input/case.json` 与源表 `/input` 保持只读。

`output_contract` 的值是原合同内容，不会原样冒充交付路径；结果中的同名字段由 `result_projection` 给出实际文件名。缺字段投影时该字段为 `null` 并触发审计失败。

## 2. 表格读取与定位

### CSV / TSV / TXT

- UTF-8（允许 BOM）；首行为唯一非空表头。
- `csv.Sniffer` 在逗号、制表符、分号和竖线中识别分隔符；失败时按扩展名回退，未知 TXT 回退为制表符。
- `source_row` 是读取器报告的一基物理行号，包含表头；首条普通数据通常为第 2 行。多行字段以该记录结束行号定位。
- `sheet` 为空字符串，`source_json_pointer` 为空字符串。

### JSON 数组表

- 必须是非空 JSON 数组，且每项都是对象；表头为所有对象键的有序并集。
- `source_row` 是零基数组索引；`source_json_pointer` 为 `/0`、`/1` 等，后者是精确定位依据。
- `sheet` 固定为 `$`。

### XLSX（标准库 ZIP/XML）

- 支持工作簿关系、指定/首个工作表、共享字符串、内联字符串和缓存单元格值；支持稀疏单元格与原始工作表行号。
- 首个非空行是唯一非空表头；`source_row` 是一基工作表行号，`sheet` 是工作表名。
- 不计算公式，只读文件中已有缓存值；不解释 Excel 日期格式、宏、外部链接或图表对象。需要日期时应先导出为明确数值/文本列。无法读取时非零退出，不静默改用其他引擎。

所有格式均要求系列引用的列存在。每个 `figure-data.csv` 记录保留 `source_path`、`sheet`、`source_row`、`source_json_pointer`、`x_column`、`y_column`，以及适用时的误差、状态和截尾方向列。

## 3. 系列字段

必填：`id`、`label`、`source`、`x_column`、`y_column`。系列 `id` 全局唯一，便于注释和审计无歧义；同一源行可以被不同面板复用，每次复用都有独立面板/系列定位。

可选：

- `filter`：仅支持 `column` + `equals` 的精确文本标量匹配。多个条件需先物化为一个分类列；本版本不隐含 AND/OR 语义。
- `y_error_column`：对称 y 误差列；必须同时提供非空 `error_type`，例如 `standard deviation`、`standard error`、`95% confidence interval`。工具不换算误差类型。
- `status_column`：质控状态列。缺省视为 `ok`。
- `status_map`：原始小写状态到 `normal`、`missing`、`saturated` 的扩展映射。
- `censor_direction_column`：值为 `upper` 或 `lower`；也识别 `+/-`、`high/low`。原始状态 `above_limit`/`below_limit` 可自动给出方向。
- `linestyle`：`-`、`--`、`-.`、`:` 等受支持值。
- `marker`：`o`、`s`、`D`、`.`、`x`、`+`、`*`、`p`、`h`、`X`、`P`。上/下三角保留给截尾。
- `color`：`#RRGGBB`。即使颜色相同，也必须以不同线型/标记组合区分同面板系列。

默认状态：`ok/normal` 为精确；空值、`NA`、`N/A`、`NaN`、`missing` 为缺失；`saturated/censored/above_limit/below_limit` 为截尾。未知状态报错。饱和点必须提供有限数值 x/y 作为限值坐标和明确方向；其 y 不得作为精确定量。

## 4. 多面板、排序与断线

每个面板独立设置轴、单位、标题、图例和注释。同一面板可含多个系列，多个面板可引用同一源。绘制前各系列按数值 x 升序排列；来源表与 `figure-data.csv` 保留源读取顺序。遇到缺失或饱和点即终止当前线段，不跨点连接。

## 5. 注释

```json
{
  "id": "limit-note",
  "text": "upper-limit reading; not exact",
  "target": {"series": "s1", "source_row": 8},
  "offset_points": [-120, -35]
}
```

`source_row` 必须是整数，并遵循源格式的行号语义。目标系列须属于当前面板，解析结果必须恰为一条记录且具有可绘制坐标。注释文字只来自 spec；工具不生成异常原因。

## 6. 五段报告

`report_sections` 只接受以下五个键，值均为非空字符串数组：

1. `trend` → 趋势
2. `anomalies` → 异常
3. `cause_candidates` → 原因候选
4. `verification_steps` → 复核步骤
5. `followup_experiments` → 后续实验

作者应把观察、候选原因和未决性写清楚。渲染器只添加固定标题和项目符号，不补充科学判断。
