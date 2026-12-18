from superfreetts_addon import system_utils


def test_open_path_windows_calls_startfile(monkeypatch):
    calls = []

    def fake(path):
        calls.append(path)

    monkeypatch.setattr(system_utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(system_utils.os, "startfile", fake, raising=False)
    assert system_utils.open_path("C:/tmp/log") is True
    assert calls == ["C:/tmp/log"]


def test_open_path_linux_uses_xdg_open(monkeypatch):
    calls = []

    def fake_popen(args):
        calls.append(args)

    monkeypatch.setattr(system_utils.platform, "system", lambda: "Linux")
    monkeypatch.setattr(system_utils.subprocess, "Popen", fake_popen)
    assert system_utils.open_path("/tmp/log") is True
    assert calls == [["xdg-open", "/tmp/log"]]


def test_open_path_returns_false_when_xdg_open_fails(monkeypatch):
    def fake_popen(args):
        raise OSError("boom")

    monkeypatch.setattr(system_utils.platform, "system", lambda: "Linux")
    monkeypatch.setattr(system_utils.subprocess, "Popen", fake_popen)
    assert system_utils.open_path("/tmp/log") is False
