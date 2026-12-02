# 文献筛选与智能排序（探针骨架）

这是第五期题目「文献筛选与智能排序」的开荒探针，技能目录名与 frontmatter `name` 均为 `literature-screen-rank`。它只做一件事：在组织方本地材料上对全部候选记录做筛选和排序，并写出 `result.json`。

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
  --work /tmp/screen-rank-work \
  --output /tmp/screen-rank-output
```

输入：`/input/case.json`、`/input/task.md` 以及它们引用的材料。工作目录：`/app/work`。主产物：`/app/output/result.json`。

## 方法

- 对本地候选集做全记录筛选，不丢行。
- 相关性用研究问题与纳入词在标题、摘要中的词面重叠计分；标题权重大于摘要。
- 判定为保留、待定或排除。摘要缺失、年份不清或输入中带有冲突意见时记为待定，不编造人工复核结论。
- 精确 DOI，或标题 + 作者 + 年份相同的记录会聚成重复簇（含预印本与正式发表导出），并留下 `file:line` 变更记录。
- 标明为合成重复或意见冲突的字段只当作输入夹具，不当作标准答案。
- 不发起在线检索，不编造文献。
- 案例若带 `output_contract`，会预填全部字段；不能确定的字段留空并标 `draft`。

## 限制

本骨架不加五个突破方向的专项检查，也不替代数据库接入、全文阅读或系统综述纳排。正式案例的隐藏材料不在本仓库中。`examples/minimal/` 仅用于说明接口，必须视为示例。
