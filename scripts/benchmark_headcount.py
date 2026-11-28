"""Tools report experiment: how well does YOLO count students in real class photos?

Runs several YOLO models and image sizes on every photo in a folder and prints,
for each setting, the count per photo and the average time per photo.

    .venv/bin/python scripts/benchmark_headcount.py private/teacher_data

The photos are not part of the repository (they show real students), so the
folder is passed on the command line. Results are also written as CSV.
"""
import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps
from ultralytics import YOLO

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
PERSON = 0  # class id of "person" in the COCO dataset YOLO was trained on


def load(path: Path) -> Image.Image:
    # Phones store rotation in EXIF metadata; apply it so people are upright.
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("photos", type=Path)
    parser.add_argument("--models", default="yolo11n,yolo11s,yolo11m,yolo26n,yolo26s,yolo26m")
    parser.add_argument("--sizes", default="640,1280,1920")  # 1920 is the size the app uses
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--out", type=Path, default=Path("headcount_benchmark.csv"))
    args = parser.parse_args()

    photos = sorted(args.photos.glob("*.jp*g"), key=lambda p: p.name)
    if not photos:
        print(f"No .jpg/.jpeg photos in {args.photos}", file=sys.stderr)
        return 1
    images = {p.name: load(p) for p in photos}
    MODELS_DIR.mkdir(exist_ok=True)

    rows = []
    for model_name in args.models.split(","):
        model = YOLO(str(MODELS_DIR / f"{model_name}.pt"))
        for size in map(int, args.sizes.split(",")):
            model.predict(next(iter(images.values())), imgsz=size, verbose=False)  # warm-up
            counts, times = {}, []
            for name, image in images.items():
                start = time.perf_counter()
                result = model.predict(image, imgsz=size, conf=args.conf, classes=[PERSON],
                                       verbose=False)[0]
                times.append(time.perf_counter() - start)
                counts[name] = len(result.boxes)
            avg_ms = statistics.mean(times) * 1000
            print(f"{model_name:8} size={size:<5} avg {avg_ms:6.0f} ms/photo | "
                  + " ".join(f"{n.split('.')[0]}={c}" for n, c in counts.items()), flush=True)
            for name, count in counts.items():
                rows.append({"model": model_name, "imgsz": size, "conf": args.conf,
                             "photo": name, "count": count, "avg_ms": round(avg_ms)})

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {len(rows)} rows to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
