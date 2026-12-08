# CHANGELOG

## v2.0.0-引证核验 — 第二次提交

本版本只做一条链：`prepare → 立场/引用/证据判读 → fail-closed 闸门 → finalize`。
方向为“引用与事实核验”。不含空探针、预生成答案、自评分、白板或与基础 Agent 的分数差。

### 相对 v1.0.0-审证链 的转向

v1.0.0-审证链 把“先建 800+ 队列、再对快照 sha256 做硬闸门、来源不在输入即判失败”作为核心，
在真实评测中得 0 分。本版本放弃该设计，改为对齐评分细则的六类得分点，复用兄弟版本
`v1.0.0-论证链`（平台 73.33 分）的引擎结构，并把域模型换成引证核验。

### 新增

- `SKILL.md`：英文；frontmatter 的 `name` 为 `citation-fact-audit`，`description`
  写明触发条件、第一条命令与输出；正文给一条命令、四步流程、输入输出表、立场/引用判定/规则/
  严重度摘要、截断处置与边界。
- `scripts/prepare_case.py`：清理上一次中间产物；PDF 三级抽取与扫描件降级；行号/页码/段落映射；
  六节识别；表格与图注；切句；立场六态、强度词梯、因果动词；解析参考文献表，绑定 `[n]` 与
  `Author et al. (year)` 标记，输出 orphan/ambiguous/uncited；扫描撤稿/更正/预印本信号；
  同量数字分组；`task.md` 要求拆解；分六层建队，第一档上限 40 条、每批 8 条；`NEXT ACTION:` 播报。
- `scripts/check_evidence.py`：fail-closed 闸门；八字段、逐字引文、定位解析、立场防线、严重度三问、
  建议三式、枚举与组合、规则表、`case_id`、批次覆盖、`changes` 对账、截断诚实；引用支持类额外校验
  `citation` 对象（判定枚举、`support_gap`、来源 `access` 与逐字引文、外部来源不得带引文、不得编造
  DOI/arXiv/URL）。
- `scripts/finalize_result.py`：合并批次、契约同义透传、四态覆盖、四组链接（引用支持、引用绑定、
  承诺—交付、跨节数字）、`result.json` 固定排序、`review_report.md` 同源渲染。
- `scripts/selftest.py`：正例全链、五条 finding（引用过度、孤儿标记、来源撤稿、因果误用、承诺未交付）、
  七类负例、三次确定性、无稿件、截断变体、四种退化输入。
- `references/`：主张立场与强度、推理链七型、引用绑定与跨节对照、来源状态机、三判据严重度、
  定位语法、规则表（含 CIT-01..05、SRC-01..03）、通用 18 条 + 引用专用 5 条失败模式、输出 schema。
- `examples/minimal/`：自造材料，首页标 `EXAMPLE`；含应报点与三个误报陷阱（对照、假设、转述）；
  含一条在输入内的来源摘要，使“引用支持”判定可核。`EXAMPLE_OUTPUT.md` 标“示意输出”；
  `examples/CASE_TEMPLATE.md` 说明如何扩题集与本地回归。

### 设计取舍

- 不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 语义判断只由模型做；脚本只负责找齐、卡住、对账，不替模型下结论。
- 来源不在输入不再判失败：写 `undetermined` + `source_not_in_input`，状态 `to_recheck`。
- 严重度按三判据回答落级，不按“读起来严不严重”；禁止整批同一级。
- 截断时只写 `partial`，未覆盖节写 `not_checked` + `truncated`，不声称全文审查。
- 全部文件为 UTF-8 文本，扩展名只有 `md`、`json`、`py`；无 `.jsonl`、无二进制、
  无符号链接、无 `__pycache__`。

### 验证

- 包自检十条：文件数、扩展名、单文件/合计字节、无符号链接、严格 UTF-8 与 NUL、frontmatter、
  无占位词、脚本编译、selftest、空 findings 与三次确定性。
- `selftest.py` 退出码 0；示例夹具 21 条主张、第一档 40 条、六类齐全、四条引用链路锚点齐全；
  三个误报陷阱的 stance 分类正确；最终 findings 无陷阱矛盾。
- 退化输入四类均写出 `result.json`：纯扫描 PDF、仅摘要、无讨论节、无 `output_contract`。
  无稿件写出 `status=failed`；截断变体写出 `status=partial`。
