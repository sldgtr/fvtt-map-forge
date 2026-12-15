"""Assemble executable, a ready-to-open demo, source and dependency licenses."""
import argparse
import hashlib
import importlib.metadata
import shutil
import sys
import zipfile
from pathlib import Path

from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.project.project_io import save_project
from app.project.project_model import Project
from app.walls.wall_model import Wall


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--v2", action="store_true")
    parser.add_argument("--v3", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    release = root / ("release-v3" if args.v3 else "release-v2" if args.v2 else "release")
    release.mkdir(exist_ok=True)
    exe = root / ("dist-v3" if args.v3 else "dist-v2" if args.v2 else "dist") / ("FVTTMapForgeV3.exe" if args.v3 else "FVTTMapForgeV2.exe" if args.v2 else "FVTTMapForge.exe")
    if not exe.is_file():
        raise SystemExit("Build the executable first.")
    shutil.copy2(exe, release / exe.name)
    for name in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(root / name, release / name)
    shutil.copytree(root / "docs", release / "docs", dirs_exist_ok=True)
    rows = [(177,142,1083,142,"wall"), (1083,142,1083,803,"wall"),
            (1083,803,177,803,"wall"), (177,803,177,142,"wall"),
            (400,142,400,340,"wall"), (400,340,400,420,"door"),
            (400,420,400,600,"wall"), (740,349,870,349,"wall"),
            (870,349,930,349,"secret"), (930,349,1083,349,"wall")]
    walls = [Wall(*row) for row in rows]
    project = Project("示例地城", load_image(root / "resources" / "demo-map.png"),
                      Grid(grid_size=80, offset_x=23, offset_y=37), {w.id: w for w in walls})
    save_project(project, release / "示例地图.fvttmap")
    if args.v2 or args.v3:
        from app.analysis.models import AnalysisSettings
        from app.analysis.pipeline import analyze
        demo_asset = load_image(root / "resources/evaluation/clean_dungeon.png")
        result = analyze(demo_asset, AnalysisSettings(), Grid(grid_size=50))
        review = Project("检测审核示例", demo_asset, Grid(grid_size=50), metadata={"analysis":result.to_dict()})
        save_project(review, release / "自动检测审核示例.fvttmap")
        shutil.copytree(root / "resources/evaluation", release / "evaluation", dirs_exist_ok=True)
    if args.v3:
        from app.document.fixtures import make_adventure
        from app.document.journals import build_journals
        from app.document.models import SceneReference, new_id
        from app.document.pipeline import analyze_adventure
        from app.document.storage import save_adventure
        from app.foundry.adventure_exporter import export_adventure
        from app.image.image_loader import from_bytes
        pdf = make_adventure(release / "Blackstone-原创测试模组.pdf")
        bundle = analyze_adventure(pdf)
        bundle.graph.name = "Blackstone Keep · 冒险审核示例"
        build_journals(bundle.graph)
        asset = bundle.graph.assets[0]
        bundle.maps[asset.id] = Project(asset.name, from_bytes(bundle.resources[asset.resource]),
                                         Grid(grid_size=50), metadata={"adventure_id": bundle.graph.id, "asset_id": asset.id})
        bundle.graph.scenes.append(SceneReference(new_id(), asset.id, asset.name))
        save_adventure(bundle, release / "冒险审核示例.fvttmap")
        for relation in bundle.graph.relationships:
            relation.status = "accepted"
        for journal in bundle.graph.journals:
            journal.status = "accepted"
        demo_target = release / "冒险导出示例-Foundry14"
        if not demo_target.exists():
            export_adventure(bundle, demo_target, "uploads/map-forge/blackstone", 14)
    for name in ("PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6", "PyMuPDF",
                 "opencv-python-headless", "Pillow", "numpy", "PyInstaller"):
        dist = importlib.metadata.distribution(name)
        for entry in dist.files or []:
            if not ("licenses" in entry.parts or entry.name.upper().startswith(("LICENSE", "COPYING"))):
                continue
            source = Path(dist.locate_file(entry))
            if not source.is_file():
                continue
            parts = entry.parts[entry.parts.index("licenses") + 1:] if "licenses" in entry.parts else (entry.name,)
            if any(part in ("..", ".") for part in parts):
                continue
            target = release / "licenses" / name / Path(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copy2(python_license, release / "licenses" / "Python-LICENSE.txt")
    source_zip = release / ("FVTTMapForgeV3-source.zip" if args.v3 else "FVTTMapForgeV2-source.zip" if args.v2 else "FVTTMapForge-source.zip")
    with zipfile.ZipFile(source_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for folder in ("app", "tests", "scripts", "resources", "docs"):
            for path in (root / folder).rglob("*"):
                relative = path.relative_to(root)
                if any(part in {"research", ".venv", "test-output", "__pycache__", ".pytest_cache", ".ruff_cache"}
                       or part.startswith(("build", "dist", "release")) for part in relative.parts[:-1]):
                    continue
                if path.is_file() and not path.name.lower().endswith((".pyc", ".pyo", ".zip", ".zip.tmp")):
                    archive.write(path, path.relative_to(root))
        for name in ("requirements.txt", "requirements-dev.txt", "pyproject.toml", "FVTTMapForge.spec",
                     "launch.py", "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", ".gitignore"):
            archive.write(root / name, name)
    hashes = []
    for path in sorted(release.iterdir()):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            hashes.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    (release / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")
    print(f"Release assembled: {release}")


if __name__ == "__main__":
    main()
