# CHANGELOG

## v1.0.0-复算审查单 — 第一次提交

本版本只做一条链：清点 → 抽统计事实 → 复算与缺项举证 → 判读 → 闸门 → 交付。
不包含空探针、预填答案、自评分或与基础 Agent 的对照表。

### 新增

- `SKILL.md`：英文，frontmatter 写触发条件与第一条命令；五步流程、输入输出、
  判定摘要、失败处置与边界。
- `scripts/prepare_case.py`：清理上一次中间产物；PDF 三级抽取与扫描件降级；
  行号/页码映射；章节与表格识别；数字候选与同量异组；`task.md` 要求拆解；
  三档分层队列；事实骨架；`NEXT ACTION:` 播报。
- `scripts/recompute.py`：R1–R14 确定性复算；逐字引文先校验；容差按
  `references/stat-recompute.md`；只输出算术状态，不写结论。
- `scripts/verify_absence.py`：A 表 15 个要素的术语白名单、设计类型适用性、
  `document`/`section`/`locator` 三种范围；输出 `verified`、`hits` 与命中定位。
- `scripts/check_evidence.py`：12 类 fail-closed 闸门，含逐字引文、定位边界、
  报告值回查、数值/缺项一致性、枚举与严重度组合、规则表上界、`case_id`、
  唯一性、计数对账、编造标识检出。
- `scripts/finalize_result.py`：合并批次、契约同义透传、固定键与覆盖表、
  `item_states` 对账、`result.json` 与 `audit_report.md` 确定性渲染。
- `scripts/selftest.py`：正例全链 + 负例断言 + 退化输入，退出码 0 才通过。
- `references/` 九份：审查协议、复算表、缺项举证、变量—模型表、严重度规则、
  报告规范映射、55 条规则表、25 条失败模式、输出 schema。
- `examples/minimal/`：自造两页材料，首页标 `EXAMPLE`；含五类可判点与一个
  "缺失值处理不在统计方法节"的陷阱；`EXAMPLE_OUTPUT.md` 标"示意输出"。
- `examples/CASE_TEMPLATE.md`：扩题集与金标准模板。

### 设计取舍

- 不领取 GitHub 公开链接 5 分；期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 不写预生成答案、不按标题或 DOI 硬编码结论、不写分数差。
- 全部 24 个文件为 UTF-8 文本，扩展名只有 `md`、`json`、`py`。

### 验证

- 包自检十条：24 文件、仅三种扩展名、无 500KB 以上文件、字节在余量内、无符号
  链接、全 UTF-8 无 NUL、frontmatter 合法、无占位词、脚本可编译、selftest 退出码 0。
- 四类退化输入均写出 `result.json`：纯扫描 PDF、仅摘要、双栏跨页表、中英混排。
