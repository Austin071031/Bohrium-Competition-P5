# CHANGELOG · export-spec-ledger

## 1.0.0

- 首个版本：方向 A「规范解析与导出凭证」。
- 新增容错技术要求读取：别名/嵌套/单位、JSON pointer 引证、明文假设、未知键上报。
- 新增 TIFF/PDF/EPS 导出：物理尺寸、DPI、颜色模式、压缩、字体嵌入、
  透明度、线宽下限、文件大小限制；不通过改 DPI 标签或插值放大伪造分辨率。
- 新增真实产物测量：TIFF 用 Pillow，PDF 用 pypdf（含 CTM 感知的线宽测量、
  嵌入字体、图像 ppi、颜色空间、透明度），EPS 用 DSC/字体资源/颜色算子解析；
  可选 Ghostscript/poppler 渲染并标注是否实际渲染。
- 新增排版修复：constrained layout、长标签换行、溢出文字有界缩小、
  figure 文本移入画布、tight bbox 适配；EPS 用 PostScript 包装保持精确页面
  与嵌入字体，不栅格化。
- 新增 `preflight.json`（每项 required/measured/pass、all_pass、方法/指针/
  限制）与 `result.json`（case_id、全部 output_contract 字段、诚实 partial）。
- 新增合成示例（TIFF/PDF/EPS）与自检脚本。
