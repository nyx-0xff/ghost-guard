import json
import os
from dataclasses import asdict
from pathlib import Path

import jsonschema
import pytest

from ghost_guard import config
from ghost_guard.exceptions import OperationalError


def test_default_and_exclusive_init(tmp_path):
    defaults = config.Settings()
    assert config.load(tmp_path) == defaults
    config.init(tmp_path)
    target = tmp_path / config.NAME
    original = target.read_bytes()
    assert json.loads(original) == asdict(defaults)
    schema = Path(__file__).resolve().parents[1] / "docs/schema/config-v1.json"
    jsonschema.validate(json.loads(original), json.loads(schema.read_text(encoding="utf-8")))
    assert config.load(tmp_path) == defaults
    with pytest.raises(OperationalError, match="exists"):
        config.init(tmp_path)
    assert target.read_bytes() == original
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize(
    "data",
    [
        b"x" * 8193,
        bytes([255]),
        b"[]",
        b'{"version":1,"secret":"fixture-private"}',
        b'{"version":true}',
        b'{"version":2}',
        b'{"version":1,"version":1}',
        b'{"version":1,"entropy":1e400}',
        b'{"version":1,"timeout":"30"}',
        b'{"version":1,"entropy":false}',
        b'{"version":1,"format":[]}',
        b'{"version":1,"model":"fixture-private"}',
        b"[" * 5100,
    ],
)
def test_reject_invalid_settings_without_echo(tmp_path, data):
    (tmp_path / config.NAME).write_bytes(data)
    with pytest.raises(OperationalError) as exc:
        config.load(tmp_path)
    assert "fixture-private" not in str(exc.value)


def test_fields_and_unsafe_file(tmp_path):
    path = tmp_path / config.NAME
    path.mkdir()
    with pytest.raises(OperationalError, match="regular file"):
        config.load(tmp_path)
    path.rmdir()
    path.write_text(
        json.dumps(dict(version=1, timeout=1, format="json", entropy=8, model="gemini-2.5-flash"))
    )
    assert config.load(tmp_path) == config.Settings(
        entropy=8, timeout=1, format="json", model="gemini-2.5-flash"
    )


def test_failure_does_not_leave_partial_config(tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("fixture-private")

    monkeypatch.setattr(config, "_publish", fail)
    with pytest.raises(OperationalError, match="atomically"):
        config.init(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_config_replacement_is_rejected_before_read(tmp_path, monkeypatch):
    config.init(tmp_path)
    monkeypatch.setattr(os.path, "samestat", lambda *_args: False)
    with pytest.raises(OperationalError, match="changed during open"):
        config.load(tmp_path)


def test_configuration_creation_failure_before_open_keeps_directory_empty(tmp_path, monkeypatch):
    def deny_temp_file(**_options):
        raise PermissionError("sensitive synthetic worktree")

    monkeypatch.setattr(config, "NamedTemporaryFile", deny_temp_file)
    with pytest.raises(OperationalError, match="atomically") as exc:
        config.init(tmp_path)
    assert "sensitive" not in str(exc.value)
    assert not list(tmp_path.iterdir())
