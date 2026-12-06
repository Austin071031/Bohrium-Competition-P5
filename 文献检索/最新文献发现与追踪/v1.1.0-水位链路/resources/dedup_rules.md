# 去重键与版本链规则（v2）

本文件是 `latest-literature-tracking` v1.1.0 的规则定义，可直接被其他追踪脚本复用。
规则版本号：`v2:doi>arxiv>title+first-author-surname`。
产物里每条判定都带 `rule_id` 与 `file:line`，本文件是这些规则号的唯一说明来源。

## 1. 身份键（去重键）

按优先级取第一个可用者，得到一个身份（identity）。同一身份在一份材料里只算一条工作。

| 优先级 | 键 | 归一化 | rule_id 前缀 |
| --- | --- | --- | --- |
| 1 | DOI | 去掉 `https://doi.org/`、`http://dx.doi.org/`、`doi:` 前缀；转小写；去掉尾部 ` .)` | `doi:` |
| 2 | arXiv 编号 | 匹配 `\d{4}\.\d{4,5}`，忽略 `arXiv:` 前缀与 `vN` 版本后缀 | `arxiv:` |
| 3 | 规范化标题 + 第一作者姓 | 标题做 NFKC、casefold、非字母数字转空格、压缩空白；作者取第一作者的姓并同样归一化 | `title-author:<title>\|<surname>` |
| 4 | 规范化标题 | 仅当没有作者信息时使用 | `title:` |
| 5 | 行兜底 | 无标题无标识符时按来源行定位，不参与合并 | `row:` |

合并规则：两条记录只要共享**任意一个**身份键（DOI / arXiv / 标题+作者）就并成同一身份。
合并顺序无关；同窗内被合并的成员数记入 `counts.merged_duplicates`，并写入
`increments.suppressed_duplicates[]`（`rule_id = MERGE-SAME-IDENTITY`）。

### 1.1 灰区仲裁（不自动合并）

出现下列情形时**不合并、不丢弃**，两条都保留，并在 `review_queue[]` 追加一条
`IDENTITY-REVIEW`，附双方 `file:line` 与不一致字段：

- DOI 相同，但规范化标题明显不同；
- 规范化标题相同，但第一作者姓不同；
- 规范化标题与第一作者都相同，但年份不同。

自动合并只在键完全命中时发生。灰区一律交人工。

## 2. 窗口规则

- 边界约定：`[start, end)`，起点闭、终点开。
- 恰好等于 `start` 的条目属于本窗；恰好等于 `end` 的条目归入下一窗（`rule_id = WINDOW-AFTER`，
  进 `increments.exclusions[]`，不混入本窗 `new`）。
- 时区：带偏移的 ISO 时间先转 UTC 再比较；date-only 按 UTC 全天；year/month 粒度按
  unknown-precision 处理并把区间并集与窗口求交，跨界时记入 `uncertainty` 的 `DATE-PRECISION`。
- 跨窗连续性：本窗 `start` 应等于上次水位 `last_window_end`。出现缝隙写
  `WINDOW-GAP`；出现重叠写 `WINDOW-OVERLAP`，都不静默跳过。
- 延迟入库补回（backfill）：日期早于本窗 `start`、且快照中没有的条目，单列
  `increments.backfill[]`，`counts.backfill` 计数，提醒 `kind = backfill`，投递一次后登记。

## 3. 版本链与迁移

每个身份维护一条有序状态链，状态取自
`{preprint, published, revised, correction, retracted}`（无 DOI、无期刊的记录额外用 `record`）。

| 迁移 | 判定依据 | 链变化 | 提醒 kind | rule_id |
| --- | --- | --- | --- | --- |
| 首到且未撤稿 | 快照无此身份 | 追加当前状态 | `new_find` | `CHAIN-NEW` |
| 首到但已撤稿 | 快照无此身份且 `retracted` | 追加 `retracted` | 不提醒，进 `exclusions[]`，`reason=retracted_on_arrival` | `CHAIN-EXCLUDE` |
| 预印本→正式版 | 快照仅 arXiv，当前新增 DOI 或期刊 | `preprint` → `published` | `venue_update`（一条），链上留双方定位 | `CHAIN-VENUE` |
| 版本修订 | 同身份版本号升高或 version 字段前进 | 追加 `revised` | `version_update` | `CHAIN-VERSION` |
| 撤稿（已见条目） | 快照有、当前 `retracted` | 追加 `retracted` | `retraction_notice` | `CHAIN-RETRACT` |
| 更正（已见条目） | 快照有、当前为 correction/erratum | 追加 `correction` | `correction_notice` | `CHAIN-CORRECT` |
| 撤稿通知记录 | 记录本身是 notice（标题形态 `Retraction:` / `Retraction Notice:` 等） | 不新增状态 | 链接到被撤身份则对该身份出 `retraction_notice`；无法链接进 `review_queue`（`NOTICE-UNLINKED`），**不当作新文献** | `CHAIN-RETRACT` |

判定顺序：撤稿 > 更正 > 预印本转正式 > 版本修订 > 已见。

## 4. 提醒合并与抑制

- 同一身份同一窗口只出一条提醒；同窗多源成员合并进该条，附全部来源定位。
- 跨运行抑制：`work/tracker_state.json` 的 `delivery_registry` 命中同一
  `(identity, kind)` 时，本条进 `suppressed_duplicate_delivery[]`，引用首次投递的
  `run_id` 与窗口（`rule_id_suppression = SUPPRESS-DUPLICATE-DELIVERY`），不再进 `alerts`。
- `counts.alerts` 等于实际投递条数；`alerts_suppressed_count` =
  同窗合并数 + 跨运行抑制数。
- 提醒是追踪通知，不是科学结论。

## 5. 计数恒等式

```
counts.new + counts.updates + counts.backfill + counts.already_seen + counts.exclusions
    == counts.current_identities
```

`counts.exclusions` 含两类：`CHAIN-EXCLUDE`（首到撤稿）与 `WINDOW-AFTER`（落在下一窗）。
`counts.new`、`counts.alerts` 分别等于 `increments.new`、`alerts` 的长度。

## 6. 复用方式

1. 复制本文件到你的项目，保持规则号不变；改规则必须同时改版本号
   （`dedup_key_version`）并在产物 `run_record.dedup_key_version` 里回显。
2. 订阅模板见 `resources/subscription.template.json`。
3. 回放工具：`python3 scripts/recheck.py`，它独立重算每条身份的判定与计数并逐项断言。
