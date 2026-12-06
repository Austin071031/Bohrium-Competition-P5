# v1.2.0-判断落地

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-bace1c46` |
| Attempt ID | 144575 |
| 方向 | 判断落地：页码级定位、引文校验、算术核对、scale_effects、独立 recheck |
| 评分点 | 使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）。实际效果、可靠体验、生态贡献沿用前两版骨架并扩文档。GitHub 公开链接附加分不领。 |
| 父版本 | v1.1.0-增益补齐（attempt 141155，`.pyc` 进包未评测）→ v1.0.0-探针（attempt 137664，终分 66） |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |
| 状态 | 已出分（status=scored / harbor_status=scored / scoringState.state=final / scoreIsFinal=true） |
| 得分 | 75.3333（resultsJson.harbor_score 75.333333） |
| 查询命令 | `playground status --attempt-id 144575 --json` |
| 提交时间（北京时间） | 2026-12-05 15:11 |
| 查询时间（北京时间） | 2026-12-06 23:46 |
| 包 sha256 | `06343407303771a306b3369e081a6e456f2bc7e75eec4935f213ddc434d9c6bc` |
| 仓库 commit | 见本次推送 |

<!-- platform-verbatim attempt=144575 -->
status: scored
scoringState.state: final
scoringState.scoreIsFinal: true
score: 75.3333
resultsJson.harbor_score: 75.333333
评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=144575 -->

提交当时的排队快照（submitted / evaluating / score 0）已由上方终评记录替换。

## 本版相对 v1.1.0 的变化

- 页码级定位：`extract.py` 按 `pdftotext` 分页符拆页，locator 到
  {file, page, line, section, table}，标题行单独成节只作摘要级证据。
- 引文校验：`--finalize` 合并 agent 行时逐条校验引文是否存在于所标页，
  通不过进 `rejected_rows` 并回落规则行；`verification` 记
  quotes_checked/verified/rejected。
- 算术核对 `checks.py`：`n_enrolled_vs_analyzed`、`group_sum`、
  `percent_denominator`、`ci_p_mismatch`、`effect_from_means`、
  `events_exceed_n`，每条 calc 行带双数字原文片段与
  `{a, b, op, tolerance, verdict}`，解析不唯一只记 ambiguous_calcs 不猜。
- `scale_effects`：abstract_downgrade / absence_not_risk 含前后等级与
  双引文。
- 独立复核 `recheck.py`：重抽原文、验引文、用自带重放表复核判级一致性、
  重算总等级与队列，写 `/app/output/recheck.json`，不导入判级聚合代码。
- 三段式：第一段确定性兜底 <20s 写完整 result.json；第二段 agent 读
  `span_pack.md` 写 `fill/<doc_id>.json`；第三段 `--finalize` 幂等合并。
- 量表扩到 15 种研究类型与 9 组类型检查点；固定偏倚条目与类型检查点
  按构念去重，消除重复计队。
- 文档：`docs/SCALE.md`、`docs/RECHECK.md`、`docs/failure_notes.md`。

## 夹具断言（本地，tests/assert_fixtures.py 不进包）

F1 交叉试验：≥14 行、四族非空、blinding_*=明确存在、washout=证据不足、
overall=高风险、队列 ≤3、scale_effects 在案、recheck 全 PASS。
F2 仅摘要：abstract_only、盲法 证据不足、总等级非低风险、
abstract_downgrade 在案。F3 扫描 PDF：全行 不可评价、status=partial、
full_text_unavailable、无编造引文。F4 数字不一致：calc 行引文含 120
与 96、overall=高风险、recheck PASS。F5 系统综述：
dual_screening/heterogeneity/publication_bias 有行、未报告与证据不足
分开。F6 双文档：跨文档 washout 不一致写 状态说明.conflicts。F7 缺
case.json：status=refused、result.json 仍写出、退出码 0。
`--finalize` 幂等。全部断言通过。

fill 合并实测：编造引文拒收、未知 item_id 拒收、越枚举等级拒收，合法行
以 merged/agent 标注，quotes_rejected 计数正确。

## 真实材料（本机验证，不进包、不进仓库的正文）

- Farjo R 等，*Efficient non-viral ocular gene transfer with compacted DNA
  nanoparticles*，PLoS One，2006-12-20，DOI `10.1371/journal.pone.0000038`，
  PMID 17183666，PMC1762345（全文 PDF 8 页）。type=animal_preclinical，
  19 行，弃权率 0%，队列 5，overall=证据不足，quotes_verified 8/8，
  recheck PASS；连跑两次 `(item_id, grade, quote)` 集合完全一致。
- Cureus 病例报告（*A Lingual Slip: Intraoral Retrieval of an
  Extraosseously Displaced Mandibular Third Molar Fragment…*，2026，DOI
  `10.7759/cureus.119050`，约 4 页）。首轮 cross-sectional imaging 误判
  已修（类型模式收紧）；type=case_report，19 行，弃权率 0%，队列 5，
  recheck PASS。

## 打包闸门（第 12 节九项）

白名单 + UTF-8 + 单文件 ≤500KB 审计对最终 zip 的 outputs/ 跑，bad=[]；
`outputs/SKILL.md` 恰好一份在根上；`native_trace/native_trace.jsonl` 恰好
一份（本次会话真实轨迹）；无 `results/`、`logs/`、`GITHUB_URL.txt`、
`session_trace.jsonl`、二进制、符号链接；全包 27 文件、306,832 字节；
`zipinfo | grep -E 'pyc$|__pycache__|\.git'` 无输出；`example_result.json`
JSON 合法；干净副本按 /skills/weekly-skill 相对结构零参数跑通；
`src/reproduce.py` 为真实复现脚本（在示例夹具上跑 outputs/scripts/run.py），
本地复跑 exit=0。

## 出分卡

- 包：`outputs/SKILL.md` 在根上且只有一条；无 `results/`；无 `GITHUB_URL.txt`
- 轨迹：本次会话的 conversation-record JSONL
- model：`grok-4.7`
- harness：`cursor-agent`
- 邮箱：`austin0710@163.com`
