"""Clinic 'Markerless POI Gait Report' PDFs: pull the phase frames and make a label sheet + CSV template.

The report shows, for each of 8 phases, four 720x1280 frames in this order:
left-side phases (dorsal camera, side camera), right-side phases (dorsal camera, side camera).
For left-side phases you walk away from the dorsal camera ('posterior'); for right-side phases you face it
('anterior'). The angle labels are burned into the pictures, so they are read by eye (or by Claude reading
the montage images) into the CSV template. Some signs are hidden under a joint marker: leave deg blank and
write the magnitude in note.
"""
from __future__ import annotations
import csv
from pathlib import Path
from PIL import Image, ImageDraw

PHASES = ["Initial Contact", "Loading Response", "Mid Stance", "Terminal Stance",
          "Pre-Swing", "Initial Swing", "Mid Swing", "Terminal Swing"]
SHORT = ["IC", "LR", "MSt", "TSt", "PSw", "ISw", "MSw", "TSw"]
MEASURES = [("Trunk lateral flexion (label RT)", ""), ("Pelvic obliquity (label RT)", ""),
            ("Hip abduction L", "L"), ("Hip abduction R", "R")]


def extract_frames(pdf: Path, out_dir: Path) -> list[Path]:
    import pymupdf as fitz
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf); paths = []
    for page in doc:
        # The PDF stores images in no particular order: place each by where it sits on the page
        # (rows top to bottom, then left to right) so frames line up with the phase headers.
        placed = []
        for img in page.get_images(full=True):
            if (img[2], img[3]) != (720, 1280):
                continue
            for r in page.get_image_rects(img[0]):
                placed.append((r.y0, r.x0, img[0]))
        placed.sort()
        rows: list[list] = []
        for y, x, xref in placed:
            if rows and y - rows[-1][0][0] < 50:
                rows[-1].append((y, x, xref))
            else:
                rows.append([(y, x, xref)])
        ordered = [xref for row in rows for _, _, xref in sorted(row, key=lambda t: t[1])]
        for xref in ordered:
            pix = fitz.Pixmap(doc, xref)
            if pix.n > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            p = out_dir / f"frame_{len(paths):02d}.png"; pix.save(p); paths.append(p)
    if len(paths) != 32:
        raise ValueError(f"{pdf.name}: expected 32 phase frames, found {len(paths)}; check the report layout")
    return paths


def label_sheets(frames: list[Path], out_dir: Path, speed: str) -> list[Path]:
    """Montages of the dorsal-camera frames, label region enlarged, 4 per image."""
    items = []
    for k, ph in enumerate(SHORT):
        items.append((f"{speed} {ph} LT", frames[4 * k]))
        items.append((f"{speed} {ph} RT", frames[4 * k + 2]))
    out = []
    for j in range(0, 16, 4):
        sheet = Image.new("RGB", (2 * 1080, 2 * 825), "white")
        for i, (lab, f) in enumerate(items[j:j + 4]):
            im = Image.open(f).crop((0, 250, 720, 800)).resize((1080, 825), Image.LANCZOS)
            d = ImageDraw.Draw(im); d.rectangle((0, 0, 300, 40), fill="yellow"); d.text((5, 5), lab, fill="black", font_size=30)
            sheet.paste(im, ((i % 2) * 1080, (i // 2) * 825))
        p = out_dir / f"labels_{j // 4}.png"; sheet.save(p); out.append(p)
    return out


def template(out_csv: Path, session: str, speed: str, source: str):
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["session", "trial", "phase", "report_side", "frontal_camera", "measure", "limb", "deg", "note", "source"])
        for ph in PHASES:
            for side, cam in (("LT", "posterior"), ("RT", "anterior")):
                for m, limb in MEASURES:
                    if m.startswith("Pelvic") and side == "RT":
                        continue       # the facing-camera frames carry no pelvic obliquity label
                    w.writerow([session, speed, ph, side, cam, m, limb, "", "", source])


def check(csv_path: Path) -> list[str]:
    problems = []
    for r in csv.DictReader(open(csv_path)):
        if r["deg"] == "" and not r["note"]:
            problems.append(f"{r['trial']} {r['phase']} {r['report_side']} {r['measure']}: empty, no note")
        elif r["deg"] != "":
            try:
                float(r["deg"])
            except ValueError:
                problems.append(f"{r['trial']} {r['phase']} {r['report_side']} {r['measure']}: not a number ({r['deg']!r})")
    return problems
