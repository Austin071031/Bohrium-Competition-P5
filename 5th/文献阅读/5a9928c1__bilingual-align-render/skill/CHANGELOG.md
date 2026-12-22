# CHANGELOG

## 1.0.0

- 按页切段并分配稳定 `para_id`。
- 保留段内句子边界，输出双语 Markdown 与 HTML。
- 覆盖检查报告漏段、重复、空译和错序。
- `result.json` 写入 `case_id` 与 output_contract 字段，覆盖失败时诚实 partial。
