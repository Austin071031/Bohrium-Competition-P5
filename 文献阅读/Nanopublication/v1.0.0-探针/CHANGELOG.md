# v1.0.0-探针

- 本版是能跑通的最小探针骨架，父版本：无。
- 一条命令 `python3 scripts/run.py` 完成五段职责：分类输入、有界文本修复（PDF 文本层抽取、断行合并、按句切分）、按 live `output_contract` 预填 `result.json`、核验证据引文在原文中、写出 `/app/output/result.json` 且退出码 0。
- 优先从 Conclusions/Results 段落拆出可独立判断的断言，并为每条绑定原文引文与 file/page/paragraph/line 定位；来源元数据只从 `case.json` 抄录，不编造年份或 DOI。
- 结果不全时写诚实的 `partial` 并在 `uncertainty` 标明 draft。不加五个突破方向的专项检查。
