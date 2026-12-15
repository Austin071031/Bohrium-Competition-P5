"""export -> audit -> render gate -> (optional repair candidate) -> report."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import specmap
import studio
import audit
import gate

SKILL = "render-fidelity-gate"


def _default_out() -> Path:
    if os.environ.get("OUTPUT_DIR"):
        return Path(os.environ["OUTPUT_DIR"])
    return Path("/app/output") if Path("/app").is_dir() else Path.cwd() / "output"


def _default_work(out: Path) -> Path:
    if os.environ.get("WORK_DIR"):
        return Path(os.environ["WORK_DIR"])
    if Path("/app").is_dir():
        try:
            p = Path("/app/work")
            p.mkdir(parents=True, exist_ok=True)
            if os.access(p, os.W_OK):
                return p
        except Exception:
            pass
    return Path(tempfile.mkdtemp(prefix="render_gate_work_"))


def _score_requirements(path: Path) -> int:
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        text = json.dumps(raw, ensure_ascii=False).lower()
    except Exception:
        return -100
    score = 0
    n = path.name.lower()
    if any(k in text for k in ("file_name", "filename", "outputfilename")):
        score += 6
    if any(k in text for k in ("width", "height", "figsize", "dpi", "resolution", "color_mode", "colormode")):
        score += 4
    if any(k in text for k in ("format", "compression", "transparent", "linewidth", "line_width", "font")):
        score += 2
    if any(k in n for k in ("requirement", "spec", "export", "config", "format")):
        score += 3
    if any(k in n for k in ("data", "plot", "series", "measurement")):
        score -= 3
    return score


def _discover_req(d: Path) -> Path | None:
    cands = []
    seen = set()
    for p in list(d.glob("*.json")) + list(d.glob("**/*.json")):
        try:
            rp = p.resolve()
        except Exception:
            continue
        if rp in seen:
            continue
        seen.add(rp)
        cands.append(p)
    scored = [(_score_requirements(p), p) for p in cands]
    scored = [x for x in scored if x[0] > -50]
    if not scored:
        return None
    scored.sort(key=lambda x: (-x[0], str(x[1])))
    return scored[0][1]


def _discover_plot(d: Path) -> Path | None:
    best = None
    seen = set()
    for p in list(d.glob("*.py")) + list(d.glob("**/*.py")):
        try:
            rp = p.resolve()
        except Exception:
            continue
        if rp in seen:
            continue
        seen.add(rp)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if "make_figure" not in text:
            continue
        score = (5 if "def make_figure" in text else 0) + (
            2 if p.name.lower() in ("make_figure.py", "plot.py", "figure.py", "script.py") else 0)
        if best is None or score > best[0]:
            best = (score, p)
    return best[1] if best else None


def _parse(argv: list[str]):
    ap = argparse.ArgumentParser(prog="export_artwork.py")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--input-dir", default=None)
    args = ap.parse_args(argv)
    paths = [Path(p) for p in args.paths]
    req = plot = indir = None
    out = Path(args.output_dir) if args.output_dir else None
    if args.input_dir:
        indir = Path(args.input_dir)
    if out is None:
        if len(paths) >= 3:
            req, plot, out = paths[0], paths[1], paths[2]
        elif len(paths) == 2:
            a, b = paths
            if a.is_dir() and b.is_dir():
                indir, out = a, b
            elif a.is_dir() and b.is_file():
                indir = a
                if b.suffix.lower() == ".py":
                    plot = b
                out = _default_out()
            elif a.is_file() and b.is_dir():
                req, out = a, b
            else:
                req, plot = a, b
                out = _default_out()
        elif len(paths) == 1:
            if paths[0].is_dir():
                indir = paths[0]
            else:
                req = paths[0]
            out = _default_out()
        else:
            out = _default_out()
    if indir is None:
        if req is not None and req.is_dir():
            indir = req
            req = None
        elif plot is not None and plot.is_dir():
            indir = plot
            plot = None
        elif req is not None:
            indir = req.parent
        elif plot is not None:
            indir = plot.parent
        else:
            indir = Path("/input") if Path("/input").is_dir() else Path.cwd()
    if req is None:
        req = _discover_req(indir)
    if plot is None:
        plot = _discover_plot(indir)
    return req, plot, out, args


def _clean(spec, plan):
    out = Path(plan.get("out_dir") or Path(plan.get("output_path")).parent)
    for p in (Path(plan.get("output_path")), out / "preflight.json", out / "result.json"):
        try:
            if p.is_file():
                p.unlink()
        except Exception:
            pass
    try:
        for field, extra, kind in gate.contract_paths(spec, plan):
            p = out / extra
            if p.is_file():
                p.unlink()
    except Exception:
        pass


def _glyph_messages(caught) -> list[str]:
    out = []
    for w in caught:
        m = str(w.message)
        if ("Glyph" in m and "missing" in m.lower()) or "missing from font" in m.lower():
            if m not in out:
                out.append(m)
    return out


def run_candidate(req_path, plot_path, out_dir, work_root, mode):
    rec = {"mode": mode, "out_dir": str(out_dir), "fatal": None, "spec": None,
           "plan": {}, "measurement": {}, "prep": {}, "fonts": {}, "export": {},
           "compare": None, "ref": {}, "plot": {}, "extra": {}, "report": None}
    try:
        spec = specmap.parse_requirements(req_path)
        rec["spec"] = spec
    except Exception as exc:
        spec = specmap.Spec(source=str(req_path), case_id=Path(req_path).stem or "unknown",
                            case_id_source="filename fallback")
        spec.warnings.append(f"could not read requirements: {type(exc).__name__}: {exc}")
        rec["spec"] = spec
        rec["fatal"] = "requirements unreadable"
        plan = studio.derive_plan(spec, None, out_dir)
        rec["plan"] = plan
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            rec["report"] = gate.build_gate(
                spec, plan, {}, {}, {}, {}, None, None, {}, {"glyph_warnings": []}, [], 0)
        return rec
    work = Path(work_root) / ("candidate-" + mode)
    work.mkdir(parents=True, exist_ok=True)
    fig = None
    plot_info = {}
    try:
        fig, plot_info = studio.load_figure(plot_path, work)
    except Exception as exc:
        plot_info = {"error": f"{type(exc).__name__}: {exc}"}
    rec["plot"] = plot_info
    plan = studio.derive_plan(spec, fig, out_dir)
    rec["plan"] = plan
    if plan.get("output_path"):
        _clean(spec, plan)
    if fig is None:
        rec["fatal"] = plot_info.get("error") or "no figure"
        rec["report"] = gate.build_gate(
            spec, plan, {}, {}, {}, {}, None, None, plot_info,
            {"glyph_warnings": [], "source_has_color": False, "partial_alpha_artists": 0}, [], 0)
        return rec
    try:
        fonts = studio.resolve_fonts(spec, fig)
        rec["fonts"] = fonts
        source_has_color, partial, src_imgs, gw = False, 0, [], []
        prep, export, ref, meas, compare = {}, {}, {}, {}, None
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            prep = studio.prepare(fig, spec, plan, fonts, mode, work)
            prep["layout_mode"] = mode
            rec["prep"] = prep
            plan["_fit"] = (prep.get("layout") or {}).get("fit")
            source_has_color, partial = studio._colors_and_alpha(fig)
            src_imgs = studio.source_images(fig)
            if plan.get("format") == "TIFF":
                export = studio.export_tiff(fig, spec, plan, work)
            else:
                export = studio.export_vector(fig, spec, plan, work)
            rec["export"] = export
            ref = studio.reference_render(fig, plan, work)
            rec["ref"] = ref
            gw = _glyph_messages(caught)
        extra = {"glyph_warnings": gw, "source_has_color": source_has_color,
                 "partial_alpha_artists": partial, "source_images": src_imgs,
                 "matplotlib_version": __import__("matplotlib").__version__}
        rec["extra"] = extra
        try:
            meas = audit.measure_file(plan.get("output_path"), work)
        except Exception as exc:
            meas = {"format": plan.get("format"), "readable": False,
                    "error": f"{type(exc).__name__}: {exc}"}
        rec["measurement"] = meas
        if meas.get("render_verified") and ref.get("path") and Path(ref["path"]).is_file():
            file_render = meas.get("render_path") or plan.get("output_path")
            if file_render and Path(file_render).is_file():
                try:
                    compare = audit.compare_images(ref["path"], file_render)
                except Exception as exc:
                    compare = {"match": False, "error": f"{type(exc).__name__}: {exc}"}
        rec["compare"] = compare
        rec["report"] = gate.build_gate(spec, plan, meas, prep, fonts, export, compare, ref,
                                        plot_info, extra, [], 0)
    except Exception as exc:
        rec["fatal"] = f"{type(exc).__name__}: {exc}"
        extra = rec.get("extra") or {"glyph_warnings": [], "source_has_color": False,
                                     "partial_alpha_artists": 0}
        try:
            rec["report"] = gate.build_gate(
                spec, plan, rec.get("measurement") or {}, rec.get("prep") or {},
                rec.get("fonts") or {}, rec.get("export") or {}, rec.get("compare"),
                rec.get("ref") or {}, plot_info, extra, [], 0)
        except Exception as exc2:
            rec["report"] = {
                "schema": "render-gate/v1", "case_id": spec.case_id, "all_pass": False,
                "checks": {}, "checks_list": [], "failed_checks": ["gate_construction"],
                "check_count": 0, "passed_count": 0,
                "uncertainty": [f"gate construction failed: {type(exc2).__name__}: {exc2}"],
                "limitations": [], "unverified": [],
            }
    return rec


def _summary(rec):
    pf = rec.get("report") or {}
    comp = rec.get("compare") or {}
    lay = (rec.get("prep") or {}).get("layout") or {}
    return {
        "mode": rec.get("mode"),
        "all_pass": pf.get("all_pass"),
        "passed_count": pf.get("passed_count"),
        "check_count": pf.get("check_count"),
        "failed_checks": pf.get("failed_checks"),
        "render_match": comp.get("match"),
        "mask_mismatch": comp.get("mask_mismatch"),
        "bbox_iou": comp.get("bbox_iou"),
        "ink_ratio": comp.get("ink_ratio"),
        "fit": (rec.get("export") or {}).get("fit"),
        "fit_scale": (rec.get("prep") or {}).get("fit_scale"),
        "layout_methods": lay.get("methods"),
        "figure_bytes": (rec.get("export") or {}).get("bytes"),
        "export_error": (rec.get("export") or {}).get("error"),
        "fatal": rec.get("fatal"),
    }


def _choose(recs):
    def key(r):
        pf = r.get("report") or {}
        comp = r.get("compare") or {}
        return (
            0 if pf.get("all_pass") else 1,
            len(pf.get("failed_checks") or []),
            0 if comp.get("match") else 1,
            comp.get("mask_mismatch") if comp.get("mask_mismatch") is not None else 9.0,
        )
    return min(range(len(recs)), key=lambda i: key(recs[i]))


def main(argv: list[str] | None = None) -> int:
    req_path, plot_path, out_dir, args = _parse(argv or [])
    if req_path is None or plot_path is None:
        print("export_artwork.py: requirements JSON and plot script not found", file=sys.stderr)
        print("usage: export_artwork.py <requirements.json> <plot_script.py> <output_dir>", file=sys.stderr)
        return 2
    req_path, plot_path, out_dir = Path(req_path), Path(plot_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(args.work_dir) if args.work_dir else _default_work(out_dir)
    work.mkdir(parents=True, exist_ok=True)
    studio.configure(work)
    import matplotlib
    mplv = matplotlib.__version__

    recs = []
    first = run_candidate(req_path, plot_path, out_dir, work, "tight")
    first["extra"]["matplotlib_version"] = mplv
    recs.append(first)
    # A layout-related gate failure is worth one alternative candidate.  The
    # second policy shrinks only overflowing labels instead of scaling the
    # whole picture; the better audited candidate is kept.
    failed = set(first.get("report", {}).get("failed_checks") or [])
    if (first.get("fatal") is None and (not first.get("report", {}).get("all_pass"))
            and (failed & {"render_match", "no_clipped_text", "not_blank"})):
        tmp_out = work / "alternative_output"
        tmp_out.mkdir(parents=True, exist_ok=True)
        second = run_candidate(req_path, plot_path, tmp_out, work, "shrink")
        second["extra"]["matplotlib_version"] = mplv
        recs.append(second)
    idx = _choose(recs)
    chosen = recs[idx]
    spec = chosen.get("spec")
    plan = chosen.get("plan") or {}
    # if the alternative candidate won, move its figure to the final path
    final_name = plan.get("file_name") or (spec.file_name if spec else "figure.tiff")
    final_fig = out_dir / final_name
    if Path(plan.get("output_path")) != final_fig:
        try:
            if Path(plan.get("output_path")).is_file():
                final_fig.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(plan.get("output_path"), final_fig)
                plan["output_path"] = str(final_fig)
                chosen["export"]["path"] = str(final_fig)
        except Exception as exc:
            chosen["fatal"] = f"could not move chosen figure: {type(exc).__name__}: {exc}"
    # rebuild the chosen report with the candidate summaries and final path
    try:
        pf = gate.build_gate(
            spec, plan, chosen.get("measurement") or {}, chosen.get("prep") or {},
            chosen.get("fonts") or {}, chosen.get("export") or {},
            chosen.get("compare"), chosen.get("ref") or {}, chosen.get("plot") or {},
            chosen.get("extra") or {}, [_summary(r) for r in recs], idx)
    except Exception as exc:
        pf = {"schema": "render-gate/v1", "case_id": spec.case_id if spec else "unknown",
              "all_pass": False, "checks": {}, "checks_list": [], "uncertainty": [
                  f"gate construction failed: {type(exc).__name__}: {exc}"],
              "failed_checks": ["gate_construction"], "check_count": 0, "passed_count": 0,
              "limitations": [], "unverified": []}
    pf_path = out_dir / "preflight.json"
    gate.write_json(pf_path, pf)

    # declared alternate contract paths
    extra_figs, extra_pres, extra_res = {}, {}, {}
    try:
        extras = gate.contract_paths(spec, plan) if spec else []
    except Exception:
        extras = []
    for field, rel, kind in extras:
        try:
            target = out_dir / rel
            if kind == "figure" and final_fig.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(final_fig, target)
                extra_figs[rel] = rel
            elif kind == "preflight":
                gate.write_json(target, pf)
                extra_pres[rel] = rel
            elif kind == "result":
                extra_res[rel] = rel
        except Exception as exc:
            pf.setdefault("uncertainty", []).append(f"cannot write contract path {rel!r}: {exc}")
    gate.write_json(pf_path, pf)
    artifacts = {
        "figure": final_name, "preflight": "preflight.json", "result": "result.json",
        "figure_abs": str(final_fig) if final_fig.is_file() else None,
        "preflight_abs": str(pf_path), "result_abs": str(out_dir / "result.json"),
        "figures": {final_name: final_name}, "preflights": {"preflight.json": "preflight.json"},
        "results": {"result.json": "result.json"},
    }
    artifacts["figures"].update(extra_figs)
    artifacts["preflights"].update(extra_pres)
    artifacts["results"].update(extra_res)
    exit_code = 0 if final_fig.is_file() else 1
    try:
        res = gate.build_result(spec, plan, pf, {"export": chosen.get("export") or {},
                                                  "matplotlib_version": mplv},
                                artifacts, exit_code, [_summary(r) for r in recs], idx)
        gate.write_json(out_dir / "result.json", res)
        for rel in extra_res:
            gate.write_json(out_dir / rel, res)
    except Exception as exc:
        gate.write_json(out_dir / "result.json", {
            "schema": "contest-result/v1", "case_id": spec.case_id if spec else "unknown",
            "status": "partial", "skill": SKILL, "skill_version": studio.VERSION,
            "outputs": {"figure": str(final_fig), "preflight": str(pf_path),
                        "result": str(out_dir / "result.json")},
            "output_contract": {}, "uncertainty": [f"result construction failed: {exc}"],
        })
    # clean up the temporary work dir only when it was our own
    if args.work_dir is None and not os.environ.get("WORK_DIR") and str(work).startswith(tempfile.gettempdir()):
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({
        "case_id": spec.case_id if spec else None, "skill": SKILL,
        "status": (json.loads((out_dir / "result.json").read_text()).get("status")
                   if (out_dir / "result.json").exists() else "unknown"),
        "all_pass": pf.get("all_pass"), "failed_checks": pf.get("failed_checks"),
        "figure": str(final_fig) if final_fig.is_file() else None,
        "preflight": str(pf_path), "result": str(out_dir / "result.json"),
        "candidates": [_summary(r) for r in recs], "chosen": idx,
        "exit_code": exit_code,
    }, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
