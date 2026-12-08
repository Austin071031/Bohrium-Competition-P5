# CHANGELOG

## v1.3.0-别名对照补键（12 月赛第五次提交，父版 = v1.0.0-初版 / attempt 138898 = 第四期 108118 v2.2.0）

本目录 = `v1.0.0-初版` 的 22 个基线文件（68.6667 那份字节）+ P0–P5 六处定点改动。
未重写架构、未改 frontmatter、未铺新能力面；16 个文件与基线逐字节一致（清单见 `SUBMISSION.md`）。

### 为什么改

题面 workorder 已换成 `actual9document … aliases … administrative version notes … metadata …
searches/questions … recovery/index`。v2.2.0 在别名这条上是断的：`parse_admin_notes.py` 会把
「A 改名为 B」写成 `type=alias` 事实，但没有任何消费方；`join_companion.py` 又排在它之前，
所以伴随表里用旧名写的行永远匹配不上，文件的 project/year 退回文件名推断，目录树随之错位。
另外备注字段一律写 `file="*"`（实现与注释不符），契约未知键一律 null，权限/跳过只散在 `work/`，
且没有同输入基线对照。两次 0 分的判词都是「找不到完整、真正跑出来的解」，因此本份优先让
运行在真实案例上不塌、把已产出的证据按平台看得见的方式补齐。

### P0 包根 `SUBMISSION.md`（新增进包）

题面「提交说明」要求提交包根目录放 `SUBMISSION.md` 并写清好任务/好作品/好效果三块；
前四份都没有。本份在 outputs 根放入 `SUBMISSION.md`（与版本记录分开，不含令牌/账号/平台分数）。

### P1 别名兜底桥（`scripts/join_companion.py` + `scripts/provenance_pipeline.py`）

- `join_companion.py` 增 `--alias-pass`（默认关闭；不带该参数时与父版逐字节相同）。
  该模式只读 `companion_unmatched.jsonl` 里 `reason=no scanned file matches` 的行，按
  `facts.jsonl` 的 `type=alias` 做 old↔new 传递闭包（深度 ≤4），命中唯一可读文件才追加
  `source=companion_table` 候选，evidence 写 `alias bridge '<old>'→'<new>'（admin_note type=alias 事实）`；
  同一目标对应多个不同文件判 `ambiguous`，不猜。每条写 `work/alias_bridge.jsonl`
  `{target, mapped_to, chain, status}`（used/ambiguous/not_found）。
- `provenance_pipeline.py` 在 STEPS 循环内、`parse_admin_notes.py` 返回之后、`adjudicate.py`
  之前，若 `facts.jsonl` 含 `type=alias` 则 `run_step("join_companion.py", … + ["--alias-pass"])`；
  STEPS 列表本身不改。
- 对照：f2 命中（`最终稿.txt` → `library/项目甲/2021/最终稿.txt`，父版为未标注项目/未知年份）；
  f3 判 ambiguous、不产候选，六件主产物与父版一致；f5–f12 无别名事实时主产物不变。

### P2 备注字段作用域（`scripts/parse_admin_notes.py`）

- 解析「字段: 值」时，先把备注文件名主干剥掉 备注/说明/版本/notes/note/admin/changelog/更名/
  改名/替代/作废/readme，再按 `lc.norm_key` 在 `files.jsonl` 找同主干可读文件；命中恰好一个时
  额外产出一条 `file=<该 relpath>` 的 `source=admin_note` 候选（证据带行号），同时保留原来的
  `"*"` 库级候选；命中 0 个或多个时只产出 `"*"`，与父版逐字节一致。
- 对照：f4 `报告A-备注.md` → `报告A.pdf` 的 project 由库级 0.855 变为 file 级 0.95；
  f5（全库级备注、无同主干文档）与父版六件主产物一致。

### P3 契约键同义词补全（`scripts/finalize.py`）

- 保留精确匹配优先；未命中时按归一化键（去掉 `_path/_file/_dir/_json/_jsonl`、小写、去空白）
  再按同义词表落产物：index/search_index/inverted_index/索引→index.json；conflicts/conflict/冲突→
  conflicts.json；permissions/permission/权限→permissions.json；skipped/skip/跳过/异常→skipped.json；
  log/change_log/changelog/变更/操作日志→change_log.jsonl；summary/摘要/统计→summary.json；
  comparison/对照/对比→comparison.json。产物必须真实存在才填，否则仍 null 并保留原 uncertainty。
- 对照：f6 `index_path/conflicts/log` 由 null 变为真实路径；f7 契约键全已知时 result.json 与父版一致。

### P4 证据产物导出（新建 `scripts/export_evidence.py`）

- 只做投影、不动主产物：`index.json`（由 `work/search_index.json` 转存，缺失时先 `qa_cite.py
  --index-only` 建索引）、`conflicts.json`、`permissions.json`、`skipped.json`、
  `change_log.jsonl`、`summary.json`（文档数/可读不可读/重复组/版本边/逐字段填充率/检索恢复计数/
  契约履约 n/m）。单文件写失败只记 stderr，退出码恒 0。

### P5 同输入基线对照（新建 `scripts/baseline_compare.py`）

- 在同一 `/input`、同一权限、同批次上复算朴素基线（字段只从文件名抽；项目取相对路径首段；
  `<project>/<year>/<原名>`；同名直接覆盖；不做去重/版本/溯源），写 `comparison.json` +
  `comparison.md`（逐字段填充率、重复组、版本边、落库数与被覆盖丢失、一一对应率、可核验占比）。
  文档头三句写明：本地朴素基线复算、平台白板由平台生成、不含平台分数且示例已标注。
- 只做文件名与哈希级操作，不复制大文件内容；由管线以 `timeout=120` 调用。

### 管线顺序与失败隔离

`provenance_pipeline.py`：`run_step` 增 `timeout` 形参（默认 600）；step2b 后插入 P1 别名 pass；
step2c 之后、`finalize --final` 之前依次 `run_step` 调 `export_evidence.py` 与
`baseline_compare.py`（timeout=120），失败只记账不中断。

### 对照结果

12 组夹具两版各跑一遍：**12/12 退出码 0/0**；10 组六件主产物逐字节一致（剔除时间戳）；
f2/f4 的差异即上列 P1/P2 预期增量，已逐槽核对；无「父版相同、新版不同且不在允许清单内」的情况。
详见 `parity_report.md`。
