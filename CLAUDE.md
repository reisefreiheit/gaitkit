# gaitkit — notes for Claude Code

Eric's treadmill gait analysis. He is technical (product lead, hardware/software background, not a
clinician) and expects mechanistic explanations and honest uncertainty. Context: possible lateral trunk
shift / pelvic asymmetry, tracked across clinic sessions (AHI clinic, rear+front passes by one fixed
camera) and gym phone sessions.

## Rules

- **Method version.** Any change that could move a number: bump `METHOD_VERSION` in
  `gaitkit/__init__.py`, re-run every session (`gaitkit run sessions/*.toml`), and say which numbers
  moved (old -> new). Never compare numbers made by different method versions without saying so.
- **Tests first.** `pytest -q` must pass. When changing a convention (signs, sides, heel-strike
  detection, windows), add a case to `tests/test_synthetic.py` that fails before the change.
- **Which pelvis number to quote.** For fixed-camera clinic sessions, the absolute measures (steady
  obliquity, swing mean) are the headline. The dynamic-only measure hides steady tilt and one-sided
  differences; never read its small L-R as "symmetric". Phone sessions with separate cameras have no
  absolute measure: say so rather than substituting the dynamic one.
- **Sides.** Rear view: subject's left on image left. Front view (direct camera): subject's left on
  image right. Mirror video: left on image left, and the pose model's labels are swapped (`mirrored = true`).
  A mirror shows up as reversed text (e.g. the treadmill logo).
- **Segments.** Choose from a contact sheet (`gaitkit sheet`). Clinic videos: ~0.5-1.5 s intro, rear pass
  with an overlay section in the middle (exclude it), then front pass with an overlay section (exclude it).
  Check every video; don't assume October's timings match December's.

## Clinic report frames

`gaitkit frames` makes 4 montages per speed (16 dorsal-camera frames: each phase, LT = walking away /
posterior camera, RT = facing / anterior camera) and a CSV template. Read the burned-in labels into the
CSV: Trunk Lat Flexion, Pelvic Obliquity (LT frames only) and Hüfte Abduktion LT/RT. Some signs sit under a
joint marker: leave `deg` empty and write e.g. "Sign hidden under joint marker (magnitude 1)" in `note`.
All labels say "RT" whatever their sign; the software's sign convention is not stated. Hip abduction is a
relative angle (pelvis line vs thigh), so camera tilt drops out of it. Run `gaitkit check-frames` after.

## Dashboards

The `out/<session>/*.json` files are `{rows, meta}` with the analysis code and session file in `meta`,
ready to attach to a Claude Data dashboard. Row keys: `metric | speed | view`.
