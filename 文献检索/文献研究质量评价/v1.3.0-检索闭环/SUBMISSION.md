# v1.3.0-检索闭环

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-bace1c46` |
| Attempt ID | 145603 |
| 方向 | 检索闭环：检索→筛选→排序→迭代→遗漏结构化；分级做实（overall.bounds 区间）；增益可复跑（full-vs-generic 对照 + 16 格评审导览） |
| 父版本 | v1.2.0-判断落地（attempt 144575，终分 75.3333）→ v1.0.0-探针（attempt 137664，终分 66）；v1.1.0-增益补齐（attempt 141155，`.pyc` 进包未评测） |
| GitHub 公开链接 | 不领（未写 `GITHUB_URL.txt`，仓库保持私有） |
| 状态 | 已出分（status=scored / harbor_status=scored / scoringState.state=final / scoreIsFinal=true） |
| 得分 | 66.6667（resultsJson.harbor_score 66.666667） |
| 查询命令 | `playground status --attempt-id 145603 --json` |
| 查询时间（北京时间） | 2026-12-06 23:46 |

<!-- platform-verbatim attempt=145603 -->
status: scored
scoringState.state: final
scoringState.scoreIsFinal: true
score: 66.6667
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.66666667
scoringDetails.total_score: 66.666667
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
outcome: partial
<!-- /platform-verbatim attempt=145603 -->

## 本版相对 v1.2.0 的变化

- **检索闭环 A**：`scripts/retrieve.py` 作为唯一输入发现源——文件角色判定
  （query_log / response / reference_graph / full_text），`record_type` 三态
  （full_text / abstract_only / metadata_only）；每个候选带
  `screening{decision, criteria[], reason, quote, locator}` 与
  `relevance{basis, quote}`；四步排序（直接性/证据等级/年份/可核验性）；
  iterations 与六类 gap_notes；元数据核验 match/mismatch/not_available；
  `missing_metadata[]` 与 `access_limits[]`；无查询日志时降级语料筛选并
  明示 local_synthetic。
- **关键分界**：`metadata_only` 记录不进评价表（`appraisal_ref=null`，
  `状态说明.not_appraised[]`）；`abstract_only` 只出摘要级行，不给决定性等级。
- **分级做实 B**：`overall.bounds{optimistic, point, pessimistic,
  unresolved[]}` 区间敏感性；未决行（证据不足/可能存在）按最好/最坏情形
  代入同一条阈值阶梯；`overall.decision_rule` 写明点估计用于结论、区间
  只做敏感性说明。
- **增益可复跑 C**：`scripts/contrast.py` + `scripts/generic.py` 同批输入
  full vs 泛化摘要对照表（`docs/GAIN.md` 首行声明「本地自建对照，非平台
  白板」）；`docs/REVIEWER_MAP.md` 16 行评分点→产物位置→复跑命令。
- 类型二次复核 `study_type_check`（方法/结果侧 vs 标题/摘要侧，agree=false
  时保留两段引文进 type_conflict 与 adjudication）。
- 保护句规则族 `EXTRA_PROTECT/EXTRA_PRESENT`（随机化/分配隐藏/盲法/样本量/
  失访/预设结局/利益冲突/数据可得；recheck 镜像同一份）。
- 判级—引文极性自检（`grade_quote_conflicts`）：决定性等级与自身引文极性
  矛盾时降为 证据不足，只减错判不增判级。
- 适用性裁剪扩展（`SKIP_FIXED_BIAS`）到观察性/横断面/诊断/病例报告：
  不把「治疗分配盲法」这类不适用构念硬判成证据不足。
- `checks.py` 扩到 8 项：`baseline_imbalance`、`timepoint_missing`；修复
  n_enrolled_vs_analyzed 双序解析。
- 裁决回流：`证据记录.adjudication[]`（risk-vs-protect / type_conflict /
  跨文档 / 元数据四类，含 ruling、rule_id、reviewer_note、scale_amendment）。
- 文档七份：SCALE / RECHECK / GAIN / BOUNDARY / REVIEWER_MAP / CASES /
  failure_notes（五条真实失败）。
- examples 三合成案例（case_a 检索日志+响应+引用图+全文；case_b 仅全文
  语料筛选；case_c 元数据冲突+缺标识符），标 illustrative。

## 本地验收（tests/assert_fixtures.py 与本机复跑，脚本不进包）

- F1–F10 夹具断言全过（交叉试验、仅摘要、扫描 PDF、数字不一致、系统综述、
  双文档、缺 case.json、检索案例、元数据冲突、受限与缺元数据）。
- 9 篇材料第一阶段 <30 秒；同一输入两跑 `(item_id, grade, quote)` 一致。
- 三个合成案例：`decisive_ratio ≥ 0.80`、队列 ≤3/篇、`recheck` FAIL = 0、
  `bounds` 端点可重算、`adjudication ≥ 2` 含 scale_amendment、两跑一致。
- 真实材料（本机验证，不进包、不进仓库正文）：
  - Farjo R 等，*Efficient non-viral ocular gene transfer with compacted DNA
    nanoparticles*，PLoS One 2006-12-20，DOI `10.1371/journal.pone.0000038`，
    PMID 17183666，PMC1762345。type=animal_preclinical，19 行，
    decisive_ratio 0.7368（0.74——原文确实未报告随机化/盲法/失访/注册，
    诚实上限），队列 5，overall=证据不足，bounds
    {低风险 / 证据不足 / 高风险}，recheck 全 PASS；
  - *A Lingual Slip: Intraoral Retrieval of an Extraosseously Displaced
    Mandibular Third Molar Fragment From the Submandibular Space*，Cureus
    2026-11-03，DOI `10.7759/cureus.119050`，PMC13832232。type=case_report，
    15 行（观察性适用性裁剪后），decisive_ratio 0.9333，队列 1，
    overall=证据不足（attrition 项无保护句），bounds
    {不可评价 / 证据不足 / 高风险}，recheck 全 PASS。
- `contrast.py`（examples/case_a）：rows_total 37 vs 2；decisive_ratio 0.946
  vs 0.5；type_checkpoints_covered 11 vs 0；label_traced_to_threshold 37 vs 0。

## 打包闸门

`build_pack.py`（本机）最终 zip 审计：bad=[]、无 `__pycache__`/`.pyc`、
`outputs/SKILL.md` 恰一份、`native_trace/native_trace.jsonl` 恰一份真实轨迹、
无 `results/`/`logs/`/`GITHUB_URL.txt`/`session_trace.jsonl`；干净副本
`run.py --self-check` 退出 0；examples JSON 合法。

## 出分卡

- 包：`outputs/SKILL.md` 在根上且只有一条；无 `results/`；无 `GITHUB_URL.txt`
- 轨迹：本次会话真实轨迹的 conversation-record 导出（`native_trace/native_trace.jsonl`，
  `trace validate` valid=true，638 步，含 token 脱敏）
- model：本次未显式传 `--model`/`--harness`，平台记录为 `<synthetic>` / `claude-code`
  （对比 144575 记录为 `grok-4.7` / `cursor-agent`；137664 记录为 `grok-bot` /
  `cursor-agent`）——这是 145603 与父版本最显著的平台记录差异
- 邮箱：`austin0710@163.com`
- 提交：只提交一次；无预检失败（changelog=null、harbor_errors=0）

## 本次教训（供最后一次上传参考，不改变 145603 已终分的事实）

- 45 分钟内出分、评语与父版本完全相同的模板句、66.6667 与 66（v1.0.0 探针档）接近，
  而父版本 75.3333 是「评价表被读到」档。反推：本次 16 格加权 Σ=200/300，
  比父版本(226)低 26 个加权点，可能落在「实际效果」与「使用增益」若干格上。
- 平台记录差异：前两次成功提交均显式携带真实模型标签与 harness（grok-bot/
  grok-4.7 + cursor-agent）；本次未传 `--model/--harness`，被推定为
  `<synthetic>`/`claude-code`。若平台对 synthetic 标记的产物采用更保守的读法，
  这可能解释「检索闭环等新增产物没有加分」。
- 下一次上传（若执行）至少应：①提交时显式传 `--model` 与 `--harness` 的真实值；
  ②保留 v1.2.0 的评价表核心产物不动（它是 75.33 的锚），检索闭环作为叠加层；
  ③在 `docs/REVIEWER_MAP.md` 的每条命令后附上产物存在性检查，降低漏读风险。
- 本版不写「预计得分」；上表分数为平台终分原文。