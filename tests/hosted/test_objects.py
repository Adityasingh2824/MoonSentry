from types import SimpleNamespace

import pytest

from services import hosted_objects as objects


def test_ciphertext_namespace_expiry_and_erasure(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("HOSTED_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("HOSTED_RETENTION_DAYS", "1")
    clock = SimpleNamespace(time=lambda: 1000)
    monkeypatch.setattr(objects, "time", clock)
    run, name = "run_" + "f"*32, "fixture.json"
    objects.write("one", run, name, b"Fictional fragment A")
    objects.write("two", run, name, b"Fictional fragment B")
    assert objects.read("one", run, name) == b"Fictional fragment A"
    first = objects.prefixes("one", run)[0] / name
    second = objects.prefixes("two", run)[0] / name
    ciphertext = first.read_bytes()
    assert b"Fictional fragment A" not in ciphertext
    second.write_bytes(ciphertext)
    with pytest.raises(FileNotFoundError):
        objects.read("two", run, name)
    with pytest.raises(FileNotFoundError):
        objects.read("../one", run, name)
    monkeypatch.setenv("APP_ENV", "ci")
    with pytest.raises(FileNotFoundError):
        objects.read("one", run, name)
    monkeypatch.setenv("APP_ENV", "staging")
    clock.time = lambda: 1000+86400
    with pytest.raises(FileNotFoundError):
        objects.read("one", run, name)
    clock.time = lambda: 1001
    objects.erase("one", run)
    first.parent.mkdir(parents=True)
    first.write_bytes(ciphertext)
    for access in (lambda: objects.read("one", run, name), lambda: objects.write("one", run, name, b"retry")):
        with pytest.raises(FileNotFoundError):
            access()
