from build_eval_v2 import merge


def test_second_look_wins_and_nothing_is_lost():
    a, b = ({"path": p, "label": "part", "rain": "0"} for p in "ab")
    out = {r["path"]: r for r in merge([a], [b], [{**b, "label": "puddle"}])}
    assert (out["a"]["output"], out["a"]["origin"]) == ("water", "v1")
    assert (out["b"]["output"], out["b"]["origin"]) == ("clear", "review")
