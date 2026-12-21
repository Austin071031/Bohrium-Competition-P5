# 渲染与复核审计规则

## 精确值、缺失和截尾

- 仅 `value_status=normal` 且 `is_quantitative=true` 的记录进入精确折线和误差棒。
- 缺失点没有数值坐标、不绘制 marker，并切断前后线段；不得以前向填充、线性插值或样条掩盖。
- 饱和点以限值坐标绘制：上限为空心 `^`，下限为空心 `v`。它们满足 `is_quantitative=false`，切断精确折线，不显示为精确误差棒。
- 审计按系列及全图统计 `normal`、`missing`、`saturated`、`upper`、`lower`。缺失或截尾本身是已处理的数据状态，不自动等于运行失败；状态不明或坐标不合法才是失败。

## 视觉与文本

- 每个面板必须有非空 x/y 轴名和单位；无量纲也应显式写 `unitless` 或 `1`，不得省略。
- 面板内系列标签非空且唯一；图例按 spec 显示。每个系列在同面板中具有唯一线型/marker 对，不依赖颜色单独编码。
- 误差棒必须注明类型，误差数值有限且非负。渲染器不将 SD 转 SEM，也不从重复数推算置信区间。
- 注释必须唯一绑定当前面板的系列和源行；目标缺失、跨面板或不唯一均非零退出。

## 来源映射

`figure-data.csv` 与 `source-map.json` 来自同一记录数组。每条记录均含源路径、sheet、源行和列名；JSON 另含数组指针。面板复用同一源行时会生成不同记录，这是明确的图形映射而非复制源文件。

`verify` 不信任已有映射：它重新解析源表、过滤、质控状态和注释，重建两个映射文件并逐字节比较。随后检查 manifest 的输入/产物路径集合与 SHA-256，防止漏列源文件或漏列产物。

## 可复现性

- 固定 `SOURCE_DATE_EPOCH=0`、SVG `hashsalt`、创建者字符串及 PDF/PNG/SVG 日期元数据。
- 清单记录 Python 与 Matplotlib 版本；跨版本字体布局可能不同，因此验证以同环境干净重跑的文本一致性为严格检查，同时保留二进制哈希用于完整性检查。
- 干净重跑比较 `figure.svg`、CSV、JSON 与 Markdown。PNG/PDF 的原输出哈希必须匹配清单，但不会被用作跨平台一致性的承诺。

## 状态与合同

- `requested_status=complete`：只有所有审计与交付投影通过才为 `complete`，否则降为 `partial`。
- `requested_status=partial`：保持 `partial`，不会升级。
- 所有 `output_contract` 字段保留在 `result.json` 顶层。未由 spec 投影、路径不受支持或文件不可用时写 `null`，并在 `errors` 中说明。
- `result.json` 额外记录 `status`、`audit_status`、`errors`、实际源表、不确定性和变化记录；不虚构科学结果、分数或基准增益。

## 验证失败

输入哈希、产物哈希、源映射或干净重跑文本任一不一致，`verify` 均退出 2。运行错误通常退出 2；命令行解析错误由 `argparse` 退出 2。不要把非零退出解释为科学假设被否定，它只表示工程审计未通过。
