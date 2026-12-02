# 多数据库联合检索（探针骨架）

这是第五期「文献检索 / 多数据库联合检索」的开荒探针，不是提分版。技能目录名与 frontmatter `name` 均为 `multi-db-joint-search`。

## 做什么

读取案例输入里的本地多库响应（Crossref、EuropePMC、publisher 或其他本地导入文件），抽出文献记录，按精确 DOI 归并，并尽快写出带契约字段的 `/app/output/result.json`。不发起在线请求，不编造文献或标识符。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。

本地夹具：

```bash
python3 scripts/run.py \
  --input /workspace/bohr-p5-kaohuang/work/challenge-5c918ff0/fixture/input \
  --work  /workspace/bohr-p5-kaohuang/work/challenge-5c918ff0/fixture/work \
  --output /workspace/bohr-p5-kaohuang/work/challenge-5c918ff0/fixture/output
```

## 五段职责

1. 分类：识别 `case.json`、`task.md` 和各库本地文件。
2. 有界机械修复：编码、DOI 去 URL 前缀、标题列表取值；坏文件记录后跳过。
3. 契约预填：写入全部 `output_contract` 字段和 `case_id`；不能确定的标 `draft`。
4. 交付核验：主文件落盘并可解析。
5. 一条运行命令：上面这一条。

## 限制

本骨架只做精确 DOI 归并，不做各库检索语法、模糊去重、冲突消解策略或覆盖率估计。结果通常是 `partial`，并写明缺什么。示例夹具中的输出只是示例，不是正式案例答案。

## 适用与不适用

- 适用：本地已有多库响应，需要一份可追溯的联合候选集。
- 不适用：实时远程检索、单库全文阅读、绕过访问限制。
