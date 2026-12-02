# domain-term-library

专业领域中英术语库建设的探针骨架：读取本地案例材料，写出可回查的术语表、待补证表、证据和运行记录，并在 `/app/output/result.json` 落盘。

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具：

```bash
python3 scripts/run.py --input /path/to/input --work /path/to/work --output /path/to/output
```

依赖仅为 Python 3.8+ 标准库。

## 管线

1. 分类：按是否提供旧表、来源材料和变更请求，区分核对（C01 类）、建表（C02 类）和维护（C03 类）。
2. 有界机械修复：只收录同时带原文短引文和具体位置的中英对应；有依据时合并重复词形；没有本地证据的新增请求进入待补证表；未取得全文只记录影响，不编造引文，不静默删除。
3. 交付核验：写出 `terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md` 与 `result.json`；检查证据 ID 能否对应；同一论文的不同入口只关联、不重复计数。证据定位为 `file:line`。
4. 契约预填：写入 `case_id`，并套用 `case.json` 中的 `output_contract`。不能确定的字段标 draft，不留 FILL。
5. 一条运行命令，见上。

## 约束

只使用给定材料，不联网。不得为了达到数量目标编造术语。无法确认的条目进入待补证表并说明原因。`collected` 表示整理者收录，评审状态单独记录。结构检查通过不能等同于学术核验通过。

本题 content 未给出 Harbor 挂载路径，也未附上 `common/output-requirements.md` 原文。本探针按第五期开荒对写作题的约定，使用 `/input/case.json`、`/input/task.md` 与 `/app/output`。公开案例包因本机无 Vouch 会话未能下载，本地夹具仅为流程验证，不是官方案例。

本骨架不声称已完成学术核验，因此结果多为 `partial` / 部分完成。
