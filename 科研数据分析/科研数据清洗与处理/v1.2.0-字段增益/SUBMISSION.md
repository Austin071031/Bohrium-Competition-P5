# v1.2.0-字段增益

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-a0e888fa |
| Attempt ID | 140625 |
| 状态 | 已出分（scored / final） |
| 得分 | 58 |
| 查询命令 | `playground status --attempt-id 140625 --json` |
| 父版本 | v1.0.0-初版（attempt 139083，终分 55.6667）——不是 v1.1.0 |
| 方向 | 字段增益：宽指标列字段规则、工作单步骤账（拒绝填补/删行）、可逆一致性记录 |

## 与父版本的关系

整份复制自 `v1.1.0` 之前的父版本 `v1.0.0-初版`。`v1.1.0-补齐主产物`（attempt 140023，终分 55.3333）整份丢弃，其四处改动（多表合并、字典换算表替换、工作单 JSON 删行、`duplicate_groups`/`impact_scope`）**没有并入**本版本。

本份只新增三处、每处都改变主产物字段：

1. 按字段处理汇总表指标列（`cleaned_table.csv` 指标列 + `change_log.json`）。
2. 工作单步骤账（`quality_report.json` 的 `workorder_steps[]`）。
3. 可复算一致性与可逆换算（`quality_report.json` 的 `consistency`）。

详见 `CHANGELOG.md` 与 `README.md`。

## 守成

- `examples/minimal` 上，父版本 `v1.0.0-初版` 与本版本的 `cleaned_table.csv` **逐字节相同**，两份进程退出码均为 0。
- 本版本 `quality_report.json` 仍有从清洗表重算的 `row_count`、`missing_subtypes`、`outlier_count`；`consistency.imputed_cell_count = 0`；`workorder_steps` 中没有任何 `applied: true` 的换算步骤（minimal 工作单无显式因子）。

## 本地失败夹具（本机 dev 目录，不进提交包、不进仓库）

`checks/fixtures/wide-metrics/`（标明 EXAMPLE）：列 `study_id`、`nitrate_mg_L`、`lead_ug_L`，无 `value` 列。

- 父版本 `v1.0.0`：`nitrate_mg_L` 仍为 `1.5`，检查脚本退出码 1。
- 本版本：`1.5 → 1500`，`-999` 记缺失类型，`250` 留行并带 outlier 标记，`impute_refused` 与 `delete_refused` 在步骤账，`consistency.reversible.ok = true`，`imputed_cell_count = 0`，退出码 0。

## 真实发表汇总表 EXAMPLE（本机，不进包、不进仓库）

- 出处：WHO. *Guidelines for drinking-water quality: fourth edition incorporating the first addendum.* Geneva: World Health Organization; 2017. 化学品健康参考值表示例子集。
- 本地字典对 arsenic/cadmium/lead/mercury 四列给 `canonical_unit=μg/L, factor=1000`；跑父版本与本版本，父版本数值不变，本版本 `0.01→10`、`0.003→3`、`0.006→6`，`imputed_cell_count = 0`、`status = success`。
- 这不是平台的 3 个隐藏案例，本地通过不等于平台分数。

<!-- platform-verbatim attempt=140625 -->
- status：`scored`；resultsJson.harbor_status：`scored`；scoringState.scoreIsFinal：`true`；scoringState.state：`final`；score：`58`（harbor_reward 0.58，score_percent 58，total_score 58）
- 评语（scoringDetails.summary）：Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
- zeroReason：（空）
- execLog：（空）；harbor_errors：`0`
- outcome：`partial`；execStatus：`completed`
- createdAt：2026-12-04 02:29:01 UTC（北京时间 2026-12-04 10:29:01）；updatedAt：2026-12-04 22:31:45 UTC（北京时间 2026-12-05 06:31:45）
- 分类：已出分（score 58 记这一次出分；高于父版本 139083 的 55.6667）
<!-- /platform-verbatim attempt=140625 -->