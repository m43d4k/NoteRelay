from __future__ import annotations

import threading
from collections.abc import Callable

import rumps

from .server import RelayServer


class NotificationGate:
    def __init__(self, display: Callable[[str], None]) -> None:
        self._display = display
        self._active = False
        self._lock = threading.Lock()

    def report(self, message: str) -> None:
        with self._lock:
            if self._active:
                return
            self._active = True
        try:
            self._display(message)
        except Exception:
            # A notification failure must not stop MIDI request processing.
            pass

    def recover(self) -> None:
        with self._lock:
            self._active = False


def display_notification(message: str) -> None:
    rumps.notification("NoteRelay", "MIDI error", message)


class NoteRelayApp(rumps.App):
    def __init__(self, server: RelayServer) -> None:
        super().__init__("🎛 NoteRelay", quit_button=None)
        self._server = server
        self.menu = [rumps.MenuItem("Quit", callback=self.quit)]

    def quit(self, _sender: object | None = None) -> None:
        self._server.stop()
        rumps.quit_application()
