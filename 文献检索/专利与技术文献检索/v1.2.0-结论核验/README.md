# 专利与技术文献检索（v1.2.0-结论核验）

第五期「文献检索 / 专利与技术文献检索」第三份。父版本 `v1.0.0-探针`（attempt 137577，终分 62.3333），代码底稿 `v1.1.0-增益补齐`（attempt 141287，终分 64.3333）。技能目录名与 frontmatter `name` 均为 `patent-tech-literature-search`。

## 本版改什么

力气分配：六成修内容，四成保住已有增益字段。字段名沿用 v1.1.0，判定逻辑重写：

- **实体解析**（`scripts/entity.py`）：记录→文献→同族三级分开；共享公开/授权/申请号核心归并为一个 `doc_id`，首页摘录不再单独占候选名次；`entity_model` 给出三个计数。
- **号码类型**：按形态判（60/61/62→provisional、29→design、90→reexam、PCT/WO/EP/US 年格式各有规则），同一号码核心全篇单一类型，冲突记 `number_conflicts[]`；查询侧号码不再是 `unknown`，检索式 terms 不再有数字碎片。
- **同族语义**：`families[]` 只装共享优先权的 `simple_family`（带 `priority_links[]` 族内边与 file:line 证据）；正文互引进 `observed_links[]`；只共享申请人/发明人/IPC/题名的对记 `near_misses[]`。
- **状态与期限**：`legal_status[]` 只含专利；official_extract/reprint/absent 三态，无官方摘录一律 null；冲突进 `status_conflict[]`；`term_estimate` 按 1995-06-08 分界两条规则计算，缺输入写 null。
- **权项版本**（`scripts/claims.py`）：认 `The invention claimed is` 等全部标题；A/B 文本分版本；`claim_diff` 词集差；双栏 >30% 宽间距行标 `layout_risk` 并 `-raw` 重抽；OCR 粘连标记原样保留。
- **结论层**（`scripts/answer.py`）：每查询 `answers[]`（facts 由脚本计算、A/B/C 分级、≤3 句结论、cannot_support、next_checks）+ 五面 `coverage_matrix` + 写盘前守卫计数 `guards{}`。
- **遗漏审计与效率**：`accounted[]` 每条记录有交代；`review_queue[]` 动作级（what/where/covers 逐条列出）；`efficiency` 条目数可复算。
- **复核自证**（`scripts/recheck.py`）：重新读入重算号码/归并/族/期限/引文/覆盖/效率/分级，逐项 PASS/FAIL 写 `recheck.json`，摘要嵌入 `result.verification`。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。`run.py` 保留读入、pdftotext 路径、契约预填、`case_id`、退出码 0；`gains.py` 抛错时仍写父版本形状、`status` 保持 `partial`、`status_notes` 记 `gains_failed`。不发起 HTTP，不新增模型请求。

## 本地验收（提交前已跑）

- 8 个夹具（F1 minimal、F2 两文本、F3 共享优先权、F4 只共享申请人/IPC、F5 状态三态+冲突、F6 期限、F7 WO 粘连与双栏、F8 缺 case/红标/无命中）全部退出 0，断言脚本 58 项全过，每个夹具 recheck 全 PASS。
- 同一输入两跑：documents/families/answers 分级与结论逐字一致。
- 真实公开著录（US 8,697,359 B1 + WO 2014/093622 A1，共享 61/736,527）本机验证：2 文献、1 简单族、期限 2033-10-15、recheck 17/17（该验证不进包）。

## 限制

只读本地文件；同族是本地证据简单族，非穷尽扩展族；无官方摘录时现势状态为 null；期限是计算值非法律意见；红标来源降级不展示原文。结果通常是 `partial` 并写明缺什么。`examples/minimal` 是示例，不是正式案例答案。

## 适用与不适用

- 适用：本地已有专利或技术文献材料，需要可核对的检索结论、同族口径、状态分级、权项版本与授权降级。
- 不适用：实时远程检索、侵权或自由实施结论、专利价值评估、绕过访问限制。
