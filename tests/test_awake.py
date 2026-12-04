import subprocess

import pytest

from costco_cli import auth, awake


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(awake.time, "sleep", lambda s: None)


@pytest.mark.parametrize("text,expected", [
    ("Current System Capabilities are: CPU Graphics Audio Network \n", True),
    ("Current System Capabilities are: CPU Network \n", False),
    ("something unexpected", True),
])
def test_fully_awake(monkeypatch, text, expected):
    monkeypatch.setattr(awake.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, text, ""))
    assert awake.fully_awake() is expected


def test_waits_then_retries(monkeypatch):
    states = iter([False, False, True, True])
    monkeypatch.setattr(awake, "fully_awake", lambda: next(states))
    calls = []

    def job():
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError("cut off")
        return "ok"
    assert awake.run(job) == "ok" and len(calls) == 2
    assert next(states, "used") == "used"


@pytest.mark.parametrize("error,tries", [(auth.SignInExpired, 1), (TimeoutError, 3)])
def test_gives_up(monkeypatch, error, tries):
    monkeypatch.setattr(awake, "fully_awake", lambda: True)
    calls = []

    def job():
        calls.append(1)
        raise error("no")
    with pytest.raises(error):
        awake.run(job)
    assert len(calls) == tries
