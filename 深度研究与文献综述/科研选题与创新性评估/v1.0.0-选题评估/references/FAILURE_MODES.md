# 失败模式与处置

原则：**材料缺失、无法判断、运行失败三者分开记录**；任何一条都不允许用编造内容顶替；任何一条都不允许阻止 `result.json` 落盘。

| 编号 | 触发 | 检出点 | 产物行为 | 证据矩阵是否受影响 |
| --- | --- | --- | --- | --- |
| F01 | `/input` 不存在 | `run.py:main` | `result.json` 写出，`run_status.status=failed`，`limits` 记原因 | 空 |
| F02 | `case.json` 缺失或非法 JSON | `plan.load_case` | `case.parse_error` 记录；用 task.md 推断研究问题；继续 | 可用则照常 |
| F03 | `case.json` 根不是对象 | 同上 | `parse_error` 记根类型；不猜测结构 | 可用则照常 |
| F04 | PDF 损坏 / 加密 / 无文本层 | `extract.extract_pdf` | 三路全失败 → `readable=false`，`errors` 保存三级返回码；整体降 `partial` | 该来源零贡献 |
| F05 | `pdftotext` 缺失 | `_run_cmd` 返回 127 | 记 `pdftotext rc=127`，退回 pypdf | pypdf 结果照常 |
| F06 | `pypdf` 缺失 | `_pypdf` ImportError | 记 `tool_unavailable`（`skipped`，retries=2） | 前两路结果照常 |
| F07 | PDF 单页解析异常 | `_pypdf` 逐页 try | 该页文本记空并写错误，其余页照常 | 其余页照常 |
| F08 | Office 二进制无解析器 | `extract_source` | 找同名 `.txt` 旁车；无则 `readable=false` 并说明 | 该来源零贡献 |
| F09 | 图片无 OCR | `extract_source` | `kind=image`，`readable=false`，不猜测内容 | 该来源零贡献 |
| F10 | 权限不足（读输入/写中间） | OS 异常 | `Ledger.classify_error` → `permission_denied` 入工具账；不静默跳过 | 按实际可读部分 |
| F11 | 检索为空（材料离题） | `_passage_score` 相关性门槛 + 要点扫描相关性闸门 + junk 过滤 | 候选为空 → 证据矩阵为空、每个子问题写检索缺口、`undetermined_items` 单列 | 空，且**不产出看似合理的候选**（已用两条离题夹具锁定：无词面重叠、以及词面重叠但语义空洞） |
| F25 | 比较字段无法从句子确定 | `derive_comparison_fields` 严格派生 | 该字段留 `null`，记 `comparison_fields_missing`；整列皆空时进 `undetermined_items` | 保留该行，不编造值 |
| F26 | 可行性前提材料未写 | `build_topic_assessment` | 该前提记 `basis=assumption_unverified`、`supported=false`；`conditional_conclusion.verdict=conditional` 并点名未证实前提 | 不受影响 |
| F27 | 四交付之一无过闸门证据 | 同上 | 该交付写 `status=no_evidence`；`topic_assessment.all_present=false` | 其余交付照常 |
| F12 | 判读文件 JSON 损坏 | `load_agent_judgments` | 记 `problem`；自动判读照常合并 | 自动条目照常 |
| F13 | 判读条目缺 `quote` | 同上 | 记 `problem` 并跳过该条 | 其余照常 |
| F14 | 引文被改写/拼接/翻译 | `gate.verify_item` | `quote_not_verbatim` 拒绝，入 `rejected_evidence` | 该条不进入 |
| F15 | 引文过短（<12 字符） | 同上 | `quote_too_short` 拒绝 | 该条不进入 |
| F16 | 定位不在该页，但全篇唯一命中另一页 | 同上 | **修复**定位，记 `locator_repaired`，接受 | 该条进入，定位已更正 |
| F17 | 定位多页命中或零命中 | 同上 | `locator_ambiguous` / `quote_not_on_recorded_locator` 拒绝 | 该条不进入 |
| F18 | 引用了不存在的 `source_id` | 同上 | `unknown_source_id` 拒绝 | 该条不进入 |
| F19 | 来源互相冲突 | `build_conflicts` | 两侧逐字引文都写入 `conflicts`，附强弱与适用范围 | 两侧都保留 |
| F20 | 子问题有候选但零通过 | `build_gaps` | `evidence_gap`，写明候选数与拒绝数 | 如实为空 |
| F21 | 结论仅单一来源支持 | `build_gaps` / `uncertainty.bias` | `replication_gap` + `single_source_claims` 计数 | 保留但标低置信 |
| F22 | 未列出 `output_contract` 的键 | `build_result` | 写成 `draft/unavailable` 并附 `declared`；记入 `contract_map` | 不影响 |
| F23 | 运行期未预期异常 | `run.py` try/except | 仍写 `failed` 的 `result.json`；traceback 进 `run_report.md` | 空 |
| F24 | 工具超时 | `_run_cmd` 捕获 `TimeoutExpired` | 返回码 124，记 `tool_timeout` | 退回下一路 |

## 不做的处置

- 不为凑数生成候选或结论；
- 不把 `unknown` 当作 `mismatch`，不把缺失当作否定；
- 不因某一来源不可读而改写其他来源的引文；
- 不把 `outcome=partial` 读作需要再写一份总体诊断；
- 不把平台隐藏案例的推断当成实测结果写入任何产物字段。
