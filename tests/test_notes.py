import pytest

from noterelay.notes import InvalidNoteError, normalize_note, note_to_number


@pytest.mark.parametrize(
    ("note", "number"),
    [("C-2", 0), ("A#-1", 22), ("C3", 60), ("G8", 127)],
)
def test_ableton_note_mapping(note: str, number: int) -> None:
    assert note_to_number(note) == number


def test_normalize_note_is_case_insensitive() -> None:
    assert normalize_note(" a#-1 ") == "A#-1"


@pytest.mark.parametrize("note", ["B#3", "Db3", "C-3", "G#8", "C9", "not-a-note"])
def test_invalid_notes_are_rejected(note: str) -> None:
    with pytest.raises(InvalidNoteError):
        normalize_note(note)

