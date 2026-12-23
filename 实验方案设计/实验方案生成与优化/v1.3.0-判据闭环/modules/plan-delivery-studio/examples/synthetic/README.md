# 合成示例：再生纸耐磨交付

本例只演示交付编译和验证，不是正式测试案例、实测材料性能或安全指南。

正例（将 `SKILL_DIR` 设为本技能目录）：

```bash
python3 "$SKILL_DIR/scripts/render_plan.py" \
  --case "$SKILL_DIR/examples/synthetic/case.json" \
  --plan "$SKILL_DIR/examples/synthetic/plan.json" \
  --output-dir /tmp/plan-delivery-example
python3 "$SKILL_DIR/scripts/verify_delivery.py" \
  --case "$SKILL_DIR/examples/synthetic/case.json" \
  --plan "$SKILL_DIR/examples/synthetic/plan.json" \
  --output-dir /tmp/plan-delivery-example
```

两个命令均应以 0 退出，并在 `/tmp/plan-delivery-example` 实际生成、复核八份产物。
`result.experiment_plan` 与 `result.risk_summary.risks` 由六条绑定自动写入完整规范记录，
不是另行维护的摘要副本；验证器对顶层和内嵌载荷逐指针检查深度相等。
正例的 H1 链接实际自变量 V-PASSES、因变量 V-MASS 和对照 C-BASE，并分别写出效应、
科学无效、技术不可判定、排除和范围规则；未提供效应阈值或等效界值时明确保留限制。
排期是相对分钟 DAG，不是预约；价格是该合成场景的输入，不是报价。

负例删除了契约要求的 `budget_summary`，并引用不存在的步骤：

```bash
python3 "$SKILL_DIR/scripts/render_plan.py" \
  --case "$SKILL_DIR/examples/synthetic/case.json" \
  --plan "$SKILL_DIR/examples/synthetic/broken-plan.json" \
  --output-dir /tmp/plan-delivery-broken
```

预期退出 1，且仍生成 `result.json`，其 `status` 为 `partial`。
`validation-report.json` 同时列出缺字段和缺依赖错误。验证器以完整交付为
零退出条件，因此不应对该故意 partial 运行声称验证通过。
