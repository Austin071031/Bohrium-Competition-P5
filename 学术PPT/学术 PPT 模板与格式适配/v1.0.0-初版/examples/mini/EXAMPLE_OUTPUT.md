EXAMPLE ONLY. 这是接口示意，不是竞赛案例的输出，也不能当作答案。

`result.json` 的形状：

```json
{
  "case_id": "example-mini-not-a-real-case",
  "status": "partial",
  "deck_path": "deck.pptx",
  "evidence_map_path": "evidence_map.json",
  "notes_path": "speaker_notes.md",
  "uncertainty": []
}
```

正式运行时，`status` 和路径由脚本按当次材料填写。主题、母版和版式是否原样继承，看 `template_report.json` 的 `inherited`。
