"""Print a compact view of the actual project directory for the report."""

from pathlib import Path

root = Path(__file__).resolve().parents[1]
paths = {
    "data": ["source", "bronze", "silver", "gold"],
    "src": ["source.py", "etl.py", "features.py", "train.py", "predict.py"],
    "artifacts": [
        "etl.json",
        "stages.json",
        "spark_plan.txt",
        "model.cbm",
        "metrics.json",
        "predictions.csv",
        "importance.csv",
    ],
    "tools": ["dashboard.py", "dashboard_template.html"],
    "deliverables": ["dashboard.html", "Divvy.pptx", "Report.pdf", "Report.docx"],
    "tests": [],
    "report": [],
    ".": ["Makefile", "requirements.txt", "sources.csv", "README.md"],
}
print(root.name + "/")
for folder, files in paths.items():
    path = root / folder
    if not path.exists():
        continue
    line = ""
    if folder != ".":
        print("├── \033[1;36m" + folder + "/\033[0m", end="")
    else:
        print("└──", end="")
    for name in files:
        item = path / name
        if item.exists():
            label = "  " + name + ("/" if item.is_dir() else "")
            if len(line + label) > (54 if folder in (".", "src") else 49):
                print(line)
                print("│    " + " " * len(folder), end="")
                line = ""
            line += label
    print(line)
