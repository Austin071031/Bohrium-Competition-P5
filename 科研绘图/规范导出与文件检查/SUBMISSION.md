# 规范导出与文件检查

- 赛道：科研绘图
- 挑战 ID：`challenge-aa714625`
- 题目链接：https://play.bohrium.com/challenge/challenge-aa714625

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-导出规格账本 | 科研绘图/规范导出与文件检查/v1.0.0-导出规格账本 | 163991 | submitted（排队） | 0（占位，非终分） | 方向 A·上游要求真值/导出规格账本：要求归一化为带 JSON pointer/单位假设的账本，按 file_name 导出 TIFF/PDF/EPS 并逐项实测；格式不支持项 applicable:false，缺外部渲染器诚实降级；合成三例 17/17、19/19、19/19，selftest 有/无 GS 通过；GITHUB_URL 公开 200 |
| v1.0.0-渲染保真闸门 | 科研绘图/规范导出与文件检查/v1.0.0-渲染保真闸门 | 163998 | submitted（排队） | 0（占位，非终分） | 方向 B·下游渲染工程/渲染保真闸门：真实成品重开实测并渲染，与导出 dpi 参考渲染对比（mask/膨胀/ink/bbox/luma）；默认 tight，闸门失败触发 shrink 候选复检；PDF 页面适配纯 pypdf；合成三例 18/18、20/20、20/20，压力 19/19，selftest 有/无 GS 通过；GITHUB_URL 公开 200 |
