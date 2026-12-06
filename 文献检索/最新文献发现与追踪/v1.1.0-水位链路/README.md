# 最新文献发现与追踪（v1.1.0-水位链路）

一条能被按时执行的追踪链路：水位状态、窗口引擎、版本链、提醒合并抑制、独立回放。父版本 `v1.0.0-探针` 的契约预填、分类、归一化、去重与退出码 0 全部保留，父版本只做一次性快照差分；本版把它扩成跨运行持续性链路。

本目录是技能本体，不是正式测试案例，也不包含预制答案。

## 适用条件

当输入要求按订阅或时间窗找出相对上次快照的新文献、版本更新、撤稿更正或可回放提醒时使用。不要把它当成一次主题检索，也不要用它写综述或声称全球最新发表。

## 一条运行命令

评测环境（技能被安装在 `/skills/weekly-skill`）里执行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

需要复核时执行回放工具：

```bash
python3 /skills/weekly-skill/scripts/recheck.py
```

本地检查时，在本目录执行，并用环境变量指向夹具：

```bash
INPUT_DIR=/path/to/input WORK_DIR=/path/to/work OUTPUT_DIR=/path/to/output \
  python3 scripts/run.py
```

默认路径与题面一致：输入 `/input`（`case.json`、`task.md` 及本地材料），工作目录 `/app/work`，主产物 `/app/output/result.json`。

> **回退保证**：追踪阶段因任何原因失败时，脚本仍写出父版本形状的完整 `result.json`，`status` 保持 `partial`，退出码 0。`run.py` 启动时先落一份 `status=partial` 的完整契约产物，追踪成功后再就地升级，因此任何时候进程被杀，产物都存在且完整。

## 管线（七段职责）

1. 分类：读取案例与任务说明，把本地材料分成上次快照、当前导入和本地元数据响应；读不了或结构漂移的文件进 `degraded_sources[]`，继续跑。
2. 窗口解析：`case.json` 的 `window` → `task.md` 可解析的起止 → 上次水位终点 → 诚实未知。带偏移的 ISO 时间先转 UTC。
3. 快照比对：归一化 DOI、arXiv、标题标点与大小写，合并同一身份，判定 new / update / backfill / already_seen / exclusions。
4. 版本链：每个身份维护 `preprint → published → revised → correction → retracted` 状态链，每条迁移带 `rule_id`。
5. 提醒合并抑制：同一身份同一窗口一条提醒，同窗多源成员并入，投递登记命中则抑制。
6. 状态持久化与运行记录：写 `/app/work/tracker_state.json`，并回显 `run_record` 与 `delivery_log`。
7. 契约预填：按 `output_contract` 写出能确定的字段；不能确定的写实测事实并标 `draft`，不留 `FILL`。

## 输入与输出

- 输入：`/input/case.json`、`/input/task.md`，以及案例里指出的本地快照 / 导入 / 元数据文件。只读本地文件，不访问在线索引。
- 输出：`/app/output/result.json`，包含 `case_id`、`status`、`sources`、`uncertainty`、`change_records` 和契约中的全部字段，另含 `run_record`、`delivery_log`。本题内容里的三块是 `检索结果`、`证据记录`、`状态说明`。
- 结果不全时状态为 `partial`，并写明已完成和未完成部分。缺 `case.json` 时为 `failed`，退出码仍为 0。
- 相同本地输入重复运行是幂等的：增量逐字节一致，第二次提醒为空，全部进 `suppressed_duplicate_delivery`。

## 订阅模板用法

模板在 `resources/subscription.template.json`（UTF-8 JSON）。复制一份，改掉以下字段，再把案例指向它：

| 字段 | 说明 |
| --- | --- |
| `query` | 本订阅的检索式或主题串 |
| `sources` | 本期要读的本地响应文件清单 |
| `window.length` / `window.timezone` / `window.start` / `window.end` | 窗口长度与时区；`start`/`end` 只在需要显式覆盖时填 |
| `schedule.cadence` / `run_at_local` / `catch_up_missed_windows` | 调用节律与补抓开关 |
| `alert_policy` | 六类提醒的开关、合并与跨运行抑制策略 |
| `identity.rules_file` | 去重与版本链规则文件，见 `resources/dedup_rules.md` |
| `state.state_file` / `version` | 追踪状态文件与版本号 |

解析优先级：`case.json` 的 `subscription` → `case.json` 的 `query` → `materials.query` → 模板默认值。产物里 `检索结果.subscription` 会回显本次真正生效的配置与 `configured_from` 来源。

## 窗口与调度规则

- 边界约定：`window_rule = "[start, end)"`，起点闭、终点开。恰好等于 `end` 的条目归入下一窗，写进 `increments.exclusions[]` 并带 `rule_id = WINDOW-AFTER`。
- 时区：带偏移的 ISO 时间先转 UTC 再比较；date-only 按 UTC 全天；year/month 粒度按 unknown-precision 处理，跨界时记入 `uncertainty` 的 `DATE-PRECISION`，不猜测日期。
- 跨窗连续性：本窗 `start` 应等于上次水位 `last_window_end`。发现缝隙写 `WINDOW-GAP`，发现重叠写 `WINDOW-OVERLAP`，都写进 `uncertainty`，不静默跳过。
- 延迟入库补回（backfill）：日期早于本窗 `start`、且快照中没有的条目，单列 `increments.backfill[]`，`counts.backfill` 计数，提醒 `kind = backfill`，投递一次后登记，不混入本窗 `new`。
- 调度建议：每次运行读取同一份 `tracker_state.json`；水位只在本窗 `end` 已知时推进，未知时不推进，避免窗口漂移造成整段漏检。

## 提醒策略表

| kind | 触发 | 抑制 |
| --- | --- | --- |
| `new_find` | 首到且未撤稿，日期落在本窗 | 同窗同身份只出一条；跨运行命中投递登记则抑制 |
| `venue_update` | 预印本→正式版（快照仅 arXiv，当前新增 DOI 或期刊） | 同上；链上同时留双方 `file:line` |
| `version_update` | 同身份版本号升高或 version 字段前进 | 同上 |
| `backfill` | 日期早于本窗起点且快照没有 | 同上；单独计数，不并入 `new` |
| `retraction_notice` | 已见条目被撤稿，或撤稿通知记录成功链接到被撤身份 | 同上；独立类别，不混入新发现 |
| `correction_notice` | 已见条目出现 correction / erratum | 同上；独立类别 |

不提醒的情形：首到即撤稿（`CHAIN-EXCLUDE`，进 `exclusions[]`，`reason=retracted_on_arrival`）、同窗重复身份（进 `suppressed_duplicates[]`）、无法链接的撤稿通知（进 `review_queue[]`，`NOTICE-UNLINKED`）。

`counts.alerts` 等于实际投递条数；`alerts_suppressed_count` = 同窗合并数 + 跨运行抑制数。提醒是追踪通知，不是科学结论。

## 回放步骤

1. 跑一次 `run.py`，产物落在 `/app/output/result.json`。
2. `python3 /skills/weekly-skill/scripts/recheck.py`。它读 `result.json` 与原始输入，用自己的解析器与自己的算法重算每条身份的判定与计数，逐项断言一致；另验证计数恒等式与每条提醒的投递登记。输出 `PASS`/`FAIL` 与差异清单，退出码对应。
3. 想看某一条增量为什么成立：`检索结果.increments` 每条带 `dedup_key` 与定位，`证据记录.chains[]` 给出状态链、迁移、`rule_id` 与双方定位，`run_record.source_files[]` 带每个来源文件的 SHA-256 前 12 位。
4. 自检：`python3 /skills/weekly-skill/scripts/selftest.py` 在临时目录里造 10 组合成夹具（G1 + F1–F9，另加缺 `case.json` 与回退路径），逐组跑 `run.py` 与 `recheck.py`，全过打印 `PASS n/n`，任一失败退出 1。夹具是合成的示意数据，不是正式案例。

## 状态文件

`/app/work/tracker_state.json`（工作目录按 Harbor 约定，不在输出目录）：

| 键 | 内容 |
| --- | --- |
| `state_version` | 状态格式版本，当前为 1 |
| `watermark.last_window_end` | 上次窗口终点；`per_source` 记每个来源文件的摘要 |
| `identities` | 跨运行去重键注册表：`first_seen`、`chain`、`last_alert_run` |
| `delivery_registry` | 提醒投递登记，键为 `<identity>:<kind>`，同键只投一次 |
| `run_history` | 逐次运行的窗口、计数与来源计数 |

状态缺失或损坏时，用输入材料确定性重建，不因丢状态而编造历史。

## 限制与失败处理

- 不编造文献、引用次数或软件状态。
- 不把提醒内容当成科学结论。
- 官方案例由平台提供；本包不附正式答案。
- 空窗口：`empty_window=true`、`alerts=[]`，状态诚实，不写成失败。
- 结构漂移 / 文件不可读：进 `degraded_sources[]` 与 `review_queue[]`，其余记录照常判定，退出码 0。
- 缺日期或粒度不足：进 `uncertainty`，不静默丢弃、不猜测日期。
- 灰区仲裁：DOI 相同但标题明显不同、或标题相同但第一作者/年份对不上时，不合并、不丢弃，两条都保留并进 `review_queue[]`。
- `review_queue[]` 汇总所有仍需人工的条目（灰区对、无法链接的撤稿通知、降级来源、缺关键字段记录），`human_review_item_count` 等于队列长度。

## 维护

- 规则版本号写在 `run_record.dedup_key_version`，当前 `v2:doi>arxiv>title+first-author-surname`。
- 改规则必须同步改 `resources/dedup_rules.md` 与规则版本号，并重跑 `selftest.py`。
- 只依赖 Python 标准库，不联网、不新增模型请求。

## 自查

在示例夹具上运行上述命令，退出码应为 0，且 `/app/output/result.json` 可被 `json` 解析，含 `case_id`、全部契约字段与 `run_record`。
