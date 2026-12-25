from flood.ask import parse


def test_unreadable_answers_are_never_clear():
    assert parse('{"answer": "water"}') == "water"
    assert [parse(t) for t in ("", "road is fine", '{"answer": "dry"}', "[]", '{"x": 1}')] == ["not sure"] * 5
