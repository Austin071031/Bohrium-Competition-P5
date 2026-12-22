# pdf-parse-audit

## 好任务

科研 PDF 解析需要同时做到排得对、拆得清、核得回。只重排或只拆结构，都无法证明输出仍来自原文。

## 好作品

`scripts/run.py` 读取真实 PDF，先恢复阅读顺序，再还原结构，最后做词流核对，写出 `/app/output/result.json` 与 `audit.json`。

## 好效果

合成示例上左栏先于右栏，章节与公式被识别，audit.failed 为 0。这是本地合成自检，不是平台分数。
