# Validation evidence

Tested on the development machine (Windows 11, Python 3.12.13).

## Automated tests

`python -m pytest -q`: **48 passed**. Includes actual Qt mouse interactions,
not just widget creation. Coverage includes:

- Image dimensions, cached preview and view/world transform round trips.
- Normal, faint, partly obscured and clean synthetic grids; no-grid confidence.
- Drawing chains, selecting, converting a door, endpoint movement, zoom/resize.
- Grid dragging as one undo command; undo/redo of wall/grid/crop operations.
- Portable save/reopen after removing the source image; corrupt project rejection.
- Original JPEG bytes, PDF vectors, rotated pages, transparent soft masks.
- PDF page browser -> render -> mouse crop -> returned map dimensions/metadata.
- Foundry 13 and 14 mapping, integer wall constraints, door states, level IDs,
  asset paths, padding, negative offsets, integer scaling, lossless image pixels.

`python -m ruff check app tests scripts`: passed.

## Packaged integration test

The executable accepts `--self-test <report.json>`. It exercises OpenCV, Pillow,
PyMuPDF, portable project IO, crop geometry, both Foundry adapters and WebP using
only the bundled runtime. Source-mode self-test passed all six stages.

Final frozen executable passed all six stages on **2026-09-10** from a separate
directory containing only the EXE and demo project. PYTHONHOME, PYTHONPATH,
VIRTUAL_ENV and Qt plugin overrides were removed, and PATH contained only
Windows directories. `frozen: true`, `passed: true`, and GUI exit code `0`.
The actual frozen workbench screenshot was inspected: Chinese interface, the
80 px grid at (23,37), ten wall segments, yellow door and purple secret door
rendered correctly. Executable size: 129,167,273 bytes (about 123.2 MiB).

SHA-256: `db5950a756ebcb21dc98a9db2439546c4fe69c9c643fc20e24b04db4bcc3f592`.

Packaging initially failed on a native dependency collision: PyInstaller found
Poppler's `icuuc.dll` on the inherited PATH. That DLL lacked all 20 ICU symbols
required by this Qt build, while the Windows system DLL exported every one.
The final build isolates PATH and bundles neither the unrelated ICU DLL nor its
data library. The actual frozen execution, not just the build exit code, verified
the correction.

## Large map probe

`python -m scripts.benchmark` on this machine:

| Input / operation | Result |
| --- | --- |
| Original map | 12000 × 8000 pixels |
| Walls | 2000 |
| Cached display image | 3072 × 2048 pixels |
| Decode and prepare cache | 1.322 s |
| First display including wall items | 0.135 s |
| 50 zoom / pan cycles | 1.619 s |
| Stored coordinates after navigation | All unchanged |

These are observations on this machine, not a hardware-independent guarantee.

## Visual checks and limits

Inspected the real workbench and PDF crop window screenshots. Chinese labels,
map content, selected endpoints, source vector overlays and crop bounds display
correctly. Screenshots and machine-readable reports are in `test-output/`.

Foundry field names/constants were checked against official v13/v14 API docs;
integer constraints were additionally checked against maintained community type
definitions. **No installed Foundry instance was available for a real import.**
The release includes an optional in-memory validation script to run in Foundry.
A clean Windows VM without Python was not available; the portable executable
is additionally tested from an isolated directory with Python paths removed.
