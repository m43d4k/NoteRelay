import logging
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
