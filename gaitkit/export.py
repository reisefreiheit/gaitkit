"""Write dashboard-ready JSON ({rows, meta}) and a quick PNG of the pelvis curves."""
from __future__ import annotations
import json
from pathlib import Path
from . import METHOD_VERSION

PKG = Path(__file__).parent
CODE_FILES = ["analysis.py", "signals.py", "timing.py", "session.py", "pose.py"]


def meta(session_file: Path) -> list[dict]:
    code = "\n\n".join(f"# ---- gaitkit/{f} ----\n" + (PKG / f).read_text() for f in CODE_FILES)
    return [dict(label="gaitkit method", value=METHOD_VERSION),
            dict(label="session config", value=session_file.read_text(), type="code", lang="toml"),
            dict(label="gaitkit code", value=code, type="code", lang="python")]


def write(out_dir: Path, session_file: Path, data: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    m = meta(session_file)
    for name in ("summary", "curves", "timing"):
        (out_dir / f"{name}.json").write_text(json.dumps(dict(rows=data[name], meta=m), ensure_ascii=False))


def plot(out_dir: Path, data: dict):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    speeds = list(dict.fromkeys(r["speed"] for r in data["curves"]))
    fig, axs = plt.subplots(1, len(speeds), figsize=(5 * len(speeds), 3.4), squeeze=False)
    for ax, sp in zip(axs[0], speeds):
        for side, c in (("Left", "C0"), ("Right", "C1")):
            kinds = {x["kind"] for x in data["curves"] if x["speed"] == sp}
            kind = "absolute" if "absolute" in kinds else "dynamic"
            r = [x for x in data["curves"] if x["speed"] == sp and x["side"] == side and x["kind"] == kind]
            p = [x["pct"] for x in r]; v = [x["value"] for x in r]; e = [1.96 * x["se"] for x in r]
            ax.fill_between(p, [a - b for a, b in zip(v, e)], [a + b for a, b in zip(v, e)], color=c, alpha=.15)
            ax.plot(p, v, c, label=side)
        ax.axhline(0, color="k", lw=.5); ax.axvline(60, color="k", ls=":", lw=.8)
        ax.set_title(f"{sp}: swing-side pelvis height ({kind})"); ax.set_xlabel("% stride from heel strike"); ax.set_ylabel("°")
        ax.legend()
    fig.suptitle(f"method {METHOD_VERSION}", fontsize=8); fig.tight_layout()
    fig.savefig(out_dir / "pelvis_curves.png", dpi=110)
