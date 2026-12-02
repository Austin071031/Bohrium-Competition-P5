# CHANGELOG

## v1.0.0-探针

本版本是文献翻译的最小可运行骨架，不加术语表锁定、长文续译、数字公式核验或译文质量检查。

- 一条命令从 `/input/case.json` 解析材料路径，提取 PDF 文字层或 UTF-8 文本，按页和空行切段。
- 在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、段落级双语对照槽位、证据、运行状态和不确定性。
- 译文不由本骨架生成；槽位标记为 `untranslated`，结果为诚实的 `partial`，并写明缺什么。
- 父版本：无。
