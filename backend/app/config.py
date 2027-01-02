"""Application settings, read from the environment and `.env`."""

lazy from functools import cache
lazy from typing import TYPE_CHECKING, Annotated, Literal

lazy from limits import RateLimitItem, parse
lazy from pydantic import (
    AnyHttpUrl,
    BeforeValidator,
    HttpUrl,
    PlainSerializer,
    SecretStr,
    WithJsonSchema,
    model_validator,
)
lazy from pydantic_settings import BaseSettings, SettingsConfigDict

if TYPE_CHECKING:
    lazy from typing import ClassVar


def _blank_to_empty(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return ""
    return value


def _validate_rate_limit(value: object) -> RateLimitItem:
    if isinstance(value, RateLimitItem):
        return value
    if not isinstance(value, str):
        msg: str = "Invalid rate limit format."
        raise TypeError(msg)
    try:
        return parse(value)
    except ValueError as error:
        msg = "Invalid rate limit format."
        raise ValueError(msg) from error


type EndpointUrl = Annotated[
    HttpUrl | Literal[""],
    BeforeValidator(_blank_to_empty),
]
type RateLimit = Annotated[
    RateLimitItem,
    BeforeValidator(_validate_rate_limit),
    PlainSerializer(str, return_type=str),
    WithJsonSchema({"type": "string"}),
]


def _validate_azure_settings(settings: Settings) -> Settings:
    if not settings.testing:
        missing: list[str] = [
            name
            for name, value in [
                ("AZURE_OPENAI_ENDPOINT", str(settings.azure_openai_endpoint)),
                (
                    "AZURE_OPENAI_API_KEY",
                    settings.azure_openai_api_key.get_secret_value(),
                ),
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
    azure_openai_endpoint: EndpointUrl = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    azure_openai_api_version: str = ""
    cors_allowed_origins: list[AnyHttpUrl] = [AnyHttpUrl("http://localhost:3000")]
    chat_rate_limit: RateLimit = parse("10/minute")
    testing: bool = False

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        arbitrary_types_allowed=True,
        env_file=".env",
        extra="ignore",
        frozen=True,
    )

    @model_validator(mode="after")
    def validate_azure_settings(self) -> Settings:
        """Require the Azure OpenAI endpoint, key, and API version outside tests."""
        return _validate_azure_settings(self)


@cache
def get_settings() -> Settings:
    """Return the settings, read once per process."""
    return Settings()
