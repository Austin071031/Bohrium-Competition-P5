# v1.3.0-补齐主产物

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-0467f5db |
| Attempt ID | 140012 |
| 方向 | 补齐主产物：漏检归因以参考集自身元数据为准；补检不因本地记录来源/provider 标签不一致误拒真实记录 |
| 父版本 | v1.2.0-不可用处置（终分 78.3333，attempt 139061） |
| 评分点 | 实际效果 → 结果正确性 15 分（漏检归因是否成立）；结果完整性/可核验性（补检命中是否真实下降） |
| 已接收次数 | 4（137449=75 / 138679=73 / 139061=78.3333 / 140012=76.6667），在途 0，本次提交 1 |
| 状态 | 已出分 |
| 得分 | 76.6667 |
| 查询命令 | `playground status --attempt-id 140012 --json` |

<!-- platform-verbatim attempt=140012 -->
评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=140012 -->

一句话方向：父版本两处主产物行为还没做对——漏检的来源/年份归因用了本地导入记录元数据而非参考集元数据，补检命中判定拿本地记录的来源/provider 标签当索引位置误拒真实记录。本版本一次补齐两条，各自带失败夹具与守成夹具。

## 覆盖表（平台只回总分，无分项分；判断列只能写「推断」）

依据：父版本 v1.2.0-不可用处置终分 **78.3333**（attempt 139061），已接收 3 次。每条 content 行为只按「主产物 + 终分」推断，不按分项分。

| content 行为 | 改变的 output_contract 字段 / 主产物 | 判断（推断） | 依据 |
| --- | --- | --- | --- |
| 覆盖率分母=参考集（不反推、不用结果当分母） | `coverage.denominator` / `denominator_definition` | 父版本已经做对 | verify() 有 hits+misses=denom 与 denom≠结果条数两条断言 |
| 未命中文献保留并逐条列出（不把没找到当不相关） | `hit_matrix` / `miss_classifications` | 父版本已经做对 | hit_matrix 覆盖全部参考条目，miss 逐条列出 |
| 漏检归因到具体查询/字段/来源（用参考集自身元数据） | `miss_classifications[].reasons[].code` | 还没做对 | 父版本 source/year 取 `local_hit or ref`，本地与参考元数据不一致时归因错（probe 已证） |
| 补检命中须有本地记录背书（不伪造幽灵命中） | `supplementary_search.new_hits[].matched_local` | 单独交过且降分 | v1.1.0-补检实证只加这一条，终分 73 较父 75 降 2；本轮不放进 |
| 补检不误拒真实本地记录（来源/provider 标签不一致） | `supplementary_search.new_hits` / `miss_count_after` / `misses_decreased` | 还没做对 | 父版本 local_query_match 拿本地 source/provider 与查询来源比对，Crossref 等 provider 标签被误拒（probe 已证） |
| 撤稿/撤回/无法获取全文的识别与处置 | `miss_classifications[].primary` / `status_notes` | 父版本已经做对 | v1.2.0-不可用处置相对父版本只加这一条，终分 78.3333 较 75 高 3.3333 |
| 检索结果候选文献+元数据+来源定位 | `retrieval_results` | 父版本已经做对 | 候选、metadata、locator 已写入 |
| 证据记录可复核（file:line） | `evidence_records` | 父版本已经做对 | 查询/命中/漏检证据均带 file:line |
| 状态说明不补造文献（空结果/冲突/异常） | `status_notes` | 父版本已经做对 | 空结果/标识冲突/不可用均有 status_note |

「还没做对」共 2 条，全部放进本版本。「单独交过且降分」1 条（幽灵命中），按规则不放进本版本。

## 本次新进行为（每条 = 四行 + 使用者少做的一步）

### 行为 A：漏检归因使用参考集自身元数据（来源/年份）

- 输入槽：`/input/case.json` 与 `task.md`，材料为 case.json `materials` 字段引用的 JSON 记录文件（reference_set / queries / search_results / local_records，均为 `{"records": [...]}`）。失败夹具与守成夹具都用这个格式，不用纯 markdown。
- 输出槽：`miss_classifications[].reasons[].code` 与 `evidence`（主产物 `/app/output/result.json` 内）。这条改动改变该槽的值：`source_not_indexed` / `time_window_cutoff` 依据参考集自身 `source`/`year` 触发，不再被本地导入记录的 `source`/`year` 掩盖成 `residual_unclassified`。
- 失败夹具：`checks/fixtures/attribution-metadata/`（EXAMPLE，不进包）。R-1 参考 source=EuropePMC、本地（同 DOI）source=PubMed、查询只搜 PubMed；R-2 参考 year=2015、本地 year=2018、窗口 2017–2024。父版本把两者都归为 `residual_unclassified`（错）。`python3 checks/check_attribution_metadata.py <父 run.py> checks/fixtures/attribution-metadata` 退出码 1；本版本归 `source_not_indexed` / `time_window_cutoff`，退出码 0。
- 守成夹具：`checks/fixtures/clean-no-unavailable/`（EXAMPLE）。参考与本地 source/year 一致，父版本已做对（`field_too_narrow`）。改动后 `reasons[].code` 不变，`evidence` 的 `file:line` 由 local_records 改为 reference_set（预期改进），检查退出码仍 0。
- 使用者少做的一步：不再需要在演示时人工核对漏检条目的来源/年份该以参考集还是本地导入记录为准——技能在归因时始终以参考集自身元数据为准。

### 行为 B：补检不误拒真实本地记录（来源/provider 标签不一致）

- 输入槽：同上（`/input/case.json` + `task.md` + materials 的 `{"records": [...]}` 文件）。
- 输出槽：`supplementary_search.new_hits[].matched_local`、`miss_count_after`、`misses_decreased`（主产物 `/app/output/result.json` 内），并联动 `coverage.coverage_rate_after_supplement`。这条改动改变该槽的值：真实存在的本地记录不再因 `source`/`provider` 标签不一致被误拒，补检后遗漏真下降。
- 失败夹具：`checks/fixtures/supplement-source-label/`（EXAMPLE，不进包）。R-1 参考 source=EuropePMC，本地记录（同 DOI）只有 `provider=Crossref`（无 source 字段），查询搜 PubMed。父版本补检误拒该记录（`new_hits` 空、`miss_count_after=1` 不降）。`python3 checks/check_supplement_recovery.py <父 run.py> checks/fixtures/supplement-source-label` 退出码 1；本版本按标识符+查询词命中找回，退出码 0。
- 守成夹具：`checks/fixtures/clean-no-unavailable/`（EXAMPLE）。C-002 本地记录 source=PubMed 与查询一致，父版本已正常补检找回。改动后该输出槽不变，检查退出码仍 0。
- 使用者少做的一步：不再需要在演示时人工把本地导入记录里的 provider 名（如 Crossref）与查询来源对齐——技能补检按标识符+查询词命中，不拿本地记录的来源标签当索引位置去过滤。

## 出分卡

| 项 | 值 |
| --- | --- |
| 行为 A 失败夹具退出码（父版本 / 本版本） | 1 / 0 |
| 行为 B 失败夹具退出码（父版本 / 本版本） | 1 / 0 |
| 守成夹具退出码（父版本 / 本版本） | 0 / 0（`clean-no-unavailable` 两行为均 0；`reasons[].code` 不变，仅 evidence 定位点改为参考集） |
| 包自检 | 通过：outputs/SKILL.md 唯一且在 outputs 根；21 个文件、109259 字节（≤50 文件/2MB 硬上限）；全部 UTF-8 文本；无符号链接；无 *.pyc/__pycache__；全部 JSON 可解析；run.py 通过 py_compile；无真实占位标记；无 GITHUB_URL.txt；native_trace/native_trace.jsonl 恰好一份且 submission.json 的 outputs sha256 与打包文件一致 |
| 真实轨迹路径 | work3/native_trace.jsonl（conversation-record JSONL，本会话真实对话导出；未入库） |
| 本次真实的 model / harness | claude / dsh |
| auth 邮箱 | austin0710@163.com |
| 已推送到私有仓库的 commit | 15cf41c（origin/main，仓库保持私有） |
| 领取 GitHub 附加分 | 否（无 GITHUB_URL.txt） |
