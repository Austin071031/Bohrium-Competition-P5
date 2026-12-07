# -*- coding: utf-8 -*-
"""Statistical enhancements on top of the standard-library pipeline.

The falsifiable behaviours the probe version (v1.0.0) did not land, each with a
deterministic counterpart on the three fixed case shapes:

1. ``integer_group_candidates`` -- recognise a low-cardinality integer-coded
   column (e.g. Wine ``class`` = 1/2/3) as a group factor, not a measure.
2. ``shapiro_normality`` / ``levene_homogeneity`` -- state the distribution and
   variance assumptions before choosing a test.
3. ``post_hoc_pairs`` -- pairwise Welch with Holm correction for >2 groups.
3b. ``mannwhitney_u`` / ``kruskal_wallis`` / ``rank_biserial`` /
   ``epsilon_squared_from_kruskal`` / ``post_hoc_mannwhitney`` -- when every
   group's normality screen rejects, the rank test becomes primary and the
   parametric result is retained beside it.
4. ``regression_analysis`` -- linear regression (per predictor + a multiple
   model) when the task asks to predict an outcome.
5. ``build_conclusion`` -- a machine-checkable conclusion bound to the primary
   test, effect size and confidence interval.

numpy/scipy are used when importable and a standard-library approximation is
reported otherwise; nothing here writes files or prints.
"""
from __future__ import annotations

import math
import re
import statistics

try:  # optional: vectorised least squares
    import numpy as _np  # type: ignore
    HAVE_NP = True
except Exception:  # pragma: no cover - environment dependent
    _np = None
    HAVE_NP = False

try:  # optional: exact distribution tests
    from scipy import stats as _scs  # type: ignore
    HAVE_SCIPY = True
except Exception:  # pragma: no cover - environment dependent
    _scs = None
    HAVE_SCIPY = False

ALPHA = 0.05


def _fnum(v, nd=6):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return round(f, nd)


def _clean(values):
    """Finite floats only."""
    out = []
    for v in values:
        if isinstance(v, bool):
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f):
            out.append(f)
    return out


def _t_pvalue(t_stat, df):
    if HAVE_SCIPY:
        return float(_scs.t.sf(abs(t_stat), df)) * 2.0, "scipy.stats.t.sf"
    return math.erfc(abs(t_stat) / math.sqrt(2.0)), "normal approximation (scipy unavailable)"


def _f_pvalue(f_stat, df1, df2):
    if HAVE_SCIPY:
        return float(_scs.f.sf(f_stat, df1, df2)), "scipy.stats.f.sf"
    z = (f_stat - 1.0) / max(1e-9, math.sqrt(2.0 / max(1, df2)))
    return 0.5 * math.erfc(z / math.sqrt(2.0)), "normal approximation (scipy unavailable)"


# --------------------------------------------------------------------------- #
# 1. integer-coded group factor detection
# --------------------------------------------------------------------------- #
GROUP_NAME_HINTS = {"class", "cls", "label", "group", "grp", "type", "species",
                    "variety", "grade", "level", "category", "cluster", "cultivar",
                    "target_label", "class_id", "group_id", "stratum", "arm"}


def integer_group_candidates(columns, rows, task_text=None, declared=None):
    """Return numeric columns that behave like integer-coded group factors.

    A candidate must have between 2 and 30 distinct values, every non-empty
    value an integer, and either (a) be the declared group field, (b) carry a
    group/label/class name hint, (c) be named in the task text, or (d) be the
    lowest-cardinality column overall. The basis is recorded so the choice can
    be audited.
    """
    task_norm = (task_text or "").lower()
    cands = []
    for c in columns:
        vals = []
        int_ok = True
        for r in rows:
            v = r.get(c)
            if v is None or str(v).strip() == "":
                continue
            try:
                f = float(v)
            except (TypeError, ValueError):
                int_ok = False
                break
            if not math.isfinite(f) or f != int(f):
                int_ok = False
                break
            vals.append(int(f))
        if not int_ok or not vals:
            continue
        uniq = sorted(set(vals))
        nlv = len(uniq)
        if nlv < 2 or nlv > 30:
            continue
        cn = c.lower().replace("_", " ").replace("-", " ")
        tokens = set(re.split(r"[^a-z0-9]+", cn))
        has_hint = bool(tokens & GROUP_NAME_HINTS)
        contiguous = (uniq == list(range(uniq[0], uniq[-1] + 1))) and uniq[0] in (0, 1)
        if not (has_hint or contiguous):
            # a measurement coded as integers (e.g. age in days {1,3,7,14,…}) is
            # not a group encoding; keep it as a numeric predictor
            continue
        basis = None
        if declared and norm(c) == norm(declared):
            basis = "declared group field"
        elif has_hint:
            basis = "name hint (class/label/group/…) with integer codes"
        elif task_text and (c.lower() in task_norm or cn in task_norm):
            basis = "named in task.md and integer-coded"
        else:
            basis = "contiguous small-integer codes (0..k or 1..k)"
        cands.append((c, nlv, basis))
    if not cands:
        return []
    # lowest cardinality first, then the ones with a stated basis
    ordered = sorted(cands, key=lambda t: (t[1], 0 if t[2].startswith(("declared", "name hint", "named")) else 1))
    return ordered


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


# --------------------------------------------------------------------------- #
# 2. distribution assumptions
# --------------------------------------------------------------------------- #
def shapiro_normality(values):
    clean = _clean(values)
    n = len(clean)
    if n < 3:
        return {"method": "shapiro-wilk", "statistic": None, "p_value": None,
                "normal": None, "note": f"n={n}; normality test needs n>=3"}
    if n > 5000:
        clean = clean[:5000]
        note = "n>5000; Shapiro-Wilk run on the first 5000 rows"
    else:
        note = None
    if len(set(clean)) == 1:
        return {"method": "shapiro-wilk", "statistic": None, "p_value": None,
                "normal": None, "note": "zero variance; normality undefined"}
    if HAVE_SCIPY:
        try:
            w, p = _scs.shapiro(clean)
            return {"method": "shapiro-wilk", "statistic": _fnum(w),
                    "p_value": _fnum(p), "normal": bool(p > ALPHA), "note": note}
        except Exception as exc:  # pragma: no cover
            return {"method": "shapiro-wilk", "statistic": None, "p_value": None,
                    "normal": None, "note": f"shapiro failed: {exc}"}
    # stdlib fallback: skew/kurtosis screen, reported as such, never over-claimed
    m = statistics.fmean(clean)
    sd = statistics.stdev(clean) if n > 1 else 0.0
    if sd == 0:
        return {"method": "skew-kurtosis screen", "statistic": None, "p_value": None,
                "normal": None, "note": "zero variance; normality undefined"}
    skew = sum((x - m) ** 3 for x in clean) / n / sd ** 3
    kurt = sum((x - m) ** 4 for x in clean) / n / sd ** 4
    normal = None if abs(skew) > 2 or abs(kurt - 3) > 7 else None
    return {"method": "skew-kurtosis screen (scipy unavailable)", "statistic": _fnum(skew),
            "p_value": None, "normal": normal,
            "note": "normality not definitively tested without scipy; skew/kurtosis "
                    f"={_fnum(skew)}/{_fnum(kurt)} recorded"}


def levene_homogeneity(series):
    names = list(series)
    groups = [_clean(series[n]) for n in names]
    groups = [g for g in groups if len(g) >= 2]
    if len(groups) < 2:
        return {"method": "levene", "statistic": None, "p_value": None,
                "homogeneous": None, "note": "fewer than two groups with n>=2"}
    if HAVE_SCIPY:
        try:
            w, p = _scs.levene(*groups)
            return {"method": "levene", "statistic": _fnum(w), "p_value": _fnum(p),
                    "homogeneous": bool(p > ALPHA), "note": None}
        except Exception as exc:  # pragma: no cover
            return {"method": "levene", "statistic": None, "p_value": None,
                    "homogeneous": None, "note": f"levene failed: {exc}"}
    # stdlib Brown-Forsythe-like screen on |x - median|
    zg = {n: [abs(x - statistics.median(g)) for x in g] for n, g in zip(names, groups)}
    ms = {n: statistics.fmean(zg[n]) for n in zg}
    grand = statistics.fmean(list(ms.values()))
    ss_b = sum(len(zg[n]) * (ms[n] - grand) ** 2 for n in zg)
    ss_w = sum((x - ms[n]) ** 2 for n in zg for x in zg[n])
    df1, df2 = len(zg) - 1, sum(len(zg[n]) for n in zg) - len(zg)
    if ss_w <= 0 or df1 <= 0 or df2 <= 0:
        return {"method": "brown-forsythe screen", "statistic": None, "p_value": None,
                "homogeneous": None, "note": "within-group spread is zero"}
    f_stat = (ss_b / df1) / (ss_w / df2)
    p, method = _f_pvalue(f_stat, df1, df2)
    return {"method": "brown-forsythe screen (scipy unavailable)", "statistic": _fnum(f_stat),
            "p_value": _fnum(p), "homogeneous": bool(p > ALPHA), "note": method}


# --------------------------------------------------------------------------- #
# 3. post-hoc pairwise comparison with multiple-comparison correction
# --------------------------------------------------------------------------- #
def holm_correct(pvalues):
    items = [(i, p) for i, p in enumerate(pvalues) if p is not None]
    if not items:
        return [None] * len(pvalues)
    order = sorted(items, key=lambda t: t[1])
    m = len(order)
    corrected = {}
    prev = None
    for rank, (idx, p) in enumerate(order, start=1):
        adj = p * (m - rank + 1)
        if prev is not None:
            adj = max(adj, prev)
        corrected[idx] = min(1.0, adj)
        prev = corrected[idx]
    return [corrected.get(i) for i in range(len(pvalues))]


def post_hoc_pairs(series):
    """Welch t-test on every pair with Holm-Bonferroni correction."""
    names = [n for n in series if len(_clean(series[n])) >= 2]
    if len(names) < 2:
        return []
    pairs, raw_p = [], []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = _clean(series[names[i]]), _clean(series[names[j]])
            na, nb = len(a), len(b)
            va = statistics.variance(a) if na > 1 else 0.0
            vb = statistics.variance(b) if nb > 1 else 0.0
            se2 = va / na + vb / nb
            if se2 <= 0:
                pairs.append({"pair": [names[i], names[j]],
                              "difference_of_means": _fnum(statistics.fmean(a) - statistics.fmean(b)),
                              "t": None, "df": None, "p_raw": None, "p_holm": None,
                              "note": "zero within-group variance"})
                raw_p.append(None)
                continue
            t_stat = (statistics.fmean(a) - statistics.fmean(b)) / math.sqrt(se2)
            df = se2 ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
            p, _ = _t_pvalue(t_stat, df)
            pairs.append({"pair": [names[i], names[j]],
                          "difference_of_means": _fnum(statistics.fmean(a) - statistics.fmean(b)),
                          "t": _fnum(t_stat), "df": _fnum(df, 4), "p_raw": _fnum(p),
                          "p_holm": None, "note": None})
            raw_p.append(p)
    holm_p = holm_correct(raw_p)
    for e, hp in zip(pairs, holm_p):
        e["p_holm"] = _fnum(hp)
    return pairs


# --------------------------------------------------------------------------- #
# 3b. rank tests, used when the normality screen rejects for every group
# --------------------------------------------------------------------------- #
def _mwu_pvalue(u_stat, n1, n2):
    """Two-sided p for the Mann-Whitney U statistic."""
    if HAVE_SCIPY:
        try:
            return float(_scs.norm.sf(abs(_z_from_u(u_stat, n1, n2))) * 2.0), \
                "scipy.stats.norm.sf"
        except Exception:  # pragma: no cover
            pass
    return float(math.erfc(abs(_z_from_u(u_stat, n1, n2)) / math.sqrt(2.0))), \
        "normal approximation (scipy unavailable)"


def _z_from_u(u_stat, n1, n2):
    mu = n1 * n2 / 2.0
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12.0)
    if sd <= 0:
        return 0.0
    # continuity correction of 0.5 towards the mean
    diff = u_stat - mu
    corr = math.copysign(0.5, diff) if diff else 0.0
    return (diff - corr) / sd


def _rank_avg(values):
    """Average ranks (1-based) with ties averaged; returns list aligned to input."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def mannwhitney_u(a, b):
    """Mann-Whitney U for group ``a`` vs group ``b`` plus the rank-biserial r."""
    x, y = _clean(a), _clean(b)
    n1, n2 = len(x), len(y)
    if n1 < 1 or n2 < 1:
        return {"method": "mann-whitney-u", "U": None, "p_value": None,
                "rank_biserial_r": None, "n": [n1, n2],
                "note": "each group needs at least one value"}
    if HAVE_SCIPY:
        try:
            res = _scs.mannwhitneyu(x, y, alternative="two-sided")
            u_stat = float(res.statistic)
            p = float(res.pvalue)
            method = "scipy.stats.mannwhitneyu"
        except Exception as exc:  # pragma: no cover
            return {"method": "mann-whitney-u", "U": None, "p_value": None,
                    "rank_biserial_r": None, "n": [n1, n2],
                    "note": f"mannwhitneyu failed: {exc}"}
    else:
        ranks = _rank_avg(x + y)
        r1 = sum(ranks[:n1])
        u_stat = r1 - n1 * (n1 + 1) / 2.0
        p, method = _mwu_pvalue(u_stat, n1, n2)
    r_rb = 2.0 * u_stat / (n1 * n2) - 1.0 if n1 * n2 else None
    return {"method": "mann-whitney-u", "U": _fnum(u_stat), "p_value": _fnum(p),
            "p_method": method, "rank_biserial_r": _fnum(r_rb),
            "n": [n1, n2], "note": None}


def kruskal_wallis(series):
    """Kruskal-Wallis H across >=2 groups, with epsilon-squared effect size."""
    names = [n for n in series if _clean(series[n])]
    groups = [_clean(series[n]) for n in names]
    sizes = [len(g) for g in groups]
    n_total = sum(sizes)
    if len(groups) < 2 or n_total < 3:
        return {"method": "kruskal-wallis", "H": None, "p_value": None,
                "df": None, "epsilon_squared": None, "note": "needs >=2 groups and n>=3"}
    if HAVE_SCIPY:
        try:
            h, p = _scs.kruskal(*groups)
            h, p = float(h), float(p)
            method = "scipy.stats.kruskal"
        except Exception as exc:  # pragma: no cover
            return {"method": "kruskal-wallis", "H": None, "p_value": None,
                    "df": None, "epsilon_squared": None,
                    "note": f"kruskal failed: {exc}"}
    else:
        allv = [v for g in groups for v in g]
        ranks = _rank_avg(allv)
        pos = 0
        rank_sums = []
        for g in groups:
            rank_sums.append(sum(ranks[pos:pos + len(g)]))
            pos += len(g)
        h = 12.0 / (n_total * (n_total + 1)) * sum(
            rs * rs / len(g) for rs, g in zip(rank_sums, groups)) - 3 * (n_total + 1)
        p, method = _f_pvalue(h, len(groups) - 1, n_total - len(groups))
    eps = h * (n_total + 1) / (n_total * n_total - 1) if n_total > 1 else None
    return {"method": "kruskal-wallis", "H": _fnum(h), "p_value": _fnum(p),
            "p_method": method, "df": len(groups) - 1,
            "epsilon_squared": _fnum(eps), "n_total": n_total, "note": None}


def post_hoc_mannwhitney(series):
    """Pairwise Mann-Whitney U with Holm-Bonferroni correction (non-parametric)."""
    names = [n for n in series if len(_clean(series[n])) >= 2]
    if len(names) < 2:
        return []
    pairs, raw_p = [], []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = _clean(series[names[i]]), _clean(series[names[j]])
            mw = mannwhitney_u(a, b)
            pairs.append({"pair": [names[i], names[j]],
                          "U": mw.get("U"),
                          "difference_of_medians": _fnum(statistics.median(a) - statistics.median(b)),
                          "rank_biserial_r": mw.get("rank_biserial_r"),
                          "p_raw": mw.get("p_value"), "p_holm": None,
                          "note": mw.get("note")})
            raw_p.append(mw.get("p_value"))
    for e, hp in zip(pairs, holm_correct(raw_p)):
        e["p_holm"] = _fnum(hp)
    return pairs


def normality_rejected_all(norm_check, ns) -> bool:
    """True only when every group's screen explicitly returned normal == False.

    A missing verdict (``None`` -- no scipy, n<3, or zero variance) never counts
    as a rejection, so the rank test is never chosen on absent evidence.
    """
    if not norm_check:
        return False
    verdicts = [v.get("normal") for v in norm_check.values() if isinstance(v, dict)]
    if not verdicts or len(verdicts) != len(norm_check):
        return False
    if any(v is not False for v in verdicts):
        return False
    return bool(ns) and min(ns) >= 3


# --------------------------------------------------------------------------- #
# 4. regression
# --------------------------------------------------------------------------- #
def regression_analysis(rows, y_col, predictors):
    """Simple linear regression of y on every predictor + a multiple model."""
    y = []
    xs = {p: [] for p in predictors}
    for r in rows:
        yv = r.get(y_col)
        try:
            yf = float(yv)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(yf):
            continue
        y.append(yf)
        for p in predictors:
            try:
                xf = float(r.get(p))
            except (TypeError, ValueError):
                xf = float("nan")
            xs[p].append(xf)
    n = len(y)
    if n < 3:
        return {"y": y_col, "predictors": predictors, "n": n,
                "note": "regression needs n>=3 finite paired values", "simple": []}

    def _linreg(x, yy):
        n_ = len(x)
        mx, my = statistics.fmean(x), statistics.fmean(yy)
        sxx = sum((v - mx) ** 2 for v in x)
        sxy = sum((v - mx) * (w - my) for v, w in zip(x, yy))
        syy = sum((w - my) ** 2 for w in yy)
        if sxx <= 0:
            return {"slope": None, "intercept": None, "r_squared": None,
                    "p_value": None, "note": "predictor has zero variance"}
        slope = sxy / sxx
        intercept = my - slope * mx
        ss_res = sum((w - (slope * v + intercept)) ** 2 for v, w in zip(x, yy))
        r_sq = (1 - ss_res / syy) if syy > 0 else None
        se2 = (ss_res / (n_ - 2)) / sxx if n_ > 2 and sxx > 0 else None
        t_stat = slope / math.sqrt(se2) if se2 and se2 > 0 else None
        p, method = _t_pvalue(t_stat, n_ - 2) if t_stat is not None else (None, None)
        tcrit = 1.96 if n_ > 120 else (2.228 if n_ - 2 > 9 else None)
        ci = None
        if tcrit and se2 and se2 > 0:
            ci = {"low": _fnum(slope - tcrit * math.sqrt(se2)),
                  "high": _fnum(slope + tcrit * math.sqrt(se2))}
        return {"slope": _fnum(slope), "intercept": _fnum(intercept),
                "slope_se": _fnum(math.sqrt(se2)) if se2 and se2 > 0 else None,
                "r_squared": _fnum(r_sq), "p_value": _fnum(p), "p_method": method,
                "slope_ci95": ci, "n": n_, "note": None}

    simple = []
    for p in predictors:
        raw_x = xs[p]
        x, yy = [], []
        for xv, yv in zip(raw_x, y):
            if math.isfinite(xv):
                x.append(xv)
                yy.append(yv)
        if len(x) < 3:
            simple.append({"predictor": p, "n": len(x),
                           "note": "fewer than 3 finite paired values"})
            continue
        e = _linreg(x, yy)
        e["predictor"] = p
        simple.append(e)

    multiple = None
    if HAVE_NP and n >= 3 and len(predictors) >= 2:
        X = []
        for p in predictors:
            col = [v for v in xs[p]]
            if len(col) != n or not all(math.isfinite(v) for v in col):
                break
            X.append(col)
        if len(X) == len(predictors):
            A = _np.column_stack([_np.ones(n)] + X)
            b = _np.asarray(y, dtype=float)
            try:
                coef, *_ = _np.linalg.lstsq(A, b, rcond=None)
                pred = A @ coef
                ss_res = float(_np.sum((b - pred) ** 2))
                ss_tot = float(_np.sum((b - b.mean()) ** 2))
                r_sq = (1 - ss_res / ss_tot) if ss_tot > 0 else None
                multiple = {"model": "ordinary least squares (numpy lstsq)",
                            "intercept": _fnum(coef[0]),
                            "coefficients": {p: _fnum(c) for p, c in zip(predictors, coef[1:])},
                            "r_squared": _fnum(r_sq), "n": n, "note": None}
            except Exception as exc:  # pragma: no cover
                multiple = {"model": "ordinary least squares", "note": f"lstsq failed: {exc}"}
        else:
            multiple = {"model": "ordinary least squares",
                        "note": "a predictor column had missing values; multiple model skipped"}
    return {"y": y_col, "predictors": predictors, "n": n,
            "simple": simple, "multiple": multiple, "note": None}


# --------------------------------------------------------------------------- #
# 5. structured conclusion
# --------------------------------------------------------------------------- #
def _effect_label(name, value):
    if value is None:
        return None
    v = float(value)
    if name in ("cohens_d", "hedges_g", "d"):
        return "small" if abs(v) < 0.5 else "medium" if abs(v) < 0.8 else "large"
    if name in ("eta_squared", "omega_squared"):
        return "small" if v < 0.01 else "medium" if v < 0.06 else "large"
    if name in ("r", "r_squared"):
        return "small" if abs(v) < 0.09 else "medium" if abs(v) < 0.25 else "large"
    if name in ("rank_biserial_r", "epsilon_squared"):
        return "small" if abs(v) < 0.3 else "medium" if abs(v) < 0.5 else "large"
    return None


def build_conclusion(primary, kind):
    """Bind the primary test, effect size and CI to one machine-checkable dict.

    ``primary`` is the richest comparison/regression entry the pipeline
    produced; ``kind`` is 'group' or 'regression'. Returns None when there is
    nothing to conclude from.
    """
    if not primary:
        return None
    if kind == "regression":
        best = None
        for e in (primary.get("simple") or []):
            if e.get("r_squared") is not None and (
                    best is None or abs(e["r_squared"]) > abs(best["r_squared"])):
                best = e
        if best is None:
            return None
        rsq = best.get("r_squared")
        verdict = "no_relationship" if (rsq is None or rsq < 0.01) else "relationship"
        return {
            "verdict": verdict,
            "primary_test": "simple linear regression",
            "target": primary.get("y"),
            "strongest_predictor": best.get("predictor"),
            "effect_size": {"name": "r_squared", "value": rsq,
                            "label": _effect_label("r_squared", rsq)},
            "slope": best.get("slope"), "intercept": best.get("intercept"),
            "p_value": best.get("p_value"),
            "slope_ci95": best.get("slope_ci95"),
            "caveats": [n for n in (best.get("note"), primary.get("note")) if n] or None,
            "needs_human_review": (rsq is not None and rsq < 0.09),
        }
    # group comparison
    p = primary.get("p_value")
    anova = primary.get("anova") or {}
    effect = primary.get("effect_size") or {}
    es_name = effect.get("name")
    es_value = effect.get("value")
    if es_name is None:
        if anova.get("eta_squared") is not None:
            es_name, es_value = "eta_squared", anova["eta_squared"]
        elif primary.get("welch_t", {}).get("cohen_d") is not None:
            es_name, es_value = "cohens_d", primary["welch_t"]["cohen_d"]
    if p is None:
        p = anova.get("p")
    significant = bool(p < ALPHA) if p is not None else None
    verdict = ("significant_difference" if significant else "no_significant_difference"
               if significant is not None else "not_testable")
    return {
        "verdict": verdict,
        "primary_test": primary.get("test"),
        "group_field": primary.get("group_field"),
        "variable": primary.get("variable"),
        "p_value": _fnum(p),
        "effect_size": {"name": es_name, "value": es_value,
                        "label": _effect_label(es_name, es_value)},
        "ci95": None,
        "practical_significance": _effect_label(es_name, es_value),
        "caveats": ([primary.get("reason")] if primary.get("reason") else []) or None,
        "needs_human_review": significant is None,
    }
