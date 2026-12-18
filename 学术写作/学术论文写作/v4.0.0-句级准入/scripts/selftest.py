#!/usr/bin/env python3
"""Regression checks for the sentence-level admission gate. Uses only synthetic fixtures."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADMIT = ROOT / "scripts" / "admit.py"
SYNTH = ROOT / "examples" / "synthetic"
V2 = ROOT / "examples" / "generate"


def run_case(case: dict | str, task: str, files: dict[str, str | bytes]) -> tuple[int, dict, str, Path]:
    tmp = Path(tempfile.mkdtemp(prefix="admit-test-"))
    inp = tmp / "in"
    out = tmp / "out"
    (inp / "materials").mkdir(parents=True)
    (inp / "case.json").write_text(case if isinstance(case, str) else json.dumps(case, ensure_ascii=False), encoding="utf-8")
    (inp / "task.md").write_text(task, encoding="utf-8")
    for rel, data in files.items():
        path = inp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(ADMIT), "--input", str(inp), "--work", str(tmp / "work"), "--output", str(out)],
        check=False, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return proc.returncode, {}, proc.stderr, out
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    manuscript = (out / "manuscript.md").read_text(encoding="utf-8")
    return 0, result, manuscript, out


def make_pdf(path: Path, lines: list[str]) -> None:
    stream = "BT /F1 12 Tf 72 720 Td " + " ".join(f"({line}) Tj 0 -16 Td" for line in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream.encode())} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = "%PDF-1.4\n"
    offsets = [0]
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out.encode()))
        out += f"{i} 0 obj\n{obj}\nendobj\n"
    xref = len(out.encode())
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n"
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    path.write_bytes(out.encode())


def make_docx(path: Path) -> None:
    xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Methods</w:t></w:r></w:p>
<w:p><w:r><w:t>Samples were heated at 800 °C for 2 h.</w:t></w:r></w:p>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Results</w:t></w:r></w:p>
<w:p><w:r><w:t>The discharge capacity was 151 mAh/g.</w:t></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>sample</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>capacity</w:t></w:r></w:p></w:tc></w:tr>
<w:tr><w:tc><w:p><w:r><w:t>S1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>151</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
</w:body></w:document>"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        zf.writestr("word/document.xml", xml)


def check(name: str, cond: bool, detail: object = "") -> None:
    if not cond:
        raise AssertionError(f"{name}: {detail}")


def main() -> int:
    # 1. Synthetic admission example.
    tmp = Path(tempfile.mkdtemp(prefix="admit-syn-"))
    out = tmp / "out"
    proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(SYNTH), "--work", str(tmp / "work"), "--output", str(out)],
                          check=False, capture_output=True, text=True)
    check("synthetic exit", proc.returncode == 0, proc.stderr)
    man = (out / "manuscript.md").read_text(encoding="utf-8")
    res = json.loads((out / "result.json").read_text(encoding="utf-8"))
    ledger = json.loads((out / "admission_ledger.json").read_text(encoding="utf-8"))
    check("synthetic case_id", res["case_id"] == "SYNTHETIC-ADMISSION-01", res["case_id"])
    check("synthetic partial", res["status"] == "partial", res["status"])
    check("synthetic contract", set(json.loads((SYNTH / "case.json").read_text())["output_contract"]) <= set(res["output_contract"]))
    body = man.split("## Evidence Map")[0]
    check("synthetic no 180", "180" not in body and "180 mAh/g" not in body)
    check("synthetic no causal", "caused" not in body.lower())
    check("synthetic no Kim", "Kim" not in body)
    check("synthetic conflict", "[CONFLICT]" in man and "151" in man and "149" in man)
    check("synthetic methods", "800 °C" in man)
    check("synthetic citation", "Lee, 2020" in man)
    check("synthetic held", any(row["action"] == "hold" for row in ledger))
    check("synthetic evidence map", "## Evidence Map" in man)
    check("synthetic readme", "合成示例" in (SYNTH / "README.md").read_text(encoding="utf-8"))

    # 2. Completeness on the lithium-ion fixture.
    if V2.is_dir():
        tmp = Path(tempfile.mkdtemp(prefix="admit-v2-"))
        out = tmp / "out"
        proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(V2), "--work", str(tmp / "work"), "--output", str(out)],
                              check=False, capture_output=True, text=True)
        check("v2 exit", proc.returncode == 0, proc.stderr)
        res = json.loads((out / "result.json").read_text(encoding="utf-8"))
        man = (out / "manuscript.md").read_text(encoding="utf-8")
        verify = json.loads((out / "verify_report.json").read_text(encoding="utf-8"))
        check("v2 sections", len(res["target_product"]["sections_present"]) == 8 and not res["target_product"]["sections_missing"], res["target_product"])
        check("v2 table", "| cycle | capacity_mAh_g |" in man)
        check("v2 references rendered", "A fixture protocol for NCM811 half cells" in man and "@article{" not in man)
        check("v2 citation resolved", "Smith2020" in json.loads((out / "citation_map.json").read_text())["cited_keys"])
        check("v2 verify pass", verify["passed"] is True, verify)

    # 3. Sentence-level admission in a draft paragraph.
    base = {"case_id": "T", "required_sections": ["Methods"], "output_contract": {"case_id": "", "status": ""}}
    code, res, man, out = run_case(
        base, "x",
        {"materials/notes.md": "# Methods\nThe sample was heated at 800 °C for 2 h.\n",
         "materials/draft.md": "# Methods\nThe sample was heated at 800 °C for 2 h. The sample reached 999 mAh/g because magic.\n"},
    )
    check("sentence-level exit", code == 0)
    check("sentence-level keeps good", "heated at 800" in man)
    body = man.split("## Evidence Map")[0]
    check("sentence-level drops bad", "999" not in body and "magic" not in body)
    ledger = json.loads((out / "admission_ledger.json").read_text(encoding="utf-8"))
    check("sentence-level hold record", any(r["action"] == "hold" and "999" in r["text"] for r in ledger))
    check("sentence-level dedup", man.count("heated at 800") == 1, man)

    # 4. PDF figure caption with page locator.
    tmp = Path(tempfile.mkdtemp(prefix="admit-pdf-"))
    inp = tmp / "in"
    (inp / "materials").mkdir(parents=True)
    (inp / "case.json").write_text(json.dumps({"case_id": "PDF-1", "required_sections": ["Methods", "Results"], "output_contract": {"case_id": "", "status": ""}}), encoding="utf-8")
    (inp / "task.md").write_text("x", encoding="utf-8")
    (inp / "materials" / "notes.md").write_text("# Methods\nSamples were heated at 800 °C.\n\n# Results\nThe capacity was 151 mAh/g.\n", encoding="utf-8")
    make_pdf(inp / "figure_caption.pdf", ["Figure 1. Discharge capacity retention after 100 cycles."])
    out = tmp / "out"
    proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(inp), "--work", str(tmp / "work"), "--output", str(out)], check=False, capture_output=True, text=True)
    check("pdf exit", proc.returncode == 0, proc.stderr)
    man = (out / "manuscript.md").read_text(encoding="utf-8")
    res = json.loads((out / "result.json").read_text(encoding="utf-8"))
    check("pdf caption captured", "**Figure 1.**" in man and "retention after 100 cycles" in man)
    check("pdf page locator", any("figure_caption.pdf:p1" in f["source"] for f in res["target_product"]["figures"]), res["target_product"]["figures"])

    # 5. DOCX heading + table extraction.
    tmp = Path(tempfile.mkdtemp(prefix="admit-docx-"))
    inp = tmp / "in"
    (inp / "materials").mkdir(parents=True)
    (inp / "case.json").write_text(json.dumps({"case_id": "DOCX-1", "required_sections": ["Methods", "Results"], "output_contract": {"case_id": "", "status": ""}}), encoding="utf-8")
    (inp / "task.md").write_text("x", encoding="utf-8")
    make_docx(inp / "materials" / "notes.docx")
    out = tmp / "out"
    proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(inp), "--work", str(tmp / "work"), "--output", str(out)], check=False, capture_output=True, text=True)
    check("docx exit", proc.returncode == 0, proc.stderr)
    man = (out / "manuscript.md").read_text(encoding="utf-8")
    res = json.loads((out / "result.json").read_text(encoding="utf-8"))
    check("docx table", "| sample | capacity |" in man and "151" in man)
    check("docx sections", res["target_product"]["sections_present"] == ["Methods", "Results"], res["target_product"])

    # 6. Malformed case.json still writes a partial result.
    code, res, man, out = run_case("{not json", "x", {"materials/notes.md": "# Methods\nSamples were heated at 800 °C.\n"})
    check("malformed exit", code == 0)
    check("malformed partial", res.get("status") == "partial", res.get("status"))
    check("malformed uncertainty", any("case.json" in u.get("detail", "") for u in res.get("uncertainty", [])), res.get("uncertainty"))

    # 7. Heading without blank line, ratio/molarity, ghost citation, multi-CSV.
    code, res, man, out = run_case(
        {"case_id": "T", "required_sections": ["Methods", "Results"], "output_contract": base["output_contract"]}, "x",
        {"materials/notes.md": "## Methods\nThe sample was heated at 800 °C for 2 h.\n\n## Results\nThe capacity was 151 mAh/g.\n"},
    )
    check("blank heading", code == 0 and "heated at 800" in man, man)

    code, res, man, out = run_case(
        {"case_id": "T", "required_sections": ["Methods"], "output_contract": base["output_contract"]}, "x",
        {"materials/notes.md": "# Methods\nThe slurry was mixed at an 8:1:1 mass ratio and 1.0 M LiPF6 was used.\n"},
    )
    check("ratio molarity", code == 0 and "8:1:1" in man and "1.0 M" in man, man)

    code, res, man, out = run_case(
        {"case_id": "T", "required_sections": ["Methods"], "output_contract": base["output_contract"]}, "x",
        {"materials/notes.md": "# Methods\nPrior work (Smith, 2020; Ghost, 2021) reported this.\n",
         "materials/refs.bib": "@article{Smith2020,\n  author = {Smith, J.},\n  year = {2020},\n  title = {T}\n}\n"},
    )
    check("ghost citation held", code == 0 and "Ghost" not in man.split("## Evidence Map")[0], man)
    check("ghost uncertainty", any("Ghost 2021" in u.get("detail", "") for u in res.get("uncertainty", [])), res.get("uncertainty"))

    code, res, man, out = run_case(
        {"case_id": "T", "required_sections": ["Results"], "output_contract": base["output_contract"]}, "x",
        {"materials/results.csv": "sample,capacity\nS1,151\n", "materials/meta.csv": "sample,lot\nS1,L1\n"},
    )
    check("multi csv", code == 0 and "151" in man and "L1" in man, man)

    # 8. --verify catches an injected error and passes the corrected manuscript.
    tmp = Path(tempfile.mkdtemp(prefix="admit-verify-"))
    inp = tmp / "in"
    (inp / "materials").mkdir(parents=True)
    (inp / "case.json").write_text(json.dumps({"case_id": "VER-1", "required_sections": ["Methods", "Results"], "output_contract": {"case_id": "", "status": ""}}), encoding="utf-8")
    (inp / "task.md").write_text("x", encoding="utf-8")
    (inp / "materials" / "notes.md").write_text("# Methods\nSamples were heated at 800 °C for 2 h.\n\n# Results\nThe capacity was 151 mAh/g.\n", encoding="utf-8")
    out = tmp / "out"
    subprocess.run([sys.executable, str(ADMIT), "--input", str(inp), "--work", str(tmp / "work"), "--output", str(out)], check=True, capture_output=True)
    good = out / "manuscript.md"
    proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(inp), "--verify", str(good), "--output", str(out)], check=False, capture_output=True, text=True)
    check("verify good", proc.returncode == 0, proc.stdout + proc.stderr)
    bad = tmp / "bad.md"
    bad.write_text(good.read_text(encoding="utf-8").replace("The capacity was 151 mAh/g.", "The capacity was 999 mAh/g because magic."), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(ADMIT), "--input", str(inp), "--verify", str(bad), "--output", str(tmp / "vbad")], check=False, capture_output=True, text=True)
    report = json.loads((tmp / "vbad" / "verify_report.json").read_text(encoding="utf-8"))
    check("verify bad exit", proc.returncode == 1, proc.stdout)
    check("verify bad issues", any(i["kind"] == "unsourced_number" for i in report["issues"]) and any(i["kind"] == "causal_claim_not_in_source" for i in report["issues"]), report)

    print("PASS all regression checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
