from __future__ import annotations

import logging
import os
import socket
import stat
import threading
from collections.abc import Callable
from pathlib import Path

from .midi import MidiOutput, MidiUnavailableError
from .notes import InvalidNoteError, normalize_note

MAX_REQUEST_BYTES = 64


class ServerStartupError(RuntimeError):
    """Raised when the worker cannot initialize its resources."""


class RelayServer:
    def __init__(
        self,
        midi: MidiOutput,
        socket_path: Path,
        *,
        logger: logging.Logger,
        on_runtime_error: Callable[[str], None] | None = None,
        on_recovery: Callable[[], None] | None = None,
    ) -> None:
        self._midi = midi
        self._socket_path = socket_path
        self._logger = logger
        self._on_runtime_error = on_runtime_error or (lambda _message: None)
        self._on_recovery = on_recovery or (lambda: None)
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._listener: socket.socket | None = None
        self._startup_error: BaseException | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="noterelay-worker", daemon=False)
        self._thread.start()
        if not self._ready_event.wait(5):
            self.stop()
            raise ServerStartupError("worker did not become ready")
        if self._startup_error is not None:
            self.stop()
            raise ServerStartupError(str(self._startup_error)) from self._startup_error

    def stop(self) -> None:
        self._stop_event.set()
        listener = self._listener
        if listener is not None:
            try:
                listener.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                listener.close()
            except OSError:
                pass
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
        self._thread = None

    def _prepare_socket_path(self) -> None:
        try:
            mode = self._socket_path.lstat().st_mode
        except FileNotFoundError:
            return
        if not stat.S_ISSOCK(mode):
            raise ServerStartupError(f"refusing to replace non-socket path: {self._socket_path}")
        self._socket_path.unlink()

    def _run(self) -> None:
        try:
            port_name = self._midi.open()
            self._prepare_socket_path()
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._listener = listener
            listener.bind(str(self._socket_path))
            os.chmod(self._socket_path, 0o600)
            listener.listen(8)
            listener.settimeout(0.5)
            self._logger.info("started: port=%s", port_name)
        except BaseException as exc:
            self._startup_error = exc
            self._ready_event.set()
            self._cleanup()
            return

        self._ready_event.set()
        while not self._stop_event.is_set():
            try:
                connection, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if self._stop_event.is_set():
                    break
                self._logger.exception("socket accept failed")
                continue
            with connection:
                try:
                    self._handle_connection(connection)
                except Exception:
                    self._logger.exception("unexpected connection handler failure")
                    self._reply(connection, "ERR internal_error")
        self._cleanup()

    def _receive_request(self, connection: socket.socket) -> str:
        connection.settimeout(1)
        data = bytearray()
        while True:
            chunk = connection.recv(MAX_REQUEST_BYTES + 1 - len(data))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_REQUEST_BYTES:
                raise ValueError("request too large")
        if not data or data.count(b"\n") != 1 or not data.endswith(b"\n"):
            raise ValueError("request must contain exactly one newline-terminated line")
        line = bytes(data[:-1])
        if not line:
            raise ValueError("note must not be empty")
        try:
            return line.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise ValueError("request is not valid UTF-8") from exc

    @staticmethod
    def _reply(connection: socket.socket, response: str) -> None:
        try:
            connection.sendall(f"{response}\n".encode("ascii"))
        except OSError:
            pass

    def _handle_connection(self, connection: socket.socket) -> None:
        try:
            raw_note = self._receive_request(connection)
        except (OSError, ValueError):
            self._reply(connection, "ERR invalid_request")
            return

        try:
            note = normalize_note(raw_note)
        except InvalidNoteError:
            self._reply(connection, "ERR invalid_note")
            return

        try:
            reconnected = self._midi.send_note(note, self._stop_event)
        except MidiUnavailableError as exc:
            self._logger.error("MIDI unavailable: %s", exc)
            self._on_runtime_error(str(exc))
            self._reply(connection, "ERR midi_unavailable")
            return
        except Exception:
            self._logger.exception("unexpected error while sending MIDI")
            self._reply(connection, "ERR internal_error")
            return

        if reconnected:
            self._logger.info("MIDI connection recovered: port=%s", self._midi.port_name)
        self._on_recovery()
        self._reply(connection, "OK")

    def _cleanup(self) -> None:
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.close()
            except OSError:
                pass
        self._midi.close()
        try:
            if self._socket_path.is_socket():
                self._socket_path.unlink()
        except OSError:
            self._logger.exception("failed to remove socket")
