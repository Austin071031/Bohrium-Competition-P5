# 素材解析规则

素材按内容识别，扩展名只是提示。扫描顺序：`case.json` 显式点名的文件 → `/input` 树下其余可解析文件。`case.json`、`task.md`、本 Skill 的产物文件名不当作素材。

## 字段别名

`case.json` 的字段名随案例变化，一律按别名读取，第一个存在且非空的键生效。

| 语义 | 别名 |
| --- | --- |
| 图稿清单 | `figures` `figure_list` `figs` `panels` `targets` |
| 单图 id | `figure_id` `id` `name` `slug` |
| 单图素材 | `path` `file` `source_file` `input` `svg` `xml` |
| 单图标题 | `title` `caption` |
| 样式 | `style` `theme` `style_rules` `design_tokens` `visual_style` `reference_style` |
| 契约 | `output_contract` `outputContract` `outputs_contract` |
| 素材库 | `assets` `asset_library` `icons` `materials` |
| 案例 id | `case_id` `caseId` `task_id` `id` `example_id` |

## KGML / 通路 XML

- `entry` → 对象。`graphics@name` 优先作标签，KEGG 用 `...` 截断长基因名列表时保留可见原文；标签为 `undefined`/`null`/`none` 时回退到 `entry@name`。
- `type` 经同义词表映射角色：`gene`/`ortholog` → gene，`compound` → compound，其余按关键词。
- `graphics` 的 `x y width height type` 决定源坐标与形状（circle/rect/roundrect）。
- `relation` → 边，`subtype@name` 为 inhibition/repression 时记为抑制，否则激活。
- 顶层 `reaction` 的 substrate→product 只在两端都在同图时补边。
- 一个文件包含多个 `<pathway>` 时拆成多个图稿，按 `number` 命名。

## SVG

- 图形元素（rect/circle/ellipse/polygon）与 `<text>` 按最近距离配对，得到「形状 + 标签」。
- `viewBox` 作为画布；`<line>` 只计数为边，`marker-end` 存在时记为激活。
- 这是近似解析：配对可能错，报告在 `notes` 里写明。

## node-link JSON

- `nodes`/`objects`/`entities`/`elements` 与 `edges`/`links`/`relations`/`connections`。
- 节点取 `label`/`name`/`text`/`title`/`value` 作标签，`type`/`role`/`kind`/`category` 作角色，`x`/`cx`、`y`/`cy`、`w`/`width`、`h`/`height` 作几何。
- 边取 `source`/`from`/`src`/`start`/`parent` 与 `target`/`to`/`dst`/`end`/`child`；也接受 `[a, b, label]` 三元组。
- 顶层若含 `figures` 且元素带 `nodes`，按图拆分。

## CSV / TSV

- 一行一个对象。标签列按 `label|name|node|object|item|term` 匹配，缺省第一列。
- 角色列 `type|role|kind|category|class|group`；父列 `parent|source|from|src|belongs` 生成边。

## 文本 / DOT

- 形如 `A -> B [label]` / `A → B` / `A | B` 的行生成边；少于两条边视为不是图，不建图稿，避免把普通文本误读成图。

## 失败处理

- 文件读不出或解析抛错：记 `run_log.jsonl`，跳过该文件，不中断整条管线。
- 全部素材都解析不出图稿：`status: partial` + `no_figure_material`，不画图。
