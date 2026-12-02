"""Stride and step timing by cross-correlating the two ankles' height signals (no event picking).

Step L = right heel strike -> left heel strike; step R = left heel strike -> right heel strike.
Uses each segment separately (needs at least ~3 strides per segment) and averages.
"""
from __future__ import annotations
import numpy as np
from scipy.signal import find_peaks

UPSAMPLE = 10


def segment_timing(yl: np.ndarray, yr: np.ndarray, fps: int):
    t = np.arange(len(yl)); tt = np.linspace(0, len(yl) - 1, len(yl) * UPSAMPLE)
    Li = np.interp(tt, t, yl - yl.mean()); Ri = np.interp(tt, t, yr - yr.mean())
    ac = np.correlate(Li, Li, "full")[len(Li) - 1:]
    pk, _ = find_peaks(ac)
    lo, hi = 0.6 * fps * UPSAMPLE, 2.0 * fps * UPSAMPLE      # walking strides: 0.6-2.0 s
    pk = [p for p in pk if lo < p < hi and ac[p] > 0]
    if not pk:
        return None
    per = max(pk, key=lambda p: ac[p])     # strongest repeat = one stride (not a half-stride harmonic)
    cc = np.correlate(Ri, Li, "full"); lags = np.arange(-len(Li) + 1, len(Li))
    m = (lags > 0) & (lags < per)
    d = lags[m][np.argmax(cc[m])]
    k = 1000 / (fps * UPSAMPLE)
    return per * k, d * k          # stride ms, L->R lag ms (= right step)


def timing(pairs: list[tuple[np.ndarray, np.ndarray]], fps: int) -> dict | None:
    res = [r for r in (segment_timing(a, b, fps) for a, b in pairs) if r]
    if not res:
        return None
    P = float(np.mean([r[0] for r in res])); D = float(np.mean([r[1] for r in res]))
    return dict(stride_ms=P, cadence=120000 / P, step_L_ms=P - D, step_R_ms=D,
                step_diff_pct=(D - (P - D)) / (P / 2) * 100, segments=len(res))
