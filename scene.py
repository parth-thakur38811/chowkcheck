import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

ROAD_TYPES = ("one_way", "two_way")
DISTANCE_METHODS = ("map", "typed", "tape", "unknown")


def as_line(value):
    (x1, y1), (x2, y2) = value
    line = ((float(x1), float(y1)), (float(x2), float(y2)))
    if line[0] == line[1]:
        raise ValueError("A line needs two different points.")
    return line


@dataclass
class Scene:
    line_a: tuple
    line_b: tuple
    road_type: str = "one_way"
    centre_line: tuple | None = None
    a_to_b_side: bool | None = None
    distance_m: float | None = None
    distance_method: str = "typed"
    speed_limit_kmh: float | None = None
    recorded_at: str | None = None

    def __post_init__(self):
        self.line_a = as_line(self.line_a)
        self.line_b = as_line(self.line_b)
        if self.road_type not in ROAD_TYPES:
            raise ValueError(f"road_type must be one of {ROAD_TYPES}.")
        if self.road_type == "two_way":
            if self.centre_line is None:
                raise ValueError("A two-way road needs a centre line.")
            self.centre_line = as_line(self.centre_line)
        else:
            self.centre_line = None
            self.a_to_b_side = None
        if self.a_to_b_side is not None and not isinstance(self.a_to_b_side, bool):
            raise ValueError("a_to_b_side must be true, false or null.")
        if self.distance_m is not None:
            self.distance_m = float(self.distance_m)
            if self.distance_m <= 0:
                raise ValueError("The distance must be more than 0 metres.")
        if self.speed_limit_kmh is not None:
            self.speed_limit_kmh = float(self.speed_limit_kmh)
            if self.speed_limit_kmh <= 0:
                raise ValueError("The speed limit must be more than 0 km/h.")
        if self.distance_method not in DISTANCE_METHODS:
            raise ValueError(f"distance_method must be one of {DISTANCE_METHODS}.")
        if self.recorded_at:
            try:
                datetime.strptime(self.recorded_at, "%H:%M")
            except ValueError:
                raise ValueError("The recording time must look like 08:30.") from None
        else:
            self.recorded_at = None

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        known = {key: data[key] for key in cls.__dataclass_fields__ if key in data}
        if known.get("a_to_b_side") == "auto":
            known["a_to_b_side"] = None
        return cls(**known)


def load_scene(path):
    with open(path, encoding="utf-8") as file:
        return Scene.from_dict(json.load(file))


def save_scene(scene, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(scene.to_dict(), file, indent=2)
