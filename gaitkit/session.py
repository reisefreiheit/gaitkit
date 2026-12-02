"""Run a whole session: pose (cached) -> per-view cycles -> per-speed summary, curves and timing."""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import numpy as np
from . import METHOD_VERSION
from .config import Session
from .pose import run_pose, DEFAULT_MODEL
from .signals import body
from .analysis import cycles_for_view, merge, summarise, curve
from .timing import timing


def analyse_session(sess: Session, cache_dir: Path, model: str = DEFAULT_MODEL, device: str | None = None):
    by_speed_view = defaultdict(list)       # (speed, view) -> [ViewCycles]
    timing_pairs = defaultdict(list)       # speed -> [(yl, yr)]
    fps_of = {}
    for clip in sess.clips:
        if not clip.file.exists():
            raise FileNotFoundError(f"video not found: {clip.file}")
        kp = run_pose(clip.file, fps=clip.fps, crop=clip.crop, model=model, device=device, cache_dir=cache_dir)
        B = body(kp, clip.mirrored, clip.roll_deg)
        n = len(kp)
        fps_of[clip.speed] = clip.fps
        for view in ("rear", "front"):
            segs = [s for s in clip.segments if s.view == view]
            if not segs:
                continue
            good = np.zeros(n, bool)
            for s in segs:
                a, b = int(s.start * clip.fps), min(n, int(s.end * clip.fps))
                good[a:b] = True
                timing_pairs[clip.speed].append((B["L"]["A"][a:b, 1], B["R"]["A"][a:b, 1]))
            by_speed_view[(clip.speed, view)].append(cycles_for_view(B, good, view, clip.mirrored, clip.fps))
    results = {}
    for speed in dict.fromkeys(c.speed for c in sess.clips):
        views = {v: merge(by_speed_view[(speed, v)]) for v in ("rear", "front") if by_speed_view[(speed, v)]}
        summ = {v: summarise(vc) for v, vc in views.items()}
        curves = {v: {s: curve(vc, s) for s in "LR"} for v, vc in views.items()}
        curves_abs = {v: {s: curve(vc, s, absolute=True) for s in "LR"} for v, vc in views.items()}
        results[speed] = dict(views=views, summary=summ, curves=curves, curves_abs=curves_abs,
                              timing=timing(timing_pairs[speed], fps_of[speed]))
    return results


def rows(sess: Session, results: dict) -> dict:
    """Flatten results into the dashboard's row format."""
    summary, curves, tim = [], [], []
    for speed, r in results.items():
        S = r["summary"]; vs = list(S)
        corr_label = "Corrected (rear + front averaged)" if len(vs) == 2 else f"{vs[0].capitalize()} only (no opposite view)"

        def add(metric, l, rr, note, view):
            summary.append(dict(key=f"{metric} | {speed} | {view}", session=sess.date, metric=metric, speed=speed,
                                view=view, left=round(l, 1), right=round(rr, 1), diff=round(l - rr, 1), note=note,
                                method=METHOD_VERSION))
        def g(k, s):      # mean over the views that have this measure
            vals = [S[v][s][k] for v in vs if np.isfinite(S[v][s][k])]
            return float(np.mean(vals)) if vals else float("nan")
        trunk_views = [v for v in vs if np.isfinite(S[v]["L"]["trunk_to_stance"])]
        se = lambda k: max(float(np.sqrt(sum(S[v][s][k] ** 2 for v in vs)) / len(vs)) for s in "LR")
        nL = sum(S[v]["L"]["n"] for v in vs); nR = sum(S[v]["R"]["n"] for v in vs)
        absolute = sess.fixed_camera and len(vs) == 2
        if absolute:
            st = float(np.mean([S[v]["static"] for v in vs])); tilt = (S["rear"]["static"] - S["front"]["static"]) / 2
            summary.append(dict(key=f"Pelvic obliquity, steady (°) | {speed} | {corr_label}", session=sess.date,
                                metric="Pelvic obliquity, steady (°)", speed=speed, view=corr_label, left=None, right=None,
                                diff=round(st, 1), note=f"+ = left hip higher, averaged over the whole walk; camera tilt removed ({tilt:+.1f}°)",
                                method=METHOD_VERSION))
            add("Swing-side pelvis height, swing mean (°)", g("hike_abs", "L"), g("hike_abs", "R"),
                f"+ = swing side higher; absolute (steady tilt kept); ±{1.96 * se('hike_abs_se'):.1f}° 95% per side; n={nL}/{nR} strides", corr_label)
        add("Swing-side pelvis height, dynamic only (°)", g("hike", "L"), g("hike", "R"),
            f"Steady tilt removed, so a one-sided offset barely shows here; ±{1.96 * se('hike_se'):.1f}° 95% per side; n={nL}/{nR} strides", corr_label)
        if trunk_views:
            tv = corr_label if len(trunk_views) == len(vs) else f"{trunk_views[0].capitalize()} only (shoulders hidden in the other view)"
            add("Trunk lean toward stance leg (°)", g("trunk_to_stance", "L"), g("trunk_to_stance", "R"),
                "Single support (15–45% of that leg's stride); dynamic only", tv)
        add("Stance foot distance from pelvis centre (% hip width)", g("stance_foot_dist", "L"), g("stance_foot_dist", "R"),
            "Smaller = pelvis more over that foot; sensitive to camera position", corr_label)
        add("Hip abduction, stride mean (°)", g("hip_abd", "L"), g("hip_abd", "R"),
            f"+ = abduction; thigh vs pelvis line, so camera tilt cancels; ±{1.96 * se('hip_abd_se'):.1f}° 95% per side; n={nL}/{nR} strides", corr_label)
        add("Hip abduction, stance 0–60% (°)", g("hip_abd_stance", "L"), g("hip_abd_stance", "R"), "+ = abduction; that leg's stance", corr_label)
        add("Hip abduction, swing 62–100% (°)", g("hip_abd_swing", "L"), g("hip_abd_swing", "R"), "+ = abduction; that leg's swing", corr_label)
        if len(vs) == 2:
            for v in vs:
                if absolute:
                    add("Swing-side pelvis height, swing mean (°)", S[v]["L"]["hike_abs"], S[v]["R"]["hike_abs"], "Single view, before averaging (includes camera tilt)", v.capitalize() + " only")
                add("Swing-side pelvis height, dynamic only (°)", S[v]["L"]["hike"], S[v]["R"]["hike"], "Single view, before averaging", v.capitalize() + " only")
                add("Stance foot distance from pelvis centre (% hip width)", S[v]["L"]["stance_foot_dist"], S[v]["R"]["stance_foot_dist"], "Single view, before averaging", v.capitalize() + " only")
                add("Hip abduction, stride mean (°)", S[v]["L"]["hip_abd"], S[v]["R"]["hip_abd"], f"Single view: biased by view-dependent effects, quote the averaged row; ±{1.96 * max(S[v][s]['hip_abd_se'] for s in 'LR'):.1f}° 95% per side", v.capitalize() + " only")
        for kind, key in (("absolute", "curves_abs"), ("dynamic", "curves")):
            if kind == "absolute" and not absolute:
                continue
            for s in "LR":
                ms = [r[key][v][s] for v in vs]
                m = np.mean([x[0] for x in ms], 0); e = np.sqrt(sum(x[1] ** 2 for x in ms)) / len(ms)
                for i in range(0, 101, 2):
                    curves.append(dict(session=sess.date, speed=speed, kind=kind, side="Left" if s == "L" else "Right", pct=i,
                                       value=round(float(m[i]), 2), se=round(float(e[i]), 2)))
        t = r["timing"]
        if t:
            tim.append(dict(key=f"{speed} | Video (gaitkit)", session=sess.date, speed=speed, source="Video (gaitkit)",
                            stride_ms=round(t["stride_ms"]), cadence=round(t["cadence"], 1), step_L_ms=round(t["step_L_ms"]),
                            step_R_ms=round(t["step_R_ms"]), step_diff_pct=round(t["step_diff_pct"], 1)))
    return dict(summary=summary, curves=curves, timing=tim)
