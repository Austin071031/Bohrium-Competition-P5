"""One-command export and preflight pipeline for export-spec-ledger."""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sys
import tempfile
import traceback
import warnings
from pathlib import Path

import render
from spec import Requirement, parse_requirements, FORMAT_EXT, EXT_FORMAT
from plan import derive_plan
import inspect_artifact
import preflight as preflight_mod
import result as result_mod

SKILL_NAME = "export-spec-ledger"
SKILL_VERSION = "1.0.0"


# --------------------------------------------------------------------------
# CLI / discovery
# --------------------------------------------------------------------------

def _default_output_dir() -> Path:
    if os.environ.get("OUTPUT_DIR"):
        return Path(os.environ["OUTPUT_DIR"])
    if Path("/app").is_dir():
        return Path("/app/output")
    return Path.cwd() / "output"


def _default_work_dir(out_dir: Path) -> Path:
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
    return Path(tempfile.mkdtemp(prefix="export_spec_ledger_work_"))


def _score_requirements(path: Path) -> int:
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        text = json.dumps(raw, ensure_ascii=False).lower()
    except Exception:
        return -100
    score = 0
    name = path.name.lower()
    if any(k in text for k in ("file_name", "filename", "outputfilename")):
        score += 6
    if any(k in text for k in ("width", "height", "figsize", "dpi", "resolution", "color_mode", "colormode")):
        score += 4
    if any(k in text for k in ("format", "compression", "transparent", "linewidth", "line_width", "font")):
        score += 2
    if any(k in name for k in ("requirement", "requir", "spec", "export", "config", "format")):
        score += 3
    if any(k in name for k in ("data", "plot", "figure_data", "series", "measurement")):
        score -= 3
    return score


def _discover_requirements(input_dir: Path) -> Path | None:
    candidates = sorted(input_dir.glob("*.json")) + sorted(input_dir.glob("**/*.json"))
    seen = set()
    uniq = []
    for p in candidates:
        try:
            rp = p.resolve()
        except Exception:
            continue
        if rp in seen:
            continue
        seen.add(rp)
        if rp.parent == input_dir.resolve() or True:
            uniq.append(p)
    scored = [(_score_requirements(p), p) for p in uniq]
    scored = [x for x in scored if x[0] > -50]
    if not scored:
        return None
    scored.sort(key=lambda x: (-x[0], str(x[1])))
    return scored[0][1]


def _discover_plot(input_dir: Path) -> Path | None:
    py_files = sorted(input_dir.glob("*.py")) + sorted(input_dir.glob("**/*.py"))
    seen = set()
    best = None
    for p in py_files:
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if "make_figure" not in text:
            continue
        score = 0
        if "def make_figure" in text:
            score += 5
        if p.name.lower() in ("make_figure.py", "plot.py", "figure.py", "script.py", "make_figure_script.py"):
            score += 2
        if best is None or score > best[0]:
            best = (score, p)
    return best[1] if best else None


def _parse_cli(argv: list[str]):
    ap = argparse.ArgumentParser(
        prog="export_artwork.py",
        description="Export a matplotlib figure according to a technical-requirements JSON and write preflight.json + result.json.")
    ap.add_argument("paths", nargs="*",
                    help="requirements.json plot_script.py output_dir (fixed contract); "
                         "directories are accepted and searched as a fallback")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--no-render", action="store_true",
                    help="skip optional external rendering during preflight")
    args = ap.parse_args(argv)
    paths = [Path(p) for p in args.paths]
    req_path = plot_path = input_dir = None
    out_dir = Path(args.output_dir) if args.output_dir else None
    if args.input_dir:
        input_dir = Path(args.input_dir)
    if out_dir is None:
        if len(paths) >= 3:
            req_path, plot_path, out_dir = paths[0], paths[1], paths[2]
        elif len(paths) == 2:
            a, b = paths
            if a.is_dir() and b.is_dir():
                input_dir, out_dir = a, b
            elif a.is_dir() and b.is_file():
                input_dir = a
                if b.suffix.lower() == ".py":
                    plot_path = b
                out_dir = _default_output_dir()
            elif a.is_file() and b.is_dir():
                req_path, out_dir = a, b
            else:
                req_path, plot_path = a, b
                out_dir = _default_output_dir()
        elif len(paths) == 1:
            if paths[0].is_dir():
                input_dir = paths[0]
            else:
                req_path = paths[0]
            out_dir = _default_output_dir()
        else:
            out_dir = _default_output_dir()
    if input_dir is None:
        if req_path is not None and req_path.is_dir():
            input_dir = req_path
            req_path = None
        elif plot_path is not None and plot_path.is_dir():
            input_dir = plot_path
            plot_path = None
        elif req_path is not None:
            input_dir = req_path.parent
        elif plot_path is not None:
            input_dir = plot_path.parent
        else:
            input_dir = Path("/input") if Path("/input").is_dir() else Path.cwd()
    if req_path is None:
        req_path = _discover_requirements(input_dir)
    if plot_path is None:
        plot_path = _discover_plot(input_dir)
    return req_path, plot_path, out_dir, args


# --------------------------------------------------------------------------
# source-artwork inspection (used for honest disclosure only)
# --------------------------------------------------------------------------

def _source_images(fig) -> list[dict]:
    out = []
    try:
        from matplotlib.image import AxesImage, FigureImage
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        dpi = float(fig.dpi)
        for im in fig.findobj(AxesImage):
            try:
                if not im.get_visible():
                    continue
                arr = im.get_array()
                if arr is None:
                    continue
                shape = tuple(int(x) for x in getattr(arr, "shape", ()))
                if len(shape) < 2:
                    continue
                hpx, wpx = shape[0], shape[1]
                bb = im.get_window_extent(renderer)
                wins = max(bb.width / dpi, 1e-9)
                hins = max(bb.height / dpi, 1e-9)
                out.append({
                    "artist": type(im).__name__,
                    "array_shape": list(shape),
                    "pixel": [wpx, hpx],
                    "displayed_in": [round(wins, 4), round(hins, 4)],
                    "native_dpi": round(min(wpx / wins, hpx / hins), 2),
                    "interpolation": str(im.get_interpolation() or ""),
                })
            except Exception:
                continue
        for im in fig.findobj(FigureImage):
            try:
                if not im.get_visible():
                    continue
                arr = im.get_array()
                shape = tuple(int(x) for x in getattr(arr, "shape", ()))
                if len(shape) < 2:
                    continue
                hpx, wpx = shape[0], shape[1]
                bb = im.get_window_extent(renderer)
                wins = max(bb.width / dpi, 1e-9)
                hins = max(bb.height / dpi, 1e-9)
                out.append({
                    "artist": type(im).__name__,
                    "array_shape": list(shape),
                    "pixel": [wpx, hpx],
                    "displayed_in": [round(wins, 4), round(hins, 4)],
                    "native_dpi": round(min(wpx / wins, hpx / hins), 2),
                    "interpolation": str(im.get_interpolation() or ""),
                })
            except Exception:
                continue
    except Exception:
        pass
    return out


def _colors_in(fig) -> tuple[bool, int]:
    """Return (source_has_color, count of semi-transparent artists)."""
    has_color = False
    partial = 0
    try:
        import matplotlib.colors as mcolors
        from matplotlib.collections import Collection
        from matplotlib.image import AxesImage, FigureImage
        import matplotlib.lines as mlines
        import matplotlib.patches as mpatches
        import matplotlib.text as mtext

        def rgba(c):
            try:
                return mcolors.to_rgba(c)
            except Exception:
                return None

        def consider(c):
            nonlocal has_color, partial
            r = rgba(c)
            if not r:
                return
            if 0.0 < r[3] < 0.999:
                partial += 1
            if r[3] > 0 and not (abs(r[0] - r[1]) < 1e-4 and abs(r[1] - r[2]) < 1e-4):
                has_color = True

        for a in fig.findobj(mlines.Line2D):
            try:
                if not a.get_visible():
                    continue
                consider(a.get_color())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
            except Exception:
                pass
        for a in fig.findobj(mpatches.Patch):
            try:
                if not a.get_visible():
                    continue
                consider(a.get_facecolor())
                consider(a.get_edgecolor())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
            except Exception:
                pass
        for a in fig.findobj(Collection):
            try:
                if not a.get_visible():
                    continue
                for c in list(a.get_facecolors() or []):
                    consider(c)
                for c in list(a.get_edgecolors() or []):
                    consider(c)
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
            except Exception:
                pass
        for a in fig.findobj(mtext.Text):
            try:
                if not a.get_visible():
                    continue
                consider(a.get_color())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
            except Exception:
                pass
        for a in list(fig.findobj(AxesImage)) + list(fig.findobj(FigureImage)):
            try:
                if not a.get_visible():
                    continue
                arr = a.get_array()
                if arr is not None:
                    try:
                        import numpy as nb
                        aa = nb.asarray(arr)
                        if aa.ndim >= 3 and aa.shape[-1] >= 3:
                            if not nb.all(aa[..., 0] == aa[..., 1]) or not nb.all(aa[..., 1] == aa[..., 2]):
                                has_color = True
                        elif aa.ndim == 2:
                            has_color = True  # colour-mapped scalar image
                    except Exception:
                        has_color = True
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
            except Exception:
                pass
    except Exception:
        pass
    return has_color, partial


def _save_warnings(caught) -> tuple[list[str], list[str]]:
    all_msgs = []
    glyphs = []
    for w in caught:
        msg = str(w.message)
        all_msgs.append(msg)
        if ("Glyph" in msg and "missing" in msg.lower()) or "missing from font" in msg.lower():
            glyphs.append(msg)
    # dedupe glyph warnings, keep order
    seen = set()
    uniq = []
    for m in glyphs:
        if m not in seen:
            seen.add(m)
            uniq.append(m)
    return all_msgs, uniq


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    req_path, plot_path, out_dir, args = _parse_cli(argv or [])
    if req_path is None or plot_path is None:
        print("export_artwork.py: could not identify the requirements JSON and the plot script", file=sys.stderr)
        print("usage: export_artwork.py <requirements.json> <plot_script.py> <output_dir>", file=sys.stderr)
        return 2
    req_path = Path(req_path)
    plot_path = Path(plot_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = Path(args.work_dir) if args.work_dir else _default_work_dir(out_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    render.configure(work_dir)
    import matplotlib
    mpl_version = getattr(matplotlib, "__version__", None)

    req = None
    plan = {}
    measurement = {}
    export_info = {
        "plot": {}, "font_plan": {}, "prepare": {}, "save": {},
        "source_images": [], "source_has_color": False,
        "partial_alpha_artists": 0, "glyph_warnings": [], "save_warnings": [],
        "matplotlib_version": mpl_version,
    }
    exit_code = 1
    fatal = None

    # ---- read requirements -------------------------------------------
    try:
        req = parse_requirements(req_path)
    except Exception as exc:
        fatal = f"could not read requirements {req_path}: {type(exc).__name__}: {exc}"
        req = Requirement(raw={}, source_path=str(req_path),
                          case_id=req_path.stem or "unknown",
                          case_id_source="requirements filename stem (fallback)")
        req.file_name = f"figure.{FORMAT_EXT.get('TIFF', 'tiff')}"
        req.fmt = "TIFF"
        req.warnings.append(fatal)

    # ---- load plot script --------------------------------------------
    fig = None
    if fatal is None:
        fig, plot_info = render.load_figure(plot_path, work_dir)
        export_info["plot"] = plot_info
        if fig is None:
            fatal = f"plot script failed: {plot_info.get('error')}"
            export_info["plot"]["error"] = fatal
    try:
        if req is not None:
            plan = derive_plan(req, fig, out_dir)
    except Exception as exc:
        fatal = fatal or f"could not derive export plan: {type(exc).__name__}: {exc}"
    # remove stale primary artifacts (and declared alternate names) before export
    if plan.get("output_path"):
        stale = [Path(plan["output_path"]), out_dir / "preflight.json", out_dir / "result.json"]
        try:
            for field, extra, kind in result_mod.contract_paths(req, plan):
                stale.append(out_dir / extra)
        except Exception:
            pass
        for p in stale:
            try:
                if p.is_file():
                    p.unlink()
            except Exception:
                pass

    # ---- prepare / export -------------------------------------------
    if fatal is None and fig is not None:
        try:
            font_plan = render.resolve_fonts(req, fig)
            export_info["font_plan"] = font_plan
            prep = render.prepare_figure(fig, req, plan, font_plan, work_dir)
            export_info["prepare"] = prep
            plan["_fit"] = (prep.get("layout") or {}).get("fit")
            export_info["source_images"] = _source_images(fig)
            has_color, partial_alpha = _colors_in(fig)
            export_info["source_has_color"] = has_color
            export_info["partial_alpha_artists"] = partial_alpha
        except Exception as exc:
            fatal = f"figure preparation failed: {type(exc).__name__}: {exc}"
            export_info["prepare_error"] = fatal

    if fatal is None and fig is not None:
        try:
            if plan.get("format") == "TIFF":
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    save = render.save_tiff(fig, req, plan, work_dir)
            else:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    save = render.save_vector(fig, req, plan, work_dir)
            save_warnings, glyph_warnings = _save_warnings(caught)
            export_info["save"] = save
            export_info["save_warnings"] = save_warnings
            export_info["glyph_warnings"] = glyph_warnings
            if save.get("error"):
                # an honest report is still required even when post-processing failed
                export_info["save_error"] = save.get("error")
        except Exception as exc:
            fatal = f"export failed: {type(exc).__name__}: {exc}"
            export_info["save_error"] = fatal
            traceback.print_exc(file=sys.stderr)

    # ---- measure the actual file -------------------------------------
    out_path = Path(plan.get("output_path", out_dir / (req.file_name if req else "figure.tiff")))
    if out_path.is_file():
        try:
            measurement = inspect_artifact.measure_artifact(out_path, work_dir, export_info)
        except Exception as exc:
            measurement = {"format": "UNKNOWN", "readable": False,
                           "parse_error": f"{type(exc).__name__}: {exc}"}
    else:
        measurement = {"format": plan.get("format"), "readable": False,
                       "bytes": None, "note": "no output file"}

    # ---- build and write reports -------------------------------------
    try:
        pf = preflight_mod.build_preflight(req, plan, measurement, export_info)
    except Exception as exc:
        # last-resort structurally valid report
        traceback.print_exc(file=sys.stderr)
        pf = {
            "schema": "artwork-preflight/v1", "case_id": req.case_id if req else "unknown",
            "all_pass": False, "checks": {}, "checks_list": [],
            "uncertainty": [f"preflight construction failed: {type(exc).__name__}: {exc}"],
            "failed_checks": ["preflight_construction"],
            "limitations": [], "unverified": [], "check_count": 0, "passed_count": 0,
        }
    preflight_path = out_dir / "preflight.json"
    result_mod.write_json(preflight_path, pf)

    # extra contract paths (declared names different from the defaults)
    extra_figures = {}
    extra_preflights = {}
    extra_results = {}
    contract_extra = []
    try:
        contract_extra = result_mod.contract_paths(req, plan)
    except Exception:
        pass
    for field, extra, kind in contract_extra:
        target = out_dir / extra
        try:
            if kind == "figure" and out_path.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(out_path, target)
                extra_figures[extra] = extra
            elif kind == "preflight":
                result_mod.write_json(target, pf)
                extra_preflights[extra] = extra
            elif kind == "result":
                extra_results[extra] = extra
        except Exception as exc:
            pf.setdefault("uncertainty", []).append(
                f"could not write extra contract path {extra!r}: {type(exc).__name__}: {exc}")

    # report now includes any extra-path issue
    try:
        result_mod.write_json(preflight_path, pf)
    except Exception:
        pass

    artifacts = {
        "figure": plan.get("file_name"),
        "preflight": "preflight.json",
        "result": "result.json",
        "figure_abs": str(out_path) if out_path.is_file() else None,
        "preflight_abs": str(preflight_path),
        "result_abs": str(out_dir / "result.json"),
        "figures": {plan.get("file_name"): plan.get("file_name")} if plan.get("file_name") else {},
        "preflights": {"preflight.json": "preflight.json"},
        "results": {"result.json": "result.json"},
    }
    for k, v in extra_figures.items():
        artifacts["figures"][k] = v
    for k, v in extra_preflights.items():
        artifacts["preflights"][k] = v
    for k, v in extra_results.items():
        artifacts["results"][k] = v
    if plan.get("file_name"):
        artifacts["figures"][plan["file_name"]] = plan["file_name"]

    exit_code = 0 if (out_path.is_file() and fatal is None) else 1
    if fatal is not None and out_path.is_file():
        # produced a figure but something in preparation failed: honest partial, exit 0
        exit_code = 0
    try:
        result_obj = result_mod.build_result(req, plan, pf, export_info, artifacts, exit_code=exit_code)
        if fatal is not None:
            status = result_obj.get("status")
            result_obj["status"] = "partial" if not (status == "success" and out_path.is_file()) else status
            result_obj.setdefault("uncertainty", []).append("fatal: " + fatal)
        result_mod.write_json(out_dir / "result.json", result_obj)
        for extra in extra_results:
            result_mod.write_json(out_dir / extra, result_obj)
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        # ensure at least a result.json exists
        result_mod.write_json(out_dir / "result.json", {
            "case_id": req.case_id if req else "unknown",
            "status": "partial",
            "skill": SKILL_NAME, "skill_version": SKILL_VERSION,
            "outputs": {"figure": str(out_path), "preflight": str(preflight_path),
                        "result": str(out_dir / "result.json")},
            "output_contract": {},
            "uncertainty": [f"result construction failed: {type(exc).__name__}: {exc}"],
        })

    # clean our temporary work directory (never /app/work or a user-specified work dir)
    if args.work_dir is None and not os.environ.get("WORK_DIR") and str(work_dir).startswith(tempfile.gettempdir()):
        shutil.rmtree(work_dir, ignore_errors=True)

    summary = {
        "case_id": req.case_id if req else None,
        "skill": SKILL_NAME,
        "status": result_obj.get("status") if 'result_obj' in locals() else "partial",
        "all_pass": (pf or {}).get("all_pass"),
        "failed_checks": (pf or {}).get("failed_checks"),
        "figure": str(out_path) if out_path.is_file() else None,
        "preflight": str(preflight_path),
        "result": str(out_dir / "result.json"),
        "exit_code": exit_code,
    }
    print(json.dumps(summary, ensure_ascii=False))
    if fatal:
        print(f"export_artwork.py: {fatal}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
