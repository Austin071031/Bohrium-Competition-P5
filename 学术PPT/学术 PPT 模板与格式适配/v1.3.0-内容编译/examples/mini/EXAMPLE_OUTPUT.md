EXAMPLE ONLY. 这是接口示意，不是竞赛案例的输出，也不能当作答案。

`prepare` 之后（兜底整册已落盘）`result.json` 的形状：

```json
{
  "case_id": "example-mini-not-a-real-case",
  "status": "partial",
  "content_mode": "autopilot",
  "deck_path": "deck.pptx",
  "evidence_map_path": "evidence_map.json",
  "notes_path": "speaker_notes.md",
  "uncertainty": []
}
```

Agent 写好 `slide_plan.json`（本目录有虚构样例）并 `compile` 通过后：

```json
{
  "case_id": "example-mini-not-a-real-case",
  "status": "success",
  "content_mode": "model-plan",
  "plan_validation": {"passed": true, "iterations": 1, "checks": [{"name": "numbers_in_source", "passed": true, "detail": ""}]},
  "figure_registry": {"count": 0, "ids": [], "referenced": [], "placed": [], "missing": []},
  "deck_path": "deck.pptx",
  "evidence_map_path": "evidence_map.json",
  "notes_path": "speaker_notes.md",
  "uncertainty": []
}
```

计划被拒时 `compile` 退出码 2，`check_report.json` 列 errors（如 `number_not_in_source`），兜底 deck/result 不被覆盖；修计划重 compile 最多 2 轮，仍失败则保留兜底并 `finalize`（`content_mode="autopilot-fallback"`）。

正式运行时，`status` 和路径由脚本按当次材料填写。主题、母版和版式是否原样继承，看 `template_report.json` 的 `inherited`；逐页导出覆盖看 `render_report.json` 的 `pages[]`。