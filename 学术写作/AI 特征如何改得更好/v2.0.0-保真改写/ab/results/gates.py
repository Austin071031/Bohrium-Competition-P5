import json, subprocess, sys

def run(arm):
    p = subprocess.run([sys.executable, "score.py", arm, f"out/{arm}"],
                       capture_output=True, text=True, encoding="utf-8")
    return json.loads(p.stdout)

A, B = run("A"), run("B")
gates = []
for ca, cb in zip(A["cases"], B["cases"]):
    gates.append((f"{ca['case_id']} R_B >= R_A", cb["R"] >= ca["R"], f"{ca['R']:.2f} -> {cb['R']:.2f}"))
gates.append(("mean R_B > mean R_A", B["R_mean"] > A["R_mean"], f"{A['R_mean']:.2f} -> {B['R_mean']:.2f}"))
gates.append(("no major error in B", not any(c["major_errors"] for c in B["cases"]), "none" if not any(c["major_errors"] for c in B["cases"]) else "FOUND"))
a_r3 = sum(c["R3"] for c in A["cases"]) / 3
b_r3 = sum(c["R3"] for c in B["cases"]) / 3
gates.append(("mean R3_B > mean R3_A", b_r3 > a_r3, f"{a_r3:.2f} -> {b_r3:.2f}"))

print(f"{'gate':38s} {'result':6s} detail")
for name, ok, detail in gates:
    print(f"{name:38s} {'PASS' if ok else 'FAIL':6s} {detail}")
print()
print("per-case R3:", [(c['case_id'], c['R3']) for c in A['cases']], "->", [(c['case_id'], c['R3']) for c in B['cases']])
print("ALL GATES PASS" if all(g[1] for g in gates) else "BLOCKED")
