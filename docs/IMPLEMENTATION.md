# FVTT Map Forge V1 implementation record

## Before implementation (2026-09-09)

Runtime: isolated Python 3.12 environment; PySide6, PyMuPDF, OpenCV, Pillow,
NumPy. Offline desktop application; PyInstaller standalone Windows release.

Directory structure: `app/{ui,pdf,image,grid,walls,foundry,project,utils}`,
`tests`, `resources`, `docs`, `scripts`. Pure dataclasses own map coordinates;
QGraphicsView handles display transformations; individual undo commands mutate
the model. PDF and image analysis run in background workers. ZIP projects embed
the map, with versioned JSON. Foundry version mapping exists only in adapters.

## Plan and acceptance gates

1. Application skeleton, logging and main window: launch smoke test.
2. Image loading and view: synthetic map, navigation, original pixel coordinates.
3. Manual grid: live overlay, snapping and grid-drag checks.
4. Grid detector: repeated axis evidence, synthetic faint/occluded/no-grid tests.
5. Wall model: serialization and extensible properties.
6. Editor: connected chains, selection, endpoints, splitting and door conversion.
7. Undo commands: geometry/grid action round trips and GUI regression tests.
8. Projects: atomic portable save, reload without original source, invalid inputs.
9. PDF: page preview, embedded extraction, rendering and crop; visual inspection.
10. Export: intermediate scene and version adapter, coordinate/asset assertions.
11. Windows packaging: frozen self-test, actual GUI launch and release hashes.

Each milestone records its checks below before moving to the next one.

## Main risks and decisions

- Foundry 14 changes background data to embedded Levels. Official live docs
  identify API version 14.365; release list identifies latest stable 14.367.
  Never emit an old background field while labeling it native v14.
- A grid offset is not an arbitrary Scene grid.x/grid.y field. The adapter must
  express this through documented background placement and a common geometry
  translation, including every wall. Images must not be silently rescaled.
- Qt view coordinates and original map pixels are separate spaces. A cached
  reduced preview may be scaled in the scene, but model geometry stays full size.
- Grid periodicity is ambiguous on illustrated maps. Always expose confidence
  and manual adjustment; no claim that every map is detectable.
- PDF raster entries can be masks/duplicates/broken images. Isolate failures,
  preserve metadata and use page rendering for composite artwork.
- Large images and slow extraction must not block interaction; bound previews
  and analysis size, avoid full image copies on paint, pan or zoom.
- Without a licensed running Foundry instance, API/schema checks and generated
  import validation are evidence, not a claim of a successful real-world import.

## Milestone verification

M1: Python GUI launched successfully; window test passed (1 test).
M2: Imported original synthetic 1280×960 PNG in real GUI. Image/transform tests
passed (6 total); preview 4000×1000 -> 1000×250 kept original dimensions.
M3: Real GUI launched with live square overlay and manual controls. Seven tests
passed, including negative-offset snapping and grid serialization.
M4: Launched image workbench again; 12 tests passed. Synthetic normal/faint/
occluded JPEG grids recovered spacing and phase; blank/noise scored low.
An initial failure on thick architecture edges was fixed with robust profile
clipping. Confidence remains conservative on weak grid evidence.
M5: Pure wall/project models added; 18 tests passed, covering wall/door/secret
serialization, future-property preservation, zero-length and nonfinite rejection.
Application launch smoke passed.
M6: 22 tests passed. Actual mouse events drew a connected chain, selected a wall,
converted it into a door and moved an endpoint. Zoom/resize preserved model
coordinates. GUI screenshot saved to test-output/wall-editor.png.
M7: 24 tests passed including add/convert/move/delete/grid undo/redo round trips
and one-command grid dragging. Fixed a Qt teardown signal lifetime failure.
Window launch succeeded. Undo holds object deltas and has a 200-command limit.
M8: 29 tests passed. Portable project reopened after deleting its original map;
rejected unsupported versions, dimension mismatches, duplicate IDs and unsafe
asset references. Real GUI launched with asynchronous image loading. The smoke
runner explicitly discards its own test document to bypass the user-facing
save prompt; normal application launches retain dirty-document protection.
M9: 33 tests passed, including original JPEG byte preservation, vector overlays,
rotated PDF pages, soft masks and crop geometry. Real PDF dialog browsed a page,
rendered at high DPI, accepted a mouse-drawn crop, and returned the expected
image dimensions/metadata. Inspected the PDF crop screenshot: page, vector
overlay and crop selection are correctly displayed.
M10: 44 tests passed. Native v13/v14 structures, door constants, asset paths,
nonzero/negative offsets, lossless pixel preservation, small-grid scaling and
safe export failures verified. Export source model remains unchanged. GUI
launch passed. No local Foundry installation found in standard program/data
locations or drive-root Foundry directories; actual world import is unverified.

Pre-packaging checks: 12000×8000 map with 2000 walls used a 3072×2048 preview;
decode/cache 1.322 s, first display 0.135 s, 50 zoom/pan cycles 1.619 s on this
machine, with all coordinates unchanged. Full-resolution decode was moved into
the IO worker. Frozen-style self-test caught phase clipping on a very clean
grid; phase now uses unclipped evidence, with a dedicated regression test.
Additional constraint cross-check found Wall.c requires integer coordinates,
which the official API's high-level type summary does not expose. Editor
gestures/splits/crops now keep integer pixels; externally supplied fractional
coordinates are explicitly quantized at export and the actual error is reported
in the dialog/transform manifest. Fractional originals remain in scene-model.json.
Official GRID_MIN_SIZE was also verified as 20 px in both v13 and v14; maps with
20–49 px grids are not unnecessarily upsampled. Added a regression at this bound.
An asynchronous save/replace race was fixed: edits made while saving keep the
current document open instead of continuing a pending file switch.

M11 packaging: the first real frozen launch failed to import QtCore.
The native dialog and Analysis TOC proved an unrelated Poppler `icuuc.dll` on the
developer PATH was bundled instead of using Windows system ICU. The build spec
now isolates its DLL search PATH to Python and Windows directories. Startup
exceptions are also written to bootstrap-error.log before Qt initializes.

M11 completed 2026-09-10: corrected standalone EXE passed six frozen integration
checks and real GUI launch from an isolated folder with development paths removed.
Inspected the frozen screenshot with the demo map, aligned grid, ten walls,
normal door and secret door. 48 automated tests and configured lint checks pass.
Release includes EXE, portable demo, source ZIP, docs, license texts and hashes.
Actual Foundry import remains the explicitly documented external acceptance check.
