from __future__ import annotations

import fcntl
import logging
import logging.handlers
import signal
import subprocess
import sys
from pathlib import Path
from types import FrameType
from typing import IO

from .config import CONFIG_PATH, PROJECT_ROOT, ConfigError, load_config, select_port

SOCKET_PATH = PROJECT_ROOT / "midi_trigger.sock"
LOCK_PATH = PROJECT_ROOT / "noterelay.lock"
LOG_PATH = PROJECT_ROOT / "midisock.log"


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("noterelay")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.handlers.RotatingFileHandler(
            LOG_PATH,
            maxBytes=1024 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


def show_fatal_dialog(message: str) -> None:
    escaped = message.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    script = f'display alert "NoteRelay could not start" message "{escaped}" as critical'
    try:
        subprocess.run(["/usr/bin/osascript", "-e", script], check=False)
    except OSError:
        print(f"NoteRelay could not start: {message}", file=sys.stderr)


def _print_error(message: str) -> int:
    print(f"ERR {message}", file=sys.stderr)
    return 1


def run_utility(argument: str) -> int:
    try:
        from .midi import list_midi_ports

        ports = list_midi_ports()
        if argument == "--list":
            for port in ports:
                print(port)
            return 0
        config = load_config()
        port = select_port(config, ports)
        print(f'OK port="{port}" channel={config.channel}')
        return 0
    except Exception as exc:
        return _print_error(str(exc))


def acquire_lock() -> IO[str] | None:
    lock_file = LOCK_PATH.open("a+", encoding="utf-8")
    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock_file.close()
        return None
    return lock_file


def run_server() -> int:
    logger = configure_logging()
    lock_file = acquire_lock()
    if lock_file is None:
        return 0

    server = None
    try:
        config = load_config(CONFIG_PATH)
        from .app import NoteRelayApp, NotificationGate, display_notification
        from .midi import MidiOutput
        from .server import RelayServer

        notifications = NotificationGate(display_notification)
        server = RelayServer(
            MidiOutput(config),
            SOCKET_PATH,
            logger=logger,
            on_runtime_error=notifications.report,
            on_recovery=notifications.recover,
        )
        server.start()
        app = NoteRelayApp(server)

        def handle_signal(_signum: int, _frame: FrameType | None) -> None:
            app.quit()

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
        app.run()
        logger.info("stopped")
        return 0
    except Exception as exc:
        logger.exception("startup failed")
        show_fatal_dialog(str(exc))
        return 1
    finally:
        if server is not None:
            server.stop()
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        lock_file.close()


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments in (["--list"], ["--check"]):
        return run_utility(arguments[0])
    if arguments:
        return _print_error("usage: run.sh [--list|--check]")
    return run_server()


if __name__ == "__main__":
    raise SystemExit(main())

