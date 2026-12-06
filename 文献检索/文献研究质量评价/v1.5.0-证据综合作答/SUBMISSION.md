# v1.5.0-证据综合作答

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-bace1c46` |
| Attempt ID | 148320 |
| 方向 | 证据综合作答：产物 = v1.4.0 全部（评价行逐行不变）+ `key_results`（每篇发现了什么）+ `证据综合`（合起来支持什么） |
| 父版本 | v1.4.0-锚定判准（attempt 145826，终分 75）← v1.2.0-判断落地（144575，75.3333）← v1.3.0-检索闭环（145603，66.6667）← v1.0.0-探针（137664，66） |
| 底稿 | `文献检索/文献研究质量评价/v1.4.0-锚定判准`（逐文件 diff 底稿） |
| GitHub 公开链接 | 不领（未写 `GITHUB_URL.txt`，仓库保持私有） |
| 得分 | 52.3333（resultsJson.harbor_score 52.333333，harbor_reward 0.52333333） |
| 提交身份 | 显式 `--model grok-4.7 --harness cursor-agent` + 本次会话真实轨迹 |
| 状态 | 已出分（status=scored / scoringState.state=final / scoreIsFinal=true） |

## 1. 四次对照实验的结论（本版为什么只改这一条轴）

| Attempt | 版本 | 终分 | 相对上一版改变的轴 | 结论 |
| --- | --- | --- | --- | --- |
| 137664 | v1.0.0-探针 | 66 | — | 无评价表 |
| 144575 | v1.2.0-判断落地 | 75.3333 | +可核验评价表 | **唯一一次提分：+9.33** |
| 145603 | v1.3.0-检索闭环 | 66.6667 | +检索层/区间/裁决/对照/文档 | 加结构：−8.67 |
| 145826 | v1.4.0-锚定判准 | 75 | +判准增量（其余锚定） | 打磨判级：±0 |

四次里，字段到位（v1.3.0）与判级更准（v1.4.0）都没有转化成分数；只有
「交付物种类」的改变得过一次分（v1.2.0 的评价表）。据此，本版把唯一的改动轴
放在从未交过的那一类交付物上：**回答案例的科研问题**。

旧产物从 v1.2.0 到 v1.4.0 都只交「每篇一张质量表」——有对研究的评判，没有研究
发现了什么，也没有「证据整体上支持什么」。题面要求的「检索并筛选与科研问题
相关的文献，输出可追溯的候选集、排序/筛选依据和遗漏说明」里的**结论**部分，
四版都没有交。本版补的就是这一块。

## 2. 本版唯一的改动轴与回归锁

产物 = v1.4.0 的全部 + 两块新产物。旧块一个字不动：

- `result.json` 顶层、`检索结果` 薄版五键、`证据记录` 四块、
  `状态说明` 六键：与 v1.4.0 相同。
- **回归锁（G1）**：F1–F13 全部 13 个夹具 + 4 篇真实材料的评价记录
  （`study_type`、`rows[]` 含 grade/quote/locator/rule_id/threshold、
  `overall`、`coverage_matrix`、`review_queue`、`resolution`、`exceptions`）
  与 v1.4.0 **逐字段相同**，差异 0 处。本版没有改任何判级、输入路径或契约键。
- 新增 `scripts/results.py`；`run.py` 只加接线（装配 + 合并 + 计数）；
  `recheck.py` 只加第 11 步重放；`appraise.py`/`checks.py`/`extract.py`
  逐字节未改。

### 2.1 `key_results`（每篇文献发现了什么）

- 结果块另读一遍同一份文件：`pdftotext` 默认阅读顺序（**不加** `-layout`）。
  评价层仍用 `-layout`（双栏论文里右栏文字会拼进左栏行、章节标题常消失），
  结果块因此拿到完整句子；条目 locator 带 `text_layer: "reading_order"`，
  判级永远看不到这一层。
- 抽取模式表（`docs/RESULTS.md` §3，`recheck.py` 逐字镜像）：
  主要结局命名句；`MD/SMD/RR/OR/HR/RD/beta`+数值（**大小写敏感**，避免英文
  `or` 被当作 OR）；`数值 (95% CI a–b)`；`结局名 (p%, 95% CI: a–b%)`；
  `数值-fold`；`a–b 单位, p = x`（前后变化）；`did not differ … p = x`
  （阴性结果）；不良事件；样本量；随访时长。
- `value` 保留题面要求的全部键（解析不全写 `null`），并额外给出
  `value_kind`（point/proportion/fold/within_group_change/null_result）、
  `unit`、`range_low/range_high`、`outcome_label`、`raws`（原文出现的字面
  拼写，用于校验）。**数字必须与其引文逐字符一致**：`raws` 里任一字面量不在
  引文中，整条降级不取（`2-fold` 不会被写成 `2.0` 通过校验）。
- 保守弃权：候选多于一个读数、参考文献行、效能/样本量计算句、纯表格数字、
  句尾半截（裸数字/逗号/悬空括号/未完成的 `95%`）一律不出，写入
  `ambiguous_extractions`；一条都抽不到时 `key_results=[]` +
  `not_extractable` 写明原因。上限 8 条/篇。
- 明确不做：定量合并、合并效应量、异质性统计量、从图表里猜数字。

### 2.2 `证据综合`（这些发现合起来支持什么）

`research_question`（case.json 研究问题键 → task.md 首行，带 locator）、
`included[]`（doc_id / overall_level / key_results_refs）、`excluded_count`、
`unsure_count`、`quality_distribution`（五档计数）、`answer[]`（每条 claim
至少一条 support，support 指向 `key_results` 的 locator 或评价行的
row_id；总体 claim 指向各篇 `overall` 所依据的第一条 bias_risk 行，不把计算
出来的等级伪装成原文引文）、`certainty`（纳入 ≥1 全部低风险→高；任一高
风险→低；无纳入或全部不可评价→极低；其余→中，附 rule 与 inputs，可由
inputs 重算）、`conflicts[]`（同一 measure 显著性/方向不一致，双引文 +
`quality_explains`）、`not_poolable`（固定声明不做定量合并，
`pooled_effect` 恒为 `null`）、`human_review_refs[]`。

纳入口径是机械的：纳入 = 有可评文本且定位到 ≥1 条 `key_results`；待定 =
可评但抽不到结果（需人工开原文）；排除 = 无文本层或不可评价。**风险等级不决定
纳入**，只进入 `certainty` 的机械计算——否则真实文献几乎全是 证据不足，
综合块会永远交白卷。

契约适配：案例模板若已有 `结论/综合/答案/回答/证据总结` 类键，按同一块填
同名键；无法确定的键仍按旧规写 `null` 并记 `uncertainty`，任何位置不留 `FILL`。
第二阶段只允许改写 `answer[].claim` 的措辞（`fill/synthesis.json` 按 index
提交）；数字集合变化即拒绝并记 `claim_rewrites_rejected`，support、计数、
等级冻结。

## 3. 本地验收闸门结果

全部测试在临时副本 `…\Temp\v150\skilltest\`（v1.4.0 与 v1.5.0 各一份副本，
夹具在 `fixtures/`，断言脚本 `assert_fixtures.py`、`harness.py`），一律
`PYTHONDONTWRITEBYTECODE=1` 与 `-B`，**从未在将打包的目录里执行脚本**。

| 门 | 内容 | 结果 |
| --- | --- | --- |
| G1 回归锁 | F1–F13 + 4 篇真实材料评价记录与 v1.4.0 逐字段一致 | PASS，差异 0 |
| G2 旧夹具 | F1–F10 断言（含 F8 保护句六行、F9 极性、F10 类型冲突） | 全过 |
| G3 新夹具 F11 | 合成 RCT `MD -4.2 (95% CI -6.1 to -2.3), p<0.001`：抽到该条、CI/p 完整、`raws` 与引文一致、`answer` 挂到该条 | 全过 |
| G4 新夹具 F12 | 双文档结果矛盾：`conflicts` 1 条、`positions` 双引文、`quality_explains` 为布尔 | 全过 |
| G5 新夹具 F13 | 结果只有图表：`key_results=[]` + `not_extractable`，不编造 | 全过 |
| G6 真实材料 | 4 篇 + 合并案例全跑通，两跑逐字节一致，第一阶段 0.37–1.32 秒 | PASS |
| G6b recheck | F1–F13 逐例 FAIL=0；真实材料 farjo 11/11、cureus 9/9、andr 19/19、ijid 14/14、合并 53/53 | PASS |
| G7 抽取审计 | 真实材料 15 条 `key_results` 逐条回原文核对数字与归类 | 15/15 零错误（§4） |
| G8 综合审计 | 4 篇 + 合并案例逐条读 `answer`/`certainty`/`conflicts`/`not_poolable` | PASS（§5） |

## 4. 真实材料记录（本机保存，不进包、不进仓库正文）

1. Farjo R 等，PLoS ONE 2006;1(1):e38，DOI `10.1371/journal.pone.0000038`：
   animal_preclinical，19 行，队列 5，overall=证据不足，`key_results` 1 条
   （fold），recheck 11/11。
2. Cureus 2026 病例报告，DOI `10.7759/cureus.119050`（PMC13832232）：
   case_report，15 行，队列 1，overall=证据不足，`key_results=[]` +
   `not_extractable`（无可解析数值结果，不硬凑），recheck 9/9。
3. Volders ELD 等，Andrology（Wiley），DOI `10.1111/andr.70445`
   （PMC13824735）：26 行，队列 6，overall=证据不足，`key_results` 8 条
   （主要结局命名、阴性主结局 p=0.653、三组前后变化、危害、样本量），
   recheck 19/19。**说明**：该 PDF 为双栏排版，`-layout` 文本层里章节标题
   丢失，评价层按既有规则读成 meta_analysis——这是 v1.4.0 的既有行为，
   本版一字未改（回归锁要求如此）；结果块用阅读顺序文本层，因此不受影响。
4. Yang J 等，Int J Infect Dis 2020;94:91–95，DOI
   `10.1016/j.ijid.2020.03.017`（PMC7194638）：meta_analysis，25 行，
   队列 6，overall=证据不足，`key_results` 6 条（fever/cough/fatigue/
   hypertension/diabetes/cardiovascular disease 的比例 + 95% CI，带
   `outcome_label`），recheck 14/14。
5. 合并案例（4 篇同一案例）：included = andr、farjo、ijid，
   unsure_count = 1（cureus），excluded_count = 0，certainty = 中
   （inputs 全为 证据不足，按规则重算一致），conflicts = 0（四篇间没有
   可比同一 measure 的冲突，给空数组而不是硬凑），recheck 53/53。

抽取审计的抽样表、发现并修掉的两类真实错误（大小写不敏感的 `\bOR\b` 把英文
"or" 读成 OR；`-layout` 双栏拼接把半句当样本量）与综合审计逐条结论，写在
`docs/failure_notes.md` §5。

## 5. 与 v1.4.0 的 diff 清单

- 新增：`scripts/results.py`、`docs/RESULTS.md`、
  `examples/minimal/example_result.json`（重生成，含新块）与
  `examples/minimal-example.md`（更新说明）。
- 修改：`scripts/run.py`（接线 + 装配 + 计数 + 第二阶段措辞合并）、
  `scripts/recheck.py`（第 11 步 key_results 重放 + 阅读顺序文本层复核）、
  `SKILL.md`、`docs/RECHECK.md`、`docs/failure_notes.md`、`CHANGELOG.md`、
  `README.md`、`SUBMISSION.md`（本文件）。
- 未改：`scripts/appraise.py`、`scripts/checks.py`、`scripts/extract.py`、
  `docs/SCALE.md` 与全部契约键。

## 6. 打包与提交

- 白名单扩展名；UTF-8；清理 `__pycache__`/`*.pyc`/符号链接；文件从测试副本
  按白名单逐个拷回版本目录（**禁止 `cp -r`**），打包目录内从不执行脚本。
- 包：≤24 文件、≤360KB；`outputs/SKILL.md` 恰一份在根；
  `native_trace/native_trace.jsonl` 恰一份真实轨迹；无 `results/`、`logs/`、
  `GITHUB_URL.txt`、二进制、符号链接；最终 zip 审计 `bad=[]`。
- 提交命令显式含 `--model grok-4.7 --harness cursor-agent`；只跑一次
  `submit`；提交后单次 `playground status` 核对 `modelTag`/`harness` 并记录。

## 7. 提交记录（平台字段原文）

<!-- platform-verbatim attempt=148320 -->
提交命令（显式身份，只跑一次）：

```bash
playground submit --challenge-id challenge-bace1c46 \
  --outputs 文献检索/文献研究质量评价/v1.5.0-证据综合作答 \
  --raw-messages native_trace.jsonl \
  --model grok-4.7 --harness cursor-agent
```

提交返回与单次 `status --attempt-id 148320 --json` 核对：

- `status`: submitted / `execStatus`: null / `changelog`: null（无预检失败）
- `modelTag`: **grok-4.7**；`harness`: **cursor-agent**（与 144575/145826 一致）
- `bundle_sha256`: `1a94cdfd8e71652590db701b28c0aad566de2be16330cd6713fbcfe4448b1a2e`
- `rawMessagesPath`: `traces/148320/raw_messages.jsonl`（本次会话真实轨迹导出，
  `trace validate`：604 events / usable 604 / valid=true；已对 `asp_`/`ghp_`
  形状的凭证串做脱敏）
- `scoringState`: `queued` / `scoreIsFinal: false` / `workerStatus: queued`
  （查询时 queuePosition=794）
- `countsTowardQuota`: false（与 145826 出分后同样为 false，不是预检信号；
  预检失败会体现在 `changelog`，此处为 null）

包：19 个文件 / 339KB（白名单 UTF-8 文本、无 `__pycache__`/`.pyc`/符号链接/
二进制、无 `results/`、无 `logs/`、无 `GITHUB_URL.txt`），
`outputs/SKILL.md` 恰一份在根上。

<!-- platform-fields attempt=148320 -->
<!-- platform-verbatim attempt=148320 -->
status: scored
scoringState.state: final
scoringState.scoreIsFinal: true
score: 52.3333
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.52333333
scoringDetails.total_score: 52.333333
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
modelTag: grok-4.7
harness: cursor-agent
execLog: null
<!-- /platform-verbatim attempt=148320 -->

查询命令：`playground status --attempt-id 148320 --json`；查询时间（北京时间）：2026-12-07 02:27
<!-- /platform-fields attempt=148320 -->

## 8. 出分结果与复盘（终分 52.3333）

- 终分 **52.3333**（harbor_score 52.333333，harbor_reward 0.52333333），
  `status=scored` / `harbor_status=scored` / `scoringState.state=final` /
  `scoreIsFinal=true`，`execLog=null`（无 verifier 失败记录）。
- 平台评语原文：**"Received and graded in full. Partial credit — push your
  agent for a more complete, genuinely-derived solution."**
- 本题历史终分：66（v1.0.0）→ 75.3333（v1.2.0）→ 66.6667（v1.3.0）→ 75（v1.4.0）
  → **52.3333（本版）**；最高终分仍为 144575 的 75.3333，榜单 rank 10。

事实对照（可核验，不做无据归因）：

| 变量 | v1.4.0（75） | v1.5.0（52.3333） |
| --- | --- | --- |
| 提交身份 | grok-4.7 / cursor-agent | grok-4.7 / cursor-agent（一致） |
| 评价行 | 19/15/26/25 行 | 与 v1.4.0 **逐行一致（G1 差异 0）** |
| 输入路径、契约键 | — | 未改 |
| 新增产物 | 无 | `key_results` + `证据综合` |
| 包 | 17 文件 / 275KB | 19 文件 / 339KB |

- 本机无法证伪新增块的任何技术断言：F1–F13 夹具全过、
  `recheck` 逐例 FAIL=0、4 篇真实材料两跑一致、抽取审计 15/15 零错误，
  并用 PyMuPDF 这条**独立于 pdftotext** 的抽取路径复核了 15 条共 41 个数字
  字面量，全部命中（missing=0）。即：技术正确性有依据，得分下降同样有依据。
- 平台未提供分项分，因此**无法**确定这 22.67 分掉在哪一格；能确定的只有：
  在本题上，把交付物扩到「回答科研问题」这一次**没有**转化成分数，且低于
  不改产物的打磨版（v1.4.0）。这与前四次对照实验合起来构成完整序列：
  字段到位（v1.3.0）−8.67、判级更准（v1.4.0）±0、交付物扩类（本版，回答
  科研问题）−22.67；四次里唯一提分的仍是 v1.2.0 的「可核验评价表」（+9.33）。
- 本账号本题配额已用尽（5/5），本版为最后一次提交，不再重交。
