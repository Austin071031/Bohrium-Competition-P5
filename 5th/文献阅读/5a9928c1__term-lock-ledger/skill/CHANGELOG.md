# CHANGELOG

## 1.0.1

- 术语表改为 `references/glossary.json`。提交包不再携带 `.tsv`。

## 1.0.0

- 从真实原文建立术语账本并锁定中文译名。
- 标题、摘要、正文、图注、结论中的同一术语回填同一译名。
- 数字、单位、引用和公式保持原样。
- `result.json` 写入 `case_id` 与 output_contract 字段，残留未译词标为 partial。
