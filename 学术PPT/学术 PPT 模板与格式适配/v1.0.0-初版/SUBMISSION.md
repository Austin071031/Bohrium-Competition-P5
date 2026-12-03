# v1.0.0-初版 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | 138687 |
| 挑战 ID | ppt-710fbc72 |
| 方向 | 74063 原样 |
| 父版本 | 74063 |
| 源提交 | be36a0197097e7f8e313f7edb0154d11be8acaad |
| 本地 selftest 退出码 | 0 |

解决的科研问题是把论文和指定模板套成可编辑、可核对的学术汇报。怎么运行是 SKILL.md 里的那条 run 命令：`python3 "$ROOT/scripts/adapt_deck.py" run --input /input --work /app/work --output /app/output`。输入是 /input/case.json、task.md 和案例材料。输出是 /app/output 的 deck.pptx、result.json、evidence_map.json 和备注。相对手工完成，少做的一步是按模板母版逐页套版并给每页主张留下 file:line。
