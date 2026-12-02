"""Synthetic walker with known pelvis behaviour, filmed from behind and from the front by one fixed camera.

Checks the conventions the analysis relies on:
- absolute measures recover a steady pelvic tilt and a left/right difference, and camera roll cancels
  when rear and front passes are averaged;
- the dynamic measure removes a steady tilt (and so hides a one-sided offset);
- heel strikes are found from ankle height in both views; step timing is symmetric for a symmetric walker;
- mirrored video swaps sides correctly.
"""
import numpy as np
import pytest
from gaitkit.signals import body
from gaitkit.analysis import cycles_for_view, merge, summarise
from gaitkit.timing import timing

FPS, P, N = 30, 33.0, 420


def walker(view, static=0.0, hike_L=0.0, hike_R=0.0, roll=0.0, mirrored=False, abd_L=0.0, abd_R=0.0, vertical_thighs=False):
    """abd_L/abd_R: hip abduction (deg, + = knee away from midline) relative to the pelvis-line normal.
    vertical_thighs: thighs hang straight down in the image instead (so a pelvic tilt shows as hip ab/adduction)."""
    t = np.arange(N)
    phL = (t / P) % 1.0; phR = (t / P + 0.5) % 1.0
    win = lambda ph: np.where((ph > 0.62), np.sin(np.pi * (ph - 0.62) / 0.38) ** 2, 0.0)   # swing bump
    theta = np.radians(static + hike_L * win(phL) - hike_R * win(phR))     # + = left hip higher
    hw, x0, y0 = 40.0, 360.0, 500.0
    left_on_left = True if view == "rear" else mirrored
    sx = -1 if left_on_left else 1                 # image x direction of the subject's left
    P_ = {}
    for side, s in (("L", 1), ("R", -1)):
        hx = x0 + sx * s * hw; hy = y0 - s * hw * np.sin(theta)
        ph = phL if side == "L" else phR
        # ankle height: heel strike (phase 0) = farthest from camera; rear: highest in image, front: lowest
        ay = 900 + (-30 if view == "rear" else 30) * np.cos(2 * np.pi * ph)
        P_[side] = dict(H=np.c_[np.full(N, hx), hy], A=np.c_[np.full(N, hx), ay],
                        K=np.c_[np.full(N, hx), (hy + ay) / 2], S=np.c_[np.full(N, hx), hy - 300])
    if not vertical_thighs:
        # knee = hip + 200 px along the pelvis's downward normal, rotated by the abduction angle toward lateral
        u = P_["L"]["H"] - P_["R"]["H"]; u = u / np.linalg.norm(u, axis=1, keepdims=True)   # toward subject's left
        nrm = np.c_[-u[:, 1], u[:, 0]]; nrm *= np.sign(nrm[:, 1:2])                         # pelvis normal, pointing down
        for side, lat, ab in (("L", u, abd_L), ("R", -u, abd_R)):
            a = np.radians(ab)
            P_[side]["K"] = P_[side]["H"] + 200 * (np.cos(a) * nrm + np.sin(a) * lat)
    th = np.radians(roll); R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    kp = np.zeros((N, 17, 3)); kp[:, :, 2] = 1.0
    idx = {"L": dict(S=5, H=11, K=13, A=15), "R": dict(S=6, H=12, K=14, A=16)}
    for side in "LR":
        lab = ("R" if side == "L" else "L") if mirrored else side      # how the model would label it
        for j, i in idx[lab].items():
            kp[:, i, :2] = (P_[side][j] - [x0, y0]) @ R.T + [x0, y0]
    return kp


def run(view, mirrored=False, **kw):
    kp = walker(view, mirrored=mirrored, **kw)
    B = body(kp, mirrored)
    good = np.ones(N, bool); good[:5] = good[-5:] = False
    return cycles_for_view(B, good, view, mirrored, FPS), B


def pass_avg(**kw):
    r, _ = run("rear", **kw); f, _ = run("front", **kw)
    sr, sf = summarise(r), summarise(f)
    avg = lambda k, s: (sr[s][k] + sf[s][k]) / 2
    return dict(static=(sr["static"] + sf["static"]) / 2, absL=avg("hike_abs", "L"), absR=avg("hike_abs", "R"),
                dynL=avg("hike", "L"), dynR=avg("hike", "R"), n=sr["L"]["n"])


def test_strides_found():
    assert pass_avg()["n"] >= 10


def test_steady_tilt_survives_absolute_and_vanishes_in_dynamic():
    r = pass_avg(static=2.0)
    assert r["static"] == pytest.approx(2.0, abs=0.05)
    assert r["absL"] - r["absR"] == pytest.approx(4.0, abs=0.1)     # +2 on the left swing, -2 on the right
    assert abs(r["dynL"] - r["dynR"]) < 0.1


def test_camera_roll_cancels_in_pass_average():
    a = pass_avg(static=1.0, hike_L=3.0, hike_R=1.0, roll=0.0)
    b = pass_avg(static=1.0, hike_L=3.0, hike_R=1.0, roll=2.5)
    assert b["static"] == pytest.approx(a["static"], abs=0.05)
    assert (b["absL"] - b["absR"]) == pytest.approx(a["absL"] - a["absR"], abs=0.1)


def test_single_view_absolute_is_biased_by_roll():
    r0, _ = run("rear", static=0.0); r1, _ = run("rear", static=0.0, roll=2.0)
    assert abs(summarise(r1)["static"] - summarise(r0)["static"]) > 1.5


def test_one_sided_hike_shows_in_absolute_more_than_dynamic():
    r = pass_avg(hike_L=3.0, hike_R=0.0)
    assert r["absL"] - r["absR"] > 2 * abs(r["dynL"] - r["dynR"])
    assert r["absL"] > 0.5


def test_mirrored_front_view_matches_direct_front_view():
    d = summarise(run("front", static=1.5, hike_L=2.0)[0])
    m = summarise(run("front", mirrored=True, static=1.5, hike_L=2.0)[0])
    assert m["static"] == pytest.approx(d["static"], abs=0.05)
    assert m["L"]["hike_abs"] == pytest.approx(d["L"]["hike_abs"], abs=0.1)


def test_symmetric_timing():
    _, B = run("rear")
    t = timing([(B["L"]["A"][:, 1], B["R"]["A"][:, 1])], FPS)
    assert t["stride_ms"] == pytest.approx(P / FPS * 1000, rel=0.02)
    assert abs(t["step_diff_pct"]) < 1.0


def test_hip_abduction_recovered_in_every_view_and_unaffected_by_roll():
    for view, mir in (("rear", False), ("front", False), ("front", True)):
        for roll in (0.0, 3.0):
            S = summarise(run(view, mirrored=mir, abd_L=4.0, abd_R=-1.0, static=1.0, roll=roll)[0])
            assert S["L"]["hip_abd"] == pytest.approx(4.0, abs=0.05), (view, mir, roll)
            assert S["R"]["hip_abd"] == pytest.approx(-1.0, abs=0.05), (view, mir, roll)


def test_pelvic_tilt_with_vertical_thighs_reads_as_adduction_on_the_high_side():
    # left hip 2 deg higher, thighs hanging straight down: left hip adducted, right abducted (Trendelenburg sign)
    S = summarise(run("rear", static=2.0, vertical_thighs=True)[0])
    assert S["L"]["hip_abd"] == pytest.approx(-2.0, abs=0.1)
    assert S["R"]["hip_abd"] == pytest.approx(2.0, abs=0.1)
