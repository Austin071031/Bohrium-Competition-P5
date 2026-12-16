# 规范导出与文件检查

- 赛道：科研绘图
- 挑战 ID：`challenge-aa714625`
- 题目链接：https://play.bohrium.com/challenge/challenge-aa714625

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-导出规格账本 | 科研绘图/规范导出与文件检查/v1.0.0-导出规格账本 | 163991 | scored / final（scoreIsFinal=true，harbor_status=scored） | 0（已出分） | 方向 A·上游要求真值/导出规格账本：要求归一化为带 JSON pointer/单位假设的账本，按 file_name 导出 TIFF/PDF/EPS 并逐项实测；格式不支持项 applicable:false，缺外部渲染器诚实降级；合成三例 17/17、19/19、19/19，selftest 有/无 GS 通过；GITHUB_URL 公开 200 |
| v1.0.0-渲染保真闸门 | 科研绘图/规范导出与文件检查/v1.0.0-渲染保真闸门 | 163998 | scored / final（scoreIsFinal=true，harbor_status=scored） | 0（已出分） | 方向 B·下游渲染工程/渲染保真闸门：真实成品重开实测并渲染，与导出 dpi 参考渲染对比（mask/膨胀/ink/bbox/luma）；默认 tight，闸门失败触发 shrink 候选复检；PDF 页面适配纯 pypdf；合成三例 18/18、20/20、20/20，压力 19/19，selftest 有/无 GS 通过；GITHUB_URL 公开 200 |

`v1.0.0-导出规格账本/` 与 `v1.0.0-渲染保真闸门/` 的版本目录 `SUBMISSION.md` 表内均未写 Attempt ID。按约定，唯一的对应关系是版本目录 `SUBMISSION.md` 表内的 Attempt ID，故 attempts 163991、163998 不写入任何版本目录，单独登记在 `提交登记说明.md` 待人工确认；本题最高终分 0，取自这两条已出分记录。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 0 |
| 榜单分 | 0.0 |
| rank | 79 |
| 上一名差距 | 0（rank 78 Kevin，attempts 4，score 0.0） |
| 下一名差距 | 0（rank 80 bohr003a80，attempts 1，score 0.0） |
| 查询时间（北京时间） | 2026-12-16 15:43 |

