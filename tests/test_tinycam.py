import datetime as dt

from flood.tinycam import parse, sun_elevation


def test_painted_floods_and_altered_copies_are_left_out():
    assert parse("train/flooded/I20240414_060651_FLOOD_4_flood_640.png") is None
    assert parse("train/flooded/CAM_BF_01_20220519011822_flood_640.png") is None
    assert parse("train/not_flooded/CAM_BF_01_20220515004821_24.jpg") is None
    assert parse("train/flooded/Flood_435.jpg") is None


def test_real_pictures_keep_camera_place_and_label():
    a = parse("val/flooded/CAM_CB_01_20220613133022.jpg")
    b = parse("train/flooded/1723230007Flood.jpg")
    assert a["place"] == b["place"] == "CB-street"
    assert a["published"] == "flooded" and a["time"].hour == 13
    assert parse("val/not_flooded/1723837687NoFlood.jpg")["published"] == "not_flooded"


def test_sun_height():
    assert sun_elevation(dt.datetime(2022, 6, 21, 17, 15)) > 75  # summer noon in North Carolina
    assert sun_elevation(dt.datetime(2022, 6, 21, 5, 0)) < -20
