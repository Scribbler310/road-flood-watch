from freeze_eval import OUTPUT, agreement, latest
from label import KEYS


def test_every_label_has_an_output():
    assert set(KEYS.values()) == set(OUTPUT)


def test_changed_answers_and_repeats():
    answers = latest([{"n": "0", "label": "dry"}, {"n": "0", "label": "wet"}, {"n": "1", "label": "part"}])
    queue = [{"path": "a"}, {"path": "a", "repeat": True}]
    assert agreement(queue, answers) == [("wet", "part")]
