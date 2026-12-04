# 检索覆盖率与遗漏分析（定向增益）

这是第五期题目「检索覆盖率与遗漏分析」的 v1.4.0 版本（父版本 v1.2.0-不可用处置，attempt 139061，终分 78.3333），技能目录名与 frontmatter `name` 均为 `retrieval-coverage-audit`。它在父版本骨架上只改补检策略：把原来一条混着所有原因的补检查询，改成按漏检主类各做一条定向本地查询，并给出同参考集的前后对照。撤稿/撤回/无法获取全文的处置沿用 v1.2.0。

使用者少做的一步：不再需要在演示时人工说明「哪一类漏检被哪一条补检找回」——技能按漏检主类各生成一条定向查询，每条查询单独成一次 pass，新命中各自带 `query_id`，并写 `same_reference_set_comparison`（分母前后相等、分子与漏检前后对照）。

## 调用

评测环境：

```bash
SKILL=/skills/weekly-skill
# 若该路径不存在，则 SKILL 取本 README / SKILL.md 所在目录
python3 "$SKILL/scripts/run.py"
```

本地示例夹具（示意，不是正式案例）：

```bash
python3 scripts/run.py \
  --input examples/minimal \
  --work /tmp/coverage-work \
  --output /tmp/coverage-output
```

输入：`/input/case.json`、`/input/task.md` 以及它们引用的材料。工作目录：`/app/work`。主产物：`/app/output/result.json`。

## 方法

- 覆盖率分母来自冻结参考集中的应检条目，不用检索结果列表反推分母。
- 命中判定：先标识符（DOI / PMID / PMCID），再标题 + 作者 + 年份。
- 漏检按具体查询式、检索字段或来源归类，证据带 `file:line`。
- 定向补检：按漏检主类各做一条本地查询（同义词补词 / 字段放宽 / 时间窗扩到记录年份 / 来源改为记录所在来源），每条查询单独成一次 pass，命中断只属于该 pass；`identifier_anomaly`、`not_in_local_corpus`、`residual_unclassified` 不发明查询，在 `passes` 里写明不触发的原因。
- 同参考集前后对照：`same_reference_set_comparison.denominator_before` 等于 `denominator_after`，`explained_by_new_hits` 只有在新命中条数等于漏检减少条数时才为 true。
- 只有漏检数下降、新增命中、且每条命中都能归到某次 pass 时，`misses_decreased` 才为 true；没有新增命中就保持 false。
- 撤稿、撤回、无法获取全文等不可用记录会标注并保留：漏检归因为 `unavailable_record`（带原因），不生成查询，不进 `new_hits`，不虚抬补检后覆盖率。
- 不发起在线检索，不编造文献或引用状态。
- 案例若带 `output_contract`，会预填全部字段；不能确定的字段留空并标 `draft`。

## 限制

本版本只改补检策略与 `supplementary_search` 字段，并把 `source_not_indexed` 的归因落点从固定 `queries[0]` 改为「来源列表里确实没有该记录来源」的那条查询。漏检归因的元数据读取（年份/来源）、`target = local_hit or ref` 与 `local_query_match` 的来源/年份过滤均保持 v1.2.0 原样；v1.1.0 与 v1.3.0 的三处改动没有并入。本技能不替代数据库接入或系统综述纳排。正式案例的隐藏材料不在本仓库中。`examples/minimal/` 仅用于说明接口，必须视为示例；`checks/` 下的夹具与检查脚本为开发用 EXAMPLE，不进入提交包。
