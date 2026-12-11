"""Explicit configuration for the local stdio application."""

import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr


class ConfigurationError(ValueError):
    """A safe, actionable startup configuration error."""


class Settings(BaseModel):
    api_key: SecretStr

    @classmethod
    def load(cls, env_file: Path | None = None) -> "Settings":
        if env_file is None:
            env_file = Path(__file__).with_name(".env")

        key = os.getenv("HUNTER_API_KEY")
        if key is None:
            try:
                key = dotenv_values(env_file, interpolate=False).get("HUNTER_API_KEY")
            except (OSError, UnicodeError):
                raise ConfigurationError(
                    "Could not read the local .env file."
                ) from None
        key = (key or "").strip()
        if not key or any(not 33 <= ord(char) <= 126 for char in key):
            raise ConfigurationError(
                "Set HUNTER_API_KEY to a nonempty credential without whitespace "
                "in the process environment or project .env file."
            )
        return cls(api_key=SecretStr(key))
