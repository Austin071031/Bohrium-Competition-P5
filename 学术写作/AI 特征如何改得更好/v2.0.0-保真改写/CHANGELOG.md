# CHANGELOG

## v2.0.0-保真改写 — 2026-12-14

从 v1.0.0-探针的"只做空白与逐字重复清理"升级为真正的保真改写 Skill。

### 新增

- **两段式运行**：`run.py prepare` 抽目标并诊断，Agent 改写 `/app/work/rewrites.json`，`run.py finalize` 过闸门落产物。无参数单命令仍可用（等价 prepare + finalize）。
- **诊断层**：逐目标识别 `exact_repetition` / `contentless_evaluation` / `empty_boilerplate` / `repeated_trend_report` / `intensifier_puffery` / `mechanical_enumeration` / `mechanical_structure` / `already_clear_or_locked`，每条带证据片段。
- **八类保真闸门**（fail-closed）：数字增减、引文移动/丢失/编造、论断强度抬高、计划写成已完成、因果与断言强度新增、否定范围收窄、外推边界丢失、比较方向反转、全稿内容单元重合度过低。
- **保真核对表**：逐目标给出 R1 事实 / R2 证据 / R3 表达 / R4 交付四组字段，含原始与改写后的数字、引文、hedge 计数、操作列表、`must_not_be_lost`、`pending_review`、`status`。
- **段落级结构识别**：区分编号目标与只读段落；只读段落进 `locked_paragraphs`，可被引用但永不编辑。
- **Markdown 输入**：除 `.docx` 外支持 `.md`/`.txt`，`[[...]]` 标出高亮片段，便于本地与公开开发案例复现。
- **`replacements.md`**：按序输出的可替换正文。
- **`scripts/selftest.py`**：21 条断言（10 违约必拦、3 忠实必放、4 确定性改写必须通顺）。
- **确定性回退的语法护栏**：`_malformed()` 拒绝悬空连接词、顿号残句、CJK 占比骤降、`a and` 类断缝；两遍制（先允许删句，失败再退到只删标点段）。

### 变更

- 确定性清理改为**只删标点边界段与无命题整句**。v1 会删词内成分（如"声发射检测系统的可行性"→"声发射检测可行性"），v2 明确禁止子句内删词，句内重排交给 Agent。
- 状态口径细化：全目标原样保留也记 `partial`，不再报 `success`。
- 目标数支持 `case.json` 的 `expected_target_count` 覆盖（固定案例 8、公开开发案例 9 为默认）。

### 修复

- NFKC 归一化会把全角标点改写成半角，导致中文引导词模式失配；改为仅折叠空白。
- `It is worth noting` 类引导语缺 `to` 时原模式不匹配。
- 计划→已完成检测在"计划词被删、完成词新增"时漏判。

### 继承

- 父版 `v1.0.0-探针` 的 `case_id` / `result` / `evidence` / `status` / `uncertainties` 外层字段与 `output_contract` 预填约定。

## 提交后勘误（attempt 162705 之后）

- 文档中的断言数由 17 更正为 21（实跑 scripts/selftest.py 输出 21 条 PASS）。仅文档更正，scripts/ 未改。
- 补记 b/results/B_c02.result.json 冻结版 E04 曾被闸门回退（显著 条件丢失）的差异。
- 补记 C03 E01 方向闸门对 increasing 的处理是最弱一行。
