import json
from pathlib import Path
from time import perf_counter

from app.analysis.debug import export_debug
from app.analysis.evaluation import evaluate
from app.analysis.models import AnalysisSettings
from app.analysis.pipeline import analyze
from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.walls.wall_model import Wall
from scripts.create_analysis_dataset import create_dataset


def main():
    root = Path("resources/evaluation")
    records = create_dataset(root)
    output = Path("test-output/evaluation")
    output.mkdir(parents=True,exist_ok=True)
    rows = []
    for record in records:
        start = perf_counter()
        result = analyze(load_image(root/record["file"]),AnalysisSettings.for_preset(record["preset"]),Grid.from_dict(record["grid"]))
        seconds = perf_counter()-start
        metrics = evaluate(result.candidates, [Wall.from_dict(w) for w in record["walls"]], [Wall.from_dict(w) for w in record["doors"]])
        row = {"name":record["name"], "total_seconds":round(seconds,3), "timings":result.metadata["timings"], **metrics}
        rows.append(row)
        export_debug(result,output/record["name"])
        print(json.dumps(row))
    (output/"metrics.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
    lines = ["# V2 synthetic map evaluation", "", "All maps are original synthetic fixtures. These scores do not establish real-world accuracy or time savings.",
             "Length sampled every ~4 pixels; match within 8 pixels and 15 degrees. Endpoint match uses authored nodes; extra splits can lower it. Null door precision means no predictions.",
             "", "| Map | Wall coverage | False-positive length | Endpoint match | Door precision / recall | Segments | Seconds |", "|---|---:|---:|---:|---|---:|---:|"]
    def fmt(x):
        return "—" if x is None else f"{x:.1%}"
    for row in rows:
        lines.append(f"| {row['name']} | {fmt(row['wall_coverage'])} | {fmt(row['false_positive_length_rate'])} | {fmt(row['endpoint_within_tolerance'])} | {fmt(row['door_precision'])} / {fmt(row['door_recall'])} | {row['wall_segments']} | {row['total_seconds']} |")
    Path("docs/V2_EVALUATION.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
