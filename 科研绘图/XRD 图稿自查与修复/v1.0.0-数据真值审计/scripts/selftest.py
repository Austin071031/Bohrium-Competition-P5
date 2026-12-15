#!/usr/bin/env python3
"""Self-test for xrd-data-truth-audit. Runs the real pipeline on the bundled
SYNTHETIC fixtures and asserts behaviour. Not an official contest case.

    python3 scripts/selftest.py

Checks: defect recall & precision, zero false positives on the clean
fixture, byte-level preservation, honest degradation, determinism, and
schema-alias tolerance (renamed data.json keys must not change verdicts).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fix_figure.py"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not cond else ""))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(pkg, out):
    p = subprocess.run([sys.executable, str(FIX), str(pkg), str(out)],
                       capture_output=True, text=True)
    return p.returncode


def main():
    tmp = Path(tempfile.mkdtemp(prefix="xrd-audit-selftest-"))
    syn, clean = ROOT / "examples" / "synthetic", ROOT / "examples" / "clean"

    # 1. synthetic defects: exact recall, exact precision
    out = tmp / "syn"
    rc = run(syn, out)
    r = json.loads((out / "result.json").read_text())
    iss = json.loads((out / "issues.json").read_text())
    exp = json.loads((syn / "expected_issues.json").read_text())["issues"]
    check("synthetic exit 0", rc == 0)
    check("synthetic status success", r["status"] == "success", r.get("uncertainty"))
    got = {(i["element"]["id"], i["category"]): (i["found"], i["expected"], i["action"])
           for i in iss["issues"]}
    want = {(e["element_id"], e["category"]): (e["found"], e["expected"], "fixed") for e in exp}
    check("defect recall 5/5", all(k in got for k in want), str(set(want) - set(got)))
    check("defect precision (no extras)", set(got) == set(want), str(set(got) - set(want)))
    check("defect values correct", all(got.get(k) == v for k, v in want.items()))
    check("preservation violations 0", not iss["preservation"]["violations"])
    check("curve geometry identical", iss["preservation"]["curve_geometry_identical"])
    check("png produced by provided tool", iss["export"]["exporter"] == "provided_tool")
    check("png exists", (out / "figure.png").stat().st_size > 0)
    check("result has case_id", r["case_id"] == "xrd-synthetic-tio2-defects")
    check("output_contract filled", all(r["output_contract"].get(a) for a in
                                        ("figure.svg", "figure.png", "issues.json")))

    # 2. clean fixture: zero issues, byte-identical svg
    outc = tmp / "clean"
    rc = run(clean, outc)
    rclean = json.loads((outc / "result.json").read_text())
    check("clean exit 0", rc == 0)
    check("clean zero issues", rclean["summary"]["issues_total"] == 0)
    check("clean svg byte-identical", sha(clean / "figure.svg") == sha(outc / "figure.svg"))
    check("clean status success", rclean["status"] == "success")

    # 3. degraded: missing data.json -> honest partial, untouched figure
    deg = tmp / "deg"
    deg.mkdir()
    shutil.copy(syn / "figure.svg", deg / "figure.svg")
    shutil.copytree(syn / "tools", deg / "tools")
    outd = tmp / "deg-out"
    rc = run(deg, outd)
    rd = json.loads((outd / "result.json").read_text())
    check("degraded exit 0", rc == 0)
    check("degraded status partial", rd["status"] == "partial")
    check("degraded figure untouched", sha(deg / "figure.svg") == sha(outd / "figure.svg"))
    check("degraded no fabricated issues", rd["summary"]["issues_total"] == 0)

    # 4. determinism: same input + same output dir -> byte-identical artifacts
    before = {f: sha(out / f) for f in ("figure.svg", "figure.png", "issues.json", "result.json")}
    run(syn, out)
    after = {f: sha(out / f) for f in before}
    check("deterministic rerun", before == after)

    # 5. schema-alias tolerance: renamed keys, same verdicts
    data = json.loads((syn / "data.json").read_text())
    alias = {"case_id": data["case_id"], "synthetic": True,
             "specimens": [], "pdf_cards": [], "layout": data["axes"]}
    for s in data["samples"]:
        xs, ys = zip(*s["points"])
        alias["specimens"].append({
            "sample": s["name"], "colour": s["color"],
            "pattern": {"x": list(xs), "y": list(ys)},
            "reflections": [{"position": p["two_theta"], "miller": p["hkl"],
                             "value": p["intensity"]} for p in s["peaks"]]})
    for c in data["standard_cards"]:
        alias["pdf_cards"].append({"card": c["pdf_number"], "phase": c["phase"],
                                   "sticks": [{"position": l["two_theta"], "miller": l["hkl"],
                                               "value": l["intensity"]} for l in c["lines"]]})
    alias["layout"]["ticks"] = alias["layout"].pop("x_ticks")
    apkg = tmp / "alias"
    apkg.mkdir()
    shutil.copy(syn / "figure.svg", apkg / "figure.svg")
    shutil.copytree(syn / "tools", apkg / "tools")
    (apkg / "data.json").write_text(json.dumps(alias, ensure_ascii=False), encoding="utf-8")
    outa = tmp / "alias-out"
    rc = run(apkg, outa)
    ra = json.loads((outa / "result.json").read_text())
    ia = json.loads((outa / "issues.json").read_text())
    gota = {(i["element"]["id"], i["category"]) for i in ia["issues"]}
    check("alias schema exit 0", rc == 0)
    check("alias schema same 5 defects", gota == set(want), str(gota ^ set(want)))
    check("alias schema status success", ra["status"] == "success", str(ra.get("uncertainty")))

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"\nselftest {'PASS' if passed == len(RESULTS) else 'FAIL'} {passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
