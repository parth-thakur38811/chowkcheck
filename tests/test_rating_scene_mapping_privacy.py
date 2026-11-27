import os

import numpy as np
import pytest

import privacy
from mapping import haversine_m, parse_coordinates
from measures import rating
from scene import Scene


def summary(count=0, share=None, median=None, limit_share=None):
    return {"count": count, "over_who_share": share, "median": median, "over_limit_share": limit_share}


def test_rating_without_problems_is_ten():
    assert rating.rate(100, 0, summary(10, 0.1, 25))["rating"] == 10


def test_rating_loses_points_and_never_drops_below_one():
    result = rating.rate(100, 20, summary(10, 0.9, 60, 0.5))
    assert result["speed_points"] == 5
    assert result["wrong_points"] == 4
    assert result["rating"] == 1


def test_rating_without_speeds_only_counts_wrong_way():
    result = rating.rate(100, 3, summary())
    assert result["speed_points"] == 0
    assert result["wrong_points"] == 2
    assert result["rating"] == 8


def test_suggestions_follow_the_rules():
    items = rating.suggestions(summary(10, 0.8, 45), 3, "wrong-way")
    assert any("speed breakers" in item for item in items)
    assert any("No Entry" in item for item in items)
    assert "No major problem" in rating.suggestions(summary(10, 0.1, 25), 0, "wrong-way")[0]


def test_scene_validation_and_round_trip():
    scene = Scene(line_a=[[0, 10], [100, 10]], line_b=[[0, 90], [100, 90]], distance_m=20, recorded_at="08:30")
    assert Scene.from_dict(scene.to_dict()) == scene
    with pytest.raises(ValueError):
        Scene(line_a=[[0, 10], [0, 10]], line_b=[[0, 90], [100, 90]])
    with pytest.raises(ValueError):
        Scene(line_a=[[0, 10], [100, 10]], line_b=[[0, 90], [100, 90]], road_type="two_way")
    with pytest.raises(ValueError):
        Scene(line_a=[[0, 10], [100, 10]], line_b=[[0, 90], [100, 90]], recorded_at="8.30am")


def test_haversine_one_degree_of_latitude():
    assert haversine_m(18.0, 73.0, 19.0, 73.0) == pytest.approx(111195, rel=1e-3)
    assert parse_coordinates("18.52, 73.85") == (18.52, 73.85)
    with pytest.raises(ValueError):
        parse_coordinates("pune")


def test_temporary_copy_is_deleted_even_after_an_error():
    with pytest.raises(RuntimeError):
        with privacy.temporary_copy(b"video", ".mp4") as path:
            assert os.path.exists(path)
            raise RuntimeError("crash")
    assert not os.path.exists(path)


def test_pixelate_changes_only_the_box():
    image = np.zeros((100, 100, 3), np.uint8)
    image[40:60, 40:60] = np.indices((20, 20)).sum(axis=0)[..., None] * 6
    out = privacy.pixelate_regions(image, [(40, 40, 60, 60)])
    assert not np.array_equal(out[40:60, 40:60], image[40:60, 40:60])
    assert np.array_equal(out[:30], image[:30])
