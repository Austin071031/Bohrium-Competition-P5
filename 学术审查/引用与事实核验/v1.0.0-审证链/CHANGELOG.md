# CHANGELOG

## v1.0.0-审证链

这一份只做一条能真实跑通的审证链，不堆第二套功能。

- 新增 `SKILL.md`：英文，frontmatter 的 `name` 为 `citation-fact-audit`，
  `description` 写明触发条件、第一条命令和主产物；正文给出四步流程、输入输出
  表、判定/严重度摘要、失败处置与边界。
- 新增 `README.md`：中文安装、依赖、quickstart、输入输出、适用范围、限制、
  失败处置、复跑与维护。
- 新增 `SUBMISSION.md`：好任务、好作品、好效果与 16 行覆盖表；每行有落点，
  打包前核对均为“有”。
- 新增 `references/` 八份规则文档：六类检查项、四值判定与过度推断六型、
  四级严重度、四种定位语法、来源状态机、规则号注册表、18 条失败模式、输出
  字段与契约透传。
- 新增 `scripts/prepare_case.py`：标准库机械抽取；清理自身中间产物；
  PDF→pdftotext/pypdf/字节/可选 OCR；文本行号映射；主张、引用、数字、要求、
  三档分层队列；打印 `NEXT ACTION:`。
- 新增 `scripts/check_evidence.py`：只读 fail-closed 闸门；七字段、逐字引文、
  定位边界、来源身份、枚举与严重度组合、规则号、ID 唯一、反证检查、`case_id`、
  快照哈希、`changes` 计数。
- 新增 `scripts/finalize_result.py`：合并批次、契约同义透传、确定性排序、写出
  `result.json` 与只从结果渲染的 `audit_report.md`；空 findings 也写完整 JSON。
- 新增 `scripts/selftest.py`：临时目录全链、合规/伪造引文/假 DOI/越界快照/
  计数不等、三次逐字节一致、缺材料仍写 `failed`、`--case` 金标准回归。
- 新增 `examples/minimal/` 四个文件：两页自造材料，首页标
  `EXAMPLE — illustrative only, not an official case`，六类各一处可判问题，
  四个章节有条目，一条来源只有条目、两条干净句。
- 新增 `examples/CASE_TEMPLATE.md`：复制四文件、加 `gold_findings.json`、
  用 `selftest.py --case` 本地回归。

## 实测记录

- `python3 -m py_compile scripts/*.py`：退出码 0。
- `python3 scripts/selftest.py`：退出码 0。临时目录全链通过；注入 6 条 finding
  （六类各一条）、逐字引文/假 DOI/越界快照/变更计数四类负例均按预期退出 1；
  三次 finalize 的 `result.json` 为 `3e2c9903...31f6`、`audit_report.md` 为
  `2adeacfb...5956`，均逐字节相同；删掉正文后仍写出 `status: failed`。
- 全干净路径：`findings: []` 时 finalize 仍写出 `status: success`，
  `audit_report.md` 数据行 0 行；三次运行 `result.json` 为 `e44a3e65...8280`。
- 退化输入四种均 `prepare`/`finalize` 退出码 0、均写出 `result.json`：
  纯扫描 PDF 为 `failed`（无文本层、未伪造行号）；仅摘要、参考文献条目缺失、
  `case.json` 无 `output_contract` 为 `partial`，后者 `output_contract: {}`。
