# CHANGELOG

## v1.3.0-检索闭环（本版）

父版本：v1.2.0-判断落地（attempt 144575，终分 75.3333，本榜 rank 9 上游）。

主线：①检索闭环——把「检索→筛选→排序→迭代→遗漏」做成 result.json 里的
结构化块；②分级做实——`overall.bounds` 区间 + 未决项清单；③增益可复跑——
full-vs-generic 对照表与 16 格评审导览。量表语义不变，只加层。

新增：

- `scripts/retrieve.py`：唯一输入发现源。文件角色判定（query_log /
  response / reference_graph / full_text），`record_type` 三态
  （full_text / abstract_only / metadata_only）；每个候选带
  `screening{decision, criteria[], reason, quote, locator}` 与
  `relevance{basis, quote}`；四步排序（直接性/证据等级/年份/可核验性）；
  iterations 与六类 gap_notes（no_result/unreachable/metadata_missing/
  access_limited/duplicate/off_scope）；元数据核验 match/mismatch/
  not_available；`missing_metadata[]` 与 `access_limits[]`；无查询日志时
  降级为语料筛选并明示 local_synthetic。
- 关键分界：`metadata_only` 记录不进评价表（`appraisal_ref=null`，
  `状态说明.not_appraised[]`）；`abstract_only` 只出摘要级行。
- `appraise.py` v1.3.0：`study_type_check` 类型二次复核（方法/结果侧 vs
  标题/摘要侧）；`EXTRA_PROTECT`/`EXTRA_PRESENT` 保护句规则族（随机化、
  分配隐藏、盲法、样本量、失访、预设结局、利益冲突、数据可得——recheck
  镜像同一份）；`overall.bounds{optimistic, point, pessimistic,
  unresolved[]}` 区间分级；判级—引文极性自检
  （`grade_quote_conflicts`）；适用性裁剪扩展到观察性/横断面/诊断/
  病例报告（`SKIP_FIXED_BIAS`）。
- `checks.py` 8 项：新增 `baseline_imbalance` 与 `timepoint_missing`；
  修复 n_enrolled_vs_analyzed 的「数字-名词-动词」双序解析。
- `run.py`：检索层编排、`summary` 全计数块（decisive_ratio 等）、
  `adjudication[]` 裁决（含 scale_amendment）、`not_appraised[]`、
  `--self-check`、`--policy generic`。
- `scripts/contrast.py` + `scripts/generic.py`：同批输入 full vs 泛化摘要
  对照表（`docs/GAIN.md` 首行声明「本地自建对照，非平台白板」）。
- `tests/selftest.py`（进包）：三合成案例核心断言，`run.py --self-check`
  调用，干净副本退出 0。
- 文档：`docs/REVIEWER_MAP.md`（16 行评审导览，只写位置与命令）、
  `docs/GAIN.md`、`docs/BOUNDARY.md`、`docs/CASES.md`，更新
  SCALE/RECHECK/failure_notes（五条真实失败）。

修复（对应 failure_notes 4-5 条）：

4. 元数据记录被当文献评：检索层按角色分类，只有文本层记录进评价表。
5. 总等级常年证据不足：bounds 摊开未决影响；不适用领域按设计裁剪；
   Farjo 2006 decisive_ratio 0.74（原文未报告随机化/盲法/失访/注册，
   诚实上限），Cureus 病例报告经裁剪后 0.93、队列 1。

## v1.2.0-判断落地

父版本：v1.1.0-增益补齐（attempt 141155，因 `.pyc` 进包未进入沙箱评测，
不扣次数）→ v1.0.0-探针（attempt 137664，终分 66）。

新增：页码级定位、引文校验（rejected_rows 回落）、算术核对 6 项、
scale_effects（abstract_downgrade / absence_not_risk 带双引文）、独立
recheck、三段式架构、量表扩到 15 种类型与 9 组类型检查点、按构念去重固定
偏倚行与类型检查点。

## v1.1.0-增益补齐

在 v1.0.0 骨架上加 appraise.py：四族评价表、弃权、分级阈值、复核队列
写入主产物。未进入沙箱评测（包内 `__pycache__/*.pyc` 属不支持文件类型）。

## v1.0.0-探针

最小探针骨架：一条命令写 result.json，三契约字段 + 候选 + file:line
摘句，不加方向检查。终分 66。