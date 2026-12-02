# CHANGELOG

## v1.0.0-探针

- 新增最小可运行骨架 `retrieval-coverage-audit`：一条 `python3 scripts/run.py` 完成输入分类、标识符机械修复、参考集覆盖率与漏检归因、本地补检、交付核验和契约预填，并在 `/app/output/result.json` 落盘。
- 覆盖率分母固定为冻结参考集，不用检索结果反推；补检仅在本地记录上执行，无新增命中不报告遗漏下降。
- 附带标明为示例的 `examples/minimal` 夹具，不是正式案例答案。
