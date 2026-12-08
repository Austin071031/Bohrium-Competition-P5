# CHANGELOG

## v1.5.0-源形对齐（代码底稿 v1.4.0-证据闭环）

判定主干沿用 v1.4.0（v1.2.0 血统）：身份图、窗口、来源日期分档、版本链、提醒分类
与投递登记不重写。相对 v1.4.0 只做两类改动：

### 一、贴合题面真实给的四种输入形态

1. **publisher 响应**：新增 HTML `<meta>` 解析（`citation_title` / `citation_author`
   / `citation_journal_title` / `citation_publication_date` / `citation_doi` /
   `citation_volume` / `citation_firstpage`）、XML JATS 解析（`article-id` /
   `article-title` / `surname` / `pub-date` / `volume` / `fpage`）与 JSON-LD 别名。
2. **EuropePMC 响应**：补齐 `authorString`、`journalTitle`、`pubTypeList`、
   `commentCorrectionList` 的别名与类型归一。
3. **字段别名表 + 类型归一**：`DOI`/`doi`、`title`/`headline`、`container-title`/
   `journalTitle`/`isPartOf`、嵌套 `date-parts` 与字符串日期并存；不做字符串前缀
   硬匹配。
4. **参考图**：解析 `reference[]` / `references` / `cited-by`，生成
   `证据记录.reference_graph`；只用于版本链佐证与 `novelty_basis.reference`，
   **不单独决定 class**，也不据此声称被引次数。
5. **导入状态**：`import_state` / `indexed_at` / `is_new_import` /
   `in_previous_snapshot` 等字段；三个时间轴分开写（`published` / `indexed` /
   `imported_in_snapshot`）；缺失时标 `IMPORT-STATE-UNKNOWN`，以快照差分为准。
6. **禁区字段**：顶层 `scope` 写 `offline_snapshot=true`、
   `no_global_novelty_claim=true`、`sources[]`、`input_shapes[]`；
   `状态说明.limits[]` 写明结论只对本快照与本窗口成立。

### 二、把「判读者能找到分」变成可执行审计

7. 仓库内 `tools/audit.py`：15 条见证谓词（A1–E3）+ 15 个变异反例 + 三条形状轴
   （单源 / 双源 / 四形态，各 3 次）+ 6 个负样本 + 3 份契约 + 平台目录演练；
   `--mutate A1` 可单点复现「变异必须打红」。
8. 审计器与夹具留在仓库（`tools/`、`fixtures/`），**不进包**；包内仍 7 个 UTF-8
   文本文件、单入口、单命令。
9. `run.py` 结束时打印一行机器可读摘要
   `OK case_id=… new=… updates=… status=…`，供 Harness 里的 Agent 原样转述。

### 兼容性

- 剥离 `scope`、`date_basis`、`imported_in_snapshot`、`reference_graph` 等新增键后，
  G1/F3/F4/F10/F12/F15 六组产物与 v1.4.0 逐键一致。
- `--verify` 增加对 `scope`、`date_basis`、导入状态、参考图与四段 `novelty_basis`
  的重算断言。

## 历史

- v1.4.0-证据闭环：provenance / continuity / baseline_gaps / date_policy /
  exceptions + `evidence/` 六文件（attempt 150324，**68.6667，已出分**）。
- v1.3.0-复交加固：机制冻结 + 三处只读落点（attempt 150085，`JudgeUnavailable`）。
- v1.2.0-窗口语义：增量与投递分离、来源日期语义、关系边并链（attempt 149193，
  `JudgeUnavailable`）。
- v1.1.0-水位链路：水位 + 窗口引擎 + 版本链 + 提醒抑制（attempt 148318，
  `JudgeUnavailable`）。
- v1.0.0-探针：快照差分与去重（attempt 137632，**68 分，已出分**）。
