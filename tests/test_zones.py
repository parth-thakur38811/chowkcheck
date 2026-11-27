from measures import crossings, zones

LINE_A = ((0, 30), (100, 30))
LINE_B = ((0, 70), (100, 70))
CENTRE = ((50, 0), (50, 100))


def track_rows(track_id, xs, ys, step=0.1):
    return [{"time": i * step, "track_id": track_id, "type": "car", "x": x, "y": y}
            for i, (x, y) in enumerate(zip(xs, ys))]


def build(*rows):
    return crossings.build_tracks([r for group in rows for r in group], LINE_A, LINE_B)


DOWN = list(range(0, 101, 5))
UP = list(range(100, -1, -5))
LEFT_SIDE = zones.half(CENTRE, (25, 50), 0)


def test_half_and_buffer():
    assert zones.half(CENTRE, (25, 50), 2) is not zones.half(CENTRE, (75, 50), 2)
    assert zones.half(CENTRE, (51, 50), 2) is None


def test_correct_and_wrong_side():
    right_way = track_rows(1, [25] * len(DOWN), DOWN)
    wrong_side = track_rows(2, [25] * len(UP), UP)
    other_half = track_rows(3, [75] * len(UP), UP)
    result = zones.wrong_side(build(right_way, wrong_side, other_half), CENTRE, LEFT_SIDE, 2, 0.7, 3)
    assert result["ids"] == [2]
    assert result["checked"] == 3


def test_overtaking_is_not_wrong_side():
    xs = [25] * len(DOWN)
    for i in range(9, 11):
        xs[i] = 75
    result = zones.wrong_side(build(track_rows(1, xs, DOWN)), CENTRE, LEFT_SIDE, 2, 0.7, 3)
    assert result["ids"] == []


def test_vehicle_on_the_centre_line_is_undetermined():
    result = zones.wrong_side(build(track_rows(1, [50] * len(DOWN), DOWN)), CENTRE, LEFT_SIDE, 2, 0.7, 3)
    assert result["undetermined"] == 1
    assert result["ids"] == []


def test_direction_of_each_half_is_inferred_from_the_majority():
    rows = [track_rows(i, [25] * len(DOWN), DOWN) for i in range(1, 5)]
    rows += [track_rows(i, [75] * len(UP), UP) for i in range(5, 8)]
    rows.append(track_rows(9, [25] * len(UP), UP))
    tracks = build(*rows)
    assert zones.infer_a_to_b_side(tracks, CENTRE, 2, 3) == LEFT_SIDE
    assert zones.infer_a_to_b_side({}, CENTRE, 2, 3) is None
