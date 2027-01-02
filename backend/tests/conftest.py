"""Shared fixtures: settings isolation, a mock Azure client, a clock and log capture."""

lazy import json
lazy from contextlib import ExitStack
lazy from typing import TYPE_CHECKING, cast

lazy import pytest
lazy from loguru import logger

lazy from app.azure_client import get_azure_openai_client
lazy from app.config import get_settings
lazy from tests.azure_double import build_client

if TYPE_CHECKING:
    lazy from collections.abc import Callable, Iterator

    lazy from httpx2 import Response
    lazy from loguru import Message
    lazy from openai import AzureOpenAI

    lazy from tests.azure_double import Responder

    type MetricValue = str | float | int | bool | None
    type AzureFactory = Callable[[Responder], list[Response]]
    type MetricsReader = Callable[[], dict[str, MetricValue]]
    type DiagnosticsReader = Callable[[], list[tuple[str, str]]]

# TESTING=true is set declaratively via pytest-env (see [tool.pytest]
# `env` in pyproject.toml) before any app module is imported, so Settings() does
# not reject missing Azure credentials during collection.

_METRICS_LOG_PREFIX: str = "Azure OpenAI stream metrics: "
# The `extra` key under which app.stream_metrics binds the metrics payload.
_METRICS_EXTRA_KEY: str = "stream_metrics"


@pytest.fixture(autouse=True)
def _clear_cached_singletons() -> Iterator[None]:
    """Give every test fresh `get_settings` and `get_azure_openai_client` caches.

    Clearing on teardown too means a test that fails mid-way cannot leak its
    cached instance into whichever test random ordering runs next.
    """
    get_settings.cache_clear()
    get_azure_openai_client.cache_clear()
    yield
    get_settings.cache_clear()
    get_azure_openai_client.cache_clear()


@pytest.fixture
def fake_azure(monkeypatch: pytest.MonkeyPatch) -> Iterator[AzureFactory]:
    """Point `app.azure_client` at a real SDK client backed by a mock transport.

    Yields:
        A factory that takes a responder and hands back the responses the
        transport returns, so tests can assert on the actual outbound request.
    """
    with ExitStack() as clients:

        def build(responder: Responder) -> list[Response]:
            responses: list[Response] = []
            client: AzureOpenAI = clients.enter_context(
                build_client(responder, responses),
            )
            monkeypatch.setattr(
                "app.azure_client.get_azure_openai_client",
                lambda: client,
            )
            return responses

        yield build


class FakeClock:
    """Deterministic `perf_counter` stand-in that tests advance explicitly.

    Timings are set by the test rather than inferred from how many times the
    production code happens to read the clock.

    `stream_metrics` imports `perf_counter` by name, so this replaces only that
    binding. Patching `time.perf_counter` would reach the global `time` module
    and skew httpx's own `response.elapsed` bookkeeping too.
    """

    def __init__(self) -> None:
        """Start the clock at an arbitrary nonzero reading, as `perf_counter` does.

        Its reference point is undefined, so durations must subtract the start;
        a clock starting at zero would also accept `now + start`.
        """
        self._now: float = 1_000.0

    def advance(self, ms: float) -> None:
        """Move the clock forward by `ms` milliseconds."""
        self._now += ms / 1000

    def __call__(self) -> float:
        """Return the current time in seconds, like `perf_counter`."""
        return self._now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    """Replace the stream metrics' `perf_counter` with a `FakeClock`."""
    fake: FakeClock = FakeClock()
    monkeypatch.setattr("app.stream_metrics.perf_counter", fake)
    return fake


@pytest.fixture
def captured_logs() -> Iterator[list[Message]]:
    """Capture every Loguru record emitted during the test.

    Yields:
        The captured messages, appended as they are logged.
    """
    messages: list[Message] = []
    sink_id: int = logger.add(messages.append, format="{message}")
    try:
        yield messages
    finally:
        logger.remove(sink_id)


@pytest.fixture
def diagnostics(captured_logs: list[Message]) -> DiagnosticsReader:
    """Read the level and text of every record except the stream metrics event.

    These are the operator-facing messages; the metrics event has its own reader.
    """

    def read() -> list[tuple[str, str]]:
        return [
            (message.record["level"].name, message.record["message"])
            for message in captured_logs
            if _METRICS_EXTRA_KEY not in message.record["extra"]
        ]

    return read


@pytest.fixture
def stream_metrics(captured_logs: list[Message]) -> MetricsReader:
    """Read the single stream-metrics log event emitted by a test.

    The payload is parsed from the *rendered* message, because the app
    configures no structured sink: that JSON is what actually reaches a log
    aggregator today. The bound copy is what a structured sink would consume
    instead, so every read also checks that it carries the same payload.
    """

    def read() -> dict[str, MetricValue]:
        events: list[Message] = [
            message
            for message in captured_logs
            if _METRICS_EXTRA_KEY in message.record["extra"]
        ]
        if len(events) != 1:
            msg: str = f"expected 1 stream_metrics event, captured {len(events)}"
            raise AssertionError(msg)
        text: str = events[0].record["message"]
        if not text.startswith(_METRICS_LOG_PREFIX):
            msg = f"stream_metrics event lacks its {_METRICS_LOG_PREFIX!r} prefix"
            raise AssertionError(msg)
        rendered: dict[str, MetricValue] = cast(
            "dict[str, MetricValue]",
            json.loads(text.removeprefix(_METRICS_LOG_PREFIX)),
        )
        if rendered != events[0].record["extra"]["stream_metrics"]:
            msg = "bound stream_metrics payload differs from the rendered one"
            raise AssertionError(msg)
        return rendered

    return read
