# v1.1.0-补检实证

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-0467f5db |
| Attempt ID | 138679 |
| 方向 | 补检实证（补检命中须有本地导入记录背书） |
| 父版本 | v1.0.0-探针（终分 75，attempt 137449） |
| 评分点 | 实际效果 → 结果正确性 15 分。题面原文：「评价覆盖率是否算得对、漏检归因是否成立、参考集与命中记录是否被如实使用。」 |
| 失败夹具检查（改动前·父版本）退出码 | 1 |
| 失败夹具检查（改动后·本版本）退出码 | 0 |
| 守成夹具检查（改动前·父版本）退出码 | 0 |
| 守成夹具检查（改动后·本版本）退出码 | 0 |
| 状态 | 已出分 |
| 得分 | 73 |
| 查询命令 | `playground status --attempt-id 138679 --json` |

<!-- platform-verbatim attempt=138679 -->
评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：（空）
<!-- /platform-verbatim attempt=138679 -->

一句话方向：补检命中必须落在本地导入记录中真实存在的记录上；不在本地库的漏检条目不再被自身标题词伪造成补检命中，保持残余漏检。

> 终分回填：attempt 138679 终分 **73**（scored / final，2026-12-03 12:21 北京时间更新），低于父版本 75 分，涨幅 −2。父版本判定不变（父版本仍为 v1.0.0-探针）。

## 归因表（平台只回总分，无分项分；判断列只能写「推断」）

依据只有一条：本题目前只有一个终分版本 v1.0.0-探针（75 分），它相对无父版本，不能提供「相对父版本只加一条针对某点的检查且涨分 ≥3」的证据；也没有任何针对单点的终分版本。因此全部评分点为「还没碰过」。

| 评分维度 | 评分点 | 分值 | 判断（推断） | 依据 |
| --- | --- | --- | --- | --- |
| 实际效果 | 任务完成度 | 15 | 还没碰过 | 无针对该点的终分版本；唯一终分版本是探针骨架 |
| 实际效果 | 结果正确性 | 15 | 还没碰过 | 同上；本版本第一次针对该点 |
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
| 可靠体验 | 异常处理 | 3 | 还没碰过 | 同上 |
| 生态贡献 | 文档完整性 | 3 | 还没碰过 | 同上 |
| 生态贡献 | 资源可复用性 | 4 | 还没碰过 | 同上 |
| 生态贡献 | 分享推广价值 | 3 | 还没碰过 | 同上 |

## 本次候选检查（四行 + 使用者少做的一步）

- 输入槽：题面 content 写明的固定案例格式——`/input/case.json` 与 `task.md`，材料为 case.json `materials` 字段引用的 JSON 记录文件（reference_set / queries / search_results / local_records，均为 `{"records": [...]}`）。失败夹具与守成夹具都用这个格式，不用为新脚本定制的纯 markdown。
- 输出槽：`output_contract` 字段 `supplementary_search`（主产物 `/app/output/result.json` 内），具体是 `new_hits[].matched_local`、`miss_count_after`、`misses_decreased` 及联动的 `coverage.coverage_rate_after_supplement`。这条改动改变该槽的值：无本地记录背书的幽灵命中被移除。
- 失败夹具：`checks/fixtures/ghost-supplementary/`（EXAMPLE，不进包）。其中参考条目 G-003 被初始检索漏检且故意不在 `local_records.json`。父版本在该输出槽上的值是错的：`new_hits` 写入一条 `matched_local` 即 G-003 参考条目自身（locator 指向 reference_set.json）的假命中，`miss_count_after=0`、`misses_decreased=true`、`coverage_rate_after_supplement` 被抬到 1.0。命令 `python3 checks/check_supplementary_hits.py v1.0.0-探针/scripts/run.py checks/fixtures/ghost-supplementary` 退出码 1。
- 守成夹具：`examples/minimal`（EXAMPLE）。父版本在该输出槽上已做对：5 条补检命中全部有 local_records.json 记录背书。改动之后该输出槽不变——同一夹具路径上新旧代码产出的 `result.json` 完全一致，检查退出码仍为 0。
- 使用者少做的一步：不再需要在演示时人工逐条核对 `supplementary_search.new_hits` 里每条补检命中是否真的存在于本地导入记录——技能在写入 result.json 前自己完成这次核对，找不到本地记录的漏检条目保持残余漏检。

## 出分卡

| 项 | 值 |
| --- | --- |
| 评分点原文和分值 | 实际效果 → 结果正确性 15 分：「评价覆盖率是否算得对、漏检归因是否成立、参考集与命中记录是否被如实使用。」 |
| 检查前退出码（父版本·失败夹具） | 1 |
| 检查后退出码（本版本·失败夹具） | 0 |
| 守成夹具退出码（父版本 / 本版本） | 0 / 0（`result.json` 完全一致） |
| 包自检 | 通过：outputs/SKILL.md 唯一且在 outputs 根；21 个文件、约 104KB（≤25 文件、≤200KB，也低于题面 50 文件/2MB 硬上限）；全部 UTF-8 文本；无符号链接；无 `*.pyc`/`__pycache__`；8 个 JSON 均可解析；脚本通过 py_compile；无占位标记；无 GITHUB_URL.txt；`native_trace/native_trace.jsonl` 恰好一份且与会话轨迹相同 |
| 真实轨迹路径 | `work/native_trace.jsonl`（conversation-record JSONL，本会话真实对话导出；未入库） |
| 本次真实的 model | kimi-k3 |
| 本次真实的 harness | dsh |
| auth 邮箱 | austin0710@163.com |
| 已推送到私有仓库的 commit | 9d45992（origin/main，仓库保持私有） |
