# CHANGELOG

## 1.0.0

- 用词框检测双栏并按左栏后右栏输出阅读顺序。
- 隔离跨页重复的页眉页脚。
- 正文 token 保持逐字，不补写读不出的字。
- `result.json` 写入 `case_id` 与 output_contract 字段，缺文字层时诚实 partial。
