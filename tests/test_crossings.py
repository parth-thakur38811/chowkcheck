import pytest

from measures import crossings

LINE_A = ((0, 30), (100, 30))
LINE_B = ((0, 70), (100, 70))


def path(track_id, points, kind="car", start=0.0, step=0.1):
    return [{"time": start + i * step, "track_id": track_id, "type": kind, "x": x, "y": y}
            for i, (x, y) in enumerate(points)]


def moving(track_id, ys, x=50, kind="car", step=0.1):
    return path(track_id, [(x, y) for y in ys], kind, step=step)


def test_cross_sign_changes_across_the_line():
    assert crossings.cross(LINE_A, (50, 10)) < 0
    assert crossings.cross(LINE_A, (50, 50)) > 0
    assert crossings.cross(LINE_A, (50, 30)) == 0


def test_crossing_time_is_interpolated_between_frames():
    assert crossings.crossing_time(LINE_A, 1.0, (50, 20), 2.0, (50, 40)) == pytest.approx(1.5)
    assert crossings.crossing_time(LINE_A, 1.0, (50, 10), 2.0, (50, 20)) is None


def test_down_moving_car_crosses_a_then_b():
    tracks = crossings.build_tracks(moving(1, range(0, 101, 10)), LINE_A, LINE_B)
    assert crossings.direction(tracks[1]) == "AB"
    assert tracks[1]["A"] == pytest.approx(0.3)
    assert tracks[1]["B"] == pytest.approx(0.7)


def test_up_moving_car_is_wrong_way():
    rows = moving(1, range(0, 101, 10)) + moving(2, range(100, -1, -10), kind="motorcycle")
    tracks = crossings.build_tracks(rows, LINE_A, LINE_B)
    result = crossings.wrong_way(tracks)
    assert result["ids"] == [2]
    assert result["by_type"] == {"motorcycle": 1}
    assert crossings.count_by_type(tracks) == {"car": 1, "motorcycle": 1}


def test_vehicle_type_is_the_most_common_label():
    rows = moving(1, range(0, 101, 10))
    rows[0]["type"] = "truck"
    tracks = crossings.build_tracks(rows, LINE_A, LINE_B)
    assert tracks[1]["type"] == "car"


def test_vehicle_that_never_reaches_line_a_is_not_counted():
    tracks = crossings.build_tracks(moving(1, range(0, 25, 5)), LINE_A, LINE_B)
    assert crossings.count_by_type(tracks) == {}


def test_speed_from_crossing_times():
    tracks = {1: {"A": 1.0, "B": 2.8, "type": "car"}, 2: {"A": 3.0, "B": 1.2, "type": "car"},
              3: {"A": 0.0, "B": 30.0, "type": "car"}, 4: {"A": 2.0, "B": None, "type": "car"}}
    speeds, excluded = crossings.compute_speeds(tracks, 20, 3, 120)
    assert [s["kmh"] for s in speeds] == [40.0, 40.0]
    assert excluded == 1


def test_speed_summary_with_and_without_limit():
    speeds = [{"kmh": v} for v in (20.0, 30.0, 40.0, 50.0)]
    summary = crossings.summarise_speeds(speeds, 30)
    assert summary["over_who"] == 2
    assert summary["median"] == 35.0
    assert summary["over_limit"] is None
    assert crossings.summarise_speeds(speeds, 30, 45)["over_limit"] == 1
    assert crossings.summarise_speeds([], 30)["average"] is None


def test_coverage_explains_vehicles_without_speeds():
    rows = (moving(1, range(0, 101, 10))
            + moving(2, range(0, 41, 10))
            + path(3, [(50, y) for y in range(50, 101, 10)], start=1.0)
            + path(4, [(50, y) for y in range(0, 61, 10)], start=2.4)
            + path(5, [(50, y) for y in range(50, 101, 10)], start=0.0))
    tracks = crossings.build_tracks(rows, LINE_A, LINE_B)
    cover = crossings.coverage(tracks, duration_s=3.0)
    assert cover == {"counted": 3, "both": 1, "lost": 1, "at_end": 1, "only_b": 1, "at_start": 1}


def test_traffic_volume_bins_and_peak():
    tracks = {i: {"A": t} for i, t in enumerate([1, 2, 12, 13, 14, 25])}
    volume = crossings.traffic_volume(tracks, 30)
    assert volume["bin_s"] == 10
    assert volume["per_bin"] == [2, 3, 1]
    assert volume["peak_bin"] == 1
    assert volume["per_hour"] == 720
