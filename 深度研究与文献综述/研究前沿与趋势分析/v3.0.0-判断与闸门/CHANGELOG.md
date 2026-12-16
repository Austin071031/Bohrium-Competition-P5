# CHANGELOG

## v3.0.0 — 判断与闸门（第三个方向，与 v1 重心错位）

父版本：`v1.0.0-四类产物`（attempt `161952`，60.3333 分，本题最高终分）。
`v2.0.0-语料身份溯源`（attempt `163385`）为平台侧 `evaluation_error`（JudgeUnavailable），未形成分数，不进归因表。

与 v1 的错位：v1 是**离线抽取引擎**（脚本靠固定主题词表自己抽四类产物）；本版重心是
**Agent 语义判断 + 脚本硬校验**——脚本只做可验证的部分（逐页取证、年份三口径、
引文逐字/页码闸门、独立复算、拒收显式化），主题/术语漂移/代表作/空白/冲突/综合由
调用方 Agent 读紧凑 digest 后写为带引文的标注，逐条过闸门。两份 bundle 零共享文件。

`run.py --prep` 写 digest → Agent 写 `work/annotations.json` → `run.py` 过闸门 +
独立复算 + 写 `result.json`；无标注时 `auto_fallback` 只报逐字可证项并写明限制。
selfcheck 38/38。
