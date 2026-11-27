from datetime import datetime, timedelta
from pathlib import Path

import analyse
import overlay
import privacy
import settings
from measures import crossings, rating, zones

VEHICLE_NAMES = {"bicycle", "car", "motorcycle", "bus", "truck"}


def buffer_px(width, height):
    return settings.BUFFER_RATIO * max(width, height)


def time_label(seconds, recorded_at=None):
    if recorded_at:
        start = datetime.strptime(recorded_at, "%H:%M")
        return (start + timedelta(seconds=seconds)).strftime("%H:%M:%S")
    minutes, secs = divmod(int(round(seconds)), 60)
    return f"{minutes}:{secs:02d}"


def peak_label(volume, recorded_at=None):
    if volume["peak_bin"] is None:
        return None
    start = volume["peak_bin"] * volume["bin_s"]
    end = start + volume["bin_s"]
    suffix = "" if recorded_at else " into the video"
    return f"{time_label(start, recorded_at)} to {time_label(end, recorded_at)}{suffix}"


def speed_coverage_note(cover, measured, excluded):
    if not cover["counted"]:
        return "No vehicle crossed line A."
    parts = [f"Speeds come from vehicles followed from line A to line B: {cover['both']} of the "
             f"{cover['counted']} vehicles counted."]
    reasons = []
    if cover["lost"]:
        reasons.append(f"{cover['lost']} lost on the way (too small, hidden or left the picture)")
    if cover["at_end"]:
        reasons.append(f"{cover['at_end']} still on screen when the video ended")
    if reasons:
        parts.append("The rest: " + "; ".join(reasons) + ".")
    if excluded:
        parts.append(f"{excluded} impossible readings were left out, so {measured} speeds are used.")
    return " ".join(parts)


def line_tips(cover):
    tips = []
    if cover["lost"] >= 2 and cover["lost"] / cover["counted"] >= 0.2:
        tips.append(f"{cover['lost']} of {cover['counted']} vehicles were lost before reaching line B, so they have "
                    "no speed. Move line B closer to line A, away from the far end of the road where vehicles "
                    "look small or get hidden.")
    seen = cover["counted"] + cover["only_b"]
    if cover["only_b"] >= 2 and cover["only_b"] / seen >= 0.2:
        tips.append(f"{cover['only_b']} vehicles crossed line B but never line A, so they were not counted. "
                    "Move line A away from the edge of the picture, so vehicles are already visible when they cross it.")
    return tips


def vehicle_table(tracks, speeds, wrong):
    speed_by_id = {s["track_id"]: s["kmh"] for s in speeds}
    flagged = set(wrong["ids"])
    table = []
    for tid, track in sorted(tracks.items()):
        if track["A"] is None and track["B"] is None:
            continue
        table.append({"track_id": tid, "type": track["type"],
                      "crossed_a_s": None if track["A"] is None else round(track["A"], 2),
                      "crossed_b_s": None if track["B"] is None else round(track["B"], 2),
                      "direction": crossings.direction(track) or "",
                      "speed_kmh": speed_by_id.get(tid), "flagged": tid in flagged})
    return table


def judge_wrong(tracks, scene, width, height):
    if scene.road_type != "two_way":
        return crossings.wrong_way(tracks), None, False
    buffer = buffer_px(width, height)
    side = scene.a_to_b_side
    inferred = False
    if side is None:
        side = zones.infer_a_to_b_side(tracks, scene.centre_line, buffer, settings.MIN_ZONE_POINTS)
        inferred = side is not None
    if side is None:
        undetermined = sum(1 for t in tracks.values() if crossings.direction(t))
        return ({"kind": "wrong-side", "ids": [], "total": 0, "by_type": {}, "checked": 0,
                 "undetermined": undetermined}, None, False)
    wrong = zones.wrong_side(tracks, scene.centre_line, side, buffer, settings.WRONG_SIDE_SHARE,
                             settings.MIN_ZONE_POINTS)
    return wrong, side, inferred


def scene_image(image, scene, side):
    if scene.road_type == "two_way":
        halves = None
        if side is not None:
            halves = (overlay.BLUE, overlay.ORANGE) if side else (overlay.ORANGE, overlay.BLUE)
        return overlay.draw_scene(image, scene.line_a, scene.line_b, scene.centre_line, ("Line A", "Line B"), halves)
    return overlay.draw_scene(image, scene.line_a, scene.line_b, names=("A (enter)", "B (exit)"))


def summarise_video(video, scene, source_name):
    tracks = crossings.build_tracks(video.rows, scene.line_a, scene.line_b)
    counts = crossings.count_by_type(tracks)
    volume = crossings.traffic_volume(tracks, video.duration)
    wrong, side, inferred = judge_wrong(tracks, scene, video.width, video.height)
    if scene.distance_m:
        speeds, excluded = crossings.compute_speeds(tracks, scene.distance_m, settings.MIN_SPEED_KMH,
                                                    settings.MAX_SPEED_KMH)
    else:
        speeds, excluded = [], 0
    speed_summary = crossings.summarise_speeds(speeds, settings.WHO_LIMIT_KMH, scene.speed_limit_kmh)
    cover = crossings.coverage(tracks, video.duration)
    score = rating.rate(volume["total"], wrong["total"], speed_summary)
    advice = rating.suggestions(speed_summary, score["wrong_per_100"], wrong["kind"])
    image = None
    if video.overview is not None:
        image = privacy.pixelate_regions(video.overview, [box for box, _ in video.overview_boxes])
        image = overlay.draw_boxes(image, video.overview_boxes, VEHICLE_NAMES)
        image = scene_image(image, scene, side)
    results = {"mode": "video", "source": source_name, "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "duration_s": video.duration, "frames": video.frames, "fps": video.fps,
               "width": video.width, "height": video.height, "scene": scene.to_dict(),
               "a_to_b_side": side, "a_to_b_side_inferred": inferred, "tracked_ids": len(tracks),
               "counts": counts, "volume": volume, "peak": peak_label(volume, scene.recorded_at),
               "wrong": wrong, "speeds": speeds, "speeds_excluded": excluded, "speed_summary": speed_summary,
               "coverage": cover, "coverage_note": speed_coverage_note(cover, len(speeds), excluded),
               "line_tips": line_tips(cover),
               "rating": score, "suggestions": advice, "vehicles": vehicle_table(tracks, speeds, wrong)}
    return results, image


def analyse_video(path, scene, stride=1, progress=None, source_name=None):
    video = analyse.track_video(path, stride=stride, progress=progress)
    results, image = summarise_video(video, scene, source_name or Path(path).name)
    return results, image, video.rows


def analyse_photo(model, image, source_name):
    counts, boxes = analyse.detect_image(model, image)
    shown = privacy.pixelate_regions(image, [box for box, _ in boxes])
    shown = overlay.draw_boxes(shown, boxes, VEHICLE_NAMES)
    results = {"mode": "photo", "source": source_name, "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "width": image.shape[1], "height": image.shape[0], "counts": counts,
               "total": sum(counts.values())}
    return results, shown
