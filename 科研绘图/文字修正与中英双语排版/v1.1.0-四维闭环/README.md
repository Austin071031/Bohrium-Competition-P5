# v1.1.0-四维闭环

父版 `v1.0.0-文字真值账本` 平台终分 97/100。本版不改变“文字真值账本”的方向，只补齐四个评分维度里容易丢分的闭环：语言/OCR、双语与字号排版、原子标签防误伤、可选的生图模型干净底片。

## 一条命令

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/ledger.py" inventory --input /input --work /app/work
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language bilingual
python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

词表案例用 `build --terms`；定点错字用 `--pair "MAPs=>MMPs"`；公式/长标签用 `--rewrite`；删除用 `--delete`。`--auto-task` 可以从 task.md 中保守提取引号对、“将 A 改为 B”和表格行，先加 `--plan-only` 审查更稳。

## 本版新增

- **多语言 OCR**：`--ocr-lang auto` 在有 `chi_sim` 时合并英文与中文 OCR；纯英文图仍以 `eng` 为准。
- **双语行栈**：`--terms ... --language bilingual` 或 `--rewrite $'OLD=>中文\nEnglish'` 生成显式两行，读取 `bilingual_order`，副行默认 0.86，逐行选字体。
- **字号与断行**：遵守 `min_font_size`；长标题强制平衡两行，中文优先在标点处断句；`labels_check` 记录每行字号与 `min_font_size_ok`。
- **原子标签匹配**：整串 rewrite/delete 要求覆盖目标至少 85%，短节点不会被长标题的相似匹配误伤。
- **模型干净底片**：读取 `environment/resources.yaml`；`prompt` 生成精确 clean-plate 提示词，平台生图工具产出底片后用 `apply --base` 重贴确定性文字，再 `verify`。没有模型或底片不合规时使用纯确定性路径。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：语言锁、词表唯一真值、OCR 原子标签、字体规则、双语行栈、模型干净底片、核验与交付契约 |
| `scripts/ledger.py` | 唯一执行管线：inventory → 构造账本 → OCR 定位 → 重贴 → 回读 → prompt/clean-plate → finish |
| `references/ledger-rules.md` | 词表解析、符号保真、OCR 兜底、labels_check 字段和限制 |
| `examples/minimal/` | 中英双语合成示例：英文流程图 + terms.json，运行时在临时目录生成 PNG |

## 输入/输出

输入 `/input/original.png`、`task.md`、`case.json`、`capability_scope.json`、
`font_rules.json`，可选 `terms.json`。中间文件在 `/app/work`，交付物在
`/app/output`（`figure.png`、`labels_check.json`、`result.json`）。`result.json`
包含 `case_id` 与所有 `output_contract` 字段，未完成项诚实标 `partial`。

## 依赖

Python 3、Pillow、numpy；tesseract 用于 OCR 定位与建议性回读（中文源图建议安装 `chi_sim`）；fontTools 用于验证字库覆盖。没有 tesseract 时可以手写带 box 的 `edit_plan.json` 后执行 `apply` / `verify`。

示例是本地合成数据，不是官方测试案例。测试包只包含 UTF-8 文本；示例脚本运行时才在临时目录生成图片。
