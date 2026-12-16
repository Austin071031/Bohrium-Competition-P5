# 文字修正与中英双语排版

- 赛道：科研绘图
- 挑战 ID：`challenge-f2630d48`
- 题目链接：https://play.bohrium.com/challenge/challenge-f2630d48
- GitHub 公开作品链接（附加分）：本仓库已按要求公开；两个作品各自在版本目录根放置 `GITHUB_URL.txt`。

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0 | `v1.0.0-文字真值账本/` | 163470 | 已出分（scored / final） | 97 | 上游文字真值：语言锁、词表唯一真值、逐条旧→新账本，确定性字面重贴 |
| v2.0.0 | `v2.0.0-排版保真闸门/` | 163471 | 已出分（scored / final） | 82 | 下游渲染与保真：确认 map、槽位/保护框、长标题两行、双语行栈、像素审计、模型干净底片掩膜合成 |


> 注意：上述版本表的 Attempt 记录来自题目级历史汇总；两个版本目录 `v1.0.0-文字真值账本/SUBMISSION.md` 与 `v2.0.0-排版保真闸门/SUBMISSION.md` 目前都没有 Attempt ID 表。按本次同步规则，163470/163471 没有写入任何三级版本目录，已登记在 `提交登记说明.md` 待人工确认。

## 两个方向的关系

- v1 负责“图里应该写什么”：读 task / terms / capability_scope，锁定语言版本，把请求变成可核对的账本，并在局部重贴后检查字面、字库覆盖和语言。
- v2 负责“怎么把确认文案排好且不伤原图”：不由 Skill 决定术语，只消费确认 map；量测真实字体、槽位换行、双语行栈、保护框、编辑区外像素和残墨审计，并支持把图像编辑模型候选只按掩膜合成到原图。
- 两份 bundle 独立、零共享文件；各自包含 `SKILL.md`（合法 YAML frontmatter）、`scripts/`、`references/`、纯文本最小合成示例。两份都已在本机端到端真实运行，产物生成于临时目录并做了 OCR/像素审计。

## 验证与诚实边界

- 本机模型不具备图像输入能力，未做“打开像素图用眼睛看”的人工目检；复核依据是脚本真实生成的 PNG、逐标签 OCR 回读、字库覆盖、编辑区外像素、保护框像素和残墨比。生成图片会随本说明之外的提交/展示流程提供给用户。
- 所有合成示例均明确标注 `SYNTH-*`，不是官方隐藏案例；本地没有官方隐藏图与在线生图/VLM 服务，不声称平台分数。
- 正式提交使用本次真实会话导出的 conversation-record JSONL，由 `playground trace validate` 通过；没有伪造轨迹。

## 提交总表

| Attempt | 版本 | 提交时间（北京时间） | 状态 | 得分 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 163470 | v1.0.0-文字真值账本 | 2026-12-15 11:02 | 已出分（scored / final） | 97 | 版本目录无 Attempt ID，见 `提交登记说明.md` |
| 163471 | v2.0.0-排版保真闸门 | 2026-12-15 11:02 | 已出分（scored / final） | 82 | 版本目录无 Attempt ID，见 `提交登记说明.md` |

查询命令：

```bash
playground status --attempt-id 163470 --json
playground status --attempt-id 163471 --json
```

两组查询结果均为 `status=scored`、`resultsJson.harbor_status=scored`、`scoringState.state=final`、`scoringState.scoreIsFinal=true`；`outcome` 均为 `partial`。版本目录内没有 Attempt ID，故本表不替代版本目录的对应关系。

## 榜单

- 已出分次数（含 0 分）：2
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：0
- 最高终分：97
- 榜单分：97.0
- rank：86
- 上一名差距：0（rank 85，name `bohr5780b4`，attempts 1，score 97.0）
- 下一名差距：0（rank 87，name `bohr84c8c3`，attempts 2，score 97.0）
- 查询时间（北京时间）：2026-12-16 15:11
