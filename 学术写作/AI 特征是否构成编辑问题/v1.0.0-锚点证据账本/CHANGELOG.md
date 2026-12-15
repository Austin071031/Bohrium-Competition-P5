# v1.0.0-锚点证据账本

父版本：无（与 v1.0.0-探针 方向正交，零共享文件）。

重心：**上游候选锚点发现与证据真实性账本**。在任何二元判断被采信之前，先固定每个候选在 Word
原稿中的段落/高亮/批注/分组位置，逐字核验引文，并记录可回查定位。

- 新增 `scripts/ledger.py`：OOXML 段落、表格、黄色高亮、原生批注解析；候选发现顺序为显式清单 →
  `candidate_groups` → Word 文本/批注中的候选编号 → 剩余高亮按文档顺序编号。无候选时如实报
  `无法判断`，不扩大候选范围。
- 每条判断输出 `candidate_id`、`expression_features`、二元 `verdict`、`contextual_function`、
  `evidence_quote`、`evidence_locator`（`word/document.xml#p<n>; candidates.txt:<line>`）、
  `handling_direction`，并附 `protected_content`、`revise_scope`、`decision_basis`、`gate_notes`。
- 引文逐字核验：`evidence_quote_verbatim` 为假则 `anchor_verified=false` 并写入 `uncertainties`。
- fail-closed 不变量门禁：越权把承担定义/适用条件/否定/方法顺序/证据边界/测量互证/比较基线/结果解释的
  候选判为 `应修改` 时强制翻转为 `应保留`；引导语修改范围收窄到引导语本身；越界候选编号忽略并记录。
- 支持 `--stage prepare|finalize` 与 `--decisions`：先产出证据账本，再合并逐候选决定。
- 输出 `result.json` 始终含 `case_id`、`result`、`evidence`、`status`、`uncertainties` 及 `output_contract`
  全部字段；缺失或异常时状态为 `部分完成` / `无法判断` / `失败`，退出码 0 或 1 与状态一致。
- 本地合成示例（非 C01–C03，非 P01）端到端自测 54 项断言通过：基线判断、门禁翻转、范围收窄、
  缺失原稿、仅高亮发现、观察性处方越界。
- 无第三方依赖，仅 Python 3.8+ 标准库；不含任何令牌或凭证。
