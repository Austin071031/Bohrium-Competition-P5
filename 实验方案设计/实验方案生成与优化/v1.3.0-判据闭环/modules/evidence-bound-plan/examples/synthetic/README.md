# 合成示例：比色读数方案

本例仅验证接口与检查机制，不是正式测试案例、实验事实或性能基准。

目标是在给定约束下比较两个储存温度对合成染料溶液吸光度读数的影响。
案例提供三个候选计划、有限重复数域、温度和体积范围及一项价格约束。
最终方案保留候选追踪并复算孔数和成本。

运行正例（将 `SKILL_DIR` 设为本技能目录）：

```bash
python3 "$SKILL_DIR/scripts/evidence_audit.py" inventory \
  --case "$SKILL_DIR/examples/synthetic/input/case.json" \
  --input-dir "$SKILL_DIR/examples/synthetic/input" \
  --out /tmp/evidence-example/inventory.json
python3 "$SKILL_DIR/scripts/evidence_audit.py" audit \
  --case "$SKILL_DIR/examples/synthetic/input/case.json" \
  --result "$SKILL_DIR/examples/synthetic/result.json" \
  --ledger "$SKILL_DIR/examples/synthetic/ledger.json" \
  --out /tmp/evidence-example/audit-report.json
```

正例退出码为 0，并在 `/tmp/evidence-example/audit-report.json` 生成 21 项通过、0 错误的报告。

负例把温度改为 35 °C、样本孔数改为 13，并省略候选处置：

```bash
python3 "$SKILL_DIR/scripts/evidence_audit.py" audit \
  --case "$SKILL_DIR/examples/synthetic/input/case.json" \
  --result "$SKILL_DIR/examples/synthetic/result.json" \
  --ledger "$SKILL_DIR/examples/synthetic/broken-ledger.json" \
  --out /tmp/evidence-example/broken-audit.json
```

负例应退出 2，同时仍生成报告。退出码为 0 不证明科学真实性或安全性。
