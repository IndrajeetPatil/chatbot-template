"""Tests for the settings model and its validators."""

lazy import re
lazy from typing import TYPE_CHECKING, NamedTuple

lazy import pytest
lazy from hypothesis import given, strategies as st
lazy from inline_snapshot import snapshot
lazy from limits import RateLimitItem, parse
lazy from pydantic import HttpUrl, ValidationError

lazy from app.config import Settings, get_settings

if TYPE_CHECKING:
    lazy from pathlib import Path

# Azure env-var names reported in the "missing" error, in the order
# app.config.validate_azure_settings lists them (endpoint, api key, api version).
AZURE_FIELDS: list[tuple[str, str]] = [
    ("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com/"),
    ("AZURE_OPENAI_API_KEY", "valid"),
    ("AZURE_OPENAI_API_VERSION", "valid"),
]


class _AzureCase(NamedTuple):
    endpoint: str
    api_key: str
    api_version: str
    missing: list[str]  # env-var names expected in the "missing" error


@pytest.fixture(autouse=True)
def _isolated_from_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep the snapshotted defaults independent of a developer's local .env."""
    monkeypatch.chdir(tmp_path)


def test_accepts_complete_azure_credentials() -> None:
    settings: Settings = Settings(
        azure_openai_endpoint="https://example.openai.azure.com/",
        azure_openai_api_key="super-secret-key",
        azure_openai_api_version="2024-09-01-preview",
        testing=False,
    )

    assert settings.model_dump(mode="json") == snapshot({
        "azure_openai_endpoint": "https://example.openai.azure.com/",
        "azure_openai_api_key": "**********",
        "azure_openai_api_version": "2024-09-01-preview",
        "cors_allowed_origins": ["http://localhost:3000/"],
        "chat_rate_limit": "10 per 1 minute",
        "testing": False,
    })
    assert settings.azure_openai_api_key.get_secret_value() == "super-secret-key"
    assert "super-secret-key" not in repr(settings)
    assert "**********" in repr(settings)
    assert isinstance(settings.chat_rate_limit, RateLimitItem)


def test_testing_mode_allows_empty_azure_credentials() -> None:
    settings: Settings = Settings(testing=True)

    assert settings.model_dump(mode="json") == snapshot({
        "azure_openai_endpoint": "",
        "azure_openai_api_key": "",
        "azure_openai_api_version": "",
        "cors_allowed_origins": ["http://localhost:3000/"],
        "chat_rate_limit": "10 per 1 minute",
        "testing": True,
    })


def test_testing_mode_normalizes_whitespace_endpoint_and_accepts_parsed_types() -> None:
    rate_limit: RateLimitItem = parse("5/second")
    blank_endpoint: Settings = Settings(
        testing=True,
        azure_openai_endpoint="  \t ",
        chat_rate_limit=rate_limit,
    )
    typed_endpoint: Settings = Settings(
        testing=True,
        azure_openai_endpoint=HttpUrl("https://example.openai.azure.com/"),
    )

    assert blank_endpoint.azure_openai_endpoint == ""
    assert blank_endpoint.chat_rate_limit == rate_limit
    assert (
        str(typed_endpoint.azure_openai_endpoint) == "https://example.openai.azure.com/"
    )


@st.composite
def _azure_credentials_with_blanks(draw: st.DrawFn) -> _AzureCase:
    """Blank out a non-empty subset of the Azure fields (with any whitespace).

    The blank values cover both empty and whitespace-only strings in one shot.
    """
    is_blank: list[bool] = draw(
        st.lists(st.booleans(), min_size=3, max_size=3).filter(any),
    )
    whitespace: st.SearchStrategy[str] = st.text(alphabet=" \t\n\r", max_size=4)
    values: list[str] = []
    missing: list[str] = []
    for blank, (env_name, valid_value) in zip(is_blank, AZURE_FIELDS, strict=True):
        values.append(draw(whitespace) if blank else valid_value)
        if blank:
            missing.append(env_name)
    return _AzureCase(values[0], values[1], values[2], missing)


@given(_azure_credentials_with_blanks())
def test_settings_raises_on_missing_azure_credentials(case: _AzureCase) -> None:
    pattern: str = "Missing required Azure OpenAI settings: " + re.escape(
        ", ".join(case.missing),
    )
    with pytest.raises(ValueError, match=pattern):
        Settings(
            azure_openai_endpoint=case.endpoint,
            azure_openai_api_key=case.api_key,
            azure_openai_api_version=case.api_version,
            testing=False,
        )


@pytest.mark.parametrize(
    "endpoint",
    [
        pytest.param("not-a-url", id="missing-scheme"),
        pytest.param("ftp://example.openai.azure.com/", id="non-http-scheme"),
    ],
)
def test_settings_rejects_invalid_azure_endpoint_url(endpoint: str) -> None:
    with pytest.raises(ValidationError):
        Settings(testing=True, azure_openai_endpoint=endpoint)


@pytest.mark.parametrize(
    "origins",
    [
        pytest.param(["not-a-url"], id="missing-scheme"),
        pytest.param(["*"], id="wildcard"),
        pytest.param(["ftp://localhost:3000"], id="non-http-scheme"),
    ],
)
def test_settings_rejects_invalid_cors_origins(origins: list[str]) -> None:
    with pytest.raises(ValidationError):
        Settings(testing=True, cors_allowed_origins=origins)


def _is_invalid_rate_limit(value: str) -> bool:
    try:
        parse(value)
    except ValueError:
        return True
    return False


@given(
    st.text(
        alphabet=st.characters(min_codepoint=33, max_codepoint=126),
        min_size=1,
    ).filter(_is_invalid_rate_limit),
)
def test_settings_raises_on_invalid_chat_rate_limit(value: str) -> None:
    with pytest.raises(ValidationError, match=r"Invalid rate limit format\.") as caught:
        Settings(testing=True, chat_rate_limit=value)

    assert caught.value.errors()[0]["msg"] == "Value error, Invalid rate limit format."


def test_settings_rejects_non_string_chat_rate_limit() -> None:
    with pytest.raises(TypeError, match=r"^Invalid rate limit format\.$"):
        Settings.model_validate({"testing": True, "chat_rate_limit": 123})


def test_get_settings_returns_cached_instance() -> None:
    first: Settings = get_settings()
    second: Settings = get_settings()

    assert first is second
