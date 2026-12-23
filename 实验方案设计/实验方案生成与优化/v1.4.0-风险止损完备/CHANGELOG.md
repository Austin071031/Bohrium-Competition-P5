# CHANGELOG — v1.4.0-风险止损完备

父版本：`v1.2.0-契约投影`（attempt 175607，终分 75.6667）。

本版只包含一条新检查：风险与异常处置记录的字段完备性。

- `modules/plan-delivery-studio/scripts/render_plan.py`：每条风险记录必须给出
  非空的 `description`、`trigger`、`mitigation`、`stop_criterion`、`diagnostic`、
  `contingency`、`owner`；任一字段为空即 `RISK_FIELD_REQUIRED` 错误，交付保持
  `partial`，不用臆造文本补齐。
- `modules/plan-delivery-studio/scripts/verify_delivery.py`：独立重读
  `risk-register.csv`，对每一行复核同一组字段，空字段报 `RISK_REGISTER_FIELD`。
- `modules/plan-delivery-studio/SKILL.md`、`references/plan-schema.md`、根
  `SKILL.md`：写明该门禁与字段要求；原有“风险记录须含触发、遏制、止损、诊断、
  替代路径与责任人”的要求由文字承诺变为机检。

上游 `evidence-bound-plan` 模块、契约投影、排期、预算、清单哈希与逐字节复跑
检查均未改动。
