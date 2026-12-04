# literature-study-quality 1.1.0

对本地文献做研究质量评价，一条命令写出 `/app/output/result.json`。评测安装路径是 `/skills/weekly-skill`。

## 怎么运行

```bash
python3 /skills/weekly-skill/scripts/run.py
```

没有模型请求。缺 `case.json`、全文读不出来、或只能弃权时，仍然写出 `result.json`，退出码 0。

## 输入

`/input/case.json`、`/input/task.md`，以及案例点名的本地 PDF、Markdown、文本或论文 JSON。PDF 用已安装的 `pdftotext` 抽文本，不用预抽取的答案层。

## 输出

`result.json` 保留 `case_id` 和案例里的 `output_contract`。主表在 `证据记录.appraisal`：每条是维度、判断、`file:line` 引文、等级和规则编号。总等级只由适用的偏倚条目按阈值汇总，写在 `overall.threshold`。

`review_queue` 是还要打开原文核对的条目。已经有引文且等级明确的条目在 `resolved_without_review`，不用再通读。

摘要不能把设计或偏倚判成支持、未见迹象或明确存在。原文没写的句子保持证据不足或不可评价，不补成低风险。

## 相对上一版少做的一步

上一版只列出本地文件和摘句。这一版直接给出评价表。复核的人只打开 `review_queue`，不用自己从摘要里重划维度和等级。

## 示例

`examples/minimal/` 是合成夹具，不是官方案例，也不是正式答案。示意输出是 `examples/minimal/example_result.json`。
