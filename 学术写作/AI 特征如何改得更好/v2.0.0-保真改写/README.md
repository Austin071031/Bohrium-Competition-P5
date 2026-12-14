# ai-feature-rewrite

保真改写 Skill：把编辑已圈定的 AI 式表达改得真正更好，同时保住事实、条件、引文落点、证据关系与论断力度。

## 它解决的问题

题目要的不是"删几句套话"，而是一版可直接替换原文的成稿。难点在两头同时成立：

- **改得动**：套话、空泛评价、机械枚举、重复重报、形容词堆叠要真的消失，抽象表态要落到具体命题。
- **不越界**：数字、单位、样本量、比较基准、术语定义、方法顺序与方向、引文归属、hedge 强度、否定范围、外推边界，一个都不能动。

只做前者会伤 R1/R2（甚至触发重大保真错误：R1=0，R 封顶 min(40, …)）。只做后者拿不到 R3 的 35 分。这个 Skill 把两件事拆开：**语言能力交给 Agent，保真闸门交给脚本**。

## 安装与调用

挂载点：`/skills/weekly-skill`。一条命令即可出产物：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

要拿到真正的改写质量，用两段式：

```bash
python3 /skills/weekly-skill/scripts/run.py prepare    # 抽目标、诊断、写 /app/work/worklist.* 与 rewrites.json 模板
# Agent 编辑 /app/work/rewrites.json：只改 replacement，不加事实
python3 /skills/weekly-skill/scripts/run.py finalize   # 逐条过闸门，落 /app/output/result.json
```

## 输入

| 路径 | 作用 |
| --- | --- |
| `/input/case.json` / `input.json` | `case_id`、稿件路径、可选 `expected_target_count`、可选 `output_contract` |
| `.docx` 稿件 | Word 原稿；黄色高亮标出被圈定的表达 |
| `.md` / `.txt` 稿件 | 同上，`[[...]]` 标出高亮片段 |

编号段（`E01…En`）是编辑目标；其余段落只读，脚本把它们收进 `worklist.json.locked_paragraphs` 供改写引用，永不编辑。

## 输出

| 文件 | 内容 |
| --- | --- |
| `/app/output/result.json` | `case_id`、`result.passages[]`（`target_id` / `replacement` / `fidelity_checklist`）、`result.fidelity_table[]`、`evidence`、`status`、`outcome`、`uncertainties` |
| `/app/output/replacements.md` | 按序排好的可替换正文 |
| `/app/work/worklist.json` | 目标、问题标签、守卫快照、只读上下文 |
| `/app/work/worklist.md` | 同上的可读版 |
| `/app/work/rewrites.json` | Agent 的改写提案 |

## 保真闸门

`finalize` 会对每条提案跑闸门，任一触发即回退到确定性保守改写，并把原因写进 `pending_review`：

- 原稿数字丢失（整句空泛重复被删时除外）或凭空出现数字；
- 引文丢失、被移到别的主张上、或凭空生成；
- 论断强度被抬高（hedge 变断言）；
- 计划 / 构造示例 / 解释被写成已完成研究；
- 加入原稿没有的因果、断言强度标记，或改反比较方向；
- 否定范围或外推边界被收窄；
- 与全稿的内容单元重合度过低（约稿幻觉代理）。

**故意 fail-closed**：诚实的 `partial` 好过流畅的编造。被回退的条目只会写确定性结果，绝不写被拒的文本。

## 自检

```bash
python3 scripts/selftest.py
```

21 条断言：10 条违约样例必须被拦（丢数字、造数字、移引文、去 hedge、计划变已完成、加因果、翻否定、消边界、编造支撑、反方向），3 条忠实改写必须放行，4 条确定性改写必须产出通顺文本。

## 状态口径

`status` 取 成功 / 部分完成 / 无法判断 / 失败，`outcome` 同步为 success / partial / undetermined / failed。`success` 要求每个预期目标（固定案例 8 段，公开开发案例 9 段，除非 case.json 另行指定）都有过闸门的替换稿，且无回退、无缺目标。任何回退、缺目标或全目标原样保留都记 `partial` 并写明原因。

## 已知限制

- `.docx` 只读 OOXML 文本层；页眉、批注、文本框、修订插入的可见文本可能漏读，缺目标会列进 `uncertainties`。
- 确定性回退故意保守：只删无命题整句与无意义强度词，不重组句内结构。句内重排由 Agent 完成。
- 闸门是词法代理。忠实但换用全新词汇的改写可能被回退；遇到时保留原稿实词再跑。
- 稿件不可读时仍写 `result.json`，`outcome=failed` 并给出原因。

## 版本

- `v2.0.0-保真改写`（当前）：两段式 prepare/finalize、八类保真闸门、保真核对表、自检 21 条。
- `v1.0.0-探针`：父版，只有空白规范化与逐字重复句删除，无语言改写。

## 账号

Skill 包内不含任何账号、令牌或 API Key。
