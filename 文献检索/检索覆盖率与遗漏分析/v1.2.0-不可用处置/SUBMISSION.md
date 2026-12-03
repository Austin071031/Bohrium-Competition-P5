# v1.2.0-不可用处置

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-0467f5db |
| Attempt ID | 139061 |
| 方向 | 不可用处置（撤稿/撤回/无法获取全文条目不补检找回、不漏检误归因） |
| 父版本 | v1.0.0-探针（终分 75，attempt 137449） |
| 评分点 | 实际效果 → 结果正确性 15 分。题面原文：「评价覆盖率是否算得对、漏检归因是否成立、参考集与命中记录是否被如实使用。」 |
| 失败夹具检查（改动前·父版本）退出码 | 1 |
| 失败夹具检查（改动后·本版本）退出码 | 0 |
| 守成夹具检查（改动前·父版本）退出码 | 0 |
| 守成夹具检查（改动后·本版本）退出码 | 0 |
| 状态 | 已出分 |
| 得分 | 78.3333 |
| 查询命令 | `playground status --attempt-id 139061 --json` |

<!-- platform-verbatim attempt=139061 -->
评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=139061 -->

一句话方向：撤稿、撤回、无法获取全文的参考条目不参与补检找回，漏检归因落为 `unavailable_record`（带原因），补检后覆盖率不再被不可用条目虚抬。

## 归因表（平台只回总分，无分项分；判断列只能写「推断」）

依据：本版本（attempt 139061）终分 **78.3333**，相对父版本 v1.0.0-探针（75）高出 **3.3333**，且相对父版本只加了针对「结果正确性」的一条检查，满足「已经带来涨分」（≥3）。v1.1.0-补检实证（attempt 138679）同样只针对该点，终分 73，较父版本 −2，属「碰过但没涨」的那一次。其余评分点尚无针对它的终分版本。

| 评分维度 | 评分点 | 分值 | 判断（推断） | 依据 |
| --- | --- | --- | --- | --- |
| 实际效果 | 任务完成度 | 15 | 还没碰过 | 无针对该点的终分版本 |
| 实际效果 | 结果正确性 | 15 | 已经带来涨分 | 本版本相对父版本只加「不可用条目不补检找回、不漏检误归因」一条检查，终分 78.3333 较父版本 75 高 3.3333 |
| 实际效果 | 结果完整性 | 5 | 还没碰过 | 无针对该点的终分版本 |
| 实际效果 | 结果可核验性 | 5 | 还没碰过 | 无针对该点的终分版本 |
| 使用增益 | 质量增益 | 15 | 还没碰过 | 无针对该点的终分版本；且无失败夹具不选增益维度 |
| 使用增益 | 效率增益 | 5 | 还没碰过 | 同上 |
| 使用增益 | 增益可验证性 | 5 | 还没碰过 | 同上 |
| 创新增益 | 新增能力 | 5 | 还没碰过 | 无针对该点的终分版本 |
| 创新增益 | 方法改进 | 5 | 还没碰过 | 同上 |
| 创新增益 | 创新证据 | 5 | 还没碰过 | 同上 |
| 可靠体验 | 调用与易用性 | 3 | 还没碰过 | 无针对该点的终分版本 |
| 可靠体验 | 运行稳定性 | 4 | 还没碰过 | 同上 |
| 可靠体验 | 异常处理 | 3 | 还没碰过 | 本检查也触及「撤稿/无法获取全文的识别与处置」，但主归因在结果正确性 |
| 生态贡献 | 文档完整性 | 3 | 还没碰过 | 无针对该点的终分版本 |
| 生态贡献 | 资源可复用性 | 4 | 还没碰过 | 同上 |
| 生态贡献 | 分享推广价值 | 3 | 还没碰过 | 同上 |

## 本次候选检查（四行 + 使用者少做的一步）

- 输入槽：题面 content 写明的固定案例格式——`/input/case.json` 与 `task.md`，材料为 case.json `materials` 字段引用的 JSON 记录文件（reference_set / queries / search_results / local_records，均为 `{"records": [...]}`）。失败夹具与守成夹具都用这个格式，不用为新脚本定制的纯 markdown。
- 输出槽：`output_contract` 字段 `supplementary_search`（主产物 `/app/output/result.json` 内）与 `miss_classifications`——具体是 `new_hits[].matched_local`、`miss_count_after`、`misses_decreased`、`miss_classifications[].primary`，并联动 `coverage.coverage_rate_after_supplement`。这条改动改变该槽的值：不可用条目不再进入 `new_hits`，其漏检归因从查询/字段/来源码改为 `unavailable_record`。
- 失败夹具：`checks/fixtures/retracted-unavailable/`（EXAMPLE，不进包）。其中参考条目 R-003 为撤稿记录（flags=retracted/unavailable），被初始检索漏检且存在于 local_records.json。父版本在该输出槽上的值是错的：R-003 被补检"找回"为 `new_hits` 命中，归因被写成 `time_window_cutoff`，`miss_count_after=0`、`coverage_rate_after_supplement` 被抬到 1.0。命令 `python3 checks/check_unavailable_records.py v1.0.0-探针/scripts/run.py checks/fixtures/retracted-unavailable` 退出码 1。
- 守成夹具：`checks/fixtures/clean-no-unavailable/`（EXAMPLE）。其中无不可用条目。父版本在该输出槽上已做对：两条条目一条命中、一条被正常补检找回。改动之后该输出槽不变——同一夹具路径上新旧代码产出的 `result.json` 除 `coverage.denominator_definition` 文档串外逐字节一致，检查退出码仍为 0。
- 使用者少做的一步：不再需要在演示时人工把带撤稿、撤回、无法获取全文标记的参考条目从补检候选里剔除——技能在写结果前先识别这些不可用标记，把它们归为 `unavailable_record` 并保留为残余漏检，不当作补检命中。

## 出分卡

| 项 | 值 |
| --- | --- |
| 评分点原文和分值 | 实际效果 → 结果正确性 15 分：「评价覆盖率是否算得对、漏检归因是否成立、参考集与命中记录是否被如实使用。」 |
| 检查前退出码（父版本·失败夹具） | 1 |
| 检查后退出码（本版本·失败夹具） | 0 |
| 守成夹具退出码（父版本 / 本版本） | 0 / 0（`result.json` 除 denominator_definition 文档串外完全一致） |
| 包自检 | 通过：outputs/SKILL.md 唯一且在 outputs 根；21 个文件、约 107KB（≤25 文件、≤200KB，也低于题面 50 文件/2MB 硬上限）；全部 UTF-8 文本；无符号链接；无 `*.pyc`/`__pycache__`；全部 JSON 可解析；脚本通过 py_compile；无占位标记；无 GITHUB_URL.txt；`native_trace/native_trace.jsonl` 恰好一份且与轨迹相同 |
| 真实轨迹路径 | `work2/native_trace.jsonl`（conversation-record JSONL，本会话真实对话导出；未入库） |
| 本次真实的 model | claude |
| 本次真实的 harness | dsh |
| auth 邮箱 | austin0710@163.com |
| 已推送到私有仓库的 commit | 3bccef8（origin/main，仓库保持私有） |
