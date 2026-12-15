#!/usr/bin/env python3
"""Self-test for xrd-render-guard-repair. Real pipeline runs on the bundled
SYNTHETIC fixtures (not official contest cases).

    python3 scripts/selftest.py

Checks: defect recall/precision, zero false positives, byte preservation,
export-gate measurements AND gate sensitivity (a tampered PNG must fail the
gate), reconciliation, honest degradation, determinism, schema-alias
tolerance, and a horizontally side-by-side (double-column) mini case.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
FIX = ROOT / "fix_figure.py"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not cond else ""))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(pkg, out):
    return subprocess.run([sys.executable, str(FIX), str(pkg), str(out)],
                          capture_output=True, text=True).returncode


def mini_horizontal(tmp):
    """Compact side-by-side two-panel package with ONE injected defect."""
    d = tmp / "horizontal"
    (d / "tools").mkdir(parents=True)
    shutil.copy(ROOT / "examples" / "synthetic" / "tools" / "svg2png.py", d / "tools" / "svg2png.py")
    peaks = [(31.8, "(100)", 60), (34.4, "(002)", 45), (36.3, "(101)", 100)]
    pts = []
    for i in range(281):
        t = 10 + 70 * i / 280
        y = 2 + sum(iv * math.exp(-0.5 * ((t - p) / 0.25) ** 2) for p, _, iv in peaks)
        pts.append([round(t, 3), round(y, 3)])
    data = {"case_id": "xrd-synthetic-zno-horizontal", "synthetic": True,
            "samples": [{"name": "ZnO", "color": "#2ca02c", "points": pts,
                         "peaks": [{"two_theta": p, "hkl": h, "intensity": iv} for p, h, iv in peaks]}],
            "standard_cards": [{"pdf_number": "01-075-0576", "phase": "ZnO",
                                "lines": [{"two_theta": p, "hkl": h, "intensity": iv} for p, h, iv in peaks]}],
            "axes": {"x_label": "2\u03b8 (degree)", "x_ticks": [10, 20, 30, 40, 50, 60, 70, 80]}}
    (d / "data.json").write_text(json.dumps(data), encoding="utf-8")

    def xp(t, x0, x1):
        return x0 + (t - 10) / 70 * (x1 - x0)

    el = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="300" viewBox="0 0 800 300">',
          '<rect x="0" y="0" width="800" height="300" fill="#ffffff"/>']
    coords = " ".join(f"{xp(t, 50, 380):.2f},{220 - y:.2f}" for t, y in pts)
    el.append(f'<polyline id="curve-0" fill="none" stroke="#2ca02c" stroke-width="1.5" points="{coords}"/>')
    el.append('<text id="sample-label-0" x="384" y="214" font-family="Arial" font-size="12" fill="#222222">ZnOx</text>')
    for i, (p, _h, iv) in enumerate(peaks):
        el.append(f'<line id="stick-{i}" x1="{xp(p, 450, 760):.2f}" y1="250" x2="{xp(p, 450, 760):.2f}" y2="{250 - iv * 1.8:.2f}" stroke="#444444" stroke-width="1.3"/>')
    el.append('<text id="card-label-0" x="450" y="278" font-family="Arial" font-size="12" fill="#222222">PDF#01-075-0576 (ZnO)</text>')
    for tag, x0, x1 in (("a", 50, 380), ("b", 450, 760)):
        el.append(f'<line id="axis-{tag}" x1="{x0}" y1="250" x2="{x1}" y2="250" stroke="#000000" stroke-width="1.1"/>')
        for t in data["axes"]["x_ticks"]:
            x = xp(t, x0, x1)
            el.append(f'<text id="tick-{tag}-{t}" x="{x:.2f}" y="266" font-family="Arial" font-size="10" text-anchor="middle">{t}</text>')
    el.append('<text id="x-title" x="400" y="294" font-family="Arial" font-size="13" text-anchor="middle">2\u03b8 (degree)</text>')
    el.append('</svg>')
    (d / "figure.svg").write_text("\n".join(el) + "\n", encoding="utf-8")
    return d


def main():
    tmp = Path(tempfile.mkdtemp(prefix="xrd-guard-selftest-"))
    syn, clean = ROOT / "examples" / "synthetic", ROOT / "examples" / "clean"

    # 1. synthetic defects
    out = tmp / "syn"
    rc = run(syn, out)
    r = json.loads((out / "result.json").read_text())
    iss = json.loads((out / "issues.json").read_text())
    exp = json.loads((syn / "expected_issues.json").read_text())["issues"]
    check("synthetic exit 0", rc == 0)
    check("synthetic status success", r["status"] == "success", str(r.get("uncertainty")))
    got = {(o["element"]["id"], o["category"]): (o["found"], o["expected"], o["status"])
           for o in iss["change_orders"]}
    want = {(e["element_id"], e["category"]): (e["found"], e["expected"], "applied") for e in exp}
    check("defect recall 5/5", all(k in got for k in want), str(set(want) - set(got)))
    check("defect precision (no extras)", set(got) == set(want), str(set(got) - set(want)))
    check("defect values correct", all(got.get(k) == v for k, v in want.items()))
    check("preservation violations 0", not iss["preservation"]["violations"])
    check("curve geometry identical", iss["preservation"]["curve_geometry_identical"])
    check("reconciliation ok", iss["reconciliation"]["ok"])
    gate = iss["export_gate"]
    check("export gate pass", gate.get("pass") is True)
    check("gate g3 deterministic", gate.get("g3_deterministic") is True)
    check("gate g4 curve trace >= 0.9", all(c["coverage"] >= 0.9 for c in gate["measurements"]["curve_trace"]))
    check("gate g5 swatch colours", gate.get("g5_swatch_colour") is True)
    check("png exists", (out / "figure.png").stat().st_size > 0)
    check("result case_id", r["case_id"] == "xrd-synthetic-lfp-defects")
    check("output_contract filled", all(r["output_contract"].get(a) for a in
                                        ("figure.svg", "figure.png", "issues.json")))

    # 2. gate sensitivity: a blank PNG of the right size must FAIL the gate
    import pngcodec
    w, h = gate["measurements"]["png_size"]
    blank = tmp / "blank.png"
    pngcodec.encode_rgb(w, h, [bytearray([255]) * (w * 3) for _ in range(h)], blank)
    import inventory
    import export_gate
    inv_final = inventory.load(out / "figure.svg")
    g2 = export_gate.gates(inv_final, blank, str(syn), out / "figure.svg",
                           {"exporter": "provided_tool"})
    check("tampered blank png fails gate", g2.get("pass") is False,
          str({k: v for k, v in g2.items() if k.startswith('g')}))

    # 3. clean fixture
    outc = tmp / "clean"
    rc = run(clean, outc)
    rclean = json.loads((outc / "result.json").read_text())
    check("clean exit 0", rc == 0)
    check("clean zero orders", rclean["summary"]["orders_total"] == 0)
    check("clean svg byte-identical", sha(clean / "figure.svg") == sha(outc / "figure.svg"))
    check("clean status success", rclean["status"] == "success")

    # 4. degraded: missing data.json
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
    check("degraded no fabricated orders", rd["summary"]["orders_total"] == 0)

    # 5. determinism
    before = {f: sha(out / f) for f in ("figure.svg", "figure.png", "issues.json", "result.json")}
    run(syn, out)
    check("deterministic rerun", before == {f: sha(out / f) for f in before})

    # 6. schema alias tolerance
    data = json.loads((syn / "data.json").read_text())
    alias = {"case_id": data["case_id"], "synthetic": True, "specimens": [],
             "pdf_cards": [], "layout": dict(data["axes"])}
    for s in data["samples"]:
        xs, ys = zip(*s["points"])
        alias["specimens"].append({"sample": s["name"], "colour": s["color"],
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
    gota = {(o["element"]["id"], o["category"]) for o in ia["change_orders"]}
    check("alias schema exit 0", rc == 0)
    check("alias schema same 5 defects", gota == set(want), str(gota ^ set(want)))
    check("alias schema status success", ra["status"] == "success", str(ra.get("uncertainty")))

    # 7. horizontal (double-column) mini case, one injected defect
    hpkg = mini_horizontal(tmp)
    outh = tmp / "horiz-out"
    rc = run(hpkg, outh)
    rh = json.loads((outh / "result.json").read_text())
    ih = json.loads((outh / "issues.json").read_text())
    oh = {(o["element"]["id"], o["category"]): (o["found"], o["expected"]) for o in ih["change_orders"]}
    check("horizontal exit 0", rc == 0)
    check("horizontal detects ZnOx->ZnO", oh.get(("sample-label-0", "sample_name")) == ("ZnOx", "ZnO"), str(oh))
    check("horizontal no extra orders", len(oh) == 1, str(oh))
    check("horizontal status success", rh["status"] == "success", str(rh.get("uncertainty")))
    check("horizontal gate pass", ih["export_gate"].get("pass") is True)

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok in RESULTS if ok)
    print(f"\nselftest {'PASS' if passed == len(RESULTS) else 'FAIL'} {passed}/{len(RESULTS)}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
