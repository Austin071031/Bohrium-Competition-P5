import json, subprocess, sys, io

def run(arm):
    p = subprocess.run([sys.executable, "score.py", arm, f"out/{arm}"],
                       capture_output=True, text=True, encoding="utf-8")
    return json.loads(p.stdout)

A, B = run("A"), run("B")
print(f"{'case':5s} {'target':6s} {'A.R3':>6s} {'B.R3':>6s} {'d':>7s}   {'A.R':>6s} {'B.R':>6s}")
for ca, cb in zip(A["cases"], B["cases"]):
    ap = {p["target"]: p for p in ca["per_target"]}
    bp = {p["target"]: p for p in cb["per_target"]}
    for t in ap:
        print(f"{ca['case_id']:5s} {t:6s} {ap[t]['R3']:6.2f} {bp[t]['R3']:6.2f} {bp[t]['R3']-ap[t]['R3']:+7.2f}")
    print(f"{ca['case_id']:5s} TOTAL  R A={ca['R']:.2f} B={cb['R']:.2f} d={cb['R']-ca['R']:+.2f}")
print()
print(f"A_mean={A['R_mean']}  B_mean={B['R_mean']}  d={B['R_mean']-A['R_mean']:+.2f}")
print("B major errors:", [(c["case_id"], c["major_errors"]) for c in B["cases"] if c["major_errors"]] or "none")
