import math
from collections import Counter
from statistics import mean, median


def cross(line, point):
    (x1, y1), (x2, y2) = line
    qx, qy = point
    return (x2 - x1) * (qy - y1) - (y2 - y1) * (qx - x1)


def crossing_time(line, t0, p0, t1, p1):
    c0 = cross(line, p0)
    c1 = cross(line, p1)
    if (c0 >= 0) == (c1 >= 0):
        return None
    return t0 + (t1 - t0) * c0 / (c0 - c1)


def build_tracks(rows, line_a, line_b):
    tracks = {}
    for row in sorted(rows, key=lambda r: r["time"]):
        tid = row["track_id"]
        t = row["time"]
        point = (row["x"], row["y"])
        track = tracks.get(tid)
        if track is None:
            tracks[tid] = {"types": Counter({row["type"]: 1}), "points": [(t, point)], "A": None, "B": None}
            continue
        prev_t, prev_point = track["points"][-1]
        for name, line in (("A", line_a), ("B", line_b)):
            if track[name] is None:
                track[name] = crossing_time(line, prev_t, prev_point, t, point)
        track["points"].append((t, point))
        track["types"][row["type"]] += 1
    for track in tracks.values():
        track["type"] = track["types"].most_common(1)[0][0]
    return tracks


def direction(track):
    if track["A"] is None or track["B"] is None:
        return None
    if track["A"] < track["B"]:
        return "AB"
    if track["B"] < track["A"]:
        return "BA"
    return None


def by_type(tracks, ids):
    return dict(Counter(tracks[tid]["type"] for tid in ids).most_common())


def count_by_type(tracks):
    return dict(Counter(t["type"] for t in tracks.values() if t["A"] is not None).most_common())


def wrong_way(tracks):
    ids = [tid for tid, track in tracks.items() if direction(track) == "BA"]
    checked = sum(1 for track in tracks.values() if direction(track) is not None)
    return {"kind": "wrong-way", "ids": ids, "total": len(ids), "by_type": by_type(tracks, ids),
            "checked": checked, "undetermined": 0}


def compute_speeds(tracks, distance_m, min_kmh, max_kmh):
    speeds = []
    excluded = 0
    for tid, track in tracks.items():
        if track["A"] is None or track["B"] is None:
            continue
        seconds = abs(track["B"] - track["A"])
        if seconds == 0:
            excluded += 1
            continue
        kmh = round(distance_m / seconds * 3.6, 1)
        if min_kmh <= kmh <= max_kmh:
            speeds.append({"track_id": tid, "type": track["type"], "kmh": kmh})
        else:
            excluded += 1
    return speeds, excluded


def summarise_speeds(speeds, who_limit, legal_limit=None):
    values = [s["kmh"] for s in speeds]
    summary = {"count": len(values), "average": None, "median": None, "max": None, "over_who": 0,
               "over_who_share": None, "over_limit": None, "over_limit_share": None}
    if not values:
        return summary
    over_who = sum(1 for v in values if v > who_limit)
    summary.update(average=round(mean(values), 1), median=round(median(values), 1), max=max(values),
                   over_who=over_who, over_who_share=over_who / len(values))
    if legal_limit:
        over_limit = sum(1 for v in values if v > legal_limit)
        summary.update(over_limit=over_limit, over_limit_share=over_limit / len(values))
    return summary


def coverage(tracks, duration_s, margin_s=0.5):
    counted = [t for t in tracks.values() if t["A"] is not None]
    unfinished = [t for t in counted if t["B"] is None]
    at_end = sum(1 for t in unfinished if t["points"][-1][0] >= duration_s - margin_s)
    only_b = [t for t in tracks.values() if t["A"] is None and t["B"] is not None]
    at_start = sum(1 for t in only_b if t["points"][0][0] <= margin_s)
    return {"counted": len(counted), "both": len(counted) - len(unfinished),
            "lost": len(unfinished) - at_end, "at_end": at_end,
            "only_b": len(only_b) - at_start, "at_start": at_start}


def traffic_volume(tracks, duration_s):
    times = sorted(t["A"] for t in tracks.values() if t["A"] is not None)
    bin_s = 60 if duration_s >= 180 else 10
    bins = max(1, math.ceil(duration_s / bin_s)) if duration_s > 0 else 1
    per_bin = [0] * bins
    for t in times:
        per_bin[min(int(t // bin_s), bins - 1)] += 1
    peak = max(range(bins), key=per_bin.__getitem__) if times else None
    return {"total": len(times),
            "per_hour": round(len(times) / duration_s * 3600) if duration_s > 0 else None,
            "bin_s": bin_s, "per_bin": per_bin, "peak_bin": peak,
            "peak_count": per_bin[peak] if peak is not None else 0}
