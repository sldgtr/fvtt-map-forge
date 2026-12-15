"""Package only the exact binary that passed isolated portable verification."""
import hashlib
import json
import shutil
import zipfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    release = root/"release-v2"
    binary = release/"FVTTMapForgeV2.exe"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    report = json.loads((root/"test-output/portable-v2-verification.json").read_text(encoding="utf-8"))
    assert report["frozen"] and report["passed"] and report["gui_smoke_exit_code"] == 0
    assert report["executable_sha256"] == digest, "Executable changed since portable verification"
    assert hashlib.sha256((root/"release/FVTTMapForge.exe").read_bytes()).hexdigest() == "db5950a756ebcb21dc98a9db2439546c4fe69c9c643fc20e24b04db4bcc3f592"
    evidence = release/"validation"
    evidence.mkdir(exist_ok=True)
    for relative in ("portable-v2-verification.json","analysis-performance.json","evaluation/metrics.json","v2-ui/report.json"):
        target = evidence/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(root/"test-output"/relative,target)
    for name in ("review","cave","debug","region"):
        shutil.copy2(root/f"test-output/v2-ui/{name}.png",evidence/f"{name}.png")
    target = root/"FVTTMapForge-V2-Windows.zip"
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(release.rglob("*")):
            if path.is_file():
                archive.write(path,Path("FVTTMapForgeV2")/path.relative_to(release))
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert hashlib.sha256(archive.read("FVTTMapForgeV2/FVTTMapForgeV2.exe")).hexdigest() == digest
    summary = {"package":str(target),"bytes":target.stat().st_size,"executable_sha256":digest,
               "package_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"crc_passed":True,"v1_preserved":True}
    (root/"test-output/v2-delivery.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
