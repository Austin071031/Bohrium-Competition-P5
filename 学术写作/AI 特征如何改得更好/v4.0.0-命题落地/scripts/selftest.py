#!/usr/bin/env python3
"""Run the synthetic example, a missing-manuscript case, and a mini docx."""
from __future__ import annotations

import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import land  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def check(cond: bool, message: str) -> None:
    if not cond:
        raise SystemExit(f"FAIL {message}")
    print(f"PASS {message}")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        out = Path(tmp) / "out"
        code = land.main(["--input", str(EXAMPLE), "--work", str(work), "--output", str(out)])
        check(code == 0, "synthetic exit 0")
        payload = json.loads((out / "result.json").read_text(encoding="utf-8"))
        check(payload["case_id"] == "SYNTHETIC-LAND-01", "case_id")
        by_id = {row["target_id"]: row for row in payload["result"]["passages"]}
        check(by_id["E01"]["replacement"] == by_id["E01"]["fidelity_checklist"]["original"], "E01 retained")
        check("2.0" in by_id["E01"]["replacement"] and "has not" in by_id["E01"]["replacement"], "E01 decimal and status")
        check("广泛关注" not in by_id["E02"]["replacement"], "E02 background dropped")
        check("12 台" in by_id["E02"]["replacement"], "E02 concrete sentence kept")
        check("创新的" not in by_id["E03"]["replacement"], "E03 inflation dropped")
        check("检测架构" in by_id["E03"]["replacement"], "E03 core proposition kept")
        check("值得注意的是" not in by_id["E04"]["replacement"], "E04 lead-in dropped")
        check("尚未开展" in by_id["E04"]["replacement"], "E04 plan status kept")
        check("无疑" not in by_id["E05"]["replacement"], "E05 overclaim dropped")
        check("不构成定型结论" in by_id["E05"]["replacement"], "E05 caveat kept")
        check(payload["result"]["locked_paragraph_count"] == 1, "unnumbered paragraph locked")
        for key in ("case_id", "result", "evidence", "status", "uncertainties"):
            check(key in payload["output_contract"], f"contract {key}")

        empty = Path(tmp) / "empty"
        empty.mkdir()
        land.main(["--input", str(empty), "--work", str(work), "--output", str(out)])
        missing = json.loads((out / "result.json").read_text(encoding="utf-8"))
        check(str(missing["status"]).startswith("失败"), "missing manuscript is 失败")

        case_dir = Path(tmp) / "docxcase"
        case_dir.mkdir()
        write_docx(case_dir / "mini.docx")
        (case_dir / "case.json").write_text(
            json.dumps({"case_id": "SYNTHETIC-DOCX", "manuscript": "mini.docx", "expected_target_count": 1}),
            encoding="utf-8",
        )
        land.main(["--input", str(case_dir), "--work", str(work), "--output", str(out)])
        doc_payload = json.loads((out / "result.json").read_text(encoding="utf-8"))
        replacement = doc_payload["result"]["passages"][0]["replacement"]
        check("LOCKED-TAIL." in replacement, "docx locked run kept")
        check("广泛关注" not in replacement, "docx background dropped")
        check("12 台机组" in replacement, "docx concrete tail kept")
        check("author note kept" in json.dumps(doc_payload, ensure_ascii=False), "docx comment recorded")
    print("PASS all")
    return 0


def write_docx(path: Path) -> None:
    document = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{NS}">
  <w:body>
    <w:p>
      <w:r><w:t xml:space="preserve">E02 </w:t></w:r>
      <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t xml:space="preserve">叶片监测受到了研究者的广泛关注。</w:t></w:r>
      <w:r><w:t>本段评估 12 台机组。 LOCKED-TAIL.</w:t></w:r>
    </w:p>
  </w:body>
</w:document>
"""
    comments = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:comments xmlns:w="{NS}">
  <w:comment w:id="1"><w:p><w:r><w:t>author note kept</w:t></w:r></w:p></w:comment>
</w:comments>
"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", document)
        zf.writestr("word/comments.xml", comments)


if __name__ == "__main__":
    raise SystemExit(main())
