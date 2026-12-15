# V2 validation and evidence boundaries

2026-09-10. All features run locally with OpenCV, NumPy, Pillow and existing Qt.
No cloud calls or model downloads. V1 release files are retained separately.

## Completed source checks

- 77 automated tests: V1 image/PDF/grid/manual editor/project/export regressions,
  V2 original-pixel transforms, centerlines, grid/furniture rejection, merging,
  intersections, cave closure, cancellation/cache, review acceptance/rejection,
  batch undo, saved pending candidates/settings, regional mouse selection,
  gap repair/ignore, manual door drag, and blocking-wall removal in either
  acceptance order.
- Eight original CC0 synthetic fixtures with authored wall/door ground truth.
  Seven structural categories have executable regression floors (coverage ≥90%,
  false-positive sampled length ≤15%). The painted texture stress fixture is
  measured but does not meet a useful coverage threshold.
- Source integration self-test includes five V2 checks in addition to six V1
  checks; candidate persistence and Foundry 13/14 export use the same models.
- GUI feature tests use actual Qt mouse events. Screenshots are captured from
  running native windows, not interface mockups. These are automated interactions,
  not a claim of human manual acceptance testing.

## Performance observations on this machine

Synthetic 4096×3072 and 12000×9000 maps analyzed at 2400×1800. Initial measurements:
0.34 s / 0.95 s analysis, cached rerun 0.07 s / 0.08 s, source load 0.27 s / 1.42 s.
These were simple enlarged structural fixtures and are not worst-case timings.
See test-output/analysis-performance.json for stage timings. Working area ≤10 Mpx,
preprocessing cache ≤64 MiB / two entries, debug images longest edge ≤1600 px.
Candidate proposals are capped at 1800; pathological intersections abort with a
region-reduction message. Cancellation is cooperative between stages/loops; an
individual image decode/OpenCV kernel cannot be interrupted mid-call.

## Known limits

- Furniture and text rejection is geometric, not semantic. Connected furniture,
  low-contrast terrain and outlines can still confuse the detector.
- Hough endpoints can leave short spurs. Cave mode assumes a useful dark/light
  boundary; textured rock requires local redetection and manual repair.
- Door gaps without symbols are intentionally low confidence; a ruins opening
  was a false door in the evaluation. Door leaves can be residual wall candidates.
- Closed-region counts assume a planar, split wall graph; diagnostic counts are
  estimates, not identified gameplay rooms.
- Portable binary verification is recorded separately in
  test-output/portable-v2-verification.json after the actual build.
- **No live Foundry world was available.** Official schema and shared export
  tests pass; actual movement/vision and door interaction in Foundry remains
  a user-side acceptance step. Do not call that final requirement verified.

## Native GUI inspection

The final Qt feature probe passed all six workflows; reviewed screenshots show
the normal review panel, orange door proposal, accepted V1-style walls, map-only,
walls-only, debug threshold overlay, cave contour, region rectangle, gap highlight
and advanced settings. Files: test-output/v2-ui/*.png and report.json.

The final V2 rebuild was verified on 2026-09-11: all eleven frozen integration
checks passed, followed by a real detection-window launch with Python/venv paths
removed. EXE SHA-256:
`cf764e62b2bd9f6f699056e5be8c6cced25badd4c2d30384723c1057b8fc246e`.
The original V1 EXE hash still matches the baseline exactly.
