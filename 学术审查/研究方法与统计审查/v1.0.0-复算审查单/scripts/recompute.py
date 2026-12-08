#!/usr/bin/env python3
"""Deterministic R1-R14 recomputation over model-transcribed facts.
Reads stat_facts.json, verifies every quote against its locator, then performs
only arithmetic. It never writes a defect class, a severity or a conclusion.
"""
import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
def norm(s):
  s = unicodedata.normalize("NFKC", s or "")
  s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
  return re.sub(r"\s+", " ", s).strip().lower()
def load_json(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def parse_locator(loc):
  loc = (loc or "").strip()
  m = re.match(r"^(?P<doc>.+?):p(?P<p1>\d+)(?::L(?P<l1>\d+)(?:-L?(?P<l2>\d+))?)?$", loc)
  if m:
    return {"doc": m.group("doc"), "p1": int(m.group("p1")),
        "p2": int(m.group("p1")),
        "l1": int(m.group("l1")) if m.group("l1") else None,
        "l2": int(m.group("l2") or m.group("l1")) if m.group("l1") else None,
        "table": None}
  m = re.match(r"^(?P<doc>.+?):L(?P<l1>\d+)(?:-L?(?P<l2>\d+))?$", loc)
  if m:
    return {"doc": m.group("doc"), "p1": 1, "p2": 10 ** 9,
        "l1": int(m.group("l1")), "l2": int(m.group("l2") or m.group("l1")),
        "table": None}
  m = re.match(r"^(?P<doc>.+?):(?P<table>Table\s*\d+(?::r\d+:c\d+)?)$", loc, re.I)
  if m:
    return {"doc": m.group("doc"), "p1": 1, "p2": 10 ** 9,
        "l1": None, "l2": None, "table": m.group("table")}
  doc, _, table = loc.partition(":")
  return {"doc": doc or "manuscript", "p1": 1, "p2": 10 ** 9,
      "l1": None, "l2": None, "table": table or None}
def load_doc(work, inventory, doc_name):
  for d in inventory.get("docs", []):
    if d.get("name") == doc_name or d.get("name") == doc_name + ".pdf":
      p = work / d.get("lines_path", "")
      data = load_json(p, {})
      return data.get("lines", []), d.get("name", doc_name)
  stem = Path(doc_name).stem.replace(".", "_")
  for cand in (work / "text").glob("*.lines.json"):
    data = load_json(cand, {})
    if data.get("doc") == doc_name or cand.name.startswith(stem):
      return data.get("lines", []), data.get("doc", doc_name)
  return [], doc_name
def in_locator(quote, locator, work, inventory):
  p = parse_locator(locator)
  lines, doc = load_doc(work, inventory, p["doc"])
  if not lines:
    return False, "doc_not_found"
  if p["l1"] is not None:
    picked = [r for r in lines if p["l1"] <= r["line"] <= p["l2"]]
  else:
    picked = [r for r in lines if p["p1"] <= r.get("page", 1) <= p["p2"]]
  hay = norm("\n".join(r["text"] for r in picked))
  needle = norm(quote)
  if not needle:
    return False, "empty_quote"
  if p["table"]:
    hay2 = norm("\n".join(r["text"] for r in lines))
    return needle in hay2, "ok" if needle in hay2 else "quote_not_found"
  return needle in hay, "ok" if needle in hay else "quote_not_found"
# ---------- special functions ----------
def norm_cdf(z):
  return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
def betacf(a, b, x):
  qab, qap, qam = a + b, a + 1.0, a - 1.0
  c, d = 1.0, 1.0 - qab * x / qap
  d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
  h = d
  for m in range(1, 201):
    m2 = 2 * m
    aa = m * (b - m) * x / ((qam + m2) * (a + m2))
    d = 1.0 + aa * d
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    c = 1.0 + aa / c
    c = c if abs(c) > 1e-300 else 1e-300
    h *= d * c
    aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
    d = 1.0 + aa * d
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    c = 1.0 + aa / c
    c = c if abs(c) > 1e-300 else 1e-300
    delta = d * c
    h *= delta
    if abs(delta - 1.0) < 3e-12:
      break
  return h
def betai(a, b, x):
  if x <= 0:
    return 0.0
  if x >= 1:
    return 1.0
  lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
  bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
  if x < (a + 1.0) / (a + b + 2.0):
    return bt * betacf(a, b, x) / a
  return 1.0 - bt * betacf(b, a, 1.0 - x) / b
def gammaincc(a, x):
  if x <= 0:
    return 1.0
  if x < a + 1.0:
    s = 1.0 / a
    term = s
    ap = a
    for _ in range(500):
      ap += 1.0
      term *= x / ap
      s += term
      if abs(term) < abs(s) * 1e-15:
        break
    return max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - math.lgamma(a)))
  b = x + 1.0 - a
  c = 1e300
  d = 1.0 / b
  h = d
  for i in range(1, 500):
    an = -i * (i - a)
    b += 2.0
    d = an * d + b
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    c = b + an / c
    c = c if abs(c) > 1e-300 else 1e-300
    delta = d * c
    h *= delta
    if abs(delta - 1.0) < 1e-15:
      break
  return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h
def p_from_t(t, df):
  if df <= 0:
    return None
  return betai(df / 2.0, 0.5, df / (df + t * t))
def p_from_z(z):
  return 2.0 * (1.0 - norm_cdf(abs(z)))
def p_from_chi2(x, df):
  return gammaincc(df / 2.0, x / 2.0)
def p_from_f(f, d1, d2):
  if f <= 0:
    return 1.0
  return betai(d2 / 2.0, d1 / 2.0, d2 / (d2 + d1 * f))
def zval(p):
  lo, hi = -10.0, 10.0
  for _ in range(200):
    mid = (lo + hi) / 2.0
    if norm_cdf(mid) < p:
      lo = mid
    else:
      hi = mid
  return (lo + hi) / 2.0
def fmt(x):
  if x is None:
    return None
  if isinstance(x, int):
    return str(x)
  if abs(x) >= 1000 or (x != 0 and abs(x) < 0.0001):
    return "%.6g" % x
  return ("%.6f" % x).rstrip("0").rstrip(".")
def decimals(raw):
  s = str(raw)
  if "." not in s:
    return 0
  return len(s.split(".")[-1].strip("0")) or len(s.split(".")[-1])
def half_unit(raw):
  d = decimals(raw)
  return 0.5 * (10.0 ** (-d))
def status_delta(delta, tol, rel=None):
  if delta is None:
    return "indeterminate"
  ok = abs(delta) <= tol + 1e-12
  if rel is not None and rel > 0:
    ok = ok and (abs(delta) / rel <= 0.05 if "p" else abs(delta) / rel <= 0.01)
  return "consistent" if ok else "inconsistent"
def rec(check, fact, status, reported=None, recomputed=None, delta=None,
    tolerance="", missing=None, scale="linear", post_hoc=False, detail=""):
  return {"check": check, "fact_id": fact.get("fact_id"),
      "status": status, "reported": reported, "recomputed": recomputed,
      "delta": delta, "tolerance": tolerance, "missing": missing,
      "scale": scale, "post_hoc": post_hoc, "locator": fact.get("locator"),
      "detail": detail}
def r7(fact):
  v = fact.get("values") or {}
  stat, df, p = v.get("stat"), v.get("df"), v.get("p")
  test = (v.get("test") or "T").upper()
  if stat is None or df is None:
    return rec("R7", fact, "indeterminate", p, None, None, "",
                   [k for k, x in (("stat", stat), ("df", df)) if x is None],
                   detail="statistic or df absent")
  if p is None:
    return rec("R7", fact, "indeterminate", None, None, None, "",
                   ["reported p"], detail="no reported p to compare")
  try:
    if test.startswith("T"):
      calc = p_from_t(float(stat), int(df))
    elif test.startswith("Z"):
      calc = p_from_z(float(stat))
    elif test.startswith("F"):
      d2 = v.get("df2")
      calc = p_from_f(float(stat), int(df), int(d2)) if d2 else None
    elif test.startswith("CHI") or test.startswith("X"):
      calc = p_from_chi2(float(stat), int(df))
    else:
      calc = p_from_t(float(stat), int(df))
  except Exception:
    calc = None
  if calc is None:
    return rec("R7", fact, "indeterminate", p, None, None, "", ["df2"])
  delta = abs(float(p) - calc)
  tol = half_unit(fact.get("reported_as") or p)
  st = status_delta(delta, tol, float(p))
  return rec("R7", fact, st, p, round(calc, 8), fmt(delta),
               "±%s (rel 5%%)" % fmt(tol), None, detail="%s=%s df=%s" % (test, stat, df))
def r1(fact):
  v = fact.get("values") or {}
  keys = ["enrolled", "excluded", "lost", "analyzed"]
  missing = [k for k in keys if v.get(k) is None]
  if missing:
    return rec("R1", fact, "indeterminate", v.get("analyzed"), None, None, "", missing,
                   detail="flow segment missing")
  calc = int(v["enrolled"]) - int(v["excluded"]) - int(v["lost"])
  delta = int(v["analyzed"]) - calc
  return rec("R1", fact, "consistent" if delta == 0 else "inconsistent",
               v["analyzed"], calc, str(delta), "0", None,
               detail="enrolled-excluded-lost")
def r2(fact):
  v = fact.get("values") or {}
  k, n = v.get("k"), v.get("n")
  pct = v.get("percent")
  if k is None or n in (None, 0) or pct is None:
    return rec("R2", fact, "indeterminate", pct, None, None, "",
                   [x for x, y in (("k", k), ("n", n), ("percent", pct)) if y is None])
  calc = 100.0 * float(k) / float(n)
  delta = abs(float(pct) - calc)
  tol = half_unit(fact.get("reported_as") or pct)
  return rec("R2", fact, status_delta(delta, tol), pct, round(calc, 6), fmt(delta),
               "±%s" % fmt(tol))
def r3(fact):
  v = fact.get("values") or {}
  rows, total = v.get("rows"), v.get("total")
  if not rows or total is None:
    return rec("R3", fact, "indeterminate", total, None, None, "", ["rows or total"])
  try:
    calc = sum(float(x) for x in rows)
  except Exception:
    return rec("R3", fact, "indeterminate", total, None, None, "", ["numeric rows"])
  delta = float(total) - calc
  return rec("R3", fact, "consistent" if abs(delta) < 1e-9 else "inconsistent",
               total, fmt(calc), fmt(delta), "0", None, detail="row sum")
def r4(fact):
  v = fact.get("values") or {}
  est, lo, hi = v.get("estimate"), v.get("ci_low"), v.get("ci_high")
  if est is None or lo is None or hi is None:
    return rec("R4", fact, "indeterminate", est, None, None, "",
                   [x for x, y in (("estimate", est), ("ci_low", lo), ("ci_high", hi)) if y is None])
  ratio = (v.get("effect") or "").upper() in ("OR", "RR", "HR") or v.get("scale") == "log"
  try:
    if ratio:
      if lo <= 0 or hi <= 0 or est <= 0:
        return rec("R4", fact, "indeterminate", est, None, None, "", ["positive ratio"])
      calc = math.exp((math.log(lo) + math.log(hi)) / 2.0)
    else:
      calc = (float(lo) + float(hi)) / 2.0
  except Exception:
    return rec("R4", fact, "indeterminate", est, None, None, "", ["numeric CI"])
  tol = half_unit(fact.get("reported_as") or est)
  delta = abs(float(est) - calc)
  return rec("R4", fact, status_delta(delta, tol), est, round(calc, 8), fmt(delta),
               "±%s" % fmt(tol), scale="log" if ratio else "linear")
def r5(fact):
  v = fact.get("values") or {}
  lo, hi, n = v.get("ci_low"), v.get("ci_high"), v.get("n")
  if lo is None or hi is None:
    return rec("R5", fact, "indeterminate", None, None, None, "", ["ci_low", "ci_high"])
  se_ci = (float(hi) - float(lo)) / (2.0 * 1.959964)
  reported = v.get("se")
  if reported is None and v.get("sd") is not None and n:
    reported = float(v["sd"]) / math.sqrt(float(n))
  if reported is None:
    return rec("R5", fact, "indeterminate", None, round(se_ci, 8), None, "",
                   ["reported SE or SD+n"], detail="CI yields SE only")
  tol = half_unit(str(reported))
  delta = abs(float(reported) - se_ci)
  return rec("R5", fact, status_delta(delta, tol), reported, round(se_ci, 8),
               fmt(delta), "±%s" % fmt(tol))
def r6(fact):
  v = fact.get("values") or {}
  sd, n, se = v.get("sd"), v.get("n"), v.get("se")
  if sd is None or not n:
    return rec("R6", fact, "indeterminate", se, None, None, "", ["sd", "n"])
  calc = float(sd) / math.sqrt(float(n))
  if se is None:
    return rec("R6", fact, "unspecified", None, round(calc, 8), None, "",
                   ["reported SE / error-bar label"], detail="SE computed; label absent")
  tol = half_unit(str(se))
  delta = abs(float(se) - calc)
  return rec("R6", fact, status_delta(delta, tol), se, round(calc, 8), fmt(delta),
               "±%s" % fmt(tol))
def r8(fact):
  v = fact.get("values") or {}
  reported = v.get("df")
  calc = None
  if v.get("n1") is not None and v.get("n2") is not None:
    calc = int(v["n1"]) + int(v["n2"]) - 2
  elif v.get("paired") and v.get("n"):
    calc = int(v["n"]) - 1
  elif v.get("r") is not None and v.get("c") is not None:
    calc = (int(v["r"]) - 1) * (int(v["c"]) - 1)
  elif v.get("k") is not None and v.get("n"):
    calc = int(v["k"]) - 1
  elif v.get("n") is not None and v.get("predictors") is not None:
    calc = int(v["n"]) - int(v["predictors"]) - 1
  elif v.get("n") is not None:
    calc = int(v["n"]) - 1
  if reported is None or calc is None:
    return rec("R8", fact, "indeterminate", reported, calc, None, "",
                   [x for x, y in (("reported df", reported), ("rule inputs", calc)) if y is None])
  delta = int(reported) - int(calc)
  return rec("R8", fact, "consistent" if delta == 0 else "inconsistent",
               reported, calc, str(delta), "0")
def r9(fact):
  v = fact.get("values") or {}
  p, lo, hi = v.get("p"), v.get("ci_low"), v.get("ci_high")
  alpha = v.get("alpha") or 0.05
  null = v.get("null", 0)
  if p is None or lo is None or hi is None:
    return rec("R9", fact, "indeterminate", p, None, None, "",
                   [x for x, y in (("p", p), ("ci", lo), ("ci", hi)) if y is None])
  ci_sig = not (float(lo) <= float(null) <= float(hi))
  p_sig = float(p) < float(alpha)
  return rec("R9", fact, "consistent" if ci_sig == p_sig else "inconsistent",
               "p=%s CI=[%s,%s]" % (p, lo, hi), "same direction" if ci_sig == p_sig else "conflict",
               "0", "0", detail="alpha=%s null=%s" % (alpha, null))
def r10(fact):
  v = fact.get("values") or {}
  a, b, c, d = v.get("a"), v.get("b"), v.get("c"), v.get("d")
  if None in (a, b, c, d):
    return rec("R10", fact, "indeterminate", None, None, None, "", ["a", "b", "c", "d"])
  a, b, c, d = float(a), float(b), float(c), float(d)
  orv = (a * d) / (b * c) if b * c else None
  rrv = (a / (a + b)) / (c / (c + d)) if c + d and a + b else None
  n = a + b + c + d
  chi = n * (a * d - b * c) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d)) if (a + b) * (c + d) * (a + c) * (b + d) else None
  expected_min = min((a + b) * (a + c), (a + b) * (b + d), (c + d) * (a + c), (c + d) * (b + d)) / n if n else 0
  return rec("R10", fact, "consistent", v.get("estimate"), round(orv, 6), None, "",
               None, detail="OR=%s RR=%s chi2=%.3f FisherSuggested=%s"
               % (fmt(orv), fmt(rrv), chi or 0, expected_min < 5))
def r11(fact):
  v = fact.get("values") or {}
  k, n, prop = v.get("k"), v.get("n"), v.get("proportion")
  if k is None or not n or prop is None:
    return rec("R11", fact, "indeterminate", prop, None, None, "",
                   [x for x, y in (("k", k), ("n", n), ("proportion", prop)) if y is None])
  calc = float(k) / float(n)
  tol = half_unit(str(prop))
  delta = abs(float(prop) - calc)
  return rec("R11", fact, status_delta(delta, tol), prop, round(calc, 8), fmt(delta),
               "±%s" % fmt(tol))
def r12(fact):
  v = fact.get("values") or {}
  alpha = float(v.get("alpha") or 0.05)
  power = v.get("power")
  reported = v.get("n")
  if power is None:
    return rec("R12", fact, "indeterminate", reported, None, None, "", ["power"])
  if v.get("p1") is not None and v.get("p2") is not None:
    p1, p2 = float(v["p1"]), float(v["p2"])
    za, zb = zval(1 - alpha / 2), zval(float(power))
    pbar = (p1 + p2) / 2
    num = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    calc = num / ((p1 - p2) ** 2)
    missing = ["n"]
  elif v.get("sigma") is not None and v.get("delta") not in (None, 0):
    za, zb = zval(1 - alpha / 2), zval(float(power))
    calc = 2 * (za + zb) ** 2 * float(v["sigma"]) ** 2 / float(v["delta"]) ** 2
    missing = ["n"]
  else:
    return rec("R12", fact, "indeterminate", reported, None, None, "",
                   [x for x, y in (("sigma", v.get("sigma")), ("delta", v.get("delta"))) if y is None],
                   detail="effect size or sigma absent")
  if reported is None:
    return rec("R12", fact, "indeterminate", None, round(calc, 2), None, "",
                   ["reported n"], detail="computed per-group n=%s" % fmt(calc))
  delta = abs(float(reported) - calc) / calc if calc else None
  return rec("R12", fact, "consistent" if delta is not None and delta <= 0.10 else "inconsistent",
               reported, round(calc, 2), fmt(delta), "±10%", missing)
def r13(fact):
  v = fact.get("values") or {}
  effect, n = v.get("effect"), v.get("n")
  alpha = float(v.get("alpha") or 0.05)
  if effect is None or not n:
    return rec("R13", fact, "indeterminate", None, None, None, "", ["effect", "n"],
                   post_hoc=True)
  try:
    ncp = abs(float(effect)) * math.sqrt(float(n)) / 2.0
    pw = 1 - norm_cdf(zval(1 - alpha / 2) - ncp)
  except Exception:
    return rec("R13", fact, "indeterminate", None, None, None, "", ["effect"], post_hoc=True)
  return rec("R13", fact, "computed", None, round(pw, 4), None, "", None, post_hoc=True,
               detail="post-hoc descriptive only")
def r14(fact):
  raw = str(fact.get("reported_as") or "")
  v = fact.get("values") or {}
  issues = []
  if v.get("p") == 0 or re.search(r"p\s*[=<>]\s*0?\.0+\b", raw, re.I):
    issues.append("p_reported_as_zero")
  if re.search(r"p\s*=\s*0\.0+\d", raw) and v.get("p") is not None and len(raw.split(".")[-1]) > 4:
    issues.append("p_over_precision")
  return rec("R14", fact, "inconsistent" if issues else "consistent",
               raw, None, None, "0", None, detail=";".join(issues) or "format ok")
def primary_check(fact):
  k = fact.get("kind")
  v = fact.get("values") or {}
  if fact.get("checks"):
    return fact["checks"]
  if k in ("p_value", "test_stat", "chi2"):
    return ["R7"] + (["R9"] if v.get("ci_low") is not None else []) + (["R14"] if k == "p_value" else [])
  if k == "ci":
    return ["R4"] + (["R9"] if v.get("p") is not None else [])
  if k in ("percent", "proportion"):
    return ["R2" if v.get("percent") is not None else "R11"]
  if k == "n":
    if v.get("enrolled") is not None:
      return ["R1"]
    if v.get("sigma") is not None or v.get("p1") is not None:
      return ["R12"]
    return ["R1"]
  if k == "table_cell":
    return ["R3"]
  if k == "effect":
    return ["R10"] if v.get("a") is not None else ["R4"]
  if k == "mean_sd":
    return ["R6"]
  if k == "df":
    return ["R8"]
  if k == "correlation":
    return ["R7"]
  return ["R14"]
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--work", default="/app/work")
  args = ap.parse_args()
  work = Path(args.work)
  inventory = load_json(work / "input_inventory.json", {}) or {}
  data = load_json(work / "stat_facts.json", {}) or {}
  facts = data.get("facts") or []
  checks, unverified = [], []
  for fact in facts:
    loc = fact.get("locator")
    ok, why = in_locator(fact.get("quote") or "", loc, work, inventory)
    if not ok:
      unverified.append({"fact_id": fact.get("fact_id"), "locator": loc,
                               "reason": why})
      continue
    for cid in primary_check(fact):
      fn = {"R1": r1, "R2": r2, "R3": r3, "R4": r4, "R5": r5,
                  "R6": r6, "R7": r7, "R8": r8, "R9": r9, "R10": r10,
                  "R11": r11, "R12": r12, "R13": r13, "R14": r14}.get(cid)
      if fn:
        checks.append(fn(fact))
  checks.sort(key=lambda c: (str(c.get("fact_id")), c.get("check")))
  summary = {}
  for c in checks:
    summary[c["status"]] = summary.get(c["status"], 0) + 1
  out = {"case_id": data.get("case_id") or inventory.get("case_id"),
           "facts_total": len(facts), "quote_unverified": unverified,
           "checks": checks, "summary": summary}
  (work / "recompute.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
  print("recompute: facts=%d checked=%d unverified=%d %s"
          % (len(facts), len(checks), len(unverified), summary))
  if unverified:
    print("quote_unverified: " + ", ".join(str(x["fact_id"]) for x in unverified))
  print("NEXT ACTION: write absence_claims.json for unreported elements, then run "
          "python3 %s/verify_absence.py --work %s" % (Path(__file__).resolve().parent, work))
  return 0
if __name__ == "__main__":
  sys.exit(main())
