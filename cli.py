import argparse
import csv
import dataclasses
import sys
from pathlib import Path

import cv2

import analyse
import pipeline
import report
import settings
from scene import load_scene

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def parse_args():
    parser = argparse.ArgumentParser(description="ChowkCheck: a road safety report from a video or a photo.")
    parser.add_argument("source", help="the video or photo to analyse")
    parser.add_argument("--scene", help="scene file with lines A and B (needed for videos)")
    parser.add_argument("--distance", type=float, help="metres between line A and line B")
    parser.add_argument("--limit", type=float, help="legal speed limit of the road in km/h")
    parser.add_argument("--recorded-at", help="clock time the video starts, e.g. 08:30")
    parser.add_argument("--stride", type=int, default=1, help="analyse every Nth frame (default 1)")
    parser.add_argument("--csv", action="store_true", help="also save the tracks and per-vehicle results")
    parser.add_argument("--out", help="folder for the results (default: output)")
    return parser.parse_args()


def show_progress():
    reported = [-1]

    def update(fraction):
        step = int(fraction * 10)
        if step > reported[0]:
            reported[0] = step
            print(f"  {step * 10}%", flush=True)
    return update


def print_photo(results):
    print(f"Vehicles visible: {results['total']}")
    for kind, n in results["counts"].items():
        print(f"  {kind}: {n}")


def print_video(results):
    volume, wrong, speed, score = results["volume"], results["wrong"], results["speed_summary"], results["rating"]
    print(f"Safety rating: {score['rating']}/10")
    print(f"Vehicles counted: {volume['total']} (about {volume['per_hour']} per hour)")
    for kind, n in results["counts"].items():
        print(f"  {kind}: {n}")
    if results["peak"]:
        print(f"Busiest period: {results['peak']}")
    print(f"{wrong['kind'].capitalize()} vehicles: {wrong['total']}")
    if speed["count"]:
        print(f"Speeds: {speed['count']} measured, average {speed['average']} km/h, median {speed['median']} km/h, "
              f"{speed['over_who']} faster than {settings.WHO_LIMIT_KMH} km/h, {results['speeds_excluded']} excluded")
        if speed["over_limit"] is not None:
            print(f"Speeding (over the legal limit): {speed['over_limit']}")
    else:
        print("Speeds: not measured (give --distance)")
    print(results["coverage_note"])
    for tip in results["line_tips"]:
        print(f"Line placement: {tip}")
    for item in results["suggestions"]:
        print(f"Suggestion: {item}")


def save_vehicles(vehicles, path):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["track_id", "type", "crossed_a_s", "crossed_b_s",
                                                  "direction", "speed_kmh", "flagged"])
        writer.writeheader()
        writer.writerows(vehicles)


def main():
    args = parse_args()
    source = Path(args.source)
    if not source.exists():
        sys.exit(f"File not found: {source}")
    out_dir = Path(args.out) if args.out else settings.OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    if source.suffix.lower() in IMAGE_TYPES:
        image = cv2.imread(str(source))
        if image is None:
            sys.exit(f"Could not read the photo: {source}")
        results, shown = pipeline.analyse_photo(analyse.load_model(), image, source.name)
        print_photo(results)
    else:
        if not args.scene:
            sys.exit("A video needs a scene file, e.g. --scene scenes/road.json")
        try:
            scene = load_scene(args.scene)
            changes = {}
            if args.distance is not None:
                changes.update(distance_m=args.distance, distance_method="typed")
            if args.limit is not None:
                changes["speed_limit_kmh"] = args.limit
            if args.recorded_at is not None:
                changes["recorded_at"] = args.recorded_at
            scene = dataclasses.replace(scene, **changes)
        except (OSError, ValueError, KeyError, TypeError) as error:
            sys.exit(f"Problem with the scene: {error}")
        print(f"Analysing {source.name}...")
        results, shown, rows = pipeline.analyse_video(source, scene, stride=max(1, args.stride),
                                                      progress=show_progress(), source_name=source.name)
        print_video(results)
        if args.csv:
            analyse.save_rows(rows, out_dir / f"{source.stem}_tracks.csv")
            save_vehicles(results["vehicles"], out_dir / f"{source.stem}_vehicles.csv")

    report_path = out_dir / f"{source.stem}_{results['mode']}_report.pdf"
    report_path.write_bytes(report.build_report(results, shown))
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    main()
