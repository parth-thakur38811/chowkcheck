import csv
from collections import Counter
from dataclasses import dataclass, field

import cv2
from ultralytics import YOLO
from ultralytics.utils import SETTINGS

import settings

ROW_FIELDS = ["time", "track_id", "type", "x", "y"]
DETECT_CLASSES = settings.VEHICLE_CLASSES + [settings.PERSON_CLASS]


def load_model(path=settings.MODEL_PATH):
    SETTINGS.update({"sync": False})
    return YOLO(path)


@dataclass
class VideoAnalysis:
    rows: list
    fps: float
    duration: float
    width: int
    height: int
    frames: int
    overview: object = None
    overview_boxes: list = field(default_factory=list)


def video_info(path):
    video = cv2.VideoCapture(str(path))
    try:
        if not video.isOpened():
            raise ValueError("Could not open the video.")
        fps = video.get(cv2.CAP_PROP_FPS) or 30.0
        frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        ok, frame = video.read()
        if not ok:
            raise ValueError("The video has no readable frames.")
        height, width = frame.shape[:2]
        return {"fps": fps, "frames": frames, "width": width, "height": height,
                "duration": frames / fps if frames else None, "first_frame": frame}
    finally:
        video.release()


def detect_image(model, image):
    result = model(image, classes=DETECT_CLASSES, verbose=False)[0]
    counts = Counter()
    boxes = []
    for box, cls in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist()):
        name = model.names[int(cls)]
        boxes.append((tuple(box), name))
        if int(cls) in settings.VEHICLE_CLASSES:
            counts[name] += 1
    return dict(counts.most_common()), boxes


def track_video(path, model_path=settings.MODEL_PATH, stride=1, progress=None):
    model = load_model(model_path)
    video = cv2.VideoCapture(str(path))
    if not video.isOpened():
        raise ValueError("Could not open the video.")
    fps = video.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    rows = []
    overview = None
    overview_boxes = []
    best = -1
    index = 0
    width = height = 0
    try:
        while True:
            ok, frame = video.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            msec = video.get(cv2.CAP_PROP_POS_MSEC)
            t = msec / 1000 if msec > 0 else index / fps
            if index % stride == 0:
                result = model.track(frame, persist=True, classes=DETECT_CLASSES, verbose=False)[0]
                boxes = result.boxes
                ids = boxes.id.tolist() if boxes.id is not None else [None] * len(boxes)
                frame_boxes = []
                vehicles = 0
                for box, cls, tid in zip(boxes.xyxy.tolist(), boxes.cls.tolist(), ids):
                    name = model.names[int(cls)]
                    frame_boxes.append((tuple(box), name))
                    if int(cls) not in settings.VEHICLE_CLASSES:
                        continue
                    vehicles += 1
                    if tid is None:
                        continue
                    x1, y1, x2, y2 = box
                    rows.append({"time": round(t, 3), "track_id": int(tid), "type": name,
                                 "x": round((x1 + x2) / 2, 1), "y": round(y2, 1)})
                if vehicles > best:
                    best = vehicles
                    overview = frame.copy()
                    overview_boxes = frame_boxes
            index += 1
            if progress and total and index % 10 == 0:
                progress(min(index / total, 1.0))
    finally:
        video.release()
    if progress:
        progress(1.0)
    return VideoAnalysis(rows, fps, index / fps, width, height, index, overview, overview_boxes)


def save_rows(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=ROW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as file:
        return [{"time": float(r["time"]), "track_id": int(r["track_id"]), "type": r["type"],
                 "x": float(r["x"]), "y": float(r["y"])} for r in csv.DictReader(file)]
