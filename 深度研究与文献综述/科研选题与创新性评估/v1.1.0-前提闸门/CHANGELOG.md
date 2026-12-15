# CHANGELOG

## v1.0.0 — 前提准入闸门（本题方向一）

`challenge-041f89c5`（科研选题与创新性评估）方向一。与同题方向二 `v1.1.0-增量划界` 相互独立、零共享文件：本版不问"新在哪"，只问"能不能做成"，重心在上游证据真实性。

### 1. 前提台账取代"技术路线可行"（对应实际效果 40：任务完成度 / 结果可正确）

`premise.extract` 把设想拆成可检验前提，来源三处：case 声明的 `premises`、`constraints`（约束本身就是前提）、`proposal` 里带承诺动词或数量的句子。没有承诺的散文不会变成前提。每条前提给出 `premise_id` / `kind` / `text` / `tokens`。

### 2. 准入闸门 fail-closed（对应实际效果 40：结果可核验性）

`gate.verify_one` 三档检查：折叠加固后逐字出现（NFKC + 连字 + 去连字符）、页码存在且含该引文、行号能落到该页真实行。失败保留诚实名 `quote_not_verbatim` / `locator_mismatch` / `source_missing`，不降级为"可能支持"。

case 自带引文（`premises[].quote` + `source` + `page`）时，该引文按原样判——不允许用材料里另一段替换它蒙混过关。

### 3. 可用性主张与反证各有专判（对应创新增益 15：方法改进）

- 可用性主张（"能拿到准入协议""能招到标注员""无需许可"）必须由处置性表述支持；仅复述需求不算支持。这挡住本题最常见的假证据。
- 反证只有一条规则：同一名词上数字冲突。散文否定与沉默都不判反证。

### 4. 带条件的结论无自由参数

`gate.verdict_from`：任一前提反证/引文失效 → `blocked`；无一条支持 → `undetermined`；有支持但仍有假设 → `conditional`；全支持 → `feasible`。`feasible` 不可达当任一前提仍是假设。

### 5. 约束矩阵与诚实降级（对应可靠体验 10：异常处理）

`matrix.build` 按 data / compute / time / personnel / access / instrument 生成需求-授予对照，缺口写明原因。无材料、全部不可读、无可检验前提 → `partial` + `undetermined`；异常 → `failed`，仍写出可解析 `result.json`，traceback 进 `audit_report.md`。

### 自测

`python3 scripts/selftest.py` → `selftest PASS 38/38`：正常路径（blocked，含 1 条反证 3 条假设）+ 无材料 + 材料跑题 + 伪造引文 + 源不可读 + 确定性复跑字节一致。
