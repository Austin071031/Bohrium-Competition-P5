# -*- coding: utf-8 -*-
"""Statistical engine for the statistical-analysis-interpretation skill.

Pure, dependency-light statistical functions built only on numpy + scipy.stats.
Every function returns a plain dict (JSON-serialisable) plus an explicit
"note" field when a result cannot be computed honestly (small n, zero
variance, all-NaN, unsuitable data). Nothing here prints or writes files.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

ALPHA = 0.05


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def _clean(values):
    """Return a float ndarray without NaN/inf, or None when nothing remains."""
    if values is None:
        return None
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    return arr if arr.size else None


def _pvalue(x):
    return None if x is None or not math.isfinite(float(x)) else float(x)


def _pairwise(x, y):
    """Pairwise-complete cleanup of two same-length numeric arrays.

    Returns (x, y, n_dropped) after removing rows where EITHER value is
    non-finite, keeping x and y aligned on the same rows. Two independent
    ``_clean`` calls would silently shift rows when one column has a missing
    value the other does not.
    """
    x = np.asarray(x, dtype=float).ravel()
    y = np.asarray(y, dtype=float).ravel()
    n = min(x.size, y.size)
    x, y = x[:n], y[:n]
    mask = np.isfinite(x) & np.isfinite(y)
    return x[mask], y[mask], int((~mask).sum())


def _round(x, nd=6):
    return None if x is None else round(float(x), nd)


def mean_ci(x, alpha=ALPHA):
    """Two-sided CI for a mean using the t distribution."""
    x = _clean(x)
    if x is None or x.size < 2:
        return {"low": None, "high": None, "note": "n<2 or no finite values"}
    n = x.size
    m = float(np.mean(x))
    sd = float(np.std(x, ddof=1))
    se = sd / math.sqrt(n) if sd > 0 and n > 1 else float("nan")
    if not math.isfinite(se):
        return {"low": m, "high": m, "note": "zero variance; CI collapses to the mean"}
    t = stats.t.ppf(1 - alpha / 2, df=n - 1)
    return {"low": round(m - t * se, 6), "high": round(m + t * se, 6), "note": None}


def describe(x, alpha=ALPHA):
    """Descriptive statistics for one numeric series."""
    raw = np.asarray(x, dtype=float)
    finite = raw[np.isfinite(raw)]
    n_total = int(raw.size)
    n_missing = int((~np.isfinite(raw)).sum())
    out = {
        "n_total": n_total,
        "n_missing": n_missing,
        "n_valid": int(finite.size),
    }
    if finite.size == 0:
        out.update({"mean": None, "std": None, "median": None, "q1": None,
                    "q3": None, "min": None, "max": None, "skew": None,
                    "kurtosis": None, "ci95_mean": None, "note": "no finite values"})
        return out
    q1, med, q3 = np.percentile(finite, [25, 50, 75])
    skew = kurt = None
    if finite.size >= 3:
        try:
            skew = float(stats.skew(finite))
        except Exception:
            skew = None
        try:
            kurt = float(stats.kurtosis(finite))
        except Exception:
            kurt = None
    out.update({
        "mean": _round(np.mean(finite)),
        "std": _round(np.std(finite, ddof=1)) if finite.size > 1 else 0.0,
        "median": _round(med),
        "q1": _round(q1), "q3": _round(q3),
        "min": _round(np.min(finite)), "max": _round(np.max(finite)),
        "skew": _round(skew), "kurtosis": _round(kurt),
        "ci95_mean": mean_ci(finite, alpha),
        "note": None,
    })
    return out


def normality(x):
    """Shapiro-Wilk normality test with honest small-n handling."""
    x = _clean(x)
    if x is None or x.size < 3:
        return {"method": "shapiro-wilk", "statistic": None, "p_value": None,
                "normal": None,
                "note": f"n={0 if x is None else x.size}; normality test needs n>=3"}
    if x.size > 5000:
        x = np.random.default_rng(0).choice(x, size=5000, replace=False)
        note = "n>5000; Shapiro-Wilk run on a seeded random subsample of 5000"
    else:
        note = None
    try:
        w, p = stats.shapiro(x)
        return {"method": "shapiro-wilk", "statistic": _round(w), "p_value": _round(p),
                "normal": bool(p > ALPHA), "note": note}
    except Exception as exc:  # noqa: BLE001
        return {"method": "shapiro-wilk", "statistic": None, "p_value": None,
                "normal": None, "note": f"shapiro failed: {exc}"}


def homogeneity(groups, names):
    """Levene variance-homogeneity test across groups."""
    clean_groups = []
    clean_names = []
    for g, nm in zip(groups, names):
        c = _clean(g)
        if c is not None and c.size >= 2:
            clean_groups.append(c)
            clean_names.append(nm)
    if len(clean_groups) < 2:
        return {"method": "levene", "statistic": None, "p_value": None,
                "homogeneous": None,
                "note": "fewer than two groups with n>=2; homogeneity not testable"}
    try:
        stat, p = stats.levene(*clean_groups)
        return {"method": "levene", "statistic": _round(stat), "p_value": _round(p),
                "homogeneous": bool(p > ALPHA), "note": None}
    except Exception as exc:  # noqa: BLE001
        return {"method": "levene", "statistic": None, "p_value": None,
                "homogeneous": None, "note": f"levene failed: {exc}"}


# --------------------------------------------------------------------------- #
# effect sizes
# --------------------------------------------------------------------------- #
def cohens_d(a, b):
    """Cohen's d (independent samples), Hedges' g and d's 95% CI."""
    a, b = _clean(a), _clean(b)
    if a is None or b is None or a.size < 2 or b.size < 2:
        return {"d": None, "hedges_g": None, "ci95": None,
                "note": "each group needs n>=2 finite values"}
    n1, n2 = a.size, b.size
    m1, m2 = float(np.mean(a)), float(np.mean(b))
    s1, s2 = float(np.std(a, ddof=1)), float(np.std(b, ddof=1))
    sp = math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2))
    if not math.isfinite(sp) or sp == 0:
        return {"d": None, "hedges_g": None, "ci95": None,
                "note": "pooled SD is zero or undefined; effect size not computable"}
    d = (m1 - m2) / sp
    hedges_g = d * (1 - 3 / (4 * (n1 + n2) - 9))
    se = math.sqrt((n1 + n2) / (n1 * n2) + d ** 2 / (2 * (n1 + n2)))
    ci = {"low": _round(d - 1.96 * se), "high": _round(d + 1.96 * se)}
    return {"d": _round(d), "hedges_g": _round(hedges_g), "ci95": ci, "note": None}


def eta_omega_squared(groups):
    """eta^2 and omega^2 for a one-way between-subjects design."""
    clean = [g for g in (_clean(x) for x in groups) if g is not None and g.size > 0]
    k = len(clean)
    if k < 2:
        return {"eta_squared": None, "omega_squared": None,
                "note": "fewer than two non-empty groups"}
    grand = np.concatenate(clean)
    ss_total = float(np.sum((grand - grand.mean()) ** 2))
    ss_between = sum(float(g.size * (g.mean() - grand.mean()) ** 2) for g in clean)
    if ss_total <= 0:
        return {"eta_squared": None, "omega_squared": None,
                "note": "total sum of squares is zero"}
    n = grand.size
    df_within = n - k
    ss_within = ss_total - ss_between
    ms_within = ss_within / df_within if df_within > 0 else 0.0
    eta = ss_between / ss_total
    omega = (ss_between - (k - 1) * ms_within) / (ss_total + ms_within) if ms_within else None
    return {"eta_squared": _round(eta), "omega_squared": _round(omega), "note": None}


def cramers_v(contingency):
    """Cramer's V from an observed contingency table (2D array)."""
    table = np.asarray(contingency, dtype=float)
    if table.ndim != 2 or table.size == 0:
        return {"cramers_v": None, "note": "contingency table must be 2D non-empty"}
    n = float(table.sum())
    if n <= 0:
        return {"cramers_v": None, "note": "contingency table sum is zero"}
    chi2, p, dof, _ = stats.chi2_contingency(table, correction=False)
    min_dim = min(table.shape[0] - 1, table.shape[1] - 1)
    if min_dim <= 0:
        return {"cramers_v": None, "chi2": _round(chi2), "p_value": _round(p),
                "note": "table has a dimension of 1; Cramer's V undefined"}
    v = math.sqrt(chi2 / (n * min_dim))
    return {"cramers_v": _round(v), "chi2": _round(chi2), "p_value": _round(p),
            "note": None}


def correlation_ci(r, n, alpha=ALPHA):
    """Fisher z confidence interval for a Pearson/Spearman r."""
    if r is None or n is None or n <= 3 or not (-1.0 < float(r) < 1.0):
        return {"low": None, "high": None, "note": "CI needs n>3 and |r|<1"}
    z = math.atanh(float(r))
    se = 1.0 / math.sqrt(n - 3)
    zc = stats.norm.ppf(1 - alpha / 2)
    return {"low": _round(math.tanh(z - zc * se)), "high": _round(math.tanh(z + zc * se)),
            "note": None}


# --------------------------------------------------------------------------- #
# hypothesis tests with explicit method-selection rationale
# --------------------------------------------------------------------------- #
def two_group_test(a, b, name_a="A", name_b="B", paired=False):
    """Choose and run the appropriate two-group test.

    Strategy: normality (Shapiro-Wilk) and variance homogeneity (Levene, only
    for independent data) decide between Student t / Welch t / Mann-Whitney U;
    paired data uses paired t or Wilcoxon. Returns test results plus the
    decision rationale so a human can audit the choice.
    """
    a, b = _clean(a), _clean(b)
    out = {"paired": paired, "name_a": name_a, "name_b": name_b,
           "n_a": None, "n_b": None, "rationale": []}
    if a is None or b is None or a.size == 0 or b.size == 0:
        out.update({"test": None, "statistic": None, "p_value": None, "df": None,
                    "significant": None, "note": "at least one group has no finite values"})
        return out
    out["n_a"], out["n_b"] = int(a.size), int(b.size)
    if paired:
        if a.size != b.size:
            out.update({"test": None, "statistic": None, "p_value": None, "df": None,
                        "significant": None,
                        "note": "paired test needs equal-length groups"})
            return out
        d = a - b
        nd = _clean(d)
        norm = normality(nd)
        if norm["normal"] is not False and nd is not None and nd.size >= 2 and np.std(nd) > 0:
            t = stats.ttest_rel(a, b)
            out.update({"test": "paired t-test", "statistic": _round(t.statistic),
                        "p_value": _round(t.pvalue), "df": int(t.df) if t.df is not None else None,
                        "normality": norm})
            out["rationale"].append("paired t-test: differences approximately normal")
        else:
            w = stats.wilcoxon(a, b)
            out.update({"test": "Wilcoxon signed-rank", "statistic": _round(w.statistic),
                        "p_value": _round(w.pvalue), "df": None, "normality": norm})
            out["rationale"].append("Wilcoxon signed-rank: differences not shown normal or constant")
        out["effect_size"] = cohens_d(d, np.zeros_like(d))
        out["mean_diff"] = _round(float(np.mean(a) - np.mean(b)))
        out["mean_diff_ci"] = _paired_diff_ci(a, b)
        out["significant"] = bool(_pvalue(out["p_value"]) < ALPHA) if out["p_value"] is not None else None
        return out
    norm_a, norm_b = normality(a), normality(b)
    hom = homogeneity([a, b], [name_a, name_b])
    both_normal = norm_a["normal"] is True and norm_b["normal"] is True
    if both_normal:
        if hom["homogeneous"] is True:
            t = stats.ttest_ind(a, b, equal_var=True)
            out["test"] = "Student t-test (equal variance)"
            out["rationale"].append("Student t: both groups normal + Levene p>0.05")
        else:
            t = stats.ttest_ind(a, b, equal_var=False)
            out["test"] = "Welch t-test (unequal variance)"
            out["rationale"].append("Welch t: both groups normal but Levene p<=0.05")
        out.update({"statistic": _round(t.statistic), "p_value": _round(t.pvalue),
                    "df": _round(t.df)})
    else:
        u = stats.mannwhitneyu(a, b, method="auto")
        out["test"] = "Mann-Whitney U"
        out.update({"statistic": _round(u.statistic), "p_value": _round(u.pvalue),
                    "df": None})
        out["rationale"].append("Mann-Whitney U: at least one group not normal")
        out["effect_size"] = {
            "rank_biserial_r": _round(1 - 2 * float(u.statistic) / (a.size * b.size)),
            "note": "rank-biserial correlation (matching the non-parametric test)",
        }
    out["normality"] = {"a": norm_a, "b": norm_b}
    out["homogeneity"] = hom
    if "effect_size" not in out:
        out["effect_size"] = cohens_d(a, b)
    else:
        out["effect_size"].update({"cohens_d_reference": cohens_d(a, b)})
    out["mean_diff"] = _round(float(np.mean(a) - np.mean(b)))
    out["mean_diff_ci"] = _mean_diff_ci(a, b)
    out["significant"] = bool(_pvalue(out["p_value"]) < ALPHA) if out["p_value"] is not None else None
    return out


def _paired_diff_ci(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    return mean_ci(d)


def _mean_diff_ci(a, b, alpha=ALPHA):
    a, b = _clean(a), _clean(b)
    if a is None or b is None or a.size < 2 or b.size < 2:
        return {"low": None, "high": None, "note": "CI needs n>=2 per group"}
    m = float(np.mean(a)) - float(np.mean(b))
    se = math.sqrt(np.var(a, ddof=1) / a.size + np.var(b, ddof=1) / b.size)
    if not math.isfinite(se) or se == 0:
        return {"low": _round(m), "high": _round(m), "note": "SE zero or undefined"}
    df = (np.var(a, ddof=1) / a.size + np.var(b, ddof=1) / b.size) ** 2 / (
        (np.var(a, ddof=1) / a.size) ** 2 / (a.size - 1)
        + (np.var(b, ddof=1) / b.size) ** 2 / (b.size - 1))
    t = stats.t.ppf(1 - alpha / 2, df=df)
    return {"low": _round(m - t * se), "high": _round(m + t * se), "note": None}


def holm(pvalues):
    """Holm-Bonferroni corrected p-values (None-safe)."""
    items = [(i, p) for i, p in enumerate(pvalues) if p is not None]
    if not items:
        return [None] * len(pvalues)
    order = sorted(items, key=lambda t: t[1])
    n = len(order)
    corrected = {}
    prev = None
    for rank, (idx, p) in enumerate(order, start=1):
        adj = p * (n - rank + 1)
        if prev is not None:
            adj = max(adj, prev)
        corrected[idx] = min(1.0, adj)
        prev = corrected[idx]
    return [corrected.get(i) for i in range(len(pvalues))]


def multi_group_test(groups, names):
    """One-way comparison: ANOVA/Tukey or Kruskal-Wallis/Dunn-like post-hoc."""
    clean = []
    clean_names = []
    for g, nm in zip(groups, names):
        c = _clean(g)
        if c is not None and c.size > 0:
            clean.append(c)
            clean_names.append(nm)
    out = {"k": len(clean), "names": clean_names, "rationale": []}
    if len(clean) < 2:
        out.update({"test": None, "statistic": None, "p_value": None, "df": None,
                    "significant": None, "note": "fewer than two non-empty groups"})
        return out
    norms = [normality(g) for g in clean]
    hom = homogeneity(clean, clean_names)
    all_normal = all(n["normal"] is True for n in norms)
    if all_normal and hom["homogeneous"] is True:
        f = stats.f_oneway(*clean)
        out["test"] = "one-way ANOVA"
        out["rationale"].append("ANOVA: all groups normal + Levene p>0.05")
        out.update({"statistic": _round(f.statistic), "p_value": _round(f.pvalue),
                    "df": (len(clean) - 1, sum(int(g.size) for g in clean) - len(clean))})
        post = stats.tukey_hsd(*clean)
        comps = []
        for i in range(len(clean)):
            for j in range(i + 1, len(clean)):
                comps.append({
                    "pair": [clean_names[i], clean_names[j]],
                    "mean_diff": _round(float(np.mean(clean[i]) - np.mean(clean[j]))),
                    "p_value": _round(float(post.pvalue[i, j])),
                    "ci95": {"low": _round(float(post.confidence_interval().low[i, j])),
                             "high": _round(float(post.confidence_interval().high[i, j]))},
                })
        out["post_hoc"] = {"method": "Tukey HSD", "comparisons": comps}
        out["effect_size"] = eta_omega_squared(clean)
    else:
        k = stats.kruskal(*clean)
        out["test"] = "Kruskal-Wallis"
        out["rationale"].append("Kruskal-Wallis: non-normal groups or unequal variance")
        out.update({"statistic": _round(k.statistic), "p_value": _round(k.pvalue),
                    "df": len(clean) - 1})
        comps = []
        pvals = []
        for i in range(len(clean)):
            for j in range(i + 1, len(clean)):
                u = stats.mannwhitneyu(clean[i], clean[j], method="auto")
                comps.append({
                    "pair": [clean_names[i], clean_names[j]],
                    "median_diff": _round(float(np.median(clean[i]) - np.median(clean[j]))),
                    "statistic": _round(u.statistic),
                })
                pvals.append(_pvalue(u.pvalue))
        holm_p = holm(pvals)
        for comp, hp, praw in zip(comps, holm_p, pvals):
            comp["p_value_raw"] = _round(praw)
            comp["p_value_holm"] = _round(hp)
        out["post_hoc"] = {"method": "pairwise Mann-Whitney U with Holm-Bonferroni",
                           "comparisons": comps}
        n_total = sum(int(g.size) for g in clean)
        eps2 = float(k.statistic) / ((n_total ** 2 - 1) / (n_total + 1)) if n_total > 1 else None
        out["effect_size"] = {
            "epsilon_squared": _round(eps2),
            "note": "epsilon-squared on ranks (matching the Kruskal-Wallis test)",
            "eta_squared_reference": eta_omega_squared(clean),
        }
    out["normality"] = {nm: n for nm, n in zip(clean_names, norms)}
    out["homogeneity"] = hom
    out["significant"] = bool(_pvalue(out["p_value"]) < ALPHA) if out["p_value"] is not None else None
    return out


def correlation_test(x, y):
    """Pearson vs Spearman correlation with method-selection rationale."""
    x, y, n_dropped = _pairwise(x, y)
    out = {"rationale": [], "n_dropped_pairwise": n_dropped}
    if x.size < 3:
        out.update({"n": int(x.size), "test": None, "r": None, "p_value": None,
                    "ci95": None, "significant": None,
                    "note": "correlation needs n>=3 finite paired values"})
        return out
    n = int(x.size)
    out["n"] = n
    nx, ny = normality(x), normality(y)
    if nx["normal"] is not False and ny["normal"] is not False:
        r = stats.pearsonr(x, y)
        out["test"] = "Pearson r"
        out["rationale"].append("Pearson: both variables not rejected as normal")
    else:
        r = stats.spearmanr(x, y)
        out["test"] = "Spearman rho"
        out["rationale"].append("Spearman: a variable is non-normal")
    out["r"] = _round(r.statistic)
    out["p_value"] = _round(r.pvalue)
    out["ci95"] = correlation_ci(out["r"], n)
    out["r_squared"] = _round(out["r"] ** 2)
    out["significant"] = bool(_pvalue(out["p_value"]) < ALPHA)
    out["normality"] = {"x": nx, "y": ny}
    return out


def regression_test(x, y):
    """Simple linear regression via scipy.stats.linregress."""
    x, y, n_dropped = _pairwise(x, y)
    out = {"n_dropped_pairwise": n_dropped}
    if x.size < 3:
        out.update({"n": int(x.size), "slope": None, "intercept": None, "r": None,
                    "r_squared": None, "p_value": None,
                    "note": "regression needs n>=3 finite paired values"})
        return out
    n = int(x.size)
    try:
        res = stats.linregress(x, y)
    except Exception as exc:  # noqa: BLE001
        return {"n": int(n), "n_dropped_pairwise": n_dropped, "slope": None,
                "intercept": None, "r": None,
                "r_squared": None, "p_value": None, "note": f"linregress failed: {exc}"}
    tcrit = stats.t.ppf(1 - ALPHA / 2, df=n - 2)
    return {
        "n": int(n),
        "n_dropped_pairwise": n_dropped,
        "slope": _round(res.slope), "intercept": _round(res.intercept),
        "slope_se": _round(res.stderr), "intercept_se": _round(res.intercept_stderr),
        "slope_ci95": {"low": _round(res.slope - tcrit * res.stderr),
                       "high": _round(res.slope + tcrit * res.stderr)},
        "r": _round(res.rvalue), "r_squared": _round(res.rvalue ** 2),
        "p_value": _round(res.pvalue),
        "significant": bool(_pvalue(res.pvalue) < ALPHA),
        "note": None,
    }


def multiple_regression(X, y, feature_names=None):
    """Multiple linear regression (with intercept) via numpy least squares.

    Uses listwise-complete rows only: a row with any non-finite predictor or
    target is dropped from THIS model and counted in ``n_dropped`` (never
    zero-filled). Returns coefficients with standard errors and 95% t
    intervals, R² / adjusted R², the overall F test and its p-value, and a
    residual Shapiro-Wilk check. A singular design matrix or an ``lstsq``
    failure is reported in ``note`` (with ``p_value=None``) so the caller can
    fall back to simple regression — it never raises.
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).ravel()
    if X.ndim != 2:
        return {"test": "multiple linear regression", "note":
                "multiple regression needs a 2D predictor matrix",
                "n": None, "n_dropped": None, "p_value": None}
    if feature_names is None:
        feature_names = [f"x{i + 1}" for i in range(X.shape[1])]
    n_total = int(X.shape[0])
    finite = np.isfinite(X).all(axis=1) & np.isfinite(y)
    n_dropped = int((~finite).sum())
    X = X[finite]
    y = y[finite]
    n = int(X.shape[0])
    p = int(X.shape[1])
    out = {"test": "multiple linear regression", "n": n, "n_dropped": n_dropped,
           "n_total": n_total, "predictors": list(feature_names)}
    if p < 1 or n <= p + 1:
        out.update({"note": f"multiple regression needs n>{p + 1} rows; got n={n}, p={p}",
                    "p_value": None, "r_squared": None, "adjusted_r_squared": None,
                    "significant": None})
        return out
    Xd = np.column_stack([np.ones(n), X])
    if np.linalg.matrix_rank(Xd) < Xd.shape[1]:
        out.update({"note": "design matrix singular; multiple regression not used as primary test",
                    "p_value": None, "r_squared": None, "adjusted_r_squared": None,
                    "significant": None})
        return out
    try:
        coef, _, _, _ = np.linalg.lstsq(Xd, y, rcond=None)
    except Exception as exc:  # noqa: BLE001
        out.update({"note": f"lstsq failed: {exc}",
                    "p_value": None, "r_squared": None, "adjusted_r_squared": None,
                    "significant": None})
        return out
    fitted = Xd @ coef
    resid = y - fitted
    dof = n - p - 1
    sse = float(np.sum(resid ** 2))
    ybar = float(np.mean(y))
    sst = float(np.sum((y - ybar) ** 2))
    r_squared = float(1.0 - sse / sst) if sst > 0 else None
    adjusted_r_squared = None
    if r_squared is not None and dof > 0:
        adjusted_r_squared = float(1.0 - (1.0 - r_squared) * (n - 1) / dof)
    mse = sse / dof if dof > 0 else None
    try:
        xtx_inv = np.linalg.pinv(Xd.T @ Xd)
    except Exception:  # noqa: BLE001
        xtx_inv = None
    coef_se = None
    if mse is not None and xtx_inv is not None:
        cov = mse * xtx_inv
        coef_se = np.sqrt(np.diag(cov))
    ssr = sst - sse
    f_stat = None
    if sse > 0 and dof > 0 and p > 0:
        f_stat = float((ssr / p) / (sse / dof))
    f_p = None
    if f_stat is not None and math.isfinite(f_stat) and f_stat >= 0:
        f_p = float(1.0 - stats.f.cdf(f_stat, p, dof))
    tcrit = stats.t.ppf(1 - ALPHA / 2, df=dof) if dof > 0 else None
    coefficients = []
    coef_vector = [float(coef[0])]
    for i in range(p):
        c = float(coef[i + 1])
        se_i = float(coef_se[i + 1]) if coef_se is not None else None
        t_i = c / se_i if se_i else None
        p_i = None
        if t_i is not None and dof > 0:
            p_i = float(2.0 * (1.0 - stats.t.cdf(abs(t_i), dof)))
        ci_i = None
        if se_i is not None and tcrit is not None:
            ci_i = {"low": _round(c - tcrit * se_i), "high": _round(c + tcrit * se_i)}
        coefficients.append({"feature": feature_names[i], "coef": _round(c),
                             "se": _round(se_i), "t": _round(t_i),
                             "p_value": _round(p_i), "ci95": ci_i})
        coef_vector.append(c)
    out.update({
        "intercept": _round(float(coef[0])),
        "intercept_se": _round(float(coef_se[0])) if coef_se is not None else None,
        "coef_vector": [round(v, 8) for v in coef_vector],
        "coefficients": coefficients,
        "r_squared": _round(r_squared),
        "adjusted_r_squared": _round(adjusted_r_squared),
        "f_statistic": _round(f_stat),
        "df": (p, int(dof)),
        "p_value": _round(f_p),
        "significant": bool(f_p is not None and f_p < ALPHA),
        "residual_normality": normality(resid),
        "note": None,
    })
    return out


def categorical_test(contingency):
    """Chi-square test with Fisher fallback for small 2x2 tables."""
    table = np.asarray(contingency, dtype=float)
    out = {}
    if table.ndim != 2 or table.size == 0:
        out.update({"test": None, "statistic": None, "p_value": None, "df": None,
                    "significant": None, "note": "contingency table must be 2D non-empty"})
        return out
    n = float(table.sum())
    do_fisher = table.shape == (2, 2) and n < 40 or (table < 5).any()
    if do_fisher and table.shape == (2, 2):
        res = stats.fisher_exact(table)
        out.update({"test": "Fisher exact", "statistic": _round(res.statistic),
                    "p_value": _round(res.pvalue), "df": None})
    else:
        try:
            chi2, p, dof, _ = stats.chi2_contingency(table, correction=False)
            out.update({"test": "chi-square", "statistic": _round(chi2),
                        "p_value": _round(p), "df": int(dof)})
        except Exception as exc:  # noqa: BLE001
            out.update({"test": None, "statistic": None, "p_value": None, "df": None,
                        "significant": None, "note": f"chi-square failed: {exc}"})
            return out
    out["cramers_v"] = cramers_v(table)["cramers_v"]
    out["n"] = int(n)
    out["significant"] = bool(_pvalue(out["p_value"]) < ALPHA)
    return out


def interpret_effect(name, value):
    """Coarse verbal labels for common effect sizes (never over-claimed)."""
    if value is None:
        return None
    v = float(value)
    if name in ("d", "hedges_g"):
        return "small" if abs(v) < 0.5 else "medium" if abs(v) < 0.8 else "large"
    if name in ("eta_squared", "omega_squared"):
        return "small" if v < 0.01 else "medium" if v < 0.06 else "large"
    if name == "r":
        return "small" if abs(v) < 0.3 else "medium" if abs(v) < 0.5 else "large"
    if name == "cramers_v":
        return "small" if v < 0.1 else "medium" if v < 0.3 else "large"
    if name in ("rank_biserial_r",):
        return "small" if abs(v) < 0.3 else "medium" if abs(v) < 0.5 else "large"
    if name == "epsilon_squared":
        return "small" if v < 0.01 else "medium" if v < 0.06 else "large"
    return None
