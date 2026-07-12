from __future__ import annotations

import threading
from typing import Any, Callable

from .config import MidiConfig, select_port
from .notes import note_to_number


class MidiUnavailableError(RuntimeError):
    """Raised when the configured MIDI output cannot be used."""


class MidiOutput:
    def __init__(
        self,
        config: MidiConfig,
        *,
        midi_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._config = config
        self._midi_factory = midi_factory
        self._output: Any | None = None
        self.port_name: str | None = None

    def _create_output(self) -> Any:
        if self._midi_factory is not None:
            return self._midi_factory()
        import rtmidi

        return rtmidi.MidiOut(rtapi=rtmidi.API_MACOSX_CORE, name="NoteRelay")

    def list_ports(self) -> list[str]:
        output = self._create_output()
        try:
            return list(output.get_ports())
        finally:
            try:
                output.close_port()
            except Exception:
                pass

    def open(self) -> str:
        self.close()
        output = self._create_output()
        try:
            ports = list(output.get_ports())
            selected = select_port(self._config, ports)
            output.open_port(ports.index(selected), "NoteRelay")
        except Exception as exc:
            try:
                output.close_port()
            except Exception:
                pass
            raise MidiUnavailableError(str(exc)) from exc
        self._output = output
        self.port_name = selected
        return selected

    def close(self) -> None:
        output, self._output = self._output, None
        self.port_name = None
        if output is not None:
            try:
                output.close_port()
            except Exception:
                pass

    def _send_message_with_retry(self, message: list[int]) -> bool:
        if self._output is None:
            try:
                self.open()
            except Exception as exc:
                raise MidiUnavailableError(str(exc)) from exc
        try:
            self._output.send_message(message)
            return False
        except Exception:
            self.close()

        try:
            self.open()
            self._output.send_message(message)
            return True
        except Exception as exc:
            self.close()
            raise MidiUnavailableError(str(exc)) from exc

    def send_note(self, note: str, stop_event: threading.Event) -> bool:
        note_number = note_to_number(note)
        channel_offset = self._config.channel - 1
        note_on = [0x90 + channel_offset, note_number, 127]
        note_off = [0x80 + channel_offset, note_number, 0]

        note_on_reconnected = self._send_message_with_retry(note_on)
        stop_event.wait(0.05)
        note_off_reconnected = self._send_message_with_retry(note_off)
        return note_on_reconnected or note_off_reconnected


def list_midi_ports() -> list[str]:
    import rtmidi

    output = rtmidi.MidiOut(rtapi=rtmidi.API_MACOSX_CORE, name="NoteRelay Check")
    try:
        return list(output.get_ports())
    finally:
        try:
            output.close_port()
        except Exception:
            pass
