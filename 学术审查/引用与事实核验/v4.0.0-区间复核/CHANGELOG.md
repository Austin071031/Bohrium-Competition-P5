# CHANGELOG

## v4.0.0-区间复核 — 第四次提交

父版为 v3.0.0-算证核验（attempt `151249`，72.3333 分）。本版只加一条得分点，
不动题面、交付契约与既有六类判读。

### 新增

- `prepare_case.py` 新增第五个证据工件 `interval_conflicts.json`：把 `估计值(下限, 上限)`
  形式拆成“估计值 + 它自己的 95% 区间”，同一估计值在两节出现两个不同区间即命中，
  每条带 `estimate`、`intervals`、`sections`、`locators`、`contexts`、`status`。
  与 `numeric_conflicts.json` 的分工：后者只在**数值变了**时命中，前者在**估计值未变、
  区间变了**时命中，两件互不替代。
- `build_queue` 新增第一档 `interval_conflict` 条目（规则 `NUM-02`，类别 `fact`，
  与跨节数字同挂 `cross_numbers` 链接）。
- `check_evidence.py` 把 `interval_conflict` 并入 `check_conflict_block`：必须有 `also_at`
  第二锚点，否则 `conflict_needs_second_anchor` 退出码 1。
- `references/rule-registry.md` 新增 `NUM-02`（cap `major`，不能判“哪个区间才对”，
  因为原始数据不在输入内）。
- `SKILL.md`/`output-schema.md`：工件表由四个改五个，机器核对块补 `interval_conflict`。
- `selftest.py` 新增区间复核正负例：同一估计值两区间必命中（且进队列），
  同一估计值同区间不得算冲突。

### 相对 v3.0.0 的判分点对应

| 评分点 | v3 怎么来 | v4 怎么来 |
| --- | --- | --- |
| 实际效果·正确性 | 同量取不同值才报 | 同一估计值带两个不同 95% 区间也报，摘要↔正文表这类高频不一致可核 |
| 使用增益·质量增益 | 跨节数字冲突（数值变化型） | 增加“数值不变、区间变化型”，召回提高而误报仍为 0（真实论文实测） |
| 创新增益·新增能力 | 四值引用判定 + 设计错配 | 估计值↔区间对齐，基础 Agent 的“数值变了才算冲突”看不到这一类 |

### 真实案例验证（`_ab4/ab_run.py`，不是平台白板）

- 样本：一篇开放获取实证论文（Hypertension/夜班/BMI，跨节含 4 张区间表）。
- 金标准：人工读取摘要与正文表，确认 3 处“同一估计值、两个不同区间”
  （`1.09`、`1.18`、`1.28` 的总效应区间摘要与表 1 不一致）。
- 对照：父版 `numeric_conflicts`（数值变化型）在样例上命中 0；本版 3/3 命中，误报 0。
- 断言：`_ab4/ab_run.py` 召回与精度均须 100%，任一不达标退出码非 0。

### 设计取舍

- 不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 只对齐 `est (lo, hi)` 这一种常见写法；`95% CI a to b` 的叙述式留给模型判读，
  由闸门的逐字引文与 `also_at` 兜底。`shortcut:` 见 `interval_conflicts` docstring。
- 语义判断仍只由模型做；脚本只负责算齐、卡住、对账。

## v3.0.0-算证核验 — 第三次提交

父版为 v2.0.0-引证核验（attempt `150926`，69.3333 分）。本版不动题面与交付契约，
只把 v2 里由模型“凭记忆算与搜”的三件事改成脚本先算、模型只判，并且把结论卡进闸门。

### 新增

- `prepare_case.py` 新增四个证据工件，每件都带稳定 id 与状态：
  - `stat_checks.json`：S1 百分比对 k/n、S2 区间中心、S3 估计值是否落在自己的区间内、
    S4 统计量+df 反推 p（t/χ²/F/z，自带不完全 beta 与不完全 gamma 实现）、S7 p 与区间是否同向、
    S8 表行合计、S9 比例越界、S12 百分数与比例口径。
  - `numeric_conflicts.json`：同一指标名在两节取不同值；指标名必须与数字相邻（24 字符内），
    `95% CI` 不计作测量百分比，避免无关百分比互撞。
  - `absence_scan.json`：伦理、知情同意、数据可得、资助与利益冲突、样本量估算、缺失处理、
    多重比较、注册、软件版本九要素；先拼接全文再匹配，避免跨行声明被误判为缺失。
  - `citation_contexts.json`：引用句与其绑定条目配对，记录条目标题里的研究设计、
    撤稿/更正/预印本信号、输入内可引段落，并标出“因果句引非因果设计”的错配。
- `check_evidence.py` 新增三类硬闸门：`recompute`（必须与脚本算出的状态和数值一致，
  不得把 inconsistent 说成 absent，也不得用 clean 结掉 inconsistent）、
  `absence`（verified + hits=0 + 全同义词表；有命中的要素不得声称缺失；零命中要素不得塞进 clean）、
  `conflict`（跨节冲突必须有第二个 anchor）、`citation.source`（输入内来源必须是条目行或已备段落）。
- `finalize_result.py`：`review_report.md` 增加“复算明细”“缺项举证”“引用判定”三张表；
  无批次时兜底写出完整 result.json（status=partial、全部 not_checked），避免超时直接 0 分；
  要求态按类别归并，修掉“有 finding 却全报 pass”的自相矛盾。
- `selftest.py`：新增两条负例（零命中要素不得 clean、有命中要素不得声称缺失）
  与两条不变量（引用句不得把自己当来源；样例必须每个要素都有声明）。

### 相对 v2.0.0 的判分点对应

| 评分点 | v2 怎么来 | v3 怎么来 |
| --- | --- | --- |
| 实际效果 | 模型自己发现算术不一致 | 脚本先算出不一致，模型只写判读与建议，平台核的值可复现 |
| 使用增益 | 提示词要求“去全文搜” | 零命中要素带同义词表与命中数，缺项结论可举证 |
| 创新增益 | 四值引用判定 | 四值判定 + 设计错配信号 + 输入内段落绑定 |
| 可靠体验 | fail-closed 闸门 | 闸门扩充到复算、缺项、冲突、来源四类；无批次也有合法产物 |

### 设计取舍

- 不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 语义判断仍只由模型做；脚本只负责算齐、卡住、对账，不替模型下结论。
- `p` 值容差取“最后一位的 1 个单位”（论文截断比四舍五入更常见），不再用半个单位。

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
