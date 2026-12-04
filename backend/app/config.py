"""Application settings, read from the environment and `.env`."""

lazy from functools import cache
lazy from typing import TYPE_CHECKING

lazy from limits import parse
lazy from pydantic import field_validator, model_validator
lazy from pydantic_settings import BaseSettings, SettingsConfigDict

if TYPE_CHECKING:
    lazy from typing import ClassVar


def _validate_rate_limit(value: str) -> str:
    try:
        parse(value)
    except ValueError as error:
        msg: str = f"Invalid rate limit format: {value}"
        raise ValueError(msg) from error
    return value


def _validate_azure_settings(settings: Settings) -> Settings:
    if not settings.testing:
        missing: list[str] = [
            name
            for name, value in [
                ("AZURE_OPENAI_ENDPOINT", settings.azure_openai_endpoint),
                ("AZURE_OPENAI_API_KEY", settings.azure_openai_api_key),
                ("AZURE_OPENAI_API_VERSION", settings.azure_openai_api_version),
            ]
            if not value.strip()
        ]
        if missing:
            msg: str = f"Missing required Azure OpenAI settings: {', '.join(missing)}"
            raise ValueError(msg)
    return settings


class Settings(BaseSettings):
    """Runtime configuration; Azure credentials are required outside tests."""

    # pydantic-settings reads each field from its upper-cased name as the env var
    # (AZURE_OPENAI_ENDPOINT, CHAT_RATE_LIMIT, TESTING, …) case-insensitively, so
    # no explicit aliases are needed.
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = ""
    cors_allowed_origins: list[str] = ["http://localhost:3000"]
    chat_rate_limit: str = "10/minute"
    testing: bool = False

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        frozen=True,
    )

    @field_validator("chat_rate_limit", mode="after")
    @classmethod
    def validate_rate_limit(cls, v: str) -> str:
        """Check that the rate limit parses as a `limits` expression."""
        return _validate_rate_limit(v)

    @model_validator(mode="after")
    def validate_azure_settings(self) -> Settings:
        """Require the Azure OpenAI endpoint, key and API version outside tests."""
        return _validate_azure_settings(self)


@cache
def get_settings() -> Settings:
    """Return the settings, read once per process."""
    return Settings()
