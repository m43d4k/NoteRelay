from __future__ import annotations

import re
import unicodedata

_NOTE_PATTERN = re.compile(r"([A-Ga-g])(#?)(-?\d{1,2})")
_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


class InvalidNoteError(ValueError):
    """Raised when a note is not valid in Ableton Live notation."""


def normalize_note(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value.strip()).replace("♯", "#")
    match = _NOTE_PATTERN.fullmatch(normalized)
    if match is None:
        raise InvalidNoteError(f"invalid note: {value!r}")

    note = f"{match.group(1).upper()}{match.group(2)}{match.group(3)}"
    note_to_number(note)
    return note


def note_to_number(note: str) -> int:
    match = _NOTE_PATTERN.fullmatch(note)
    if match is None or match.group(1) != match.group(1).upper():
        raise InvalidNoteError(f"invalid note: {note!r}")

    pitch = f"{match.group(1)}{match.group(2)}"
    try:
        pitch_index = _NOTE_NAMES.index(pitch)
    except ValueError as exc:
        raise InvalidNoteError(f"invalid note: {note!r}") from exc

    octave = int(match.group(3))
    number = (octave + 2) * 12 + pitch_index
    if not 0 <= number <= 127:
        raise InvalidNoteError(f"note out of range: {note!r}")
    return number

