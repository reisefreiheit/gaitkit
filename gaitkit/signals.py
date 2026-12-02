"""Keypoint clean-up: confidence masking, gap filling, smoothing, side mapping, roll correction."""
from __future__ import annotations
import numpy as np
from scipy.signal import savgol_filter

# COCO indices as the model labels them (anatomically, assuming a non-mirrored image)
COCO = {"L": dict(S=5, H=11, K=13, A=15), "R": dict(S=6, H=12, K=14, A=16)}


def joint(kp: np.ndarray, i: int, min_conf: float = 0.5, min_coverage: float = 0.5) -> np.ndarray:
    """Smoothed track of one keypoint; all-NaN if it is confidently seen in under min_coverage of frames
    (e.g. shoulders hidden behind a treadmill console)."""
    a = kp[:, i, :2].astype(float).copy()
    ok = kp[:, i, 2] >= min_conf
    if ok.mean() < min_coverage:
        return np.full_like(a, np.nan)
    a[~ok] = np.nan
    for j in range(2):
        v = a[:, j]; m = np.isnan(v)
        if m.all():
            continue
        if m.any():
            v[m] = np.interp(np.flatnonzero(m), np.flatnonzero(~m), v[~m])
        a[:, j] = savgol_filter(v, 7, 2)
    return a


def body(kp: np.ndarray, mirrored: bool, roll_deg: float = 0.0) -> dict:
    """Subject-side joint tracks {'L': {S,H,K,A}, 'R': {...}} in image pixels.

    In a mirrored video the model's 'left' is the subject's right, so the labels are swapped.
    roll_deg rotates coordinates to undo a known camera roll.
    """
    th = np.radians(-roll_deg)
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    out = {}
    for side in "LR":
        model_side = ("R" if side == "L" else "L") if mirrored else side
        out[side] = {j: joint(kp, idx) @ R.T for j, idx in COCO[model_side].items()}
    return out
