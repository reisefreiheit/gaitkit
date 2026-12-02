# gaitkit

Treadmill gait analysis from ordinary video: pose tracking (YOLO11-pose), left/right pelvis, trunk and
step-timing measures, and JSON files in the format the Claude gait dashboards read.

Every session goes through the same code, and every output file records the method version
(`gaitkit --version`), so sessions stay comparable.

## Setup (MacBook, Apple Silicon)

```sh
# once: install uv (Python manager) if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

cd gaitkit
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
gaitkit device        # should print: mps  (the Apple GPU)
pytest -q             # 7 synthetic tests, ~1 s
```

The pose model (`yolo11m-pose.pt`, 40 MB) downloads on first use.

## A session, start to finish

0. Film it: see [FILMING.md](FILMING.md) for camera setup, clothing/markers and the recording sequence.
1. Put videos in `videos/` and clinic report PDFs in `reports/`.
2. Make a contact sheet and note the seconds of each clean rear/front pass (skip overlay sections,
   turnarounds and tracking glitches):
   `gaitkit sheet videos/<clip>.mp4`  -> `videos/<clip>_sheet.jpg`
3. Copy a file in `sessions/` and edit it (format below).
4. `gaitkit run sessions/<session>.toml --plot`
   -> `out/<session>/summary.json`, `curves.json`, `timing.json`, `pelvis_curves.png`
   Pose results are cached in `cache/`, so re-runs after a method change take seconds.
5. Clinic reports only: `gaitkit frames sessions/<session>.toml` writes the phase frames, 4 label
   montages and a CSV template per speed. Fill in the CSV from the montages (Claude Code can read the
   images), then `gaitkit check-frames out/<session>/frames_<speed>/report_frames.csv`.

To re-run everything after changing the method: `gaitkit run sessions/*.toml`.

## Session file

```toml
name = "Clinic, 2 Dec 2026"
date = "2026-12-02"
place = "AHI clinic"
fixed_camera = true     # rear and front passes filmed by the SAME camera that did not move (clinic setup)
notes = "..."

[report_pdf]            # optional, clinic only
"4.5 km/h" = "reports/....pdf"

[[clip]]
file = "videos/....mp4"
speed = "4.5 km/h"      # clips with the same speed are pooled
fps = 30                # analysis rate; 60 fps sources use every 2nd frame
mirrored = false        # true for video filmed in a mirror / mirrored selfie video
crop = [380, 380, 400, 800]   # optional [x, y, w, h]: enlarge a small subject before pose tracking
roll_deg = 0.0          # optional known camera tilt to undo
incline_pct = 0
  [[clip.segment]]
  view = "rear"         # rear = walking away from the camera, front = facing it (directly or in a mirror)
  start = 1.6           # seconds
  end = 5.0
```

## What the numbers mean

- **Pelvic obliquity, steady**: average tilt of the hip line over the whole walk, + = left hip higher.
  Only reported for `fixed_camera = true` sessions with both a rear and a front pass; averaging the two
  passes cancels camera tilt. The camera-tilt estimate is printed in the note.
- **Swing-side pelvis height, swing mean**: how high each leg's side of the pelvis sits while that leg
  swings, + = higher. Absolute (keeps any steady tilt); fixed-camera sessions only.
- **Swing-side pelvis height, dynamic only**: the same after removing each stride's average tilt. Works
  with any camera but hides a steady tilt and most one-sided differences, so a near-zero L-R here does
  **not** mean the pelvis is symmetric. Use it for the shape of the curves, and for phone sessions where
  nothing else is available.
- **Trunk lean toward stance leg**: sideways trunk movement during single support, steady lean removed.
- **Stance foot distance**: how far the stance foot sits from under the pelvis centre, % of hip width.
  Rear and front views often disagree by 10+ points; treat as rough.
- **Timing**: stride, cadence and step times from cross-correlating the two ankles (no event picking).
  Step L = right heel strike to left heel strike.

## Limits

2D video at modest resolution: in the clinic videos the hips are ~85 px apart, so 1° of pelvic tilt is
~1.5 px. Averages over 10-20 strides per leg are what make sub-degree values usable; single strides are
noise. Hip keypoints sit under clothing (loose shorts ride up with the swinging thigh).
