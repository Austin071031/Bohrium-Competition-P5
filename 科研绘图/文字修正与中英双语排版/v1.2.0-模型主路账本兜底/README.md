# v1.2.0-模型主路账本兜底

父版 `v1.0.0-文字真值账本` 平台终分 **97**；`v1.1.0-四维闭环` 因收紧匹配/核验闸门回退到 **90**。本版**恢复父版 97 分的匹配与核验语义**，并把题面要求的“指导 AI 调用生图模型”提为**主路**：模型按精确 prompt 改图 → 独立审计 → 不合格用确定性账本修复。双语行栈、字号只做渲染与建议记录，不做硬闸门。

## 五步闭环

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/ledger.py" inventory --input /input --work /app/work
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language bilingual --plan-only
python3 "$SKILL/scripts/ledger.py" prompt --plan /app/work/edit_plan.json \
  --out /app/work/image_edit_prompt.txt --mode final
#   调用 resources.yaml 声明的生图/改图工具 -> /app/work/figure.png
python3 "$SKILL/scripts/ledger.py" model-check --plan /app/work/edit_plan.json
#   不合格则: apply [--base 干净底片] + verify
python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

## 相对父版/v1.1.0 的取舍

- **恢复**：OCR 默认 eng、整串命中宽松回退、`min_scale=0.82`、核验只要求 新墨+字库覆盖+语言（父版 97 语义）。
- **新增（只增不减）**：`prompt`(final/clean)、`model-check`（模型产图独立审计）、`apply --base`（干净底片）、双语显式两行（逐行字体/副行比例/顺序）、`min_font_size`/overflow 仅建议记录。
- **安全修正**：en/preserve 目标不被词表误译；整串 rewrite/delete 有完整命中时丢弃短节点相似命中，无完整命中时回退父版宽松命中（不丢定位）。
- **移除（v1.1.0 的回退源）**：原子标签 0.85 硬覆盖、min_font_size 硬下限、overflow 硬失败、强制两行标题。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：五步闭环、语言锁、模型主路、审计与修复、交付契约 |
| `scripts/ledger.py` | inventory/build/prompt/model-check/apply/verify/finish |
| `references/ledger-rules.md` | 规则、模型路径、核验语义与限制 |
| `examples/minimal/` | 中英双语合成示例（运行时生成 PNG） |

## 依赖

Python 3、Pillow、numpy；tesseract（中文源图加 `chi_sim`）；fontTools 验证字库覆盖。生图/VLM 工具以 `environment/resources.yaml` 为准；无模型时走确定性路径。
