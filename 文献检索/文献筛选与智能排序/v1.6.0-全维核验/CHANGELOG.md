# CHANGELOG

## v1.6.0-全维核验（本次提交）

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