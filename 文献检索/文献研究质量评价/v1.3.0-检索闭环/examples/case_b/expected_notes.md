# case_b 预期（illustrative，非官方案例）

输入：只有 3 篇全文，无查询日志/响应/引用图。
预期：检索层降级为语料筛选——queries 一条本地合成检索式（local_synthetic），iterations 记一跳（合成检索式→本地候选集），gap_notes 至少一条 off_scope 或 metadata_missing；counts 与状态说明.resolution_summary 写明未做联网检索。
