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

    def _send_once(self, note_number: int, stop_event: threading.Event) -> None:
        if self._output is None:
            raise MidiUnavailableError("MIDI output is not open")
        channel_offset = self._config.channel - 1
        self._output.send_message([0x90 + channel_offset, note_number, 127])
        stop_event.wait(0.05)
        self._output.send_message([0x80 + channel_offset, note_number, 0])

    def send_note(self, note: str, stop_event: threading.Event) -> bool:
        note_number = note_to_number(note)
        reconnected = False
        try:
            self._send_once(note_number, stop_event)
            return reconnected
        except Exception:
            self.close()

        try:
            self.open()
            reconnected = True
            self._send_once(note_number, stop_event)
            return reconnected
        except Exception as exc:
            self.close()
            raise MidiUnavailableError(str(exc)) from exc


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
