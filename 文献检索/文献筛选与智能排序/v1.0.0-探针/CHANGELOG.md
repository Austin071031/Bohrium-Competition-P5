# CHANGELOG

## v1.0.0-探针

- 新增最小可运行骨架 `literature-screen-rank`：一条 `python3 scripts/run.py` 完成输入分类、标识符机械修复与重复簇归并、全记录筛选排序、交付核验和契约预填，并在 `/app/output/result.json` 落盘。
- 筛选只依据本地候选和题面研究问题的词面重叠；摘要缺失与输入中的意见冲突记为待定，不编造人工复核，也不发起在线检索。
- 附带标明为示例的 `examples/minimal` 夹具，不是正式案例答案。
