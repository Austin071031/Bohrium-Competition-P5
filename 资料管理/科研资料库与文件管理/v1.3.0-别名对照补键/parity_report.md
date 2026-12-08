# parity_report — v1.3.0-别名对照补键 与父版 v1.0.0-初版 的 12 组对照

合成夹具（示例），均不进包、不进仓库。两版均在 Linux 容器中以评测原姿势运行两条命令：
`finalize.py ... --partial` → `provenance_pipeline.py ...`。

“六件主产物”指：`library/` 树、`manifest.json`、`manifest.csv`、`duplicates.json`、`versions.json`、`provenance.jsonl`。
比较前仅剔除时间戳字段（generated_at/ts/adjudicated_at/written_at/finished_at），其余逐字节比较。

| 夹具 | 父版 rc | 新版 rc | 六件主产物 | 允许外差异 | 结论 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| f1 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 仅新增 P4/P5 产物（index/conflicts/permissions/skipped/change_log/summary/comparison）；六件主产物与父版一致 |
| f2 | 0/0 | 0/0 | DIFF:library,manifest.json,manifest.csv,provenance.jsonl | library,manifest.json,manifest.csv,provenance.jsonl | PASS | P1 命中：初稿→中间稿→最终稿 闭包；最终稿 project/year 归位（library/项目甲/2021/最终稿.txt），alias_bridge used |
| f3 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | P1 判 ambiguous，不产出候选；六件主产物与父版一致 |
| f4 | 0/0 | 0/0 | DIFF:manifest.json,provenance.jsonl | manifest.json,provenance.jsonl | PASS | P2 命中：报告A.pdf 的 project 由库级 0.855 变为 file 级 admin_note 0.95（manifest/provenance 差异） |
| f5 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 全库级备注、无同主干文档：六件主产物与父版逐字节一致 |
| f6 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | P3 命中：index_path/conflicts/log 由 null 变为真实产物；六件主产物一致 |
| f7 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 契约键全部精确命中：result.json 与父版一致；六件主产物一致 |
| f8 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | GBK 伴随表 + 幽灵行：六件主产物一致，companion_unmatched 计数一致 |
| f9 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 深层目录 + 中文/特殊字符文件名：六件主产物逐字节一致 |
| f10 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 内容相同副本 + 同名覆盖风险：六件主产物一致（dup 组一致，__N 不覆盖） |
| f11 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 坏 zip + 空目录 + 无权限：六件主产物一致；skipped/permissions 多出条目 |
| f12 | 0/0 | 0/0 | IDENTICAL | 无 | PASS | 无 case.json：两版 rc=0，result.json 结构相同 |

**结论**：12/12 组的退出码均为 0/0；10 组六件主产物逐字节一致；f2/f4 的差异是 P1/P2 的预期增量且已逐槽核对；未出现任何「父版相同、新版不同且不在允许清单内」的情况。

允许差异的逐槽核对：
- f2：`最终稿.txt` → `library/项目甲/2021/最终稿.txt`（父版为 `library/未标注项目/未知年份/最终稿.txt`）；`alias_bridge.jsonl` = `{target:初稿.txt, mapped_to:最终稿, chain:[初稿,中间稿,最终稿], status:used}`。
- f4：`报告A.pdf` 的 `project` 出处由 `library-wide default applied`（confidence 0.855）变为 file 级 `报告A-备注.md line 1: '项目: 甲'`（confidence 0.95）；其余文件仍走库级默认。
- f3：`alias_bridge.jsonl` status=ambiguous，未产出候选，故六件主产物与父版一致。
- f1/f11：P4/P5 只新增产物，不改六件主产物；`summary.json` 记录 search 2 answered/1 no_evidence、recovery 1 restored/1 failed、contract 6/6。
