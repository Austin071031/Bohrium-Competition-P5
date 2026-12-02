# 文献知识图谱构建（v1.0.0-探针）

这是第五期「文献阅读 / 文献知识图谱构建」（`product-arena-10-760d1a0b`）的开荒探针骨架，不加方向检查。

## 做什么

一条命令读取 `/input/case.json` 与两篇独立论文材料，在同一张图谱里保留两篇的节点、关系和来源，把带 `case_id` 和 `output_contract` 字段的 `result.json` 写到 `/app/output`，并导出可读的 `graph.json`。每个实质节点和边带有该篇自己的 `source_id`、JATS `paragraph_id` 和原文短引。至少执行 3 个查询。跨篇相同表面形式默认记为不得合并，不把第一篇的 DOI、标题、作者套到第二篇，也不把不同论文的条件和数值结果合成一个结论。本包没有 PDF 页码，不会把自建第 1 页写成原 PDF 页。完整实体类型和深层关系不在本骨架范围内；结果记为诚实的 `partial`。

## 怎么跑

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

技能安装根目录是 `SKILL.md` 所在目录，评测时通常为 `/skills/weekly-skill`。

## 示例夹具（仅示例，不是正式案例）

夹具含两篇自拟短文（`primary-material.json`、`secondary-material.json`）、汇总索引 `material.json`、清单 `corpus-manifest.json`，以及仅供核对第二篇的 `secondary-publisher.xml`。运行后应得到退出码 0，并写出含 `papers`、`entities`、`relations`、`alignment`、至少 3 条 `queries` 的 `result.json`。

## 限制

- 不把缺篇材料补造成第三篇论文。
- 不发明 PDF 页码，也不从图像或未提供的实验数据推断数值。
- 不提交预制正式答案。不领取 GitHub 公开链接附加分。
