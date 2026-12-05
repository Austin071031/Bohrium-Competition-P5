# 科研资料库与文件管理（v1.1.0-别名与约定目录）—— 完整说明

## 0. 这道题要解决的科研问题

科研流程里最容易断链的一环是资料交接：一次结题要交给合作方几百个文件，里面混着仪器原始数据、扫描件、补充材料、旧版本分析稿和已经改过名的备份；目录按人、按时间、按项目各建一套，元数据只存在于某个人的记忆里。真正的困难不是把文件拖进文件夹，而是让这批资料半年后还能被找到、被信任、被交接。

本技能把「整理」做成可复核的记录：文件落库且与源文件按 sha256 一一对应；元数据是带出处、证据、置信度的台账而不是猜测；重复按内容哈希判定；版本按管理备注 superseded_by 优先、启发式兜底；检索命中带 {文件,行号,原文}；恢复文件回到 library/recovered/ 并重算 sha256。任何取值都必须能回答「从哪来、证据是什么、有多可信、与谁冲突过」。

v1.1.0 在父版（v2.2.0 溯源管线，attempt 138898 / 108118）基础上，把隐藏工单里已经出现、但父版没有落到输出字段的三类事实变成结果：**文件别名（改名备份）** 恢复与伴随表命中、**点名文件的管理备注** 只落到被点名的那一份、**题目写明的目录模板** 驱动 library 相对路径。本份保留父版 22 个文件、两条命令，只做字段级增量。

## 1. 使用者少做的步骤（每一步对应一个主产物字段）

| 省掉的步骤 | 主产物字段/文件 |
| --- | --- |
| 逐字段写出处与证据 | `provenance.jsonl`（field/value/source/evidence/confidence/conflicts/rule） |
| 按内容判断哪两个文件是重复 | `duplicates.json`（流式 sha256 分组，保留路径最短主副本） |
| 找出同一文档的版本差与谁替代谁 | `versions.json`（superseded_by 优先，文本 +/-/~ 行差异摘要） |
| 凭「旧稿.txt 改名为 新稿.txt」把旧名恢复/匹配到实际文件 | `recovery_log.jsonl`（matched_by=alias + 证据来源行）、`companion_unmatched.jsonl`（旧名行不再 unmatched） |
| 按题目给出的目录模板决定文件放哪 | manifest 的 `library_path`（layout / task.md 单行模板） |

## 2. 怎么运行（两条命令，路径逐字）

```bash
python3 /skills/weekly-skill/scripts/finalize.py --input /input --work /app/work --output /app/output --config /skills/weekly-skill/config/field_dictionary.json --partial
python3 /skills/weekly-skill/scripts/provenance_pipeline.py --input /input --work /app/work --output /app/output
```

第一条尽早写出 `status=partial` 的 result.json；第二条管线做完一切确定性工作（扫描、展开、抽取、别名、伴随表、管理备注、裁决、library 组织、finalize），并按 case.json 自动衔接检索问答（qa_cite.py）与恢复/索引重建（recover.py）。Agent 只需在脚本证据不足时按步骤 4 克制地补 agent_inference 级字段。

## 3. 架构总览

```
/input ──► scan（sha256/无权限登记/空目录/zip·tar展开）
             │ files.jsonl + scan_summary.json
             ▼
   extract_from_filename ─┐
   extract_from_content ──┼─► candidates.jsonl
   parse_admin_notes ─────┼─► facts.jsonl（superseded_by / alias）
   join_companion ────────┘   （先于 join_companion 产出 alias，供其归并旧名行）
             ▼ adjudicate（优先级裁决，冲突留痕）
        provenance.jsonl
             ▼ build_manifest（hash 重复组 / 版本链 / 目录模板 library / manifest）
   manifest · duplicates · versions · field_coverage_report
             ▼ finalize（--partial 先行，--final 汇总）
        /app/output/result.json
```

编排器 `provenance_pipeline.py` 的 STEPS 顺序（v1.1.0 把 parse_admin_notes 移到 join_companion 紧前面，别名事实在伴随表匹配开始时已就绪；候选优先级由 adjudicate 裁决，与步骤顺序无关）。

## 4. 字段字典与裁决规则

- `config/field_dictionary.json` 是管线宪法：fields 定义/合法来源/格式/required/example，field_aliases 表头别名，filename_patterns 与 content_sniffers。换库只改配置不改代码。
- 优先级 `admin_note > companion_table > content > filename > agent_inference`（0.95/0.85/0.75/0.60/0.50）；同级取置信度高者、再平按证据字典序（可复现）；落选候选全部保留在 `conflicts`。
- `file="*"` 候选只在某文件该字段无任何候选时作为库级默认补用，置信度 ×0.9，证据前缀 `library-wide default applied`。
- 抽不到就是 `null` + uncertainty 原因，绝不猜测。

## 5. v1.1.0 的三个增量（都发生在管线内部，不增加命令）

1. **文件别名归并**（`ledger_common.resolve_alias`）：给定 facts 和 files.jsonl，先把名字按 basename/relpath 的 norm_key 命中；命不中再看 `type=alias` 的显式事实（「A 改名为 B」）——old 与 new 有一边唯一落到可读文件，另一边指向该文件；一边对应多个不同哈希的文件时记 `ambiguous`，不猜。recover.py 查找顺序改为 sha256 → 别名 → 文件名；build_manifest 版本名 resolve 与 join_companion 伴随表匹配在两次查找失败后同样回退别名。别名命中写进证据原文：recovery_log 的 `matched_by="alias"` + 来源行，伴随表命中的行不再进 companion_unmatched。
2. **点名文件的备注只落到该文件**（`parse_admin_notes.py`）：同一份备注里，字段行之前出现能唯一 resolve 到可读文件的点名行（「文件: 新稿.txt」）时，该行之后的字段候选挂到那个文件；resolve 不到唯一点名行保持 `file="*"`（库级默认逻辑仍在 adjudicate.py，不改）。CSV 备注有文件名列 + 可映射字段列时同理逐行挂文件，不涂全库。
3. **目录模板驱动归位**（`build_manifest.py`）：仅当模板整串匹配 `{字段}(/{字段})*`、字段名全在字段字典、段数 1–6 时采用。来源按序：case.json 的 `layout`/`directory_template`/`library_layout` 字符串；否则 task.md 里恰好一行、去空白后整行为模板。两行都像模板或出现字典外字段：不用模板走默认 project/year 路径，并在 uncertainty 写明原因。缺值缺省：project→未标注项目、year→未知年份、其他字段→未标注+字段名。复制后重算 sha256，与源不一致才在该条目 errors 追加 `hash_mismatch` 并经 finalize 已有渠道进 uncertainty；一致不给成功条目加新键。

## 6. 工程要点

- Python3 仅标准库，无第三方依赖、无网络。
- 编码：utf-8-sig → utf-8 → gb18030 → utf-16 依次尝试并记录实际编码；全失败 utf-8+replace + 告警。
- PDF：仅当环境有 pdftotext 时调用（前 3 页）；无文本层/无工具 → 登记 content_unreadable，不编造。
- `/input` 只读；压缩包 stdlib 展开，路径穿越条目跳过，单包 ≤2000 条目、单条目 ≤200MB；坏包登记不崩溃。
- 中文/特殊字符文件名：UTF-8 + NFC 归一化比较；library 路径组件清洗 `/ \`。
- 幂等：同输入、同样的全新 work 目录重复运行，library 相对路径、sha256、字段值、duplicates 分组一致；恢复重跑转 already_present 不重复复制。
- 干净失败：不可读/坏包/空目录/伴随表幽灵行/歧义别名全部登记进 uncertainty；单条失败记账不崩溃。

## 7. 自查记录（本会话实跑，夹具为合成示例）

夹具在 `/tmp`（Windows 为 `%TEMP%`）现做，含 case.json、task.md、中文文件名文件+内容相同副本、文本两版、管理备注、伴随 csv、空目录、截断坏 zip；PDF 不预抽文本。每条命令先 finalize --partial 再 provenance_pipeline，父版用未改脚本（/tmp/parent-138898），本份用版本目录脚本。

**失败夹具**（备注「旧稿.txt 改名为 新稿.txt」「文件: 新稿.txt」「title: 热稳定性」「year: 2024」「project: Alpha」「doc_type: 实验记录」；伴随表旧名行；case.json 含 recovery=旧稿.txt、layout={project}/{year}/{doc_type}）：四个槽相对父版全部变化——recovery 由 not_found 变 restored（matched_by=alias、sha256 一致）；说明.txt 的 title 由 热稳定性（父版涂全库）变 null；旧稿.txt 不再出现在 companion_unmatched；新稿 library_path 由 library/Alpha/2024/新稿.txt 变 library/Alpha/2024/实验记录/新稿.txt。退出码 0。

**守成夹具**（同文件字节，备注只有「year: 2020」，无 layout/recovery/模板）：library_path、year 值与 duplicates 分组与父版逐项一致。退出码 0。另跑反例：task.md 放两行模板 → 本份走父版路径，uncertainty 留有原因。

**幂等**：失败/守成夹具各两次干净运行，manifest（path|sha256|title|year）与 duplicates 分组一致。

## 8. 参考

- `references/provenance_model.md`：台账模型与证据链。
- `references/reproduce.md`：复跑核对命令清单。
- `references/output_contract.md`：result.json 契约。
- `references/edge_cases.md`：边界情况清单（v1.1.0 增加「别名无法唯一对应」「模板不合法则退回 project/year」两节）。
- `examples/minimal_example.md`：虚构最小示例，仅演示格式，数值为示例。