from flood.live.state import ALERT, SOME, Camera


def run(cam, scores, trusted=False):
    return [cam.see(s, trusted) for s in scores]


def test_one_high_picture_is_not_an_alert():
    assert run(Camera(), [0.0, 0.5, 0.5, 0.0]) == ["clear"] * 4


def test_three_in_a_row_start_and_five_low_end():
    out = run(Camera(), [0.5] * 3 + [0.0] * 5)
    assert out == ["clear", "clear"] + ["water"] * 5 + ["clear"]


def test_a_puddle_is_shown_but_is_not_an_alert():
    assert run(Camera(), [0.12] * 5) == ["clear"] * 2 + ["some water"] * 3


def test_middling_scores_keep_an_alert_open():
    cam = Camera()
    run(cam, [0.5] * 3)
    assert run(cam, [ALERT[0] * 0.7] * 20) == ["water"] * 20


def test_unseen_road_is_not_sure_and_never_ends_an_alert():
    cam = Camera()
    assert run(cam, [None, None]) == ["not sure"] * 2
    run(cam, [0.5] * 3)
    assert run(cam, [None] * 10) == ["water"] * 10


def test_camera_learns_its_own_line_only_from_trusted_pictures():
    a, b = Camera(), Camera()
    run(a, [0.19] * 40, trusted=True)
    run(b, [0.19] * 40, trusted=False)
    assert a.cut > ALERT[0] and b.cut == ALERT[0]


def test_alert_line_has_a_ceiling_and_a_floor_and_the_quiet_line_never_learns():
    high, low = Camera(), Camera()
    high.clear.extend([0.6] * 50)
    low.clear.extend([0.0] * 50)
    assert high.cut == ALERT[1] and low.cut == ALERT[0]
    assert high.some.line(high.clear) == low.some.line(low.clear) == SOME
