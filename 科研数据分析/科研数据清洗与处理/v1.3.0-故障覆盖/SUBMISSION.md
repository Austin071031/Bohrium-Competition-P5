# v1.3.0-故障覆盖

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-a0e888fa |
| Attempt ID | 149756 |
| 状态 | 已出分（scored / final） |
| 得分 | 66.3333 |
| 查询命令 | `playground status --attempt-id 149756 --json` |
| 父版本 | v1.2.0-字段增益（attempt 140625，终分 58；本份提交时本题最高） |
| 方向 | 故障覆盖：输入形态鲁棒性、编码/存储故障映射表、哨兵扩展与检出限分类、内嵌单位与工作单规则提取、字段级清单与近似重复保守标记 |

## 与父版本的关系

整份复制自 `v1.2.0-字段增益`。`v1.1.0-补齐主产物`（attempt 140023，终分 55.3333）整份丢弃，其四处改动（多表合并、字典换算表替换 `UNIT_FACTORS`、工作单 JSON 删行、`duplicate_groups`/`impact_scope`）**没有并入**本版本。父版本 `v1.0.0` 的长表路径与 `v1.2.0` 的三处新增全部保留。

本份只新增五处，每处都改变主产物字段：

1. 输入形态鲁棒性：字典多格式（JSON / Markdown 表 / CSV）、表头探测与 `metadata_preamble`、列名↔字段名归一（`field_matched`）。
2. 编码/存储故障宽覆盖：显式残迹映射表（最长优先）、控制字符、Excel 前导撇号、全角数字、Unicode 负号、千分位、微符号变体。
3. 缺失哨兵扩展与检出限分类：三型互不合并、检出限值置空且原文进 `_raw`、阈值进日志 `detail`。
4. 内嵌单位单元格（`1.5 mg/L`）与工作单规则提取（目标单位、QC 阈值）。
5. 字段级问题清单 `field_summary[]`、`consistency.field_summary_total` 对账、近似重复保守标记（两行都保留）。

详见 `CHANGELOG.md` 与 `README.md`。

## 守成

- `examples/minimal` 上，父版本 v1.2.0 与本版本的 `cleaned_table.csv` **逐字节相同**（`cmp` 无差异），两份进程退出码均为 0。
- `consistency.imputed_cell_count = 0`；`population_statistics_inferred = false`；minimal 工作单无显式因子，`workorder_steps` 无 `applied: true` 的换算步骤。
- 未覆盖 `/input` 原文件；脚本零模型请求、零网络调用；`partial`/`refused`/`undetermined` 退出码均为 0。

## 本机夹具退出码（只放开发目录 `checks/fixtures/`，标明 EXAMPLE，不进提交包、不进仓库）

| 夹具 | 断言要点 | v1.2.0 父本 | v1.3.0 本份 |
| --- | --- | --- | --- |
| `messy-header/` | 两条元数据进 `metadata_preamble`、一条 `field_matched`、`1.5`→`1500` | 退出码 1 | 退出码 0 |
| `encoding-faults/` | `−5`→`-5`、`１２`→`12`、`1,234`→`1234`、NBSP 去、`'7`→`7`、`â€™s` 整体变 `'s`、`Â°C`→`°C`、NUL 清除，全部带日志 | 退出码 1 | 退出码 0 |
| `sentinels-lod/` | `NA`/`n.d.`/`<0.01`/`0`/`0.0`/`-999` 六格分类正确、阈值在 `detail`、`imputed_cell_count=0` | 退出码 1 | 退出码 0 |
| `inline-units/` | `1.5 mg/L`→`1500`（带 `inverse_factor`）、`2 µg/L`→`2`、`3.2` 按既有规则 | 退出码 1 | 退出码 0 |
| `workorder-rules/` | `250` 打标留行、阈值来源写工作单第 2 步、第 1 步换算 `applied: true`、第 3 步 `impute_refused` | 退出码 1 | 退出码 0 |
| `near-dup/` | `near_duplicate_flag` 一条、两行都在清洗表、`near_duplicate_count=1`、完全相同的 `S1` 仍去重 | 退出码 1 | 退出码 0 |
| `who-reference/` | `Âµ`、全角数字、`<0.001` 三处全修、`imputed_cell_count=0` | 退出码 1 | 退出码 0 |
| `wide-metrics/`（父版本回归守成） | `1.5`→`1500`、`-999` 记缺失、`250` 打标、`delete_refused`/`impute_refused` 在账、可逆 OK | 退出码 0 | 退出码 0 |

## 真实发表汇总表 EXAMPLE（本机，不进包、不进仓库）

- 出处：WHO. *Guidelines for drinking-water quality: fourth edition incorporating the first addendum.* Geneva: World Health Organization; 2017. 化学品健康参考值表示例子集。
- 本地字典对 arsenic/cadmium/lead/mercury 四列给 `stored_unit=mg/L, canonical_unit=μg/L, factor=1000`。
- 本机副本手工注入清单：① 一个 `Âµ` 编码残迹（note 列 `reference value expressed in Âµg/L`）；② 一个全角数字 `０.０１`（arsenic 列）；③ 一个 `<0.001` 检出限值（cadmium 列）。
- 父版本三处原样（`０.０１`、`<0.001`、`Âµg/L` 不变）；本版本 arsenic `０.０１`→`10`、cadmium→`below_detection_limit` 且原文在 `_raw`、note→`µg/L`，`imputed_cell_count = 0`。
- 这不是平台的 3 个隐藏案例，本地通过不等于平台分数。

## 提交

- 本会话提交数：1。
- 提交命令（本会话只执行这一次，未重跑、未打 `/score`）：`playground submit --challenge-id challenge-a0e888fa --bundle submission-v130.zip --raw-messages native_trace/native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`
- 打包：`playground submit --dry-run` 生成 ARM 包后解包，删 `results/`、`logs/`，用真实实现替换 CLI 占位的 `src/reproduce.py`、`Dockerfile`、`requirements.txt`、`README.md` 与 `characterization.json` 的 `independent_characterization_pending`，放入 `native_trace/native_trace.jsonl`（本会话真实轨迹，与 `--raw-messages` 传入文件 `cmp` 相同），再压回 zip 提交清洗后的包。
- `outputs/SKILL.md` 在 outputs 根且唯一；`checks/`、失败夹具、正式答案、`GITHUB_URL.txt` 均不入包；仓库保持私有。

<!-- platform-verbatim attempt=149756 -->
- 提交回执：`status=submitted`、`attempt_id=149756`、`modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`model_source=declared`、`harness_source=declared`、`rawMessagesAvailable=true`、`bundle_sha256=0c8367969245d2159dfb55fa42081f8e9dcf4403c9509d6ccb9191ecd4ac301f`、`bundle_bytes=475483`。
- 出分结果（2026-12-07 22:30 北京时间查询）：`status=scored`；`resultsJson.harbor_status=scored`；`scoringState.scoreIsFinal=true`；`scoringState.state=final`；score：`66.3333`（harbor_reward 0.66333333，score_percent 66.333333，total_score 66.333333）。
- 评语（scoringDetails.summary）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- zeroReason：（空）；execLog：（空）；harbor_errors：`0`。
- outcome：`partial`；execStatus：`completed`。
- createdAt：2026-12-07 07:30:31 UTC（北京时间 2026-12-07 15:30:31）；updatedAt：2026-12-07 07:52:33 UTC（北京时间 2026-12-07 15:52:33）。
- 分类：已出分（score 66.3333 记这一次出分；高于父版本 140625 的 58，为本题当前最高终分）。
<!-- /platform-verbatim attempt=149756 -->
