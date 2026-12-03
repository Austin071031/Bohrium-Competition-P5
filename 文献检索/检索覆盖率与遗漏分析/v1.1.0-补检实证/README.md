# 检索覆盖率与遗漏分析（补检实证）

这是第五期题目「检索覆盖率与遗漏分析」的 v1.1.0 版本（父版本 v1.0.0-探针），技能目录名与 frontmatter `name` 均为 `retrieval-coverage-audit`。它只做一件事：在组织方本地材料上跑完「算覆盖—列漏检—做补检」并写出 `result.json`，并保证补检命中都有本地导入记录背书。

使用者少做的一步：不再需要在演示时人工逐条核对 `supplementary_search.new_hits` 里的每条补检命中是否真的存在于本地导入记录——技能自己在写入前完成这次核对，找不到本地记录的漏检条目保持残余漏检。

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
- 补检只在本地导入记录上执行；补检命中必须是本地导入记录中真实存在的记录，参考条目自身不算命中；只有新增命中时才报告遗漏下降。
- 撤稿、无法获取全文等不可用记录会标注并保留，不默默删掉。
- 不发起在线检索，不编造文献或引用状态。
- 案例若带 `output_contract`，会预填全部字段；不能确定的字段留空并标 `draft`。

## 限制

本版本只在父版本骨架上加了「补检命中须有本地记录背书」一条检查，其余四个突破方向未触及，也不替代数据库接入或系统综述纳排。正式案例的隐藏材料不在本仓库中。`examples/minimal/` 仅用于说明接口，必须视为示例；`checks/` 下的夹具与检查脚本为开发用 EXAMPLE，不进入提交包。
