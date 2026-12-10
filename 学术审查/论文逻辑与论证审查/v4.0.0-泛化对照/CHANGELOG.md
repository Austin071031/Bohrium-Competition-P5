# CHANGELOG

## v4.0.0-泛化对照 — 第四次提交

父版 `v3.0.0-同量核验`（attempt 153006，75.00 / 100，outcome `partial`，已终分）。
按题面五维度逐项排查父版缺口，只补「父版还没做对、且写齐事实」的考察内容；已正确
的值不动。

### 补 1：对照证据进包（使用增益 25 + 创新证据 5）

题面把 25 分押在「加载后是否稳定多发现真实问题、少报不成立条目」和「是否通过公平
对照证明改善」。父版把对照放在仓库 `_ab3/`，不进包，且 `SKILL.md` 明写不做比较。

- 新增 `scripts/compare_runs.py`：读两条真实 `result.json`，按五维度逐项比较；
  两臂输入先 sha256 比对，不一致退出 2。
- `finalize_result.py` 在输入目录发现基础臂 `base_result.json` 时，把对照块写进
  `result["comparison"]`；没有则 `null` 并记 `limits`，绝不填猜测。
- 规格与边界：`references/comparison-evidence.md`。

### 补 2：跨学科泛化（结果正确性 15）

父版数量词表只有生物医学词。非医学论文（化学/物理/ML）每个 `%` 都塌进同一个
`unspecified` 桶，要么假冲突、要么漏真冲突。

- `_head_words` + `_quantity_key`：词表外按数字紧邻 3 个内容词兜底。实测「催化剂效率
  92% ↔ 88%」跨节配对成功，「转化率 61%」不并入；干净 RCT 仍 0 冲突。
- 新增设计标签 `controlled_experiment`（消融/benchmark/train-test split），实验类论文
  的因果动词不再因 `unknown` 被跳过。
- `selftest.py` 新增跨学科门槛（`xd gate`）。

### 补 3：六类召回与要求清洗（结果完整性 5 + 任务完成度）

- 每类从 1 条探针提到最多 3 条，且跨类去重，避免同一段摘要被三个类目重复探测。
- 探针排序改为按「可疑度」（含数字、引用、强度、因果动词、断言、绝对化词）而非仅强度，
  使审读资源落在内容句而非无害的概述句；`argument` 类目不再只取讨论节，结果节里
  「outperforms … on all tasks」这类超出证据的断言也能被探到。
- 新增 **跨节扫描档**（`sweep`）：在六类、章节锚点、衔接项之外，用剩余名额填入全文最
  可疑的句子（含数字/引用/绝对化词/因果动词），让技能臂像基础臂一样读全篇，而不是只看
  约 18 个锚点句。实测在 ViT 论文上把 `outperforms BiT-L`、「2–4× less compute」、图表
  标题过度声称等原先未被审的句子纳入 tier-1。
- `REQ_SKIP`：`task.md` 的评分维度表、失败模式叙述段、Harbor 契约段不再被当成审查
  要求（真实 `task.md` 上从 20 条降到 16 条，去掉的都是伪要求）。

### 补 4：完整稿件/实验论文的稳定性（可靠体验）

- 真实 A/B 暴露两处崩溃/误判：ViT 论文（letter-spaced 标题、末页只有页码 `22`）导致
  ① heading 重排后 `None` 参与 `sorted()` 崩溃；② 完整论文被判 `truncated → partial`。
  两处均修：letter-spaced 标题识别 + `None` 安全排序；文末仅页码或纯数字表行不算截断。
- **定位与文件行号一致**：纯文本输入含分页符（`\f`）时，旧代码按页切分并重新编号
  （1573 行变 1551），导致 `:L330` 对读者与对 Skill 指向不同文本。改为整篇一页，
  行号等于编辑器里看到的行号。
- `results` 章节模式补 `experiments?|evaluation`。

### 补 5：交付材料

- `references/review-checklist.md`：六类 + 四组跨节的可复用审查清单（题面「资源可复用
  性」）。
- 包内 `SUBMISSION.md`：好任务 / 好作品 / 好效果三块。

核对：`selftest.py` 全过（含 fp 门槛、xd 门槛、compare 门槛、四类负例、四类退化输入、
三次 finalize 逐字节相同）。

### 补 6：真实 A/B 暴露的衔接计数缺陷（实际效果-衔接）

真实 A/B 里技能臂六类、引文可核验、问题条数、对齐证据都达标，唯一挂的是「跨节衔接
覆盖 3 < 基础臂 4」。根因在本包 `finalize_result.py`，不是判读：

- 数值衔接的 tier-1 代表项与 tier-2 扫描提示共用 `linkage=cross_numbers` 标签。
  覆盖率却按**全队列**统计：`[x for x in queue if x.get("linkage")==key]` 同时收进
  永不判读的 tier-2 提示，于是 `all(x in adjudicated)` 恒假，一个**已判读且干净**的
  衔接组被误报为 `not_checked`。
- 修复：覆盖率只看 `tier == 1` 的代表项（与六类覆盖的口径一致）。修复后 ViT A/B 的
  `cross_numbers` 由 `not_checked` 变为 `pass`，衔接覆盖 4 ＝ 基础臂。
- `selftest.py` 新增回归：往队列注入一条 tier-2 `linkage` 提示后重新 finalize，断言
  该衔接组不为 `not_checked`。
- 真实 A/B 终态：`compare_runs.py` 退出 0、verdict `pass`，七项维度全过；`check_evidence
  --strict` 退出 0；`finalize` 退出 0、`result["comparison"].verdict = "pass"`。

## v3.0.0-同量核验 — 第三次提交

父版是 `v1.0.0-论证链`（attempt 150538，73.33 / 100）。v2.0.0 加的「一致性核验」
被平台判为**负增益**（attempt 151509，50.33 / 100，outcome `partial`）：数值冲突
只按单位分组，在干净论文上把「目标值 130 mmHg / 基线 148 / 疗效 4」和「入组 320 /
分析 318」当成冲突，还把这些假候选排进第一档，挤掉真正的六类检查。v3 不新增能力，
只修确定性缺陷，并把「不制造假问题」做成可回归的门槛。

### 修 1：数值冲突从「按单位」改成「按量」

签名改为 `时间点:单位:数量词`。数量词取自共现度量词（`systolic`、`blood
pressure`、`adverse event`…），但 `mean`/`median`/`rate`/`proportion` 不计入——
否则「4 mmHg 均差」与「12 mmHg 收缩压升高」会被拆桶而漏报真冲突；`serious` 另起
子层，严重不良事件与不良事件不互判；时间点（baseline/3/6/12 月）入键；阈值句
（target/threshold/goal/界值）不参与疗效比较；`95% CI`、`p<0.001`、审批号
`2022-88`、4 位年份显式跳过。

入组 vs 分析：同一句同时出现排除语 + 数字 + 样本词才算 `enrollment_flow`（合法
流向）；全文没有任何排除说明时标 `unexplained` 并升第一档。`misclassification
cannot be excluded` 是局限性，不是排除。

### 修 2：`unsupported_strong` 收紧

只留「结论位 + `confirm` + 全文无数字无引用」。v2 把 `indicate` 也算，普通小结句
全被打成缺证据。

### 修 3：扫描产出降为候选

逐条对齐、方向冲突、跨节数值一律进 tier 2 作提示；第一档留给六类、四组跨节代表
项与需求项。唯一例外是 `unexplained` 样本量矛盾，那是可复现的事实冲突。

### 修 4：非循环 A/B 与假阳性回归

- `selftest.py` 新增干净 RCT 门槛：阈值 130 / 基线 148 / 3 与 12 月疗效 6 与 5 /
  对照 3 与 9 / 严重不良事件 4 与 3 / 入组 320 分析 318，必须 0 条
  `number_conflicts` 且第一档 0 条 `alignment`。v2 会报 3 条假冲突，直接失败。
- `_ab3/`（不随包提交）用真实子代理跑两臂，金标准按**稿件行号**独立定义，不引用
  扫描正则。结果见 README「对照验证」。

### 修 5：验证中暴露的三处判定层问题

真实 A/B 里技能臂先输给基础臂，问题不在扫描而在判定层，故补：

- `stance_misread` / `non_defect_anchor`：按引文**重算立场**。假设句、对照组描述、
  被引观点被当成缺陷锚点即硬失败——模型反复把「对照组接受常规照护」写成 method gap。
- `duplicate_defect`：同 `rule_id` + 同对照锚点只算一个缺陷。模型把同一个未兑现
  承诺在承诺端与结果端各报一次。
- 第一档文案改为探针语义：「只有该行确实有缺陷才写 finding，否则记
  `checked_clean`」。「六个类目各一条」曾把「每类都要有发现」变成目标。
- `finalize_result.py`：未判读的 tier-2/3 不再计入 `not_checked`，只有 tier-1 缺失
  才降 `partial`；否则 40/40 全判读的完整交付仍被标 `partial`。
- `promise_delivery()`：承诺点名的检验（剂量反应/亚组/长期/安全性/成本）若在结果
  节完全没出现，机械标 `not_delivered` 并升第一档。

### 打包

移出 `SUBMISSION.md`（记账随仓库提交，不进运行包）。

## v2.0.0-一致性核验 — 第二次提交（负增益，已弃用）

在 v1 上加确定性对齐与跨节扫描，被判负增益：按物理单位分组制造假冲突并挤占第一档。
v3 前三项修复逐条针对它。

## v1.0.0-论证链 — 第一次提交

prepare → 判读 → check → finalize 的一条论证审查链，73.33 / 100。
