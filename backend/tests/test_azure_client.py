"""Integration tests for the Azure OpenAI client wrapper.

Every test here drives the real `openai` SDK over a mock HTTP transport (see
`tests.azure_double`), so the assertions are about the actual outbound request
and the SDK's real response handling rather than about a stub's bookkeeping.
"""

lazy import json
lazy from typing import TYPE_CHECKING

lazy import httpx2
lazy import openai
lazy import pytest
lazy from fastapi import status
lazy from inline_snapshot import snapshot

lazy from app.azure_client import get_azure_openai_client, stream_azure_openai_response
lazy from app.config import Settings
lazy from app.entities import AssistantModel, ReasoningEffort
lazy from tests.azure_double import (
    CONNECT_ERROR,
    DONE,
    content_chunk,
    error_event,
    error_status,
    keepalive_chunk,
    raw_stream,
    record_request,
    sse_bytes,
    stream_of,
    unreachable,
    usage_chunk,
)

if TYPE_CHECKING:
    lazy from collections.abc import Generator, Iterator

    lazy from openai.types.chat import ChatCompletionChunk, ChatCompletionMessageParam

    lazy from tests.conftest import (
        AzureFactory,
        DiagnosticsReader,
        FakeClock,
        MetricsReader,
    )

PROMPT: list[ChatCompletionMessageParam] = [{"role": "user", "content": "Test prompt"}]
_MID_STREAM_FAILURE: str = "mid-stream failure"
_STREAM_DROP: str = "connection dropped mid-stream"


def open_stream(
    *,
    model: AssistantModel = AssistantModel.ASTRA,
    reasoning_effort: ReasoningEffort = ReasoningEffort.MEDIUM,
) -> Generator[str]:
    return stream_azure_openai_response(
        messages=PROMPT,
        model=model,
        reasoning_effort=reasoning_effort,
    )


def stream_text(
    *,
    model: AssistantModel = AssistantModel.ASTRA,
    reasoning_effort: ReasoningEffort = ReasoningEffort.MEDIUM,
) -> list[str]:
    return list(open_stream(model=model, reasoning_effort=reasoning_effort))


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        pytest.param(
            AssistantModel.ASTRA,
            snapshot([
                {
                    "url": "https://example.openai.azure.com/openai/deployments/gpt-6-astra/chat/completions?api-version=2024-02-01",
                    "body": {
                        "messages": [{"role": "user", "content": "Test prompt"}],
                        "model": "gpt-6-astra",
                        "reasoning_effort": "medium",
                        "stream": True,
                        "stream_options": {"include_usage": True},
                    },
                },
            ]),
            id="astra",
        ),
        pytest.param(
            AssistantModel.SOL,
            snapshot([
                {
                    "url": "https://example.openai.azure.com/openai/deployments/gpt-5.6-sol/chat/completions?api-version=2024-02-01",
                    "body": {
                        "messages": [{"role": "user", "content": "Test prompt"}],
                        "model": "gpt-5.6-sol",
                        "reasoning_effort": "medium",
                        "stream": True,
                        "stream_options": {"include_usage": True},
                    },
                },
            ]),
            id="sol",
        ),
    ],
)
def test_posts_to_the_model_deployment(
    fake_azure: AzureFactory,
    model: AssistantModel,
    expected: object,
) -> None:
    responses: list[httpx2.Response] = fake_azure(stream_of(content_chunk("Hi")))

    stream_text(model=model)

    assert [
        {
            "url": str(response.request.url),
            "body": json.loads(response.request.content),
        }
        for response in responses
    ] == expected


@pytest.mark.parametrize("reasoning_effort", list(ReasoningEffort))
def test_forwards_the_requested_reasoning_effort(
    fake_azure: AzureFactory,
    reasoning_effort: ReasoningEffort,
) -> None:
    responses: list[httpx2.Response] = fake_azure(stream_of(content_chunk("Hi")))

    stream_text(reasoning_effort=reasoning_effort)

    assert (
        json.loads(responses[0].request.content)["reasoning_effort"]
        == reasoning_effort.value
    )


def test_yields_text_deltas_and_drops_everything_else(
    fake_azure: AzureFactory,
) -> None:
    fake_azure(
        stream_of(
            content_chunk("Hello"),
            content_chunk(None),
            keepalive_chunk(),
            content_chunk(""),
            content_chunk(" world"),
            usage_chunk(),
        ),
    )

    assert stream_text() == snapshot(["Hello", " world"])


def test_releases_the_upstream_response_when_the_consumer_disconnects(
    fake_azure: AzureFactory,
    clock: FakeClock,
    stream_metrics: MetricsReader,
) -> None:
    # The stream is deliberately abandoned mid-way: on a fully consumed body
    # httpx closes the response itself, so only an early disconnect can show
    # that the client releases the connection rather than leaking it.
    def body() -> Iterator[bytes]:
        clock.advance(250)
        yield sse_bytes(content_chunk("Hi"), content_chunk(" there"))

    responses: list[httpx2.Response] = fake_azure(raw_stream(body))
    stream: Generator[str] = open_stream()
    assert next(stream) == "Hi"
    clock.advance(250)

    stream.close()

    assert responses[0].is_closed
    # Abandoning the stream must still report the progress made before the
    # disconnect, under the `interrupted` status rather than `completed`.
    assert stream_metrics() == snapshot({
        "event": "azure_openai_stream",
        "status": "interrupted",
        "model": "gpt-6-astra",
        "reasoning_effort": "medium",
        "duration_ms": 500.0,
        "ttft_ms": 250.0,
        "output_chars": 2,
        "usage_received": False,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
    })


@pytest.mark.parametrize(
    ("status_code", "expected_error", "expected_logs"),
    [
        pytest.param(
            status.HTTP_401_UNAUTHORIZED,
            openai.AuthenticationError,
            snapshot([
                (
                    "ERROR",
                    "Azure OpenAI authentication failed — verify API key and endpoint",
                ),
            ]),
            id="unauthorized",
        ),
        pytest.param(
            status.HTTP_429_TOO_MANY_REQUESTS,
            openai.RateLimitError,
            snapshot([("WARNING", "Azure OpenAI rate limit exceeded")]),
            id="rate-limited",
        ),
        pytest.param(
            status.HTTP_400_BAD_REQUEST,
            openai.BadRequestError,
            snapshot([("ERROR", "Azure OpenAI API error creating stream")]),
            id="bad-request",
        ),
        pytest.param(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            openai.InternalServerError,
            snapshot([("ERROR", "Azure OpenAI API error creating stream")]),
            id="server-error",
        ),
    ],
)
def test_maps_upstream_status_to_sdk_error_and_logs_it(
    fake_azure: AzureFactory,
    diagnostics: DiagnosticsReader,
    status_code: int,
    expected_error: type[openai.APIStatusError],
    expected_logs: object,
) -> None:
    fake_azure(error_status(status_code))

    with pytest.raises(expected_error):
        stream_text()

    # The log line, not the exception, is what tells an operator what to fix.
    assert diagnostics() == expected_logs


def test_raises_connection_error_when_the_endpoint_is_unreachable(
    fake_azure: AzureFactory,
    diagnostics: DiagnosticsReader,
) -> None:
    fake_azure(unreachable)

    with pytest.raises(openai.APIConnectionError) as caught:
        stream_text()

    # The SDK normalises the message, so the transport failure only survives
    # as the chained cause — that link is what makes the log actionable.
    assert str(caught.value.__cause__) == CONNECT_ERROR
    assert diagnostics() == snapshot([
        (
            "WARNING",
            "Azure OpenAI connection failed — check network and endpoint settings",
        ),
    ])


def test_reraises_in_band_error_event_after_partial_content(
    fake_azure: AzureFactory,
    clock: FakeClock,
    stream_metrics: MetricsReader,
    diagnostics: DiagnosticsReader,
) -> None:
    def body() -> Iterator[bytes]:
        clock.advance(250)
        yield sse_bytes(content_chunk("partial"))
        # Azure reports usage in a trailing chunk, so a stream can fail after
        # the counts arrive; an errored stream must still report them.
        yield sse_bytes(usage_chunk())
        clock.advance(250)
        yield error_event(_MID_STREAM_FAILURE)

    fake_azure(raw_stream(body))
    received: list[str] = []

    with pytest.raises(openai.APIError, match=_MID_STREAM_FAILURE):
        received.extend(open_stream())

    assert received == snapshot(["partial"])
    assert diagnostics() == snapshot([
        ("ERROR", "Azure OpenAI error during streaming after 7 characters"),
    ])
    # A failure part-way through keeps the progress already measured; the
    # connection-drop case below reaches this same handler.
    assert stream_metrics() == snapshot({
        "event": "azure_openai_stream",
        "status": "error",
        "model": "gpt-6-astra",
        "reasoning_effort": "medium",
        "duration_ms": 500.0,
        "ttft_ms": 250.0,
        "output_chars": 7,
        "usage_received": True,
        "prompt_tokens": 12,
        "completion_tokens": 12,
        "total_tokens": 24,
    })


def test_reraises_connection_drop_after_partial_content(
    fake_azure: AzureFactory,
    diagnostics: DiagnosticsReader,
) -> None:
    def body() -> Iterator[bytes]:
        yield sse_bytes(content_chunk("partial"))
        raise httpx2.ReadError(_STREAM_DROP)

    fake_azure(raw_stream(body))
    received: list[str] = []

    with pytest.raises(openai.APIConnectionError):
        received.extend(open_stream())

    assert received == snapshot(["partial"])
    assert diagnostics() == snapshot([
        ("ERROR", "Azure OpenAI error during streaming after 7 characters"),
    ])


def test_logs_metrics_for_a_completed_stream(
    fake_azure: AzureFactory,
    clock: FakeClock,
    stream_metrics: MetricsReader,
) -> None:
    def body() -> Iterator[bytes]:
        clock.advance(250)
        yield sse_bytes(content_chunk("Hi"))
        # Separate writes with time between them, so TTFT that reset on every
        # delta would show up as 1250 rather than 250.
        clock.advance(1_000)
        yield sse_bytes(content_chunk("!"))
        clock.advance(250)
        # The keepalive trailing the token report must not clear the usage.
        yield sse_bytes(usage_chunk(), keepalive_chunk())
        yield DONE

    fake_azure(raw_stream(body))

    assert stream_text() == snapshot(["Hi", "!"])
    assert stream_metrics() == snapshot({
        "event": "azure_openai_stream",
        "status": "completed",
        "model": "gpt-6-astra",
        "reasoning_effort": "medium",
        "duration_ms": 1500.0,
        "ttft_ms": 250.0,
        "output_chars": 3,
        "usage_received": True,
        "prompt_tokens": 12,
        "completion_tokens": 12,
        "total_tokens": 24,
    })


@pytest.mark.parametrize(
    ("chunks", "expected"),
    [
        # TTFT marks the first *delta*, not the first chunk: a stream that only
        # ever carries empty and choiceless chunks has no first token to time.
        pytest.param(
            [keepalive_chunk(), content_chunk(None), content_chunk("")],
            snapshot({
                "event": "azure_openai_stream",
                "status": "completed",
                "model": "gpt-6-astra",
                "reasoning_effort": "medium",
                "duration_ms": 250.0,
                "ttft_ms": None,
                "output_chars": 0,
                "usage_received": False,
                "prompt_tokens": None,
                "completion_tokens": None,
                "total_tokens": None,
            }),
            id="no-text-deltas-records-no-ttft",
        ),
        # A provider reporting zero tokens has reported usage. Deriving
        # `usage_received` from the counts' truthiness would file a real answer
        # under the same value as "Azure told us nothing".
        pytest.param(
            [usage_chunk(0)],
            snapshot({
                "event": "azure_openai_stream",
                "status": "completed",
                "model": "gpt-6-astra",
                "reasoning_effort": "medium",
                "duration_ms": 250.0,
                "ttft_ms": None,
                "output_chars": 0,
                "usage_received": True,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }),
            id="zero-token-usage-counts-as-a-report",
        ),
    ],
)
def test_logs_metrics_for_a_stream_without_text(
    fake_azure: AzureFactory,
    clock: FakeClock,
    stream_metrics: MetricsReader,
    chunks: list[ChatCompletionChunk],
    expected: object,
) -> None:
    def body() -> Iterator[bytes]:
        clock.advance(250)
        yield sse_bytes(*chunks)
        yield DONE

    fake_azure(raw_stream(body))

    assert stream_text() == []
    assert stream_metrics() == expected


def test_logs_error_metrics_when_stream_creation_fails(
    fake_azure: AzureFactory,
    clock: FakeClock,
    stream_metrics: MetricsReader,
) -> None:
    # A request that never yields a stream must still emit one event: this is
    # what pins stream creation inside the metrics context rather than before it.
    def respond(request: httpx2.Request) -> httpx2.Response:
        clock.advance(250)
        return error_status(status.HTTP_500_INTERNAL_SERVER_ERROR)(request)

    fake_azure(respond)

    with pytest.raises(openai.InternalServerError):
        stream_text()

    assert stream_metrics() == snapshot({
        "event": "azure_openai_stream",
        "status": "error",
        "model": "gpt-6-astra",
        "reasoning_effort": "medium",
        "duration_ms": 250.0,
        "ttft_ms": None,
        "output_chars": 0,
        "usage_received": False,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
    })


def test_client_is_built_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    settings: Settings = Settings(
        azure_openai_endpoint="https://test.openai.azure.com/",
        azure_openai_api_key="test-key-123",
        azure_openai_api_version="2024-02-01",
    )
    monkeypatch.setattr("app.azure_client.get_settings", lambda: settings)

    with get_azure_openai_client() as client:
        request: httpx2.Request = record_request(client, model="gpt-6-astra")
        wiring: dict[str, object] = {
            "url": str(request.url),
            "api_key_header": request.headers.get("api-key"),
            # Retry count is configuration we own. Proving the SDK honours it
            # would spend ~14s in real backoff to re-assert its own guarantee.
            "max_retries": client.max_retries,
        }

    assert wiring == snapshot({
        "url": "https://test.openai.azure.com/openai/deployments/gpt-6-astra/chat/completions?api-version=2024-02-01",
        "api_key_header": "test-key-123",
        "max_retries": 5,
    })
