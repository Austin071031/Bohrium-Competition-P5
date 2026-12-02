# 最小调用示例（示例，不是正式案例结果）

## 输入

- `case.json`：`case_id` 为 `example-min-joint-search`，`materials.sources_dir` 为 `sources`。
- `task.md`：在本地 Crossref / EuropePMC / publisher 响应中检索 CRISPR-Cas 相关文献。
- 本地文件：同一篇 `10.1126/science.1225829` 的三种库形态，外加只出现在 Crossref 的 `10.1126/science.1231143`。字段来自公开 Crossref 元数据；未编造 pmid/pmcid。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /path/to/example/input \
  --work /tmp/work \
  --output /tmp/output
```

## 示意输出（示例）

`/tmp/output/result.json` 含 `case_id`、`status: "partial"`、两条联合记录（一篇三库来源、一篇仅 Crossref）、带 `file:line` 的 `sources`/`evidence`，以及“只做精确 DOI 归并、未做在线检索”的 `limits`。

以上输出仅为接口示意，不是正式测试案例的答案。
