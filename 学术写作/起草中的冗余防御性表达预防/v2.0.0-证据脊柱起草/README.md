# evidence-spine-discussion

学术论文讨论起草 + 证据脊柱综合（Bohrium 竞赛第五期 · 学术写作 · 起草中的冗余防御性表达预防，`challenge-b54a152b`）。

## 安装

把本目录放到 Agent 可读取的 Skill 位置即可（评测时挂在 `/skills/weekly-skill`，入口 `/app/submission/SKILL.md`）。仅用 Python 3 标准库，无第三方依赖、无网络、无凭证。

## 调用

```bash
python3 scripts/run.py --input /input --work /app/work --output /app/output
python3 scripts/selfcheck.py
```

本地合成示例（非官方固定案例）：

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/work --output /tmp/out
```

## 输入 / 输出

- 输入：`case.json` 或 `input.json`（`case_id`、`task`、`materials`、可选 `outline`、`output_contract`）、`task.md`、`materials/`（`evidence.json`、`evidence.md`、`outline.md` 等）。
- 输出：`/app/output/discussion.md`（自然正文）、`/app/output/verification_report.json`（`passed`、`findings`、`counts` V1–V5、`word_count`、`verbatim_fallback`）、`/app/output/result.json`（`case_id`、`status`、`output_contract` 全字段、`uncertainty`、`sources`、`change_records`、`limits`）；`/app/work/spine.json`（类型化证据脊柱：角色、锚点、区间、限定词、来源定位）。

## 复用

换一份 `case.json` 与材料目录即可复用，无需改代码。中文、英文由任务文本与材料自动判定；提纲可以是表格、列表、JSON 或记录内前缀标注；`materials` 按 `material_base` 相对 `case.json` 解析。`--work` 中会写出 `spine.json`，可直接检查每条主张被归入的语篇角色与锚点。

## 限制

- 只做措辞、结构与锚点忠实度校验，不验证事实真假、不联网检索。
- 退让词表是显式清单（`scripts/verify.py: CAVEAT_PHRASES`），清单外的空退让不抓。
- V1 依赖与待核实项的 topic token 重叠，与待核实主题无词面重合的改写缺陷可能漏检。
- 不足字数下限时只能从材料已有单元补足或做接地重排；材料可用单元不够时如实返回 `partial`。
- `examples/synthetic/` 为合成示例，不是官方固定案例答案。

## 目录

```
SKILL.md
SUBMISSION.md
CHANGELOG.md
README.md
GITHUB_URL.txt
scripts/run.py
scripts/spine.py
scripts/compose.py
scripts/verify.py
scripts/selfcheck.py
references/evidence-spine-architecture.md
examples/synthetic/README.md
examples/synthetic/case.json
examples/synthetic/task.md
examples/synthetic/materials/evidence.json
examples/synthetic/materials/evidence.md
examples/synthetic/materials/outline.md
```
