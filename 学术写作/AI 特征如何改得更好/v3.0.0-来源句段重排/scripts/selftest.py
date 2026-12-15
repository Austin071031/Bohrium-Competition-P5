#!/usr/bin/env python3
"""Run the synthetic example and the docx lock check. Exits 1 on the first miss."""
from __future__ import annotations

import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402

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
        code = assemble.main(["--input", str(EXAMPLE), "--work", str(work), "--output", str(out)])
        check(code == 0, "synthetic exit 0")
        payload = json.loads((out / "result.json").read_text(encoding="utf-8"))
        check(payload["case_id"] == "SYNTHETIC-PROVENANCE-01", "case_id")
        check(payload["status"] == "成功", "synthetic status")
        by_id = {row["target_id"]: row for row in payload["result"]["passages"]}
        e01 = by_id["E01"]
        check(e01["replacement"] == e01["fidelity_checklist"]["original"], "E01 retained")
        check(e01["fidelity_checklist"]["status"] == "retained", "E01 not reverted")
        e02 = by_id["E02"]["replacement"]
        check(e02.startswith("E02 KEEP-LOCK."), "E02 locked head kept")
        check(e02.index("The planned check covers 12 turbines.") < e02.index("the overview is broad."), "E02 fact clause moved")
        check("It is important to note that" not in e02, "E02 lead-in removed")
        check("KEEP-LOCK" in e02, "E02 locked tail kept")
        actions = [row["action"] for row in by_id["E02"]["fidelity_checklist"]["provenance"]]
        check("strip_lead" in actions and "move_front" in actions, "E02 ledger")
        e03 = by_id["E03"]["replacement"]
        check(e03.count("12%") == 1, "E03 duplicate dropped once")
        check("Passive watching was common." in e03, "E03 other clause kept")
        e04 = by_id["E04"]["replacement"]
        check("值得注意的是" not in e04, "E04 lead-in removed")
        check("3 mm" in e04 and "尚未" in e04, "E04 fact and status kept")
        check("Smith, 2019" in by_id["E05"]["replacement"], "E05 citation not moved off")
        check(payload["result"]["locked_paragraph_count"] == 1, "unnumbered paragraph locked")
        for key in ("case_id", "result", "evidence", "status", "uncertainties"):
            check(key in payload["output_contract"], f"contract {key}")

        empty = Path(tmp) / "empty"
        empty.mkdir()
        assemble.main(["--input", str(empty), "--work", str(work), "--output", str(out)])
        missing = json.loads((out / "result.json").read_text(encoding="utf-8"))
        check(missing["status"].startswith("失败"), "missing manuscript is 失败")

        docx = Path(tmp) / "mini.docx"
        write_docx(docx)
        case_dir = Path(tmp) / "docxcase"
        case_dir.mkdir()
        (case_dir / "case.json").write_text(
            json.dumps({"case_id": "SYNTHETIC-DOCX", "manuscript": "mini.docx", "expected_target_count": 1}, ensure_ascii=False),
            encoding="utf-8",
        )
        docx.replace(case_dir / "mini.docx")
        assemble.main(["--input", str(case_dir), "--work", str(work), "--output", str(out)])
        doc_payload = json.loads((out / "result.json").read_text(encoding="utf-8"))
        replacement = doc_payload["result"]["passages"][0]["replacement"]
        check("LOCKED-TAIL." in replacement, "docx locked run kept")
        check("It is important to note that" not in replacement, "docx highlighted lead-in removed")
        check("author note kept" in json.dumps(doc_payload, ensure_ascii=False), "docx comment recorded")
    print("PASS all")
    return 0


def write_docx(path: Path) -> None:
    document = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{NS}">
  <w:body>
    <w:p>
      <w:r><w:t xml:space="preserve">E02 </w:t></w:r>
      <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t xml:space="preserve">It is important to note that the overview is broad. </w:t></w:r>
      <w:r><w:t>LOCKED-TAIL.</w:t></w:r>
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
