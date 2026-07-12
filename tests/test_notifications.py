from noterelay.app import NotificationGate, display_notification


def test_notification_is_suppressed_until_recovery() -> None:
    displayed: list[str] = []
    gate = NotificationGate(displayed.append)

    gate.report("first")
    gate.report("duplicate")
    assert displayed == ["first"]

    gate.recover()
    gate.report("after recovery")
    assert displayed == ["first", "after recovery"]


def test_macos_notification_content(monkeypatch) -> None:
    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr("noterelay.app.rumps.notification", lambda *args: calls.append(args))

    display_notification("MIDI port disappeared")

    assert calls == [("NoteRelay", "MIDI error", "MIDI port disappeared")]


def test_notification_backend_failure_is_contained() -> None:
    def fail(_message: str) -> None:
        raise RuntimeError("notification service failed")

    gate = NotificationGate(fail)
    gate.report("MIDI port disappeared")
    gate.report("duplicate")
