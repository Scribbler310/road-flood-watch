import csv

from flood.views import VIEWS, clear_picture, roads, view_of


def test_view_changes_when_the_camera_moved():
    assert view_of("CAM_BF_01", "2021-11-08T14:30:00+00:00") == "CAM_BF_01/A"
    assert view_of("CAM_BF_01", "2022-05-17T00:42:00+00:00") == "CAM_BF_01/B"
    assert view_of("I2024", "") == "I2024/A"


def test_outlines_cover_part_of_the_picture():
    assert all(0.01 < m.mean() < 0.9 for v in VIEWS for m in roads(v, 240, 320))


def test_clear_pictures_are_not_test_pictures():
    used = {r["path"] for r in csv.DictReader(open("labels/eval_v2.csv", encoding="utf8"))}
    assert not used & {clear_picture(v, n) for v in VIEWS for n in "01"}
