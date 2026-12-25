from flood.live.state import BASE_CUT, MAX_CUT, Camera


def run(cam, scores, trusted=False):
    return [cam.see(s, trusted) for s in scores]


def test_one_high_picture_is_not_an_alert():
    assert run(Camera(), [0.0, 0.5, 0.5, 0.0]) == ["clear"] * 4


def test_three_in_a_row_start_and_five_low_end():
    out = run(Camera(), [0.5] * 3 + [0.0] * 5)
    assert out == ["clear", "clear"] + ["water"] * 5 + ["clear"]


def test_middling_scores_keep_an_alert_open():
    cam = Camera()
    run(cam, [0.5] * 3)
    assert run(cam, [BASE_CUT * 0.7] * 20) == ["water"] * 20


def test_unseen_road_is_not_sure_and_never_ends_an_alert():
    cam = Camera()
    assert run(cam, [None, None]) == ["not sure"] * 2
    run(cam, [0.5] * 3)
    assert run(cam, [None] * 10) == ["water"] * 10


def test_camera_learns_its_own_line_only_from_trusted_pictures():
    foggy = [0.06] * 40
    a, b = Camera(), Camera()
    run(a, foggy, trusted=True)
    run(b, foggy, trusted=False)
    assert a.cut > BASE_CUT and b.cut == BASE_CUT


def test_line_has_a_ceiling_and_never_drops_below_base():
    high, low = Camera(), Camera()
    high.clear.extend([0.6] * 50)
    low.clear.extend([0.0] * 50)
    assert high.cut == MAX_CUT and low.cut == BASE_CUT
