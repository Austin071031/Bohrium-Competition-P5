# 系列图的素材与风格统一

`series-figure-style-unifier` 把一个系列里的每张科研插图收进同一套视觉规则：同一个对象在任何一张图里画法一致，配色、字号、线宽只来自一份令牌，新增或替换一张图时沿用已确认的规则而不是重新发明。产出一张可编辑 SVG 加一张 PNG 预览，附 `style.json`、`asset_map.json`、`consistency_report.json` 和 `result.json`。

## 一条命令

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

参数：`--input DIR --output DIR --work DIR`、`--mode init|extend|replace`、`--no-png`。默认读 `/input`，写 `/app/output`。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：何时用、读什么、写什么、判断规则、限制 |
| `scripts/run.py` | 唯一的执行管线：解析 → 令牌 → 版面 → 渲染 → 核验 → 报告 |
| `references/materials.md` | 五类素材的解析规则与字段别名表 |
| `references/tokens.md` | 样式令牌的字段、取值来源与复用语义 |
| `references/checks.md` | 16 条自查项的含义、判定与失分含义 |
| `examples/minimal/` | 一个自备最小案例（真实 KEGG 片段），可复跑 |

## 输入容错

`case.json` 的字段名随案例变化，因此按别名读取：图稿清单可为 `figures` / `figure_list` / `figs` / `panels` / `targets`；样式可为 `style` / `theme` / `style_rules` / `design_tokens` / `reference_style`；契约可为 `output_contract` / `outputContract`。素材按内容识别，扩展名只是提示：KGML/XML、SVG、node-link JSON、CSV/TSV、文本边表都能进同一条管线。

## 复用语义

`--mode init` 从案例推导令牌；`--mode extend` / `replace` 读到输入里的 `style.json` 就直接复用，只渲染新增或替换的图，`style.json` 与 `result.json` 记录 `token_source` 与 `reused:` 来源。这样同一对象在不同版本之间不会换色换形。

## 诚实边界

- 没有可解析素材时写 `status: partial` 并说明，不画凭空捏造的图。
- 缺少光栅后端时记 `png_preview_unavailable` 并给出原因，不伪造 PNG。
- 契约字段无实测值时留 `null` 并在 `uncertainty` 写明原因，不留占位符。
- 不统计、不解释生物学含义，只负责一致性与保真。

## 版本

见 `CHANGELOG.md`。
