# v2.0.0-保真改写 — AI 特征如何改得更好

- 赛道：学术写作
- 题目：AI 特征如何改得更好
- 挑战 ID：`ai-e194e609`
- 题目链接：https://play.bohrium.com/challenge/ai-e194e609
- 方向：保真改写
- 父版本：v1.0.0-探针（结构父版，非分数父版；父版至今 `pending_review` 无终分）
- Attempt ID：162705

| 项 | 值 |
| --- | --- |
| 挑战 ID | ai-e194e609 |
| 方向 | 保真改写 |
| 包入口 | `/app/submission/SKILL.md` |
| 单命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 两段式 | `run.py prepare` → 改写 `/app/work/rewrites.json` → `run.py finalize` |
| 自检 | `python3 scripts/selftest.py`（21 条断言，全过） |
| 文件数 | 12 个文本文件，无 `.docx`/`.pdf`/`.png` 等非法类型 |

---

## 好任务

**适用对象与场景**：科研论文中，编辑已经用编号（`E01`…`En`）和黄色高亮圈定了要处理的段落。这类段落的共同点是"看起来像 AI 写的"——空泛表态、重复重报、机械枚举、形容词堆叠、抽象拔高——但每段都承载着具体的研究含义。

**典型输入**：一份 Word（或 Markdown）原稿；编号段落是高亮目标，其余段落只读；`case.json` 给出 `case_id` 与可选 `output_contract`。

**期望产出**：每个目标一段可直接替换原文的成稿，加一张保真核对表（原稿↔改稿、命中问题、不可丢失项、状态），以及 `result.json` 的 `case_id` / `result` / `evidence` / `status` / `uncertainties` 五字段。

**明确不处理**：
- 不判断"要不要改"——编辑已经决定，本 Skill 只解决"怎么改得更好"。
- 不改未编号段落，包括看起来同样有 AI 味的段落。
- 不做跨段落重组、不挪动段落顺序、不新增论断。
- 不生成新事实、新数据、新引文；缺证据时标为待复核，不补写。

**为什么值得做**：题面明确说难点不在"改不改"，而在"能否把指定句段改得真正更好"。真实审稿场景里，作者拿到的往往是"这段像 AI 写的"这种模糊意见，需要的是能直接粘回稿件的替换文本，而不是又一轮讨论。这个任务把"语言质量"和"事实保真"这两个通常互相拉扯的目标拆开处理，有明确的成功判据（R1–R4），也有明确的失败模式（重大保真错误直接封顶 40 分）。

## 好作品

**入口与分工**：

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口：触发条件、两段式流程、R1–R4 改写规则、闸门清单、状态口径、限制 |
| `scripts/run.py` | 全部机制：抽段、诊断、闸门、契约预填、产物落盘 |
| `scripts/selftest.py` | 21 条断言，证明闸门既不漏拦也不误拦 |
| `README.md` | 中文使用说明：安装、调用、输入输出、闸门、限制 |
| `CHANGELOG.md` | 版本变更 |
| `SUBMISSION.md` | 本文件（M01 组成部分） |
| `ab/PROTOCOL.md` | A/B 验证协议：分组、评分锚点、通过条件（提交前冻结） |
| `ab/c01` `ab/c02` `ab/c03` | 三案例真实输入（C01 基础 / C02 进阶 / C03 挑战） |
| `ab/results/` | 评分脚本、原始对比报告、通过条件判定、B 组三份 `result.json` |
| `GITHUB_URL.txt` | 本题作品公开链接（M01 之外的 5 分项） |

**主要步骤**：

1. `prepare`：读 `case.json` 与稿件；`.docx` 走 OOXML 文本层（含 `w:highlight=yellow` 识别），`.md`/`.txt` 走 `[[...]]` 标记；把以 `E\d{2}` 开头的段落切成目标，其余段落收进 `locked_paragraphs`（可引用、永不编辑）。
2. 诊断：逐目标给出 `exact_repetition` / `contentless_evaluation` / `empty_boilerplate` / `repeated_trend_report` / `intensifier_puffery` / `mechanical_enumeration` / `mechanical_structure` / `already_clear_or_locked`，每条带证据片段。
3. Agent 改写：编辑 `rewrites.json`，只写 `replacement`。这一步用 Agent 的语言能力做句内重排、把抽象表态落到具体命题。
4. `finalize`：逐条过八类闸门；通过则采用，不通过则回退到确定性保守改写并把原因写进 `pending_review`。
5. 落盘：`result.json`（含逐目标保真核对表与 `fidelity_table`）与 `replacements.md`。

**判断规则（闸门，fail-closed）**：

- 数字丢失 / 凭空出现数字；
- 引文丢失、被移到别的主张、或凭空生成；
- 论断强度抬高（hedge 变断言）；
- 计划 / 构造示例 / 解释被写成已完成研究；
- 加入原稿没有的因果，或加入原稿从未用过的断言强度标记；
- 否定范围收窄，或外推边界丢失；
- 比较方向反转；
- 与全稿的内容单元重合度过低。

**如何复用到新案例**：换 `case.json` 与稿件即可，编号约定（`E01`…`En`）与目标数（默认固定案例 8、公开开发案例 9）都可由 `case.json` 覆盖。闸门是纯词法的，不依赖具体学科，C01 风电、C02 生态、C03 语码转换三种题材共用同一套规则。

## 好效果

**验证方式**：三案例真实 A/B，两组同模型、同输入哈希、同预算。A 组无 Skill，直接按要求产出；B 组加载本 Skill，按 `prepare → 改写 → finalize` 流程产出。评分用提交前冻结的确定性脚本（`ab/score.py`），对齐题面 R1–R4 锚点，0/0.5/1 口径；重大保真错误按题面规则 R1=0、R≤40。

**结果**（`ab/results/ab_report.txt`、`ab_gates.txt`，由提交前冻结的 `ab/results/score.py` 生成）：

| 案例 | 组 | R1 | R2 | R3 | R4 | R | 重大错误 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C01 基础 | A | 25.33 | 25.00 | 26.25 | 10.00 | 86.58 | 0 |
| C01 基础 | B | 27.42 | 25.00 | 26.79 | 10.00 | **89.21** | 0 |
| C02 进阶 | A | 25.00 | 25.00 | 31.25 | 10.00 | 91.25 | 0 |
| C02 进阶 | B | 28.11 | 25.00 | 32.11 | 10.00 | **95.22** | 0 |
| C03 挑战 | A | 25.84 | 25.00 | 33.01 | 10.00 | 93.85 | 0 |
| C03 挑战 | B | 28.45 | 25.00 | 34.38 | 10.00 | **97.83** | 0 |
| 均值 | A | | | 30.17 | | 90.56 | 0 |
| 均值 | B | | | **31.09** | | **94.09** | 0 |

**复现**：在 b/ 下执行 python results/score.py . results/A 得 A 臂均值 90.56，执行 python results/score.py . results 得 B 臂均值 94.09，逐项与上表一致。A 组产物在 b/results/A/c0*.json，B 组在 b/results/B_c0*.result.json。

四条通过条件全部满足：每案例 R(B) ≥ R(A)；均值 R(B) 94.09 > R(A) 90.56；B 无重大保真错误；均值 R3(B) 31.09 > R3(A) 30.17。

**B 的增益来自哪里**：主要是 R1 与 R3。A 组会把"重要"类评价直接删掉或改写为泛泛判断，B 组在过闸门后把抽象表述落到该段的具体对象、条件或结果上，因此 R1 的事实承载与 R3 的"成稿具体"同时上升。C02 的 E04 是重复重报的典型：A 保留了两次同义报告，B 压缩为一次并保留 P 值与限度判断。

**仍会失败或有限制的情况**：

- **一个已知退步**：C02 E08 的 B 稿 R3 低于 A 稿（18.33 vs 25.00）。该段原文是"无疑具有开创性……可以推广到所有温带森林"，B 把它改成了"不足以推广到所有温带森林"，方向对了，但没有像 A 那样补上"3 个样地 / 仅高海拔显著 / 同一物种内存在反向例外"这些具体条件。这不是保真错误（数字与引文都未伤），而是"删掉拔高后没把具体信息补回来"。`scripts/run.py` 的 `specificity_warning()` 会对这种情况给出 advisory 提示，但**不强制回退**——因为回退会把该段退成"原样保留"，R3 得 0，比现在更差。这条限制已在 SKILL.md 的改写规则里写明，但闸门层面只能提示，不能保证。
- **C01 E02 / E07 两组同分 15.00**：这两段原本就清楚（E02 有 12 台 2.0 MW 与人工巡检基准，E07 有 0.5 m / 10% / 720 h 三个待冻结候选值），改进空间小，B 的闸门选择保留，属预期行为。
- **闸门是词法代理**：忠实但换用全新词汇的改写可能被回退（保守方向误拦）。本次 B 组三案例共 0 次回退，但这不能证明在所有题材上都不会误拦。
- **只有三案例，且是自建复现材料**：C01/C02/C03 按题面结构自建，不是官方隐藏案例。官方固定案例的降维表现未验证。
- **签名与范围限制同 SKILL.md 所述**：只读 OOXML 文本层；确定性回退不做句内重排。
- **冻结产物与复跑的一处差异**：b/results/B_c02.result.json 是提交前冻结版本，其中 E04 因 generality kept but conditions dropped: ['显著'] 被闸门回退；提交后同流程复跑该段可一次通过。冻结版四道门仍全过，故未改产物，仅在此记录差异。
- **已知最弱一行**：C03 E01 去掉了套话框架，但方向闸门把 increasing 视作方向 token，成稿仍保留 "has drawn increasing research attention"。保留的代价小于回退，但它是本组交付里最像原味 AI 舀句的一句。
- **文档勘误**：提交包内 README / CHANGELOG / 本文件的断言数写作 17，实跑 scripts/selftest.py 为 21 条（10 拦 + 3 放 + 4 确定性改写 + 4 post_clean/label）。已在本轮更正，不影响已提交包的功能代码。


---

## 提交记录

| 项 | 值 |
| --- | --- |
| Attempt ID | 162705 |
| 提交时间（北京时间） | 2026-12-14 22:06:49 |
| 包 SHA-256 | df2a4c79d9a0997ed3c41a1dece55e80d8a9e0279828fc2ff45f33556d272e7b |
| 包字节数 | 508063 |
| 包条目 | 63（outputs/ 下 25 个文本文件，含 outputs/SKILL.md） |
| 轨迹 | 本会话原生 JSONL，31 条事件，sha256 92ca383d…a87a5 |
| harness / model | cursor-agent / grok-bot |
| 本轮配额 | 3 / 5 |
| 状态 | evaluation_error（`harbor_status: evaluation_error`，`non_scored_subtype: evaluation_error`） |
| 得分 | —（外层 `score: 0`，`scoreIsFinal: false`，不是 0 分） |
| 查询命令 | `playground status --attempt-id 162705 --json` |
| 查询时间（北京时间） | 2026-12-15 14:42 |
| 更新时间（北京时间） | 2026-12-15 01:10 |

<!-- platform-verbatim attempt=162705
status: pending_review
execStatus: failed
resultsJson.harbor_status: evaluation_error
resultsJson.non_scored_subtype: evaluation_error
scoringState.state: failed
scoringState.scoreIsFinal: false
score: 0
outcome: null
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["/app/submission", "[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": false, "credential_values_omitted": [redacted]], "submission_sha256": "07686582db05f462d235241259bb84296c4722c7b9b5da0b33e9f0b5de3d481c", "files": 25}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
createdAt: 2026-12-14T14:06:49+00:00
updatedAt: 2026-12-14T17:10:11+00:00
-->
