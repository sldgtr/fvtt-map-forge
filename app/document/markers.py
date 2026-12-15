"""Map-label extraction with original-pixel coordinates and optional local OCR."""
import csv
import io
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.analysis.models import checkpoint
from app.document.models import Marker, Source, source_id
from app.document.relationships import propose

LABEL = re.compile(r"^[A-Za-z]?\d{1,3}[A-Za-z]?$")


def inverse_image_point(matrix, x, y, width, height):
    a, b, c, d, e, f = matrix
    determinant = a * d - b * c
    if abs(determinant) < 1e-9:
        raise ValueError("PDF 图像坐标变换不可逆。")
    u = (d * (x - e) - c * (y - f)) / determinant
    v = (-b * (x - e) + a * (y - f)) / determinant
    return u * width, v * height


def tesseract_labels(data, executable="", cancel=None):
    executable = executable or shutil.which("tesseract")
    if not executable:
        raise ValueError("未找到本地 Tesseract；可手动添加标记，或选择已安装的 tesseract.exe。")
    with tempfile.TemporaryDirectory(prefix="mapforge-ocr-") as folder:
        path = Path(folder) / "map.png"
        path.write_bytes(data)
        flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        process = subprocess.Popen([str(executable), str(path), "stdout", "--psm", "11", "tsv"],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
        try:
            for _ in range(120):
                checkpoint(cancel)
                try:
                    output, error = process.communicate(timeout=.5)
                    break
                except subprocess.TimeoutExpired:
                    continue
            else:
                raise TimeoutError("地图 OCR 超过 60 秒，已停止。")
            if process.returncode:
                raise ValueError(error.decode("utf-8", errors="replace"))
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
    result = []
    for row in csv.DictReader(io.StringIO(output.decode("utf-8", errors="replace")), delimiter="\t"):
        text = row["text"].strip()
        confidence = float(row["conf"]) / 100
        if LABEL.fullmatch(text) and confidence >= .35:
            x = int(row["left"]) + int(row["width"]) / 2
            y = int(row["top"]) + int(row["height"]) / 2
            result.append((text, x, y, min(1, confidence)))
    return result


def detect_native_markers(graph):
    documents = {doc.id: doc for doc in graph.documents}
    known = {m.id for m in graph.markers}
    for asset in graph.assets:
        if "map" not in asset.category:
            continue
        for occurrence, source in enumerate(asset.sources):
            page = documents[source.document_id].pages[source.page - 1]
            matrix = asset.transforms[occurrence] if occurrence < len(asset.transforms) else None
            if not matrix:
                continue
            for block in page.blocks:
                label = block.raw_text.strip()
                if not LABEL.fullmatch(label) or block.suppressed:
                    continue
                x0, y0, x1, y1 = block.source.bbox
                x, y = inverse_image_point(matrix, (x0 + x1) / 2, (y0 + y1) / 2, asset.width, asset.height)
                if 0 <= x <= asset.width and 0 <= y <= asset.height:
                    key = source_id(asset.id, "native-marker", label, round(x, 2), round(y, 2))
                    if key not in known:
                        graph.markers.append(Marker(key, asset.id, label, x, y, block.source, .97,
                                                    ["PDF 原生标签", "逆变换到原图像素"]))
                        known.add(key)


def add_ocr_markers(graph, asset, rows):
    source = asset.sources[0]
    for label, x, y, confidence in rows:
        if not (0 <= x <= asset.width and 0 <= y <= asset.height):
            continue
        if any(m.asset_id == asset.id and m.label.casefold() == label.casefold()
               and abs(m.x - x) < 12 and abs(m.y - y) < 12 for m in graph.markers):
            continue
        graph.markers.append(Marker(source_id(asset.id, "ocr", label, round(x), round(y)), asset.id,
                                    label, x, y, Source(source.document_id, source.pdf, source.page, source.bbox),
                                    confidence, ["本地 OCR；位置为原图像素；来源框为所属图像"] ))


def link_markers(graph):
    for marker in graph.markers:
        locations = {r.from_id for r in graph.relationships if r.kind == "map_of"
                     and r.to_id == marker.asset_id and r.status != "rejected"}
        candidates = [e for e in graph.entities if e.kind == "area" and e.parent_id in locations
                      and e.number.casefold() == marker.label.casefold()]
        for area in candidates:
            propose(graph, marker.id, area.id, "area_marker", min(marker.confidence, .96) if len(candidates) == 1 else .5,
                    ["地图所属地点一致", f"区域编号匹配：{marker.label}", "唯一匹配" if len(candidates) == 1 else "编号重复，需审核"])
