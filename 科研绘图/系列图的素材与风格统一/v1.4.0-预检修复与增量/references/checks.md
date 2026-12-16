# 自查项

`consistency_report.json` 里的 19 项，全部由**独立读回产出的 SVG** 判定，不信任渲染时的中间状态。`status` 只有在全部通过时才是 `success`。

## 内容保真（7 项）→ 评分维度「需要保留的内容是否完整准确」

| 检查 | 判定 | 失分含义 |
| --- | --- | --- |
| `content.node_count_preserved` | 每张图的节点 id 集合与场景图完全一致，无缺失无多余 | 增删了对象 |
| `content.label_text_verbatim` | 每个节点的 `data-label` 与源标签逐字相同 | 改了科学文本 |
| `content.edge_count_preserved` | 每张图的连线数与源关系数一致 | 丢了关系 |
| `content.source_edges_accounted` | 回到**素材**数连线，没接上的记 `unresolved_lines` | 连线被静默丢弃 |
| `content.roles_preserved` | 每个节点的角色未被改写 | 对象类别被误判 |
| `content.assets_drawn_on_objects` | 每一个「已用」的声明素材都真的画到了产出的图稿上（`data-asset` 回读） | 素材只登记在表里、没落到图上 |
| `content.declared_objects_present` | 图稿声明了 `objects` 等对象清单时，清单里的每个对象都出现在产出 SVG 里 | 案例指定的对象没落实 |

## 风格统一（7 项）→ 评分维度「系列图的画法、配色和字体是否统一」

| 检查 | 判定 | 失分含义 |
| --- | --- | --- |
| `style.palette_closed` | 产出里出现的颜色全部属于令牌调色板或画布底色 | 有硬编码颜色 |
| `style.font_family_single` | 全系列只有一个字体族 | 字体不一致 |
| `style.font_size_scale_only` | 所有字号都在令牌阶梯内 | 字号漂移 |
| `style.stroke_weights_only` | 所有线宽都在令牌集合内 | 线宽漂移 |
| `style.canvas_consistent` | 整套系列一个画布尺寸 | 画板不齐 |
| `style.role_shape_consistent` | 同一角色只对应一种形状 | 同类对象画法不同 |
| `style.single_token_source` | 每张 SVG 都带同一个 `data-style-id` | 不是同一份令牌渲染 |

## 交付可用（5 项）→ 评分维度「图稿和配置是否符合交付要求」

| 检查 | 判定 |
| --- | --- |
| `delivery.nodes_inside_canvas` | 所有节点完全在画布内 |
| `delivery.nodes_not_overlapping` | 分离后剩余重叠为 0 |
| `delivery.every_declared_figure_has_one_file` | 每张声明图恰好一个产出文件，无合并无遗漏 |
| `delivery.every_figure_has_svg` | 每张图都有以 `<?xml` 开头、可解析的 SVG |
| `delivery.canvas_matches_case` | 案例声明了画布尺寸时，产出画布与声明值一致 |

## 与外部评测的独立对照

本仓库的验证另用一个**不读本 Skill 自检结果**的评测脚本（随版本目录留存的 `eval_independent.py`），直接从案例素材取真值（节点标签、节点数、关系数）并与产出的 SVG 比对，覆盖四组检查：

1. **对象与素材**：每张声明图都渲染；逐图标签覆盖率 ≥ 95%；关系数保留 ≥ 95%；每个声明素材都在 `asset_map.asset_usage` 里有交代（用上，或写明为何未用）。
2. **风格统一**：单一字体族；字号 ≤ 5 档；线宽 ≤ 4 档；同一标签跨图取同一 fill；跨图调色板 Jaccard ≥ 0.8；全系列一个画布；`style.json` 存在。
3. **内容保真**：逐图标签集合逐字一致率 ≥ 98%；无新增编造标签；`result.json` 无编造结论。
4. **交付**：`result.json` 存在且含 `case_id`；契约字段齐；SVG 可解析；有 PNG 预览；文件名对应案例图稿 id。

两套检查互相独立，任何一套发现的问题都按真实缺陷修，不通过改检查来「过」。
