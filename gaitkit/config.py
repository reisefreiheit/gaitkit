"""Session config (TOML). One file per recording session; see sessions/*.toml."""
from __future__ import annotations
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

VIEWS = ("rear", "front")


@dataclass
class Segment:
    view: str            # "rear" (walking away from camera) or "front" (facing camera)
    start: float         # seconds
    end: float           # seconds


@dataclass
class Clip:
    file: Path
    speed: str                       # label used to group clips, e.g. "4.5 km/h"
    segments: list[Segment]
    mirrored: bool = False           # filmed in a mirror / mirrored selfie video
    crop: list[int] | None = None    # [x, y, w, h] in source pixels, before pose
    fps: int = 30                    # analysis frame rate (source is subsampled to this)
    roll_deg: float = 0.0            # known camera roll to undo (deg, + = image rotated clockwise)
    incline_pct: float = 0.0


@dataclass
class Session:
    name: str
    date: str
    place: str
    notes: str
    clips: list[Clip]
    root: Path
    report_pdfs: dict[str, Path] = field(default_factory=dict)   # speed -> clinic report PDF
    fixed_camera: bool = False     # rear and front passes filmed by the same camera that never moved


def load_session(path: str | Path) -> Session:
    path = Path(path).resolve()
    d = tomllib.loads(path.read_text())
    root = path.parent.parent          # project root (sessions/ lives in it)
    clips = []
    for c in d.get("clip", []):
        segs = [Segment(s["view"], float(s["start"]), float(s["end"])) for s in c.get("segment", [])]
        for s in segs:
            if s.view not in VIEWS:
                raise ValueError(f"{path.name}: segment view must be one of {VIEWS}, got {s.view!r}")
            if s.end <= s.start:
                raise ValueError(f"{path.name}: segment end must be after start ({s})")
        clips.append(Clip(file=(root / c["file"]).absolute(), speed=c["speed"], segments=segs,
                          mirrored=bool(c.get("mirrored", False)), crop=c.get("crop") or None,
                          fps=int(c.get("fps", 30)), roll_deg=float(c.get("roll_deg", 0.0)),
                          incline_pct=float(c.get("incline_pct", 0.0))))
    pdfs = {k: (root / v).absolute() for k, v in d.get("report_pdf", {}).items()}
    return Session(name=d["name"], date=d["date"], place=d.get("place", ""), notes=d.get("notes", ""),
                   clips=clips, root=root, report_pdfs=pdfs, fixed_camera=bool(d.get("fixed_camera", False)))
