# 追踪规则（rules.md）

`latest-literature-tracking` v1.5.0 的规则定义，人读版；运行时以 `scripts/run.py`
为准。规则版本：`v3:union-find(doi,arxiv,relation,title+author+year)`。

## 1. 身份键与合并（去重键）

记录是节点，以下四类边把记录并成同一身份（并查集），按优先级：

| 优先级 | 边 | 条件 | 归一化 |
| --- | --- | --- | --- |
| 1 | `EDGE-DOI` | DOI 相同 | 去 `doi.org`/`dx.doi.org`/`doi:` 前缀、小写、去尾部 ` .)` |
| 2 | `EDGE-ARXIV` | arXiv 编号相同 | `\d{4}\.\d{4,5}`，忽略 `arXiv:` 与 `vN`；`10.48550/arxiv.<id>` 也产生该边 |
| 3 | `EDGE-RELATION` | 显式关系字段指向对方 | `relation.is-preprint-of` / `has-preprint` / `is-revision-of` / `is-version-of` |
| 4 | `EDGE-TITLE-AUTHOR-YEAR` | 标题规范化后相同、首作者姓相同、年差 ≤1 | NFKC + casefold + 去标点 + 压缩空白 |

连通分量即一个身份；`merged_duplicates = 记录数 − 身份数`。
灰区**不自动合并**，两条都保留并进 `review_queue`（`IDENTITY-REVIEW`）：同 DOI
异标题；同标题异首作者；同标题同作者但年差 >1。

## 2. 来源日期分档

| 来源 | 发布日期优先级（高→低） | 只作入库证据 |
| --- | --- | --- |
| Crossref | `published-print` > `published-online` > `issued` > `published` | `created` / `deposited` / `indexed` |
| EuropePMC | `firstPublicationDate` > `electronicPublicationDate` > `pubYear` | `firstIndexDate` |
| 出版方 | `datePublished` / `citation_publication_date` / `dc.date` > `availableOnlineDate`/`onlineDate` > `coverDate` > `date` | `dateModified` |

- 同一身份多条日期时，只从**发布日期**里取最早值；入库日不因更早而胜出。
- 只有入库日可用时标 `DATE-DEGRADED` 进 `uncertainty`，该条不进 `new`。
- 三个时间轴分开写：`published`（发表日期）、`indexed`（入库日）、
  `imported_in_snapshot`（本次是否新导入）。`window_slot.date_basis` 取
  `published` / `indexed`。

## 3. 输入形态与别名

真实响应字段名不统一，适配层用别名表 + 类型归一，不做字符串前缀硬匹配。

| 形态 | 识别 | 必解析 |
| --- | --- | --- |
| Crossref | `message.items[]` | `DOI`/`doi`、`title`、`author[]`、`container-title`、`published-print`/`published-online`/`issued`/`created`、`type`、`update-to[]`、`relation`、`reference[]` |
| EuropePMC | `resultList.result[]`、`hitCount` | `doi`、`title`、`authorString`、`journalTitle`、`firstPublicationDate`/`electronicPublicationDate`/`pubYear`/`firstIndexDate`、`pubTypeList`、`commentCorrectionList` |
| publisher | HTML `<meta>` / XML JATS / JSON-LD | 标题、作者、刊名、卷期页、`citation_publication_date`/`dc.date`/`datePublished`、DOI |
| 参考图 + 导入状态 | `reference[]`/`references`/`cited-by`、`import_state`/`indexed_at` 等 | 引用边、导入状态与时间 |

## 4. 窗口

- 边界 `[start, end)`；恰好等于 `end` 归下一窗（`WINDOW-AFTER`，`excluded`）。
- 来源顺序：`case.json` → `task.md` 正文 → 水位 → unknown；写进 `window.source`。
- 衔接：`window.continuity = {prev_end, gap_seconds, status}`；负值为重叠、正值为
  缝隙，均显式写出。

## 5. 分类与规则号

| 情形 | class | rule_id | 提醒 kind |
| --- | --- | --- | --- |
| 快照外、在本窗、未撤稿 | new | CHAIN-NEW | new_find |
| 首到即撤稿 / 通知 | excluded | CHAIN-EXCLUDE | 无（带 reason） |
| 预印本→正式版 | updates | CHAIN-VENUE | venue_update |
| 版本前进 | updates | CHAIN-VERSION | version_update |
| 已见条目被撤稿 | updates | CHAIN-RETRACT | retraction_notice |
| 已见条目被更正 | updates | CHAIN-CORRECT | correction_notice |
| 延迟入库 | backfill | WINDOW-BACKFILL | backfill |
| 已见无迁移 | already_seen | CHAIN-SEEN | 无 |
| 落在 end 或之后 | excluded | WINDOW-AFTER | 无 |
| 日期无法解析 | 依快照 | DATE-UNKNOWN | 进 uncertainty |

`new` 的判据是「本次导入出现、上次快照没有」；窗口只决定归属，不单独决定新旧。
参考图**不得**单独把一条判成 `new`，也不得据此声称被引次数。

## 6. 提醒合并与抑制

- 同一身份同一 kind 只出一条；多源成员合并进该条并附全部定位。
- `alerts[]` 只由输入决定；每条带 `rule_id` 与 `suppressed_by`。
- `delivery_log[]` 只由状态决定：`deliver` 或 `already_delivered`。抑制只作用于
  投递，`increments` 不因抑制而消失。

## 7. 计数恒等式

```
new + updates + backfill + already_seen + excluded == current_identities
```

以文本形式写在 `证据记录.counts_identity`；`--verify` 独立复算。

## 8. 三种工作流

- **检索式**：只从 `case.json` 的 `queries` / `subscription.query` 或 `task.md` 的
  `检索式:`/`query:` 行读取，不生成、不补写；`queries[]` 的 `hits` 是本次本地材料
  中该来源集合的实际记录数，`used_in_window` 表示窗口是否解析成功。
- **迭代补检**：某来源命中为 0 或解析失败时，对同一本地文件做一次别名容忍扫描，
  上限 2 轮；`iterations[]` 记 `{round, trigger, action, effect}`，`effect` 写实际
  恢复条数或「仍为空」，不访问网络。
- **质量核查**：每条 `new`/`updates` 检查 `metadata_complete`、`date_consistent`、
  `type_ok`、`notice_linked` 四项；缺什么记进 `flags`，枚举固定为 `MISSING_DOI`、
  `DATE_MISMATCH`、`TYPE_UNKNOWN`、`NOTICE_UNLINKED`，不猜。
