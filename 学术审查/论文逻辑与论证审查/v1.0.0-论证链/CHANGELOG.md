# CHANGELOG

## v1.0.0-论证链 — 第一次提交

本版本只做一条链：`prepare → 立场/证据/章节判读 → fail-closed 闸门 → finalize`。
不含空探针、预生成答案、自评分、白板或与基础 Agent 的分数差。

### 新增

- `SKILL.md`：英文；frontmatter 的 `name` 为 `logic-argument-audit`，`description`
  写明触发条件、第一条命令与输出；正文给一条命令、四步流程、输入输出表、
  立场/规则/严重度摘要、截断处置与边界。
- `scripts/prepare_case.py`：清理上一次中间产物；PDF 三级抽取与扫描件降级；
  行号/页码/段落映射；六节识别；表格与图注；切句；立场六态、强度词梯、因果
  动词、引用/数字标记；承诺、锚点、同量候选；`task.md` 要求拆解；分六层建队，
  第一档上限 40 条、每批 8 条；`NEXT ACTION:` 播报。
- `scripts/check_evidence.py`：fail-closed 闸门；八字段、逐字引文、定位解析、
  立场防线、严重度三问、建议三式、枚举与组合、规则表、`case_id`、批次覆盖、
  `changes` 对账、截断诚实。
- `scripts/finalize_result.py`：合并批次、契约同义透传、四态覆盖、四组链接、
  `result.json` 固定排序、`review_report.md` 同源渲染。
- `scripts/selftest.py`：正例全链、三条 finding、四类负例、反证锚点越界、
  对账不一致、三次确定性、无稿件、截断变体、四种退化输入。
- `references/` 八份：主张立场与强度、推理链七型、跨节四组、三判据严重度、
  定位语法、规则表、18 条失败模式、输出 schema。
- `examples/minimal/`：自造两页材料，首页标 `EXAMPLE`；含四个应报点与三个
  误报陷阱；`EXAMPLE_OUTPUT.md` 标“示意输出”；`examples/CASE_TEMPLATE.md`
  说明如何扩题集与本地回归。

### 设计取舍

- 不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 语义判断只由模型做；脚本只负责找齐、卡住、对账，不替模型下结论。
- 严重度按三判据回答落级，不按“读起来严不严重”；禁止整批同一级。
- 截断时只写 `partial`，未覆盖节写 `not_checked` + `truncated`，不声称全文审查。
- 全部文件为 UTF-8 文本，扩展名只有 `md`、`json`、`py`；无 `.jsonl`、无二进制、
  无符号链接、无 `__pycache__`。

### 验证

- 包自检十条：文件数、扩展名、单文件/合计字节、无符号链接、严格 UTF-8 与
  NUL、frontmatter、无占位词、脚本编译、selftest、空 findings 与三次确定性。
- `selftest.py` 退出码 0；示例夹具 27 条主张、第一档 38 条、六类齐全；
  三个误报陷阱的 stance 分类正确；最终 findings 无陷阱矛盾。
- 退化输入四类均写出 `result.json`：纯扫描 PDF、仅摘要、无讨论节、
  无 `output_contract`。无稿件写出 `status=failed`；截断变体写出 `status=partial`。
