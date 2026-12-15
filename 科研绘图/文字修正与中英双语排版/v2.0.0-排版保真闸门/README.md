# v2.0.0-排版保真闸门

`label-render-preserve` 把已确认文案排进原图，并以像素审计证明非目标图形没有变。重心是**下游渲染工程**：字库量测、槽位换行、双语行栈、长标题两行、阈值删除、可选生图模型的干净底片合成，以及保护框/编辑区外/重叠/残墨审计。

## 一条命令（示例）

```bash
python3 examples/minimal/run_example.py --outdir /tmp/g04-v2-example
```

## 生产流程

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/layout.py" skeleton /input/original.png \
  --plan /app/work/skeleton_plan.json --case /input/case.json \
  --font-rules /input/font_rules.json --language preserve
# 人工根据 task.md/terms.json 写 /app/work/labels_map.json
python3 "$SKILL/scripts/layout.py" resolve --map /app/work/labels_map.json \
  --plan /app/work/plan.json
python3 "$SKILL/scripts/layout.py" render --plan /app/work/plan.json
python3 "$SKILL/scripts/layout.py" audit --plan /app/work/plan.json
python3 "$SKILL/scripts/layout.py" finish --case /input/case.json \
  --plan /app/work/plan.json --output /app/output
```

有生图/改图模型时，只让它产出**干净底片**（旧字区域可合成），再：

```bash
python3 "$SKILL/scripts/layout.py" compose --plan /app/work/plan.json \
  --candidate /app/work/candidate.png --out /app/work/base.png --mode masked
python3 "$SKILL/scripts/layout.py" render --plan /app/work/plan.json --base /app/work/base.png
```

模型写的文字不作为最终文字；最终文字由本 Skill 用已确认字符串重排，避免语言版本、符号和限定语漂移。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：确认 map 边界、尺寸/槽位/保护框、审计闸门 |
| `scripts/layout.py` | skeleton / resolve / render / audit / compose / finish |
| `references/layout-audit.md` | map 字段、混排字体量测、换行/缩字规则、审计阈值、契约 |
| `examples/minimal/` | 纯文本合成示例：长标题两行、同图双语、中文标签、阈值删除、保护箭头 |

## 输入/输出

输入 `/input/original.png`、`task.md`、`case.json`、`font_rules.json`，可选
`terms.json`；经调用方确认的 `labels_map.json` 是唯一文案来源。交付
`/app/output/figure.png`、`labels_check.json`、`result.json`，中间文件在 `/app/work`。

示例为本地合成数据，不是官方案例。测试包只含 UTF-8 文本，运行时才生成 PNG。
