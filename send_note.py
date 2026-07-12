#!/usr/bin/env python3
from __future__ import annotations

import socket
import sys
import time
import unicodedata
from pathlib import Path

SOCKET_PATH = Path(__file__).resolve().parent / "midi_trigger.sock"
TIMEOUT_SECONDS = 1.0
VALID_RESPONSES = {
    "ERR invalid_request",
    "ERR invalid_note",
    "ERR midi_unavailable",
    "ERR internal_error",
}


def normalize_note(value: str) -> str:
    value = unicodedata.normalize("NFKC", value.strip()).replace("♯", "#")
    if value:
        value = value[0].upper() + value[1:]
    return value


def fail(code: str) -> int:
    print(f"ERR {code}")
    return 1


def remaining_time(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise socket.timeout("communication deadline exceeded")
    return remaining


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        return fail("invalid_arguments")

    note = normalize_note(arguments[0])
    deadline = time.monotonic() + TIMEOUT_SECONDS
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(remaining_time(deadline))
            client.connect(str(SOCKET_PATH))
            client.settimeout(remaining_time(deadline))
            client.sendall(f"{note}\n".encode("utf-8", "strict"))
            client.settimeout(remaining_time(deadline))
            client.shutdown(socket.SHUT_WR)
            response = bytearray()
            while b"\n" not in response:
                client.settimeout(remaining_time(deadline))
                chunk = client.recv(65 - len(response))
                if not chunk:
                    return fail("invalid_response")
                response.extend(chunk)
                if len(response) > 64:
                    return fail("invalid_response")
    except socket.timeout:
        return fail("timeout")
    except (OSError, UnicodeError):
        return fail("connect_failed")

    line, remainder = bytes(response).split(b"\n", 1)
    if remainder:
        return fail("invalid_response")
    try:
        result = line.decode("ascii", "strict")
    except UnicodeDecodeError:
        return fail("invalid_response")

    if result == "OK":
        print("OK")
        return 0
    if result in VALID_RESPONSES:
        print(result)
        return 1
    return fail("invalid_response")


if __name__ == "__main__":
    raise SystemExit(main())
