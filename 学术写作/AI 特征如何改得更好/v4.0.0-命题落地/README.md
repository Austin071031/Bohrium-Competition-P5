# proposition-land

把编辑圈定的编号段改成可直接替换的成稿。重心是把抽象表态落到同一段里已经写出的具体命题，同时保住数字、引文、研究状态和论断力度。

## 用法

```bash
python3 scripts/land.py --input /input --work /app/work --output /app/output
python3 scripts/selftest.py
```

Harbor 默认路径就是 `/input`、`/app/work`、`/app/output`。脚本只依赖 Python 3.8+ 标准库。

## 输入

- `case.json` 或 `input.json`
- Word（`.docx`）、Markdown 或纯文本原稿
- 可选：`task.md`、`materials/`

## 输出

`/app/output/result.json`：`case_id`、`result.passages[]`（`target_id`、`replacement`、`fidelity_checklist`）、`evidence`、`status`、`uncertainties`。

## 限制

官方固定案例 Word 不在公开下载包里。`examples/synthetic/` 是合成示例。封闭词表以外的表态句会保留原句。
