"""Package only a verified V3 executable; check ZIP byte identity."""
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[1]
    release = root / "release-v3"
    exe = release / "FVTTMapForgeV3.exe"
    report_path = root / "test-output/portable-v3-verification.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] and report["frozen"] and report["gui_smoke_exit_code"] == 0
    assert report["executable_sha256"] == digest(exe)
    shutil.copy2(report_path, release / "portable-verification.json")
    sums = [f"{digest(path)}  {path.name}" for path in sorted(release.iterdir()) if path.is_file() and path.name != "SHA256SUMS.txt"]
    (release / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    target = root / "FVTTMapForge-V3-Windows.zip"
    temporary = target.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(release.rglob("*")):
            if path.is_file():
                archive.write(path, Path("FVTTMapForgeV3") / path.relative_to(release))
    with zipfile.ZipFile(temporary) as archive:
        assert archive.testzip() is None
        assert hashlib.sha256(archive.read("FVTTMapForgeV3/FVTTMapForgeV3.exe")).hexdigest() == digest(exe)
    os.replace(temporary, target)
    delivery = {"exe": str(exe), "exeBytes": exe.stat().st_size, "exeSha256": digest(exe),
                "zip": str(target), "zipBytes": target.stat().st_size, "zipSha256": digest(target),
                "frozenChecks": len(report["checks"]), "zipCrcPassed": True}
    (root / "test-output/v3-delivery.json").write_text(json.dumps(delivery, indent=2), encoding="utf-8")
    print(json.dumps(delivery, indent=2))


if __name__ == "__main__":
    main()
