# v1.0.0-文字真值账本

`bilingual-label-ledger` 把“图里到底该写什么”先做成一份可核对的账本，再对原图做确定性重贴。它处理错字、缩写、科学符号与单位、按确认词表转中文/双语、长标签和阈值删除；不改图的结构。

## 一条命令

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/ledger.py" inventory --input /input --work /app/work
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language zh
python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

词表案例用 `build --terms`；定点错字用 `--pair "MAPs=>MMPs"`；公式/长标签用
`--rewrite`；删除用 `--delete`。`--auto-task` 可以从 task.md 中保守提取引号对、
“将 A 改为 B”和表格行，先加 `--plan-only` 审查更稳。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：语言锁、词表唯一真值、场景命令、核验与交付契约 |
| `scripts/ledger.py` | 唯一的执行管线：inventory → 构造账本 → OCR 定位 → 重贴 → 回读 → finish |
| `references/ledger-rules.md` | 词表解析、符号保真、OCR 兜底、labels_check 字段和限制 |
| `examples/minimal/` | 纯文本合成示例：英文流程图 + terms.json，运行时在临时目录生成 PNG |

## 输入/输出

输入 `/input/original.png`、`task.md`、`case.json`、`capability_scope.json`、
`font_rules.json`，可选 `terms.json`。中间文件在 `/app/work`，交付物在
`/app/output`（`figure.png`、`labels_check.json`、`result.json`）。`result.json`
包含 `case_id` 与所有 `output_contract` 字段，未完成项诚实标 `partial`。

## 依赖

Python 3、Pillow、numpy；tesseract 用于 OCR 定位与建议性回读；fontTools 用于
验证字库覆盖。没有 tesseract 时可以手写带 box 的 `edit_plan.json` 后执行
`apply` / `verify`。

示例是本地合成数据，不是官方测试案例。测试包只包含 UTF-8 文本；示例脚本运行
时才在临时目录生成图片。
