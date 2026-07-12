from noterelay import __main__


def test_fatal_dialog_content(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(args, *, check):
        calls.append(args)

    monkeypatch.setattr(__main__.subprocess, "run", fake_run)
    __main__.show_fatal_dialog('bad "config"')

    assert calls
    assert calls[0][:2] == ["/usr/bin/osascript", "-e"]
    assert "NoteRelay could not start" in calls[0][2]
    assert 'bad \\"config\\"' in calls[0][2]

