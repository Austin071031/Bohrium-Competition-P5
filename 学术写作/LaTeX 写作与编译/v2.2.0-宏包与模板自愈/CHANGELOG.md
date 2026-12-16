# v2.2.0-模板宏包自愈

父版本：`v2.0.0-编译闭环`（attempt 162721，63.6667）。废弃同期回退的 `v2.1.0-编译收敛`（54.6667）。

## 新增

- `E-PKG-ORDER` 宏包加载顺序冲突检测与有界重排（`xcolor`→`tikz`、`amsmath`→`amssymb`、`hyperref`→`cleveref` 等）。
- `E-PKG-MISSING` 升级为自动注入缺失宏包，按安全顺序写入导言区并带默认选项。
- `E-CLASS-MISSING`/`E-BST-MISSING` 查 `kpsewhich`，系统已装的模板不再误报。
- `W-TEMPLATE-META`、`W-TEMPLATE-BSTYLE`、`template_compliance`、`package_graph`、`completeness`、`task_checklist`、`next_actions.json`。
- `--file-line-error` 日志解析、日志警告映射、缺字体/缺包文件/孤立 `\item` 分类。
- 自适应 bibtex（`.aux` 条件触发）、CJK/XeLaTeX 自动引擎选择、`engine_version`/`packages`/`fonts_in_log` 复现证据。
- 非 UTF-8 源码、空输入、坏 `case.json`、缺声明材料的鲁棒落盘；Python 3.8 `newline=` 修复。

## 移除（相对 v2.1.0）

- 不再执行 `Required sections:`/`Required commands:` 硬性阻塞检查（改为非阻塞 `task_checklist`）。
- 不再无条件跑 bibtex；不再引入 `E-MATH-AMP`/`E-MATH-DELIM`/`E-FLOAT-CAPTION` 这类过严静态报错。
