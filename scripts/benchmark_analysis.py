import io
import json
from dataclasses import replace
from pathlib import Path
from time import perf_counter

from PIL import Image

from app.analysis.models import AnalysisSettings
from app.analysis.pipeline import analyze
from app.grid.grid_model import Grid
from app.image.image_loader import from_bytes


def main():
    rows = []
    for size in ((4096,3072),(12000,9000)):
        with Image.open("resources/evaluation/clean_dungeon.png") as source:
            big = source.resize(size)
            data = io.BytesIO()
            big.save(data,"PNG")
        start = perf_counter()
        asset = from_bytes(data.getvalue())
        load_seconds = perf_counter()-start
        settings = replace(AnalysisSettings(), min_length=30*size[0]/800, snap_distance=min(100,6*size[0]/800))
        for attempt in range(2):
            start = perf_counter()
            result = analyze(asset, settings, Grid(grid_size=round(50*size[0]/800)))
            rows.append({"original_size":size,"working_size":result.metadata["workingSize"],
                         "load_seconds":round(load_seconds,3),"analysis_seconds":round(perf_counter()-start,3),
                         "cached":result.metadata["preprocessingCacheHit"],"candidates":len(result.candidates),
                         "timings":result.metadata["timings"]})
    Path("test-output/analysis-performance.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
    print(json.dumps(rows,indent=2))


if __name__ == "__main__":
    main()
