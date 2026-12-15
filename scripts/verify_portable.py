"""Run the frozen binary from an isolated folder without development paths."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--v2", action="store_true")
    parser.add_argument("--v3", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    directory = root / "test-output" / ("portable-v3" if args.v3 else "portable-v2" if args.v2 else "portable")
    directory.mkdir(parents=True, exist_ok=True)
    release = root / ("release-v3" if args.v3 else "release-v2" if args.v2 else "release")
    source = release / ("FVTTMapForgeV3.exe" if args.v3 else "FVTTMapForgeV2.exe" if args.v2 else "FVTTMapForge.exe")
    binary = directory / source.name
    shutil.copy2(source, binary)
    shutil.copy2(release / ("冒险审核示例.fvttmap" if args.v3 else "自动检测审核示例.fvttmap" if args.v2 else "示例地图.fvttmap"), directory / "demo.fvttmap")
    environment = dict(os.environ)
    environment["LOCALAPPDATA"] = str(directory / "local")
    for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
        environment.pop(name, None)
    system_root = environment.get("SystemRoot", "C:\\Windows")
    environment["PATH"] = f"{system_root}\\System32;{system_root}"
    report_path = directory / "frozen-selftest.json"
    result = subprocess.run([str(binary), "--self-test", str(report_path)], cwd=directory,
                            env=environment, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, f"Self-test returned {result.returncode}"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["frozen"] is True and report["passed"] is True, report
    screenshot = directory / "frozen-workbench.png"
    command = [str(binary), str(directory / "demo.fvttmap"), "--smoke-test", "--screenshot", str(screenshot)]
    if args.v2:
        command.append("--detect-walls")
    result = subprocess.run(command, cwd=directory, env=environment,
                            timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0 and screenshot.is_file()
    if args.v3:
        shutil.copy2(release / "Blackstone-原创测试模组.pdf", directory / "adventure.pdf")
        shutil.copy2(release / "自动检测审核示例.fvttmap", directory / "map.fvttmap")
        for input_name, option, output_name in [("adventure.pdf", "--adventure", "frozen-analysis.png"),
                                                 ("map.fvttmap", "--detect-walls", "frozen-map-detection.png")]:
            output = directory / output_name
            command = [str(binary), str(directory / input_name), option, "--smoke-test", "--screenshot", str(output)]
            run = subprocess.run(command, cwd=directory, env=environment, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
            assert run.returncode == 0 and output.is_file(), input_name
        report["fresh_pdf_gui_analysis"] = True
        report["legacy_map_gui_detection"] = True
    report["isolated_directory"] = True
    report["python_paths_removed"] = True
    report["gui_smoke_exit_code"] = result.returncode
    report["executable_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    (root / "test-output" / ("portable-v3-verification.json" if args.v3 else "portable-v2-verification.json" if args.v2 else "portable-verification.json")).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
