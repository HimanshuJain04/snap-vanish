import pytest

from snap_vanish.snap_test import parse_arguments


@pytest.mark.parametrize(
    "argv",
    [
        ["--replay", "a.jsonl", "--camera", "0"],
        ["--label", "x"],
        ["--expect", "3"],
        ["--record", "new.jsonl"],
        ["--record", "new.jsonl", "--expect", "-1"],
        ["--record", "new.jsonl", "--replay", "a.jsonl"],
    ],
    ids=[
        "camera-with-replay",
        "label-alone",
        "expect-alone",
        "record-without-expect",
        "negative-expect",
        "record-with-replay",
    ],
)
def test_conflicting_arguments_are_rejected(argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        parse_arguments(argv)
