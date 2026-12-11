from pathlib import Path

import pytest

from settings import ConfigurationError, Settings


def test_import_does_not_load_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HUNTER_API_KEY", raising=False)
    import server

    assert callable(server.create_server)


def test_dotenv_fallback_and_environment_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / ".env"
    path.write_text("HUNTER_API_KEY=synthetic-file-key\n", encoding="utf-8")
    monkeypatch.delenv("HUNTER_API_KEY", raising=False)
    assert Settings.load(path).api_key.get_secret_value() == "synthetic-file-key"
    monkeypatch.setenv("HUNTER_API_KEY", " synthetic-environment-key ")
    settings = Settings.load(path)
    assert settings.api_key.get_secret_value() == "synthetic-environment-key"
    assert "synthetic-environment-key" not in repr(settings)


@pytest.mark.parametrize("value", [None, "", "  ", "embedded space", "invalid\nvalue"])
def test_invalid_configuration(
    value: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if value is None:
        monkeypatch.delenv("HUNTER_API_KEY", raising=False)
    else:
        monkeypatch.setenv("HUNTER_API_KEY", value)
    with pytest.raises(ConfigurationError, match="Set HUNTER_API_KEY"):
        Settings.load(tmp_path / ".env")


def test_unreadable_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HUNTER_API_KEY", raising=False)
    path = tmp_path / ".env"
    path.write_bytes(b"\xff")
    with pytest.raises(ConfigurationError, match="Could not read"):
        Settings.load(path)
