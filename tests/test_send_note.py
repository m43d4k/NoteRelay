import logging
import socket
import threading
import time
import uuid
from pathlib import Path

import send_note

from noterelay.server import RelayServer
from tests.test_server import FakeMidi


def test_send_note_end_to_end(monkeypatch, capsys) -> None:
    midi = FakeMidi()
    path = Path("/tmp") / f"noterelay-client-{uuid.uuid4().hex}.sock"
    server = RelayServer(midi, path, logger=logging.getLogger("test-client"))  # type: ignore[arg-type]
    server.start()
    monkeypatch.setattr(send_note, "SOCKET_PATH", path)
    try:
        assert send_note.main(["a#-1"]) == 0
    finally:
        server.stop()
        path.unlink(missing_ok=True)
    assert capsys.readouterr().out == "OK\n"
    assert midi.notes == ["A#-1"]


def test_send_note_rejects_invalid_arguments(capsys) -> None:
    assert send_note.main([]) == 1
    assert capsys.readouterr().out == "ERR invalid_arguments\n"


def test_send_note_reports_connect_failure(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(send_note, "SOCKET_PATH", tmp_path / "missing.sock")
    assert send_note.main(["C3"]) == 1
    assert capsys.readouterr().out == "ERR connect_failed\n"


def test_send_note_deadline_covers_the_whole_exchange(monkeypatch, capsys) -> None:
    path = Path("/tmp") / f"noterelay-timeout-{uuid.uuid4().hex}.sock"
    ready = threading.Event()

    def slow_server() -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(str(path))
            listener.listen(1)
            ready.set()
            connection, _ = listener.accept()
            with connection:
                while connection.recv(64):
                    pass
                time.sleep(0.6)
                connection.sendall(b"O")
                time.sleep(0.6)
                try:
                    connection.sendall(b"K\n")
                except BrokenPipeError:
                    pass

    thread = threading.Thread(target=slow_server)
    thread.start()
    ready.wait(1)
    monkeypatch.setattr(send_note, "SOCKET_PATH", path)
    try:
        assert send_note.main(["C3"]) == 1
    finally:
        thread.join(2)
        path.unlink(missing_ok=True)
    assert capsys.readouterr().out == "ERR timeout\n"
