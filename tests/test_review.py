from choose_review import clashes


def row(path, minute, label):
    return {"path": path, "time_utc": f"2022-01-01T00:{minute:02}:00+00:00", "label": label}


def test_only_close_pictures_with_different_outputs_clash():
    rows = [row("a", 0, "puddle"), row("b", 10, "part"), row("c", 50, "dry"), row("d", 55, "wet")]
    assert clashes(rows) == {"a", "b"}
