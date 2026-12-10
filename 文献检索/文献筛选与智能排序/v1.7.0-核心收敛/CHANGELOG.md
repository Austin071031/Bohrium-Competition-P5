# CHANGELOG

## v1.7.0-核心收敛（本次提交）

父版 v1.6.0-全维核验（attempt 153227，65）。只修主产物可观察的语义缺陷，
不新增文件、不加命令段。

- **核心集只收有证据的层**：`core_set` 从「前 k 条非排除」改为「前 k 条
  A_core/B_method」；`E_pending` 保留 `rank`、留在 `ranked` 与复核队列里，但
  不再占据核心槽。新增 `ranking_rules.core_rule` 说明该规则，`k_effective`
  改为实际入集条数（切分处同分仍可增长）。此前真实材料 8 条核心集里 5 条是待定，
  含离题记录，等于把「关键文献」这件事稀释掉了。
- **有界 match 必须有引文**：`match.py` 的设计标签分支此前会用 `state=match`
  但 `quote=null` 记一条命中（真实材料 `epmc-42926911` 的 E3），导致产物自报
  1 条引文校验失败、`recheck` 内嵌 FAIL。现在该分支先在摘要、再在标题里定位
  引文，定位不到就记 `unknown + design_tag_unquoted`，绝不无引文记 match。
- **人群反证不再判 keep**：必需人群/对象判据 `mismatch` 且有已验证引文时记
  `D_excluded`（`scope:<id>`），无引文才留 `E_pending`。真实材料 DELIVER 与
  EMPEROR-Preserved（摘要 `more than 40%`）此前被记 `B_method/keep`，与判据相反。
- **高排除告警改为看引文**：排除比例 >50% 不再触发 `partial`（真实检索多数命中
  本就超范围），改看「无引文支撑的排除占比 >50%」。
- **稳定性不再是"删证据"**：V2 从「禁用摘要证据」改为「evidence 权重减半、
  余量并入 coverage」。旧 V2 让 14/16 条无条件翻转，那不是稳健性而是"删掉证据
  会怎样"，且删掉的证据人工无法审回。现在四变体只改权重与 unknown 取值，分层
  由带引文的判据决定，因此翻转只记 core 进出。真实材料：14/16 → 0/16。
- **复核队列闭合**：没有判据命中的待定项（`unknown_criterion`）与缺关键字段的
  待定项（`missing_field`）直接入队，不再被"单条翻转不改结论"的探针静默裁定。
  此前 4 条待定对应 0 条队列条目；现在每一条待定都能在队列里指到对应条目。
- **设计反证判排除**：必需 `study_type` 判据有已验证 mismatch → `D_excluded`
  （`scope:<id>`），且这条判断移到 unknown 闸门之前。此前 COHORT 政策研究与
  二次分析都停在"证据不足"。
- **经济评价识别**：设计画像新增 `economic` 标签（`cost-utility` /
  `cost-effectiveness` / `economic evaluation`），E3 这类析取判据只要命中
  其中之一即可排除。
- **质量增益可度量**：`contrast.criterion_anchoring` 逐判据统计"有引文且定位"
  的比例（`decidable_hits` / `quoted_and_located` / `rate`，并写明 B0 结构性
  为 0 的原因）。这是与 recall/precision 正交的可比指标：两臂可以选中同一批
  文献，但只有一臂的每条结论能指回原文。
- **recheck 契约同步**：核心集校验从 `len(core) >= k` 改为
  `k_effective == len(core)`、`len(core) <= k_effective`、且核心集内不得出现
  非证据层；`cut_splits_tie` 仍要求 `k_effective > k`。

## v1.6.0-全维核验

父版 v1.1.0-判据分层（attempt 145751，64.6667）。只补正确性与可信度，不引入
新流程、不加第二段命令、不新增文件。

- **短词词边界**：`profile.py` 的 `contains_term` 对 ≤6 字符 ASCII 词加词边界，
  `hazard ratio` 不再被当成 `rat`（此前会把 DAPA-HF 判成动物研究并排除）。
- **否定窗口收窄**：否定检测从 90–120 字符收到 24 字符并带词边界，背景句
  `absence of type 2 diabetes` 不再否掉后文 `randomly assigned`。
- **标题 design 优先**：`Systematic Review and Meta-Analysis` 这类标题标记压过
  摘要里的 `randomized trials`，综述不再被当成 RCT。
- **判据只来自入选标准**：`retrieval_scope` 不再扩成 required 判据，检索范围
  不等于入选标准。
- **数值阈值互斥**：`EF <= 40%` 判据对 `EF more than 40%` 记 mismatch 并附句；
  六种比较写法归一。
- **companion 试验级链接**：共享试验注册号（NCT/ISRCTN/EUCTR）或标题带主试验
  缩写的二次分析标 `linked_report`；`unique_studies` 改为研究单元数，二次分析
  不再虚增研究数（真实材料 16 条 → 15 个研究）。
- **夹具合并**：17 个夹具文件合并为 `examples/traps/fixtures.json`，断言矩阵
  不变（PASS 8/8），包体文件数从 51 降到 48。

## v1.1.0-判据分层

- **判据分层**：把 v1.0.0-探针的"标题加权词面重叠"排序器替换为三值判据网格
  （match/mismatch/unknown）。每条判据对每条候选输出原文引文与定位，标题命中
  而无摘要佐证记 `unknown + title_only`，`title_trap` 记录不能进核心证据层。
- **结构化画像**：population/design/intervention/outcome/year/species 六槽，
  摘要优先、标题兜底，每槽带证据句。
- **硬闸门五层**：核心证据 A_core / 方法参考 B_method / 背景资料 C_context /
  待定 E_pending / 排除 D_excluded；硬排除只认 E 类判据，范围不符降层不排除。
- **可解释排序**：分层优先 + 可分解分数（coverage/evidence/design/recency/
  metadata）+ k + 平局与切分规则，全部可复算。
- **版本族合并**：duplicate / preprint_published / variant / companion 四种
  关系分开处理，合并只影响计数，不丢条目。
- **冲突裁定**：输入意见分歧按证据裁定或升级人工，写 `conflicts[]`。
- **稳定性审计**：V1–V4 四组扰动重算分层与 core 归属，fragile 进复核队列。
- **独立复核**：`recheck.py` 只读 result.json + 输入还原分数、分层、引文与
  计数；`selftest.py` 对 8 个失效模式夹具断言并校验两跑字节一致。
- **本地对照**：`contrast.py` 同批输入跑父版 B0 与全流程 B1，输出可复算差异
  计数（本地自建，非平台白板）。

## v1.0.0-探针

- 新增最小可运行骨架 `literature-screen-rank`：一条 `python3 scripts/run.py`
  完成输入分类、标识符机械修复与重复簇归并、全记录筛选排序、交付核验和契约
  预填，并在 `/app/output/result.json` 落盘。
- 筛选只依据本地候选和题面研究问题的词面重叠；摘要缺失与输入中的意见冲突
  记为待定，不编造人工复核，也不发起在线检索。
- 附带标明为示例的 `examples/minimal` 夹具，不是正式案例答案。