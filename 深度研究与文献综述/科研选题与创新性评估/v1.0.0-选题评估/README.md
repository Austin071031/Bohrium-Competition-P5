# 科研选题与创新性评估 Skill

`research-topic-novelty-assessment`。把一份研究设想（研究问题 + 本机文献材料）做成可决策的选题评估结论：可检验的问题定义、按任务/方法/数据/评价/结论建的已有工作比较矩阵、逐条判定是否被已有工作覆盖的创新点增量台账、以及前提逐条有来源或标为假设的带条件可行性判断。以上四项都回链到带逐字引文与页/行定位的证据矩阵，并附问题拆解树、检索规划、多步工具调用记录、冲突证据两侧并列、综合结论、研究缺口与诚实不确定性。

## 用途与适用条件

**适用**：案例目录含 `/input/case.json` 与 `/input/task.md`，材料是本机文件（PDF 全文、txt、md、json 元数据记录），任务要求围绕一个研究设想做选题评估——判断问题如何表述才可检验、别人已做到哪一步、自己的增量在哪里、以现有条件能否做成，并且要求结论能回链到具体文献段落。

**不适用**：单篇文献逐句精读、全文翻译、写作润色、纯元数据核对（那些属于相邻课题）；需要联网检索或访问在线数据库的任务；需要重跑论文实验的任务。

## 调用方式

```bash
# The evaluator installs the skill at /skills/weekly-skill and copies the same
# files to /app/submission. Try both, then this file's own directory.
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found; expected /skills/weekly-skill or /app/submission" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

If the paths are remapped, pass them explicitly:

```bash
python3 "$SKILL/scripts/run.py" --input <input-dir> --work <work-dir> --output <output-dir>
```

`run.py` 支持显式路径映射（本地复跑用）：

```bash
python3 "$SKILL/scripts/run.py" --input <输入目录> --work <工作目录> --output <输出目录>
python3 "$SKILL/scripts/run.py" --stage prepare    # 只做拆解与候选检索
python3 "$SKILL/scripts/run.py" --stage finalize   # 写入判读后重跑闸门与产物
```

`--no-agent` 只用确定性判读；`--timestamp` 才写 `generated_at`（默认不写，保证两次运行逐字节一致）；`--strict` 在主产物 status 为 failed 时返回退出码 2。

## 输入与输出

| 位置 | 内容 |
| --- | --- |
| `/input/case.json` | 案例信封。字段名不固定：支持别名、camelCase、嵌套容器。`output_contract` 的每个键都会成为 `result.json` 的顶层键 |
| `/input/task.md` | 任务说明与输出要求 |
| `/input/**` | 材料：PDF 全文、txt/md、json 元数据。逐字节读取，不依赖文件名推断内容 |
| `/app/work/` | 中间产物：`candidate_bundles.json`（判读入口）、`judgments.template.json`、`passages.json`、`sources.json`、`decomposition.json`、`retrieval_plan.json`、`pages_S*.json`、`tool_calls.json` |
| `/app/output/result.json` | 主产物 |
| `/app/output/evidence_matrix.csv` | 证据矩阵的表格视图（UTF-8 文本） |
| `/app/output/run_report.md` | 运行报告：六类要点覆盖、质量指标、状态与限制 |

`result.json` 顶层固定含 `case_id`、`research_question`、`output_contract` 的每个键，以及：`decomposition`、`retrieval_plan`、`tool_calls`、`tool_call_summary`、`evidence_matrix`、`gate_report`、`rejected_evidence`、`conflicts`、`synthesis`、`research_verdict`、`research_gaps`、`uncertainty`、`topic_assessment`、`sources`、`quality_metrics`、`reproducibility`、`change_log`、`run_status`、`six_point_coverage`、`contract_map`。

四项交付同时挂在顶层键上，便于 `output_contract` 直接映射：`problem_definition`、`prior_work_comparison`、`novelty`、`feasibility`。

`topic_assessment` 汇总这四项：`problem_definition`（研究对象、关键变量、比较基线、预期结论、可证伪条件、逐条 `statements`）、`prior_work`（`comparison_matrix`：任务/方法/数据/评价/结论 + 不可直接比较的原因）、`novelty`（`increment_ledger`：方法/数据/场景/结论四类增量 + `covered_by_prior_work` + `coverage_basis`）、`feasibility`（`premises` 逐条 `supported`/`basis`、`risk_statements`、`conditional_conclusion`），以及 `deliverables_required` 与 `all_present`。四项都只引用过闸门的 `evidence_id`；材料没写的前提记为 `assumption_unverified`，不编造来源。

`contract_map` 记录每个契约键填到哪个内部字段；能不能映射都会写明。映射不到的键写成 `{"draft": true, "status": "unavailable", "reason": ...}`，不编造值，也不留 FILL 占位。

## 证据矩阵的比较字段（案例声明时才启用）

案例在顶层或 `constraints` 里声明 `comparison_fields`（如 `["dataset","horizon","metric","reported_value","baseline","direction"]`）时，每一行证据都带这些字段：

- Agent 在 `judgments/*.json` 里给的值优先，**不会被派生值覆盖**；显式写 `null` 表示「这句没写该字段」，也不会再被派生；
- 否则从引文句子里**保守**抽取：指标缩写或百分数、比较动词、紧邻 dataset/benchmark 的数据集名、紧邻 horizon/steps 的预测长度、紧跟在 than/versus/compared with 后的基线名；
- 抽取器**宁可留空也不猜**：`input-96-predict-336` 只取输出长度 336（不取 96）、`lower triangular`/`higher requirement` 不算方向、裸数字不算数据集；
- 歧义一律留 `null`，记入 `comparison_fields_missing`，并用 `comparison_fields_status` 标明来源（`agent`/`derived`/`partial`/`none`/`not_declared`）。自测断言「每个非空值都必须逐字出现在它自己那条引文里」。

空值是「材料没说」这一事实，不是失败——不为了让格子好看去编数据集或基线。整列都为空的字段会在 `uncertainty.undetermined_items` 里单列。

来源级纳排理由在 `screening_decisions`（逐来源给出 include/exclude、所依据的规则、理由、是否贡献了过闸门的引文）。

## 判读阶段（Agent 参与的唯一步骤）

`prepare` 之后候选集已经落在 `/app/work/candidate_bundles.json`，每条候选都带 `source_id`、`page`、`line` 与逐字文本。候选集分三层：逐子问题词面候选（每来源上限 3 条）、**来源要点扫描**（每个可检索来源的首页正文、全部表/图题、以及按要点显著性排序的其余句子，候选带 `"sweep": true`）、以及**覆盖率回填**（仍未进候选的来源补一个位）。

Agent 按 `/app/work/judgments.template.json` 为每个子问题写 `/app/work/judgments/<SQn>.json`，包含 `evidence`、`conclusions`、`conflicts`、`gaps`。**候选是地板不是天花板**：判读之后还要做**逐来源通读**——亲自打开 `/input` 下的每篇来源（`pdftotext <file> -`，表格用 `pdftotext -layout`），把每条头条发现按逐字引文 + 页/行记入证据表。头条发现指：与具名基线的比较结论、主实验的基准数值（数据集/预测长度/指标/数值）、作者自述的局限或未决问题、以及改变结论成立条件的适用范围。读完仍无发现的来源是可报告结果；从未打开的来源不是。

判读是**单调补全**：Agent 写下的条目不会被自动条目覆盖；自动判读只补 Agent 没覆盖的子问题与片段。模板里另有四个可选的选题评估块（`problem_definition` / `prior_work` / `novelty` / `feasibility`）：Agent 按材料填，没填的部分由过闸门的证据自动装配成对应交付，判读文件缺失时退化成较小但诚实的评估，而不是空表。这样即使判读文件缺失或格式错误，主产物仍然落盘。

## 闸门（fail-closed）

每条证据过两道检查：

1. **引文真实性**：引文在命名来源中逐字存在（先做 Unicode NFKC、连字符断行合并、空白折叠）。改写、翻译、拼接都会被拒。
2. **定位真实性**：引文确实落在记录的页上。定位缺失但能唯一命中某一页时，修复并记录 `locator_repaired`；命中多页或无法命中则拒绝并写明原因。

被拒条目留在 `rejected_evidence` 里，进入 `uncertainty.undetermined`，不进入证据矩阵，也不为任何结论提供支撑。通过闸门的条目 `quote_veracity` 与 `locator_veracity` 恒为 1.0。

## 退级行为

| 情况 | 行为 |
| --- | --- |
| 缺 `case.json` 或无法解析 | 写 `result.json`，`run_status.status=failed`，写明原因；不编造 |
| PDF 损坏 / 无解析工具 | 该来源保留 `readable=false` 与提取阶梯错误；整体降为 `partial`；可读来源继续出证据 |
| 材料与问题无语义交集 | 证据矩阵为空，每个子问题写成带检索依据的证据缺口；不产出看似合理的候选 |
| 判读文件格式错误 | 记录为 problem，自动判读继续完成产物 |
| 引文造假 | `quote_not_verbatim` 拒绝；通过条目的引文真实性仍为 1.0 |
| 来源互相冲突 | 两侧逐字引文都进 `conflicts`，给出证据强弱与适用范围说明 |
| 运行期未预期异常 | `run.py` 兜底，仍写出 `failed` 的 `result.json`，traceback 进 `run_report.md` |

## 依赖、权限与配置

- Python 3.8+。**核心管线只依赖标准库**，无网络调用，管线内模型请求数为 0。PDF 解析首选外部命令 `pdftotext`（poppler-utils）；缺失时回退到**可选**第三方包 `pypdf`；两者都不可用时该来源标记不可读。
- 运行期不写 `__pycache__`（`sys.dont_write_bytecode=True`），提交包保持纯文本。
- 权限：只需读 `/input`、写 `/app/work` 与 `/app/output`。不访问网络，不读取宿主个人文件，不写 `/input`。
- 配置：全部通过命令行参数或环境变量 `DEEP_RESEARCH_INPUT/WORK/OUTPUT/SKILL`，无需配置文件、无密钥。

## 最小调用示例（示例，不是正式案例结果）

`examples/minimal/` 是一份可直接运行的最小输入：

```bash
python3 "$SKILL/scripts/run.py" \
  --input examples/minimal --work /tmp/dr-work --output /tmp/dr-out
```

示意输出（节选，字段名以本机运行为准）：

```json
{
  "case_id": "example-minimal",
  "research_question": "Do transformer architectures outperform simple linear baselines for long-horizon time-series forecasting?",
  "evidence_matrix": [
    {"evidence_id": "E0001", "source_id": "S01", "locator": {"page": 1, "line": 4},
     "quote": "...", "stance": "challenges", "quote_veracity": true, "locator_veracity": true}
  ],
  "conflicts": [{"topic": "...", "side_a": ["E0002"], "side_b": ["E0001"],
                 "strength_note": "...", "scope_note": "..."}],
  "run_status": {"status": "success", "limits": []}
}
```

以本机实测为准；示例输出不是平台正式案例结果。完整节选见 `examples/minimal/expected_output.md`（标注为示例）。

## 适用范围与限制

- 只处理本机材料；材料缺失、无法判断、运行失败分别记录，不互相顶替。
- 自动判读的立场标签是检索辅助的启发式，不是最终判定；正式结论应优先采用 Agent 判读项。
- 引文中的数值按来源原文转述，Skill 不重跑来源实验、不做方法学审查。
- 元数据类 JSON 只作溯源，不作为可引用证据。

## 自查

```bash
python3 "$SKILL/scripts/selftest.py"     # 1 正常 + 1 比较字段 + 2 离题/空检索 + 3 退级，输出 PASS n/n
```

自查断言：正常夹具六类要点全覆盖、引文与定位真实性 1.0、契约键齐全、两次运行除时间戳外逐字节一致；退级夹具必须仍写出 `result.json` 且不编造证据。

## 维护

- 版本与变更见 `CHANGELOG.md`；方法与判据见 `references/METHOD.md`；契约与字段见 `references/CONTRACT.md`；失败模式与处置见 `references/FAILURE_MODES.md`。
- 脚本间接口：`common.py` 提供路径/哈希/原子写/规范化/工具账；`extract.py` 负责材料发现与提取；`plan.py` 负责案例解析、拆解、检索规划与候选；`adjudicate.py` 负责判读；`gate.py` 负责闸门；`finalize.py` 负责产物装配；`run.py` 负责编排。
