# FVTT Map Forge V2 implementation and milestone log

## Verified starting point (2026-09-10)

V1: 48 tests passed. Source GUI launched and screenshot inspected. Integration
self-test passed image/grid, portable project, crop geometry, PDF extraction and
rendering, Foundry 13 and 14 adapters. Evidence: test-output/v2-v1-baseline.*.
No live Foundry world is installed for the final import check.

## Existing architecture and integration decisions

MapImage owns original compressed bytes and a display preview. Project owns Grid,
Wall objects and metadata. MapWorkspace displays original-pixel scene coordinates;
WallInteraction creates deltas, WallCommand applies them through QUndoStack.
ProjectActions manages asynchronous IO and dirty state. SceneModel snapshots the
accepted geometry for the existing Foundry adapters. These systems are retained.

Add app/analysis with pure preprocessing, line proposals, heuristic classification,
cleanup, topology, doors and cave boundaries. Candidates wrap the existing Wall
model and carry confidence/evidence; candidate data never enters export until
accepted. GUI integration resides in a separate analysis controller and panel.
Review state lives in compact Project.metadata; undo restores review and geometry
together. Background jobs carry cancellation/progress and discard obsolete results.
Working-image transforms explicitly track each axis and region origin.

## Implementation order / verification gates

1. Analysis models, configurable preprocessing, debug export/preview.
2. Structural proposals: morphology, Hough edges, paired-edge centerlines.
3. Grid-pattern and small decorative-object classification.
4. Geometry cleanup: short/duplicate removal and collinear merging.
5. Bounded endpoint joining, intersections, network diagnostics.
6. Candidate review overlay, confidence selection, batch undo.
7. Region rectangle workflow using the same pipeline.
8. Gap diagnostics and undoable repair/ignore.
9. Experimental doors and manual wall/door/wall insertion.
10. Simplified cave contour boundaries.
11. Four presets and expandable advanced settings.
12. Cancellable workers, bounded cache and scaled analysis performance.
13. Original synthetic dataset, measured regression report, portable V2 build.

Each gate runs the automated suite and V1 self-test, launches a GUI feature probe,
and records the outcome below. Automated Qt interactions supplement screenshot
inspection; real human interaction and live Foundry import must not be claimed.
V1 release/ and FVTTMapForge-V1-Windows.zip are preserved; V2 uses release-v2/.

## Completion log

- Baseline: PASS (48 tests, six integration checks, visible GUI screenshot).
- M1 PASS: 50 tests; immutable-source preprocessing, region transforms and debug preview.
- M2 PASS: 51 tests; thick rectangle reduced to four centerlines. Fixed OpenCV 5 Hough array shape.
- M3 PASS: 53 tests; visible-grid overlap preservation and small-object classification.
- M4 PASS: 54 tests; collinear fitting/duplicate removal without filling doorway gaps.
- M5 PASS: 55 tests; cross/T junctions, parallel-wall protection and closed-network diagnostics.
- M6 PASS: 58 tests; real Qt review selection, batch accept/undo, reopen, cancellation.
- M7 PASS: 59 tests; mouse-drawn region and scaled original-coordinate bounds.
- M8 PASS: 61 tests; endpoint/T gap repair, ignore and undo.
- M9 PASS: 65 tests; experimental opening proposals, manual wall-door-wall drag and blocker removal.
- M10 PASS: 66 tests; simplified cave boundary with exactly one closed region.
- M11 PASS: 67 tests; four presets and parameter persistence before detection.
- M12 PASS: 68 tests; bounded immutable preprocessing cache and stale-job protection.
- M13 source gate PASS: 77 tests and GUI launch. Dataset evaluation exposed furniture
  border false positives and diagonal duplicate edges; both were corrected and
  the full regression suite rerun. Texture stress remains a documented limitation.

Each milestone's GUI capture and V1 integration report is in
test-output/milestone-NN/. Final feature-specific screenshots and portable reports
supplement these gates; none replace live Foundry acceptance.

- Final portable gate PASS (2026-09-11): eleven self-tests inside the final V2
  EXE, isolated PATH and actual automatic-detection GUI launch. V1 baseline hash
  remains unchanged. Windows ZIP is validated against the tested EXE hash.
