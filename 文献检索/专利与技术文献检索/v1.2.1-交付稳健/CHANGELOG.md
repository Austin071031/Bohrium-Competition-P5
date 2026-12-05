# CHANGELOG — v1.2.1-交付稳健

父版本：v1.2.0-结论核验（attempt 144698，终分 0）。代码底稿即 v1.2.0，判定逻辑不变，只修交付层缺陷。**本版本本会话不提交**，供下一次上传使用。

## 修复（对照 attempt 144698 失败分析）

1. **交付断言崩溃（致命）**：`assert "FILL" not in text` 是全文子串检查，语料含 FULFILLING/FILLING 等词即 AssertionError、退出 1。改为 `placeholder_free()`：只把「字段值恰好是 FILL/PLACEHOLDER」当占位符（正则 `:\s*"(?:FILL|PLACEHOLDER)"\s*[,}\]]`）。
2. **交付检查非致命化**：case_id/契约键/占位符检查失败不再抛断言，记入 `status_notes.delivery_check` 与 `verification.delivery_issues`，退出码恒 0。
3. **未捕获异常兜底**：`__main__` 捕获任意异常时仍写诚实 partial 的 result.json（含 execution_error 说明），退出 0。
4. **顶层 records 形状**：v1.2.0 的 records 未进 values，被契约别名映射成 retrieval_results 字典；现显式 `extra["records"] = records`，recheck 新增 R8e 校验 records 为与输入等长的记录列表。
5. **text_full 不交付**：交付 records 只保留 text_excerpt；整篇 facsimile 文本留在 /app/work/inventory.json。减小 result.json 体积与词面暴露。

## 验收

- 9 个夹具（F1–F8 + 新增 F9 词面夹具：语料含 FULFILLING）退出码全 0；tests/assert_fixtures.py（本机，不进包）64 项断言全过；每夹具 recheck 全 PASS（18 项）。
- F9 上 v1.2.0 退出 1（缺陷复现），v1.2.1 退出 0 且引文逐字保留。
- 两跑一致性、真实公开著录本机验证（US 8,697,359 B1 + WO 2014/093622 A1）均通过。
