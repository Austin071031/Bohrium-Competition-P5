# v1.0.0-渲染保真闸门｜提交说明

## 好任务

**适用对象与场景**：已经有 matplotlib 作图脚本（定义 `make_figure()`）和技术要求 JSON，需要导出指定 TIFF/PDF/EPS 并交付的图稿。这个方向关心的不是“图有没有画出来”，而是**导出成功的文件到底显示了什么**：是否空白/损坏、标签和特殊字符是否缺失、边缘是否被裁、字体/矢量/透明度是否还在、页面是否真的等于要求的物理尺寸。它特别适合“预览正常、导出后出问题”的交付前检查。

**典型输入**：要求 JSON（`file_name`、格式、物理尺寸、DPI、颜色模式、压缩、字体/嵌入、透明度、线宽下限、文件大小上限、矢量保留、可选 `output_contract`）和提供 `make_figure()` 的脚本；平台会换图、换要求。本 Skill 不改变脚本的数据和科学结论。

**明确不处理**：不选科学内容、不造数据、不重画图、不把 OCR 当作曲线数值的证明。也不把“改 DPI 标签”或“插值放大”当作恢复原生细节；源图原生 ppi 低于导出要求时如实记为限制。它不替代方向 A 的“要求真值账本”，而是把已经导出的成品当作不可信对象做下游验证。

**为什么值得做**：题目评分明确包含“文件能否正常读取或渲染、画面是否完整”和“预检报告是否真实准确”。仅靠导出参数或 PNG 预览不能证明最终 TIFF/PDF/EPS 显示正确：字体回退、EPS 透明度扁平化、页面紧适配、PDF 颜色转换都可能改变最终画面。一个可复算的“真实文件渲染 → 与同一张图的参考渲染比较 → 闸门”流程，能把“看起来通过”变成有指标、有边界、有未验证项的交付证据。

## 好作品

**入口与分工**：
- `SKILL.md`：运行契约（`/input`、`/app/work`、`/app/output`；固定 `export_artwork.py <requirements.json> <plot_script.py> <output_dir>`；`result.json` 含 case_id 与全部 output_contract 字段；诚实 partial）和适用边界。
- `export_artwork.py` + `scripts/pipeline.py`：固定入口、目录兜底发现、候选编排、清洗旧产物和报告落盘。
- `scripts/specmap.py`：把嵌套/别名要求折叠成目标值，保留来源 pointer、假设和未知键；单位无歧义时归一化，无单位尺寸按毫米并在与图尺寸匹配时披露地重解释为英寸。
- `scripts/studio.py`：加载脚本（Agg）、字体解析与缺字回退、最小线宽、排版（默认 `tight` 保留相对字形并整体缩放；可选 `shrink` 只缩溢出文字）、TIFF/PDF/EPS 导出、参考渲染。PDF 页面适配用纯 Python `pypdf` 内容流缩放/平移；Ghostscript 只用于 CMYK/灰度 PDF 颜色转换（或作为适配后备）。EPS 适配用 PostScript 包装，保留矢量和嵌入字体。
- `scripts/audit.py`：重新打开真实文件测量；真实渲染 TIFF/PDF/EPS；把真实文件渲染与参考渲染对比（墨迹 mask XOR/union、膨胀后 mismatch、ink ratio、bbox IoU、亮度 MAE）。
- `scripts/gate.py`：逐项 required/measured/pass、all_pass、契约映射、候选汇总、局限性和未验证项。
- `scripts/selftest.py`：三格式端到端自检；`references/` 记录闸门方法、探针和格式能力；`examples/minimal/` 是**合成**双面板样例（不是官方题）。

**核心判断规则**：
1. 参考渲染用**导出 dpi**重放同一张已准备的图；真实文件用 Ghostscript/poppler（PDF/EPS）或 Pillow（TIFF）渲染。两者缩到同一网格比较，避免“参考图换了排版 dpi 造成假 mismatch”。
2. 闸门在真实测量到时才进入 `all_pass`。没有 Ghostscript/poppler 时 `render_match` 为 `applicable:false` 并写入 `unverified`，不把不可验证说成通过。没有外部渲染器时 RGB PDF 的页面适配仍可由 `pypdf` 完成，TIFF 仍可由 Pillow 比较。
3. 默认 `tight` 首选；若 `render_match`、`no_clipped_text` 或 `not_blank` 失败，再导出一次 `shrink` 候选并独立复检，按 all-pass、失败数、渲染闸门与 mask mismatch 选较好者，两个候选都进报告。
4. 格式不能承载的属性（TIFF 的字体对象/矢量操作、EPS 的对象级 alpha）标 `applicable:false` 或 limitation；缺字回退、源图原生 ppi 较低、EPS 半透明图元扁平化都写入报告。
5. `status=success` 只在图存在且全部 gating 检查通过、契约字段可落地时成立；否则 `partial` 并说明原因。坏 JSON 或脚本无 `make_figure` 时仍写报告并 exit 1。
6. 不联网、不发模型请求、不需要凭据；报告 `environment` 明确声明。与方向 A（导出规格账本）是两套独立代码树和独立样例，文件零共享。

**复用方式**：把要求 JSON 和作图脚本放在输入目录，执行固定三参数命令。先看 `preflight.json.gate.render_gate` 和 `failed_checks`，再看 `gate.candidates`、`uncertainty`、`limitations`、`unverified`，最后看 `result.json.output_contract`。有外部渲染器时能得到真实文件渲染对比；没有时仍能得到独立结构测量和诚实未验证标记。

## 好效果

**本地实跑（全部是自建合成材料，不是官方隐藏案例；不声称任何平台分数）**：

| 验证 | 输入 | 实测结果 |
| --- | --- | --- |
| 合成三格式 | `examples/minimal`（TIFF 120×90mm/300dpi/RGB/LZW；PDF 透明背景/嵌入字体/矢量/Deflate；EPS 嵌入字体/矢量） | 三例 exit 0、`all_pass=true`、`status=success`；检查数 TIFF 18/18、PDF/EPS 各 20/20；TIFF 渲染闸门 mask mismatch=0.0；PDF=0.107（膨胀后 0.053，ink ratio 0.992，bbox IoU 0.995）；EPS=0.159（膨胀后 0.083，ink ratio 1.112，bbox IoU 1.0）；三例均有真实文件渲染与参考渲染对比 |
| 无外部渲染器 | 同一合成三格式，PATH 中移除 Ghostscript/poppler | 三例仍 `all_pass=true`、`status=success`；TIFF 仍由 Pillow 与参考对比；PDF/EPS 的 render gate 明确为 `unavailable` 并写入 `unverified`；PDF 页面适配由 `pypdf` 完成，EPS 由 PostScript 包装完成 |
| 严重排版压力 | 合成 120×90mm PDF：超长标题、溢出图例、画布外 `fig.text`、线宽 0.8pt | B 版 19/19 通过；`tight` 适配 fit scale≈0.827；真实文件渲染对比 raw mismatch 0.223、膨胀后 0.067、bbox IoU 0.992；文字完整、无裁切 |
| 颜色与嵌入 | CMYK/灰度 TIFF（Pillow）；CMYK/灰度 PDF（`pypdf` 适配 + Ghostscript 色彩转换）；CMYK/灰度 EPS（PostScript 颜色算子替换） | 均得到对应颜色模式；PDF CMYK 20/20、PDF 灰度 18/18；EPS 18/18；字体与矢量保留；渲染闸门通过 |
| 透明度 | 透明 TIFF（RGBA）、透明 PDF、透明 EPS（仅背景） | 对应 alpha/背景透明实测为透明；EPS 无对象级 alpha，合成图的 32 个半透明图元被扁平化并写入 limitations，不声称保留对象级 alpha |
| 特殊字形 | 含中文、希腊字母、Å、µ 的合成图 | 缺字按字符回退到已安装字体（本机 Arial Unicode MS）；PDF 17/17；limitations 记录回退字体；PDF/EPS/PNG 文字抽取与 OCR 可见特殊字符 |
| 图像分辨率诚实性 | `imshow` 合成栅格，要求 600dpi | 嵌入图像有效 ppi 实测 600；源栅格原生 ppi 较低写入 limitation，未声称恢复原生细节；渲染闸门通过 |
| 容错要求 | 嵌套 `requirements`、别名/单位、无单位英寸尺寸、无尺寸、子目录 file_name | 嵌套/别名 20/20；无单位英寸按当前 figsize 重解释并记录假设；无尺寸保留图当前尺寸；子目录文件名正确写入并可测 |
| 契约与字体类型 | 输出契约改文件名/带 result 字段/未知字段；PDF/EPS `font_type=42` | 改名副本可生成；result 字段可落地；未知字段为 null 且 status=partial；Type 42 PDF/EPS 各 19/19，EPS 的 `sfnts` 嵌入被正确识别 |
| 诚实失败 | 180×120mm/300dpi/LZW TIFF 限 100KB；坏 JSON；脚本无 `make_figure` | 大小限制失败，status=partial，保留实测字节；坏 JSON/无图时仍写 preflight/result，exit 1，错误写入 fatal/uncertainty，不声称成功 |

**预览与目检说明**：所有预览都由真实成品通过 Pillow 或 Ghostscript 渲染；本地用 OCR、ASCII 缩略图、墨迹/边界与像素检查复核。本次会话的模型没有图像输入能力，未进行人眼查看；报告中的“实测”均来自文件读取/渲染和像素比较，不把这些合成结果说成官方人工评审结论。

**仍会失败/有限制的写法**：
- 官方隐藏案例不可得（公开数据集只有 manifest），以上全部为合成夹具；不声称平台隐藏测试分数或排名。
- 渲染闸门的 match 阈值（膨胀后 mask mismatch≤0.30、ink ratio 0.5–2.0、bbox IoU≥0.75）是针对合成样例校准的显示保真初筛，不是科学正确性证明或 OCR；很小的缺字可能低于 mask 阈值，另由字体 cmap 与显示空间文字边界检查覆盖。
- EPS 无对象级 alpha，半透明图元只能扁平化并披露；TIFF 无法携带字体对象/矢量，相关检查标 `applicable:false`。
- PDF 的 CMYK/灰度颜色转换依赖 Ghostscript；缺少时会保留已适配文件并报告转换失败，不伪装完成。外部渲染验证依赖 Ghostscript/poppler；缺少时 render gate 只能诚实标为 unavailable。
- PDF 图像 ppi 的首选来源是 `pdfimages -list`；缺失时的内容流后备解析不跟踪所有嵌套 CTM，可能不如 `pdfimages` 可靠。
- 要求字体未安装时会做已披露的替代并使字体检查失败；页面紧适配会整体缩放内容，方法写入报告。
