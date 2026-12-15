# v1.0.0-语境边界闸门

父版本：无（与 v1.0.0-探针、v1.0.0-锚点证据账本 方向正交，零共享文件）。

重心：**下游语境功能裁决与不变量边界保护**。输入候选集合已由上游确定性脚本固定，本 Skill 不负责
搜索候选；它为每个候选读取当前句、前后段与原生批注，从固定边界矩阵指派语境功能，输出必须保护的
边界契约，并在接受任何 `应修改` 之前运行 fail-closed 不变量检查。

- 新增 `scripts/gate.py`：独立的精简 OOXML 读取器（段落、表格、黄色高亮、原生批注）；候选来源为
  显式清单 / `candidate_groups` / 未被认领的黄色高亮（仅作确定性脚本的已标记集合，按文档顺序编号）。
- 边界矩阵角色：`empty_packaging`（句首引导语，应修改）、`empty_emphasis`（空泛评价，应修改）、
  `overextended_prescription`（观察性设计强处方，应修改并降级）、`definition_scope`、`method_constraint`、
  `evidence_boundary`、`measurement_support`、`logical_link`、`navigation`、`plain_academic`（均应保留）。
- 每条判断输出 `candidate_id`、`expression_features`、`anchor_text`、二元 `verdict`、`contextual_function`、
  `functional_role`、`boundary_contract`、`evidence_quote`、`evidence_locator`、`handling_direction`、
  `protected_content`、`revise_scope`、`context`、`comments`、`decision_basis`、`decision_rule`、`gate_notes`。
- 不变量闸门：INV-1 受保护功能禁止改判为应修改（越权强制翻转）；INV-2 修改范围必须落在锚点/引导语内
  （过宽或为空时收窄）；INV-3 引导语之后的命题加入保护清单；INV-4 处理方向不得含“改写全文/整段重写”；
  INV-5 应保留方向必须显式声明不删除/不改写；越界候选编号忽略并写入 `uncertainties`。
- 输出 `result.json` 始终含 `case_id`、`result`、`evidence`、`status`、`uncertainties` 及 `output_contract`
  全部字段；缺失原稿时状态为 `失败：missing Word manuscript` 且退出码 1，仍落盘。
- 本地合成示例（非 C01–C03，非 P01）端到端自测 56 项断言通过：基线裁决、INV-1 翻转、修改范围收窄、
  缺失原稿、仅高亮候选、观察性处方越界。
- 无第三方依赖，仅 Python 3.8+ 标准库；不含任何令牌或凭证。
