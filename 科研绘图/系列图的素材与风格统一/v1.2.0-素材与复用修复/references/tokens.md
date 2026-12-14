# 样式令牌

`style.json` 是整套系列唯一的视觉真源。所有图从它取值，渲染器里不出现硬编码颜色、字号或线宽。

## 字段

| 字段 | 含义 |
| --- | --- |
| `style_id` | 令牌集 id，同时写进每张 SVG 的 `data-style-id`，用于核对「同一份令牌」 |
| `canvas` | `width` `height` `margin` `background`，整套系列共用一份 |
| `font.family` | 字体族，全系列一个 |
| `font.size_scale` | 字号阶梯：`title` `node` `node_dense` `node_tiny` `edge` `legend`。标签只在阶梯内取字号 |
| `stroke` | `node_width` `edge_width` `inhibition_width` `outline` |
| `shape` | `corner_radius` `node_pad` `min_node` |
| `palette` | 每个角色一组 `fill` + `stroke` |
| `edge` | `color` `label_color` `arrow_size` |
| `token_source` | `derived:case+task` 或 `reused:<style_id>` |
| `derived_from` | 来源案例 id 与图稿列表 |
| `reuse` | 复用方式说明 |

## 取值来源（按优先级）

1. **案例显式样式**：`style` / `style_rules` / `design_tokens` 里的 `palette`、`font`、`canvas`、`stroke`。显式给出的角色颜色永远优先。案例写出的数字是规则不是提示：`canvas` 宽高、`stroke.node_width`/`edge_width`、`font.size_scale` 一旦声明就**整体替换**默认值，不与默认值并列合并；否则图稿会与案例自己给的规格不一致。
2. **注释调色板**：`task.md` 里出现的 `#RRGGBB` 按出现顺序填进**案例没有显式命名的角色**。已命名角色不覆盖，否则同一角色会在两次运行间换色。
3. **字号与字体线索**：`字号/字体大小: 9`、`serif`/`无衬线` 等文字线索。
4. **内置默认**：都没有时用 `series-unified-v1` 的中性配色与字号阶梯。

## 角色

`gene` `protein` `enzyme` `compound` `cell` `tissue` `organ` `device` `process` `input` `output` `group` `object`。

角色由素材里的类型字段经同义词表映射而来。**同一角色恒同形同色**，这是跨图一致性的机制：一致性不靠逐图检查，而是结构上不可能不一致。

形状映射：gene → rect，protein/enzyme/process → roundrect，compound → circle，cell/tissue/organ → ellipse，input/output → parallelogram，其余 roundrect。

## 复用语义

- `--mode init`：从案例推导令牌，`token_source: derived:case+task`。
- `--mode extend` / `replace`：输入目录里存在 `style.json` 就直接复用，`token_source` 记 `reused:<原 style_id>`，只渲染新增或替换的图。
- 复用时不重新推导调色板，因此「同一对象在旧图和新图里颜色不同」不会发生。

## 稠密系列

节点数超过 80 **且案例没有声明画布尺寸**时，整体放大画布（最多 1.8 倍），令牌里的其余字段不变。放大系数写在 `_canvas_auto_scale`，发布会剔除下划线开头的内部键。

案例声明了画布尺寸时画布不动，改由方框让路：确定性分离最多 200 轮，之后再做最多两轮有界收缩重排，直到剩余重叠为 0。已声明尺寸是案例的交付规则，不能被自动缩放悄悄改掉。
