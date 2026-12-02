# Filming checklist

What limits the numbers today: the hips are ~85 px apart (1° of tilt ≈ 1.5 px), the hip keypoints sit
under loose shorts, camera tilt is unknown in single-view sessions, and each pass gives only ~14 strides
per side (±0.4–0.7°). Each item below attacks one of those. Priority order: **1 and 2 first.**

## Before the session

- [ ] **Clothing:** tight shorts or leggings, fitted top (tucked in or short enough to show the waistband).
- [ ] **Markers** (~2 cm round stickers, high contrast against the clothing, e.g. white on black):
  - [ ] Rear: left and right PSIS (the two dimples at the back of the pelvis)
  - [ ] Front: left and right ASIS (the bony points at the front of the hips)
  - [ ] Trunk: C7 (bony bump at the base of the neck) and sacrum (midline, between the PSIS)
  - Note: gaitkit doesn't track markers yet. The videos still work with pose tracking, and markers make
    a precise tracker possible later.
- [ ] **Shoes:** same pair as the session you want to compare against (note which).
- [ ] **Clinic:** ask for the **raw camera files** (full resolution, full frame rate, no angle overlay)
  in addition to the report PDF. December's export was 720×1280 with overlays covering ~⅓ of each pass.

## Camera setup

- [ ] **Tripod, not handheld.** Pelvis height, square-on, centred on the treadmill midline.
- [ ] **Do not move or touch the camera** between the walking-away and facing passes (this is what lets
  gaitkit cancel camera tilt).
- [ ] **Frame tight:** waist to feet fills the frame. Stand the camera farther back and zoom in rather
  than going close with a wide lens. Target **≥ 250 px between the hips**.
- [ ] **4K, 60 fps** (or higher), **fast shutter** (1/500 s or faster) and bright, even light, so feet
  and markers don't blur.
- [ ] **Level reference in frame,** in the plane of the pelvis: a laser-level line on the wall behind,
  or a plumb line hanging beside the treadmill. Lets a single view give an absolute tilt.
- [ ] **Record the setup:** photo of the tripod position, camera height and distance to the treadmill,
  so the next session can repeat it.

## Recording sequence

Per speed, in the same order every session (4.5 km/h, then 6 km/h):

1. [ ] **Warm up** 2–3 min at the speed before recording.
2. [ ] **Standing, facing away:** 10 s, still, feet hip-width, arms relaxed.
3. [ ] **Walking, facing away:** 60–90 s continuous. Eyes ahead, no watch-checking or phone.
4. [ ] **Standing, facing the camera:** 10 s.
5. [ ] **Walking, facing the camera:** 60–90 s continuous.

Say the speed out loud, or show a card, at the start of each clip so files can be matched later.

## Afterwards

- [ ] Copy videos to `videos/`, PDFs to `reports/`, and note shoe, speed, incline, time of day and
  anything unusual (stiffness, recent stretching) in the session file's `notes`.
- [ ] `gaitkit sheet` each clip and choose segments at 0.1 s precision. Skip turnarounds, overlays and
  anything where an arm is raised.
- [ ] If there was a level reference, measure the camera tilt from it and set `roll_deg`.

## Keep constant between sessions

Camera position and height · shoes · speed order · warm-up · roughly the same time of day.
