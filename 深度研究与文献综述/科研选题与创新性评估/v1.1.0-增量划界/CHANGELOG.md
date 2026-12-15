# CHANGELOG

## v1.0.0 — 增量边界档案（本题方向二）

`challenge-041f89c5`（科研选题与创新性评估）方向二。与同题方向一 `v1.1.0-前提闸门` 相互独立、零共享文件：本版不问"能不能做成"，只问"新在哪、被谁覆盖"，重心在下游增量划界与决策。

### 1. 五维比较矩阵（对应实际效果 40：已有工作比较）

`library.profile` 为设想与每篇对照工作在 task / method / data / evaluation / conclusion 上画像。取值只有三种来源并记录：`declared`（字段名命中）、`mined`（自由文本里出现维度名后接的从句）、`unknown`。不写的维度是 `unknown`，不用别的维度反推——反推就是造比较。

### 2. 逐维 delta 与不可比原因（对应实际效果 40：结果可核验性）

`compare.delta` 每维判 `same` / `differs` / `unknown`（内容词 Jaccard ≥ 0.60 视为 same），`delta_score` = differs 维数。关系分型：`duplicate` / `near_duplicate` / `thin_comparison` / `comparable_distinct` / `not_directly_comparable`，并由 `why_not_direct` 写明是哪一维缺失导致不能直接比。

### 3. 增量分型与覆盖判定（对应创新增益 15：方法改进）

- 分型：case 声明优先，否则按措辞推断，`type_origin` 记录来源；映射到声称维度（method→method，data→data，scenario→task，conclusion→conclusion）。
- 覆盖：用陈述的**区别性术语**（去掉每条陈述都会出现的动词）在对照工作画像里的命中比例判定。≥75% `covered_by`，≥25% `partially_covered`，零命中 `not_covered`，维度缺失 `unverifiable`。专门抓"措辞新、组件旧"。

### 4. 决策规则（对应实际效果 40：结论一致）

任一被覆盖 → `revise` 并点名要撤/收窄的条目；全部被覆盖 → `no_go`；无覆盖且最近工作 delta ≥ 2 → `go`；半数以上部分覆盖 → `revise`；无法判定 → `undetermined`。

### 5. 诚实范围声明

`uncertainty.scope` 写入输出："新颖性仅相对于本 case 提供的工作集，未做检索，不主张全局新颖"。结果不可被后续引用成全局新颖结论。

### 自测

`python3 scripts/selftest.py` → `selftest PASS 29/29`：示例（revise）+ 重复工作（no_go）+ 远距工作（go）+ 无对照工作（undetermined）+ 纯字符串工作（降级不静默成功）+ 确定性复跑。
