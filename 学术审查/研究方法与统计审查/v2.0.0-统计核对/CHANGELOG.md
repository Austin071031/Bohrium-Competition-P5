# 变更记录

## v2.0.0-统计核对（本版）

替代 `v1.0.0-复算审查单`。v1 在同题上评 0 分，平台给出的原因是未找到完整且真正推导出的解；对照同赛道已得 73.33 的 `v1.0.0-论证链`，差别不在检查项多少，而在 v1 把确定性工作压给了模型。

### 结构调整

- **确定性工作前移**。v1 要求模型先抄统计事实到 `stat_facts.json`，再跑 `recompute.py`，再抄缺项主张到 `absence_claims.json`，再跑 `verify_absence.py`。四步写盘在 64 次请求与 900 秒预算内做不完，结果是闸门永远拿不到完整批次。v2 把 S1–S10 复算与 A1–A15 全文扫描全部放进 `prepare_case.py`，模型第一次调用前结果已在磁盘上。
- **判读只做判读**。模型读 `stat_checks.json` 与 `absence_scan.json`，把结论抄进 finding 的 `recompute` 与 `absence` 块，不重算、不自行搜词。
- **不再 fail-closed 到死锁**。v1 的 12 条阻断闸门互相咬合，任一不过就无产物。v2 的闸门只管形式与来源一致性（字段、逐字引文、定位、缺陷类与状态组合、缺项举证、建议可执行、规则上限），且 `finalize_result.py` 无条件写出完整 `result.json`。
- **第二档队列不计为缺口**。第一档 40 条未判读才计入 `not_checked` 并压 `status=partial`；第二档只是深度，写进 `limits` 而不影响交付。

### 新增

- 纯标准库统计分布复算：`betainc`（正则化不完全 beta）算 t/F 的 p，`_gammainc_upper` 算 χ² 的 p，`zcrit` 算区间与 p 的方向一致性。不引入 numpy/scipy。
- `ABSENCE_APPLIES` 设计门控：随机化、盲法、注册在队列/横断面研究上判 `not_applicable`，避免把“不适用”报成“缺失”。
- 四级缺陷类与四级严重度分列，并在闸门里绑定组合：`error` 必须 `recompute.status=inconsistent`；`indeterminate` 必须 `insufficient`+`needs_review`；`norms`/`insufficient` 不得为 `critical`。
- `references/absence-proof.md`：十五个要素的词表、适用范围与举证要求。
- `references/variable-model.md`：V1–V15 变量口径不一致的判据与严重度上限。
- `examples/CASE_TEMPLATE.md`：他人如何造案例与金标准。
- 全文缺项扫描改为**拼接后再匹配**：短语跨行折断时不再误判为缺失（本版修正）。

### 修正

- `absence_scan` 原先逐行匹配，`examined the association` 被行尾折断后误报 `absent`；改为整篇归一化空白后匹配，命中位置回溯到行号与章节。
- `finalize_result.py` 的 `not_checked` 原先包含全部未判读队列条目，导致第二档永远压低 `status`；改为只统计第一档，并把第二档未读数写入 `limits`。
- `revision_ok()` 增加“改为/替换为 + 数字”的可执行性识别，中文数值替换句不再被误拒。

### 打包记录

文件数与体积在提交前由命令实测，结果写在 `SUBMISSION.md` 的“本地实测”一节。目录只含 `md`、`json`、`py`；无 `.jsonl`、无二进制、无 `__pycache__` 与 `*.pyc`、无符号链接。
