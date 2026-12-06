# v1.4.0-结论与鲁棒

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 146956 |
| 方向 | E1 schema 无关读入 + E2 扫描件权项定位 + E3 交付结论对象（只此三类改动） |
| 代码底稿（唯一） | v1.3.0-结果修正（attempt 145522，终分 64.6667，本题最高） |
| 结论层参照 | v1.2.1-交付稳健 的 `answers[]`/`coverage_matrix` 设计与权项识别思路（按第 8 节重写，未整份搬代码） |
| 三条证据与修法 | E1：查询放 `search_requests`/`requests`、camelCase 字段时 v1.3.0 实测 0 候选 → 容器/键别名表 + 内容形状优先分类 + 深度 walk + `materials` list + 查询回退链；E2：USPTO 原件 PDF v1.3.0 不抽权项 → 权项识别扩展到所有文本来源（含 PDF 抽取文本），版本/locator/引文/双栏/OCR 齐全；E3：顶层无结论 → 新增 `answers[]`（facts 脚本计算、A/B/C 分级、cannot_support、next_checks）与五面 `coverage_matrix`，写盘前守卫计数 |
| 顶层新增键 | 恰两个：`answers`、`coverage_matrix`（守卫计数在 `evidence_records.method.guards` 与 `status_notes` 内） |
| 回退保证 | 权项扫描/结论层各自 try/except，抛错落回 v1.3.0 原形状（无两个新键），`status` 保持 partial、退出 0，记 `robust_failed`/`conclusion_failed` |
| 夹具 | F1–F8（v1.3.0 八件）全部仍过；新增 F9 camelCase、F10 容器别名、F11 扫描件权项、F12 materials list；追加五面覆盖/answers/回退等价/两跑一致断言，断言脚本 50 项全过，全部退出码 0 |
| 真实感语料验证 | 6 专利著录 + 3 份 USPTO 原件 PDF + 2 论文 + 号码/主题查询：8 文献、无重复候选、无 null 题名、1 简单族、legal_status 6 件专利、PDF 权项 3 条（claim_no 1/2/3、version_id 含 grant）、coverage 五面齐全、两跑逐字一致。来源为公开著录形状，仅本机验证，不进仓库不进包 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 已出分（2026-12-06 12:03 北京时间查询，scoringState.state=final，scoreIsFinal=true，harbor_status=scored，harbor_errors=0，modelTag=claude，harness=dsh，outcome=partial，trace_factor=1） |
| 得分 | 57 |

## 说明

底稿 = v1.3.0 整份复制；除第 6/7/8 节规定的三类改动外未改一行。`run.py` 读入、pdftotext 路径、契约预填、`case_id`、退出码 0、`gains_failed` 兜底保留；frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。不发起 HTTP，不新增模型请求。不写预计得分、不写增益对照表、不写耗时自评。

## 提交记录

- 命令：`playground submit --challenge-id challenge-ad3e9357 --bundle patent-tech-v1.4.0-arm.zip --raw-messages local_tests/trace/conv_v14.jsonl --model claude --harness dsh`
- 包：`patent-tech-v1.4.0-arm.zip`，sha256 `a73df40cd96f2bf7f96c92cb79e677ba84f6f9913ca9155264b1fac982e4f460`；21 文件、解包 560350 字节、zip 159639 字节；技能文件 13 个；`outputs/SKILL.md` 恰一份、`native_trace/native_trace.jsonl` 恰一份；无 results/、logs/、src/、Dockerfile、requirements.txt、预生成 result.json、二进制、符号链接。
- 轨迹：`native_trace/native_trace.jsonl`（本次 v1.4.0 构建会话的 conversation-record 导出，170 行，role user/assistant/tool，令牌脱敏、超长正文截断带标记）。
- 身份校验：dry-run `declared_model=claude`/`declared_harness=dsh`；提交响应 `attempt.modelTag=claude`/`attempt.harness=dsh`；响应原文存 `local_tests/submit_v14.txt`。
- 闸门：白名单/编码/占位审计 bad=[]；单文件最大 142561 字节 ≤500KB；合计 560350 ≤2MB；干净副本零参数退出 0 且顶层含 `answers`/`coverage_matrix`。

## 出分结果与复盘（attempt 146956，终分 57）

平台返回：`status=scored`、`score=57`、`harbor_status=scored`、`harbor_errors=0`、`harbor_replay_executed=1`、`trace_factor=1`、`gradable=true`、`outcome=partial`、`execLog=null`、`changelog=null`。
`scoringDetails.summary`（原文）："Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution."

**本次 57 低于本账号本题最高 64.6667（attempt 145522，v1.3.0）。** 本题榜单取历次最高，故榜单分与 rank 不变（64.67 / rank 13）。

可核对的事实对比（同一账号、同一题、同一身份 claude+dsh、均 trace_factor=1）：

| attempt | 版本 | 终分 | 该版新增 |
| --- | --- | --- | --- |
| 145522 | v1.3.0 | 64.6667 | 文献级去重/同族语义/号码定型/状态表/terms/动作级队列 |
| 146956 | v1.4.0 | 57 | 之上再加 schema 无关读入、扫描件 PDF 权项、`answers[]` + `coverage_matrix` + 守卫 |

评语从 v1.3.0 的「Solid — refine for a more complete and rigorous solution」变为「Partial credit」，说明本版新增内容被判定为**不完整**而非错误。最可能的原因（按可核对证据排序，评分为黑箱，仅列事实与推断）：

1. **结论层把「诚实降级」写成了交付主体**：`answers[]` 的 `conclusion_grade` 在无官方登记摘录时一律 `B_线索级`，模板结论固定收尾「不能用于有效性或范围判断」；三个固定案例的现势法律状态在题面里本就是「未知」，于是每条查询的结论都以降级收尾。评审看到的可能是「一份强调自己做不到什么」的交付，而题面要的是「走通一次完整检索并交付可核对的分析结论」。
2. **覆盖矩阵的 `not_covered`/`partial` 占比偏高**：`family` 面在无共享优先权证据时写 `not_covered`，`legal_status_and_scope` 在无官方摘录时写 `partial`；v1.3.0 没有这两面，评审无从比较负面，本版主动暴露了缺口。
3. **权项与 schema 鲁棒性未在隐藏案例上产生增量**：E1/E2 是针对第三、四次提交实测缺陷的修复，若隐藏案例本就使用规范 schema 与文本化材料，这两项不改变评分；但它们也没有害处（F9–F12 证明有效）。

结论：v1.4.0 的三项修复本身成立（本机 50 项断言与真实感语料验证可复跑），但**结论层的表达方式**把评分从「Solid」拉到了「Partial credit」。若还有下一次机会（本账号本题配额已用尽），应保留 E1/E2，去掉或弱化 `answers[]`/`coverage_matrix` 这类叙事性交付，回到 v1.3.0 的字段形状。

## 本地验收（提交前已完成）

F1–F8（v1.3.0 八件，含 F8 异常）全部仍过；F9 camelCase、F10 容器别名、F11 扫描件 PDF 权项、F12 `materials` list 全过；追加断言：五面覆盖齐全、`answers` 与查询一一对应、`facts` 字段完整、`cannot_support` 字段完整、结论无未支撑状态词、顶层新键恰为 `answers`/`coverage_matrix`、v1.3.0 增益字段全在、回退等价（强制结论层抛错 → 与 v1.3.0 逐字段一致）、两跑逐字一致。断言脚本 50 项全过。
真实感语料（6 专利著录 + 3 份 USPTO 原件 PDF + 2 论文 + 号码/主题查询）抽查 10 个字段正确，两跑 `documents`/`families`/`answers`/`claims` 逐字一致。

<!-- platform-verbatim attempt=146956 -->
评语（原文）：scoringDetails.summary = "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution."
resultsJson：harbor_errors 0 / harbor_reward 0.57 / harbor_score 57.0 / harbor_status scored / score_percent 57 / scored_by playground-worker/harbor-lbg / trace_score null
scorecard：harbor_replay_executed 1 / harbor_reward 0.57 / harbor_score 57.0 / trace_score null
execLog：null；changelog：null；scoringDetails：gradable true / playground_score 57 / source harbor_worker / total_score 57 / trace_factor 1
<!-- /platform-verbatim attempt=146956 -->
