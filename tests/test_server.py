import logging
import socket
import threading
import time
import uuid
from pathlib import Path

import pytest

from noterelay.midi import MidiUnavailableError
from noterelay.server import RelayServer


class FakeMidi:
    def __init__(self) -> None:
        self.notes: list[str] = []
        self.closed = False
        self.fail = False
        self.port_name = "IAC_Driver Bus1"
        self.thread_ids: list[int] = []

    def open(self) -> str:
        self.thread_ids.append(threading.get_ident())
        return self.port_name

    def close(self) -> None:
        self.thread_ids.append(threading.get_ident())
        self.closed = True

    def send_note(self, note: str, _stop_event: threading.Event) -> bool:
        self.thread_ids.append(threading.get_ident())
        if self.fail:
            raise MidiUnavailableError("disconnected")
        self.notes.append(note)
        return False


def request(path: Path, payload: bytes) -> bytes:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(1)
        client.connect(str(path))
        client.sendall(payload)
        client.shutdown(socket.SHUT_WR)
        return client.recv(128)


@pytest.fixture
def socket_path() -> Path:
    path = Path("/tmp") / f"noterelay-test-{uuid.uuid4().hex}.sock"
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


@pytest.fixture
def running_server(socket_path: Path):
    midi = FakeMidi()
    errors: list[str] = []
    recoveries: list[bool] = []
    server = RelayServer(
        midi,  # type: ignore[arg-type]
        socket_path,
        logger=logging.getLogger("test-server"),
        on_runtime_error=errors.append,
        on_recovery=lambda: recoveries.append(True),
    )
    server.start()
    try:
        yield server, midi, errors, recoveries, socket_path
    finally:
        server.stop()


def test_server_sends_valid_note(running_server) -> None:
    _server, midi, _errors, recoveries, path = running_server
    assert request(path, b"a#-1\n") == b"OK\n"
    assert midi.notes == ["A#-1"]
    assert recoveries == [True]


@pytest.mark.parametrize(
    ("payload", "response"),
    [
        (b"C3 extra\n", b"ERR invalid_note\n"),
        (b"C3\nextra", b"ERR invalid_request\n"),
        (b"\xff\n", b"ERR invalid_request\n"),
        (b"C9\n", b"ERR invalid_note\n"),
    ],
)
def test_server_rejects_invalid_requests(running_server, payload: bytes, response: bytes) -> None:
    assert request(running_server[-1], payload) == response


def test_server_reports_midi_failure(running_server) -> None:
    _server, midi, errors, _recoveries, path = running_server
    midi.fail = True
    assert request(path, b"C3\n") == b"ERR midi_unavailable\n"
    assert errors == ["disconnected"]


def test_server_rejects_extra_data_arriving_after_newline(running_server) -> None:
    path = running_server[-1]
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(1)
        client.connect(str(path))
        client.sendall(b"C3\n")
        client.sendall(b"extra")
        client.shutdown(socket.SHUT_WR)
        assert client.recv(128) == b"ERR invalid_request\n"


def test_server_rejects_request_larger_than_64_bytes(running_server) -> None:
    assert request(running_server[-1], b"C" * 64 + b"\n") == b"ERR invalid_request\n"


def test_server_receive_deadline_is_not_extended_by_partial_data(running_server) -> None:
    path = running_server[-1]
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(2)
        client.connect(str(path))
        client.sendall(b"C")
        time.sleep(0.6)
        client.sendall(b"3")
        time.sleep(0.5)
        assert client.recv(128) == b"ERR invalid_request\n"


def test_server_removes_socket_on_stop(running_server) -> None:
    server, _midi, _errors, _recoveries, path = running_server
    assert path.exists()
    server.stop()
    assert not path.exists()


def test_all_midi_operations_run_on_worker_thread(running_server) -> None:
    server, midi, _errors, _recoveries, path = running_server
    main_thread_id = threading.get_ident()
    assert request(path, b"C3\n") == b"OK\n"
    server.stop()

    assert midi.thread_ids
    assert len(set(midi.thread_ids)) == 1
    assert midi.thread_ids[0] != main_thread_id
