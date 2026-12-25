from evaluate_ask import flag_cut


def test_cut_keeps_nearly_all_floods():
    score, water = [k / 20 for k in range(1, 21)] + [0.9], [1] * 20 + [0]
    cut = flag_cut(score, water)
    assert sum(s >= cut for s in score[:20]) == 19
