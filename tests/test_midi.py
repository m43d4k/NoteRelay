import threading

from noterelay.config import MidiConfig, Selector
from noterelay.midi import MidiOutput


class FakeOutput:
    def __init__(self, fail_on_call: int | None = None) -> None:
        self.fail_on_call = fail_on_call
        self.calls = 0
        self.messages: list[list[int]] = []
        self.opened = False

    def get_ports(self) -> list[str]:
        return ["IAC_Driver Bus1"]

    def open_port(self, _index: int, _name: str) -> None:
        self.opened = True

    def close_port(self) -> None:
        self.opened = False

    def send_message(self, message: list[int]) -> None:
        self.calls += 1
        if self.calls == self.fail_on_call:
            raise RuntimeError("simulated MIDI failure")
        self.messages.append(message)


def config() -> MidiConfig:
    return MidiConfig(
        channel=16,
        device=Selector("name", "IAC_Driver"),
        port=Selector("name", "Bus1"),
    )


def test_note_on_failure_retries_note_on_only_then_sends_note_off() -> None:
    first = FakeOutput(fail_on_call=1)
    second = FakeOutput()
    outputs = iter([first, second])
    midi = MidiOutput(config(), midi_factory=lambda: next(outputs))
    midi.open()

    assert midi.send_note("A#-1", threading.Event()) is True

    assert first.messages == []
    assert second.messages == [[0x9F, 22, 127], [0x8F, 22, 0]]


def test_note_off_failure_retries_note_off_without_resending_note_on() -> None:
    first = FakeOutput(fail_on_call=2)
    second = FakeOutput()
    outputs = iter([first, second])
    midi = MidiOutput(config(), midi_factory=lambda: next(outputs))
    midi.open()

    assert midi.send_note("A#-1", threading.Event()) is True

    assert first.messages == [[0x9F, 22, 127]]
    assert second.messages == [[0x8F, 22, 0]]
