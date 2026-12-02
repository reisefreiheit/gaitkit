"""Gait measures from keypoint tracks.

Conventions
- Stride = heel strike (0%) to the next heel strike of the same foot. Heel strike is taken from
  ankle height in the image: when walking away from the camera (rear view) it is the foot's farthest
  point (highest in image); facing the camera (front view, direct or mirror) its nearest (lowest).
- Pelvis: obliquity = angle of the hip-hip line, + = left hip higher.
  Swing-side height for a leg = mean obliquity, signed so + = that leg's side higher, over its swing
  (62-100% of its own stride) AND over 12-50% of the other leg's stride; the two are averaged, which
  cancels most bias in where each foot's heel strike is detected. Two versions:
  * ABSOLUTE (hike_abs, static): raw obliquity. Camera roll adds +roll in the rear view and -roll in the
    front view (the subject's sides swap in the image), so averaging rear and front passes filmed by the
    SAME FIXED CAMERA cancels roll, lateral camera offset and the apparent tilt that pelvic rotation makes
    when the camera sits above hip height. A steady pelvic tilt and a true left/right difference survive.
    Only valid when the session says fixed_camera = true (clinic setup).
  * DYNAMIC (hike): a one-stride moving average is removed first. Works with any camera, but it also removes
    any steady tilt and most of a left/right difference that has the shape of one (a leg whose swing side
    sits higher throughout looks like a steady tilt). Use it for the shape of the curves and for sessions
    without a fixed camera; do not read its L-R difference as 'no asymmetry'.
- Trunk lean toward stance leg: shoulder-centre vs hip-centre angle, detrended like the pelvis,
  averaged over 15-45% of that leg's stride (single support).
- Stance-foot distance: |ankle x - pelvis-centre x| at 30% of the leg's stride, in % of hip width.
- Hip abduction: frontal-plane angle of the thigh (hip -> knee) from the pelvis line's downward normal,
  + = knee away from the midline (abduction), - = adduction. A relative angle (both lines rotate with the
  camera), so camera roll cancels within a single view. Other view-dependent biases do NOT cancel (where the
  hip keypoints land under clothing seen from behind vs in front, perspective, pelvic rotation): in the
  clinic sessions the rear and front L-R differ by up to ~3 deg and can move in opposite directions between
  sessions, so quote the rear+front average and treat single-view values as rough. Reported
  per leg as the mean over that leg's own stride, and over its stance (0-60%) and swing (62-100%). With the
  thighs hanging straight down, a pelvis that is higher on one side reads as adduction on that side.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import uniform_filter1d

SWING = (62, 100)       # own swing, % of own stride
SWING_OPP = (12, 50)    # the other leg's swing, % of this leg's stride
SINGLE_SUPPORT = (15, 45)
MIDSTANCE = 0.30


@dataclass
class ViewCycles:
    view: str
    period: float                           # frames per stride
    obl: dict = field(default_factory=dict)   # side -> (n, 101) detrended obliquity per own stride
    obl_raw: dict = field(default_factory=dict)  # side -> (n, 101) raw obliquity per own stride
    static: float = float("nan")              # mean raw obliquity over the used frames (+ = left higher)
    trunk: dict = field(default_factory=dict)
    dist: dict = field(default_factory=dict)  # side -> (n,)
    abd: dict = field(default_factory=dict)   # side -> (n, 101) hip abduction of that leg over its own stride
    abd_other: dict = field(default_factory=dict)  # side -> (n, 101) the OTHER leg's hip abduction over this leg's stride
    n_frames_used: int = 0


def stride_period(y: np.ndarray, good: np.ndarray, fps: int) -> int:
    yy = np.where(good, y - np.nanmean(y[good]), 0.0)
    n = len(yy)
    ac = np.correlate(yy, yy, "full")[n - 1:]
    lo, hi = int(0.5 * fps), int(2.0 * fps)       # strides between 0.5 and 2 s
    pk, _ = find_peaks(ac[lo:hi])
    if not len(pk):
        raise ValueError("no periodic gait signal found in the selected segments")
    return lo + int(pk[np.argmax(ac[lo:hi][pk])])


def cycles_for_view(B: dict, good: np.ndarray, view: str, mirrored: bool, fps: int) -> ViewCycles:
    LH, RH = B["L"]["H"], B["R"]["H"]
    hw = np.abs(LH[:, 0] - RH[:, 0]); pc = (LH + RH) / 2
    sc = (B["L"]["S"] + B["R"]["S"]) / 2
    # Is the subject's left on the image's left? rear: yes; front direct: no; front in a mirror: yes.
    left_on_left = (view == "rear") or mirrored
    fl = 1 if left_on_left else -1
    period = stride_period(B["L"]["A"][:, 1], good, fps)
    obl = np.degrees(np.arctan2(RH[:, 1] - LH[:, 1], hw))
    obl_d = obl - uniform_filter1d(obl, period, mode="nearest")
    trunk = fl * np.degrees(np.arctan2(sc[:, 0] - pc[:, 0], pc[:, 1] - sc[:, 1]))  # + = toward subject's right
    trunk_d = trunk - uniform_filter1d(trunk, period, mode="nearest")
    u = LH - RH; u = u / np.linalg.norm(u, axis=1, keepdims=True)          # unit vector toward subject's left
    nrm = np.c_[-u[:, 1], u[:, 0]]; nrm = nrm * np.sign(nrm[:, 1:2])        # pelvis-line normal, pointing down
    abd = {}
    for s_, lat in (("L", u), ("R", -u)):
        th = B[s_]["K"] - B[s_]["H"]
        abd[s_] = np.degrees(np.arctan2((th * lat).sum(1), (th * nrm).sum(1)))
    vc = ViewCycles(view=view, period=period, n_frames_used=int(good.sum()), static=float(np.nanmean(obl[good])))
    prom = 0.08 * np.nanmedian(hw[good])
    for s in "LR":
        ya = B[s]["A"][:, 1]
        sig = ya if view == "front" else -ya
        sig = np.where(good, sig, np.nanmin(sig[good]))
        hs, _ = find_peaks(sig, distance=int(period * 0.7), prominence=prom)
        O, OR, T, D, AB, ABo = [], [], [], [], [], []
        o_ = "R" if s == "L" else "L"
        for a, b in zip(hs[:-1], hs[1:]):
            if not (0.7 * period < b - a < 1.3 * period) or not good[a:b + 1].all():
                continue
            L = b - a; x = np.linspace(0, L, 101); t = np.arange(L + 1)
            O.append(np.interp(x, t, obl_d[a:b + 1])); OR.append(np.interp(x, t, obl[a:b + 1]))
            T.append(np.interp(x, t, trunk_d[a:b + 1]))
            AB.append(np.interp(x, t, abd[s][a:b + 1])); ABo.append(np.interp(x, t, abd[o_][a:b + 1]))
            m = a + int(MIDSTANCE * L)
            D.append(abs(B[s]["A"][m, 0] - pc[m, 0]) / hw[m] * 100)
        vc.obl[s] = np.array(O); vc.obl_raw[s] = np.array(OR); vc.trunk[s] = np.array(T); vc.dist[s] = np.array(D)
        vc.abd[s] = np.array(AB).reshape(-1, 101); vc.abd_other[s] = np.array(ABo).reshape(-1, 101)
    return vc


def merge(vcs: list[ViewCycles]) -> ViewCycles:
    """Pool cycles from several clips of the same view."""
    nf = [v.n_frames_used for v in vcs]
    out = ViewCycles(view=vcs[0].view, period=float(np.mean([v.period for v in vcs])),
                     n_frames_used=sum(nf), static=float(np.average([v.static for v in vcs], weights=nf)))
    cat = lambda arrs: np.concatenate([a for a in arrs if len(a)]) if any(len(a) for a in arrs) else np.zeros((0, 101))
    for s in "LR":
        out.obl_raw[s] = cat([v.obl_raw[s] for v in vcs])
        out.obl[s] = np.concatenate([v.obl[s] for v in vcs if len(v.obl[s])]) if any(len(v.obl[s]) for v in vcs) else np.zeros((0, 101))
        out.trunk[s] = np.concatenate([v.trunk[s] for v in vcs if len(v.trunk[s])]) if any(len(v.trunk[s]) for v in vcs) else np.zeros((0, 101))
        out.dist[s] = np.concatenate([v.dist[s] for v in vcs])
        out.abd[s] = cat([v.abd[s] for v in vcs]); out.abd_other[s] = cat([v.abd_other[s] for v in vcs])
    return out


def summarise(vc: ViewCycles) -> dict:
    sgn = {"L": 1, "R": -1}
    w = lambda a, r: a[:, r[0]:r[1] + 1].mean(1)
    out = {}
    for s, o in (("L", "R"), ("R", "L")):
        if len(vc.obl[s]) == 0 or len(vc.obl[o]) == 0:
            raise ValueError(f"{vc.view}: no complete strides found for one leg")
        own = sgn[s] * w(vc.obl[s], SWING)
        other = sgn[s] * w(vc.obl[o], SWING_OPP)
        est = np.r_[own, other]
        own_a = sgn[s] * w(vc.obl_raw[s], SWING)
        other_a = sgn[s] * w(vc.obl_raw[o], SWING_OPP)
        est_a = np.r_[own_a, other_a]
        tl = (1 if s == "R" else -1) * vc.trunk[s][:, SINGLE_SUPPORT[0]:SINGLE_SUPPORT[1] + 1].mean(1)  # NaN if shoulders unseen
        out[s] = dict(hike=float(np.mean([own.mean(), other.mean()])),
                      hike_se=float(est.std(ddof=1) / np.sqrt(len(est))),
                      hike_abs=float(np.mean([own_a.mean(), other_a.mean()])),
                      hike_abs_se=float(est_a.std(ddof=1) / np.sqrt(len(est_a))),
                      trunk_to_stance=float(tl.mean()),
                      stance_foot_dist=float(vc.dist[s].mean()),
                      hip_abd=float(vc.abd[s].mean()),
                      hip_abd_se=float(vc.abd[s].mean(1).std(ddof=1) / np.sqrt(len(vc.abd[s]))),
                      hip_abd_stance=float(vc.abd[s][:, :61].mean()),
                      hip_abd_swing=float(vc.abd[s][:, SWING[0]:SWING[1] + 1].mean()),
                      n=int(len(own)))
    out["static"] = vc.static
    return out


def curve(vc: ViewCycles, side: str, absolute: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Swing-side pelvis height over the leg's own stride: mean and standard error, 101 points."""
    a = (1 if side == "L" else -1) * (vc.obl_raw[side] if absolute else vc.obl[side])
    return a.mean(0), a.std(0, ddof=1) / np.sqrt(len(a))
