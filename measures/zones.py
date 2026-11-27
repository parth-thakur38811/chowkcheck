import math
from collections import Counter

from measures.crossings import by_type, cross, direction


def distance_to_line(line, point):
    (x1, y1), (x2, y2) = line
    length = math.hypot(x2 - x1, y2 - y1)
    return abs(cross(line, point)) / length if length else 0.0


def half(line, point, buffer_px):
    if distance_to_line(line, point) <= buffer_px:
        return None
    return cross(line, point) >= 0


def halves_between_lines(track, centre_line, buffer_px):
    start, end = sorted((track["A"], track["B"]))
    found = (half(centre_line, p, buffer_px) for t, p in track["points"] if start <= t <= end)
    return [h for h in found if h is not None]


def infer_a_to_b_side(tracks, centre_line, buffer_px, min_points):
    votes = Counter()
    for track in tracks.values():
        moving = direction(track)
        if moving is None:
            continue
        halves = halves_between_lines(track, centre_line, buffer_px)
        if len(halves) < min_points:
            continue
        votes[(Counter(halves).most_common(1)[0][0], moving)] += 1
    true_side = votes[(True, "AB")] + votes[(False, "BA")]
    false_side = votes[(False, "AB")] + votes[(True, "BA")]
    if true_side == false_side == 0:
        return None
    return true_side >= false_side


def wrong_side(tracks, centre_line, a_to_b_side, buffer_px, share_needed, min_points):
    ids = []
    checked = 0
    undetermined = 0
    for tid, track in tracks.items():
        moving = direction(track)
        if moving is None:
            continue
        halves = halves_between_lines(track, centre_line, buffer_px)
        if len(halves) < min_points:
            undetermined += 1
            continue
        checked += 1
        forbidden = a_to_b_side if moving == "BA" else not a_to_b_side
        if sum(1 for h in halves if h == forbidden) / len(halves) >= share_needed:
            ids.append(tid)
    return {"kind": "wrong-side", "ids": ids, "total": len(ids), "by_type": by_type(tracks, ids),
            "checked": checked, "undetermined": undetermined}
