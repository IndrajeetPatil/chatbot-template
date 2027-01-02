"""Timing and token metrics for one Azure OpenAI response stream."""

lazy from dataclasses import dataclass
lazy from time import perf_counter
lazy from typing import TYPE_CHECKING, Literal

lazy from loguru import logger
lazy from pydantic import BaseModel

lazy from app.entities import AssistantModel, ReasoningEffort

if TYPE_CHECKING:
    lazy from types import TracebackType

    lazy from openai.types.chat import ChatCompletionChunk
    lazy from openai.types.completion_usage import CompletionUsage


type StreamStatus = Literal["completed", "error", "interrupted"]


class StreamMetricsEvent(BaseModel, frozen=True):
    """Structured telemetry event emitted for one Azure OpenAI stream."""

    event: Literal["azure_openai_stream"] = "azure_openai_stream"
    status: StreamStatus
    model: AssistantModel
    reasoning_effort: ReasoningEffort
    duration_ms: float
    ttft_ms: float | None
    output_chars: int
    usage_received: bool
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None


def _build_metrics_event(
    metrics: StreamMetrics,
    status: StreamStatus,
) -> StreamMetricsEvent:
    usage: CompletionUsage | None = metrics.usage
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    if usage is not None:
        prompt_tokens = usage.prompt_tokens
        completion_tokens = usage.completion_tokens
        total_tokens = usage.total_tokens

    return StreamMetricsEvent(
        status=status,
        model=metrics.model,
        reasoning_effort=metrics.reasoning_effort,
        duration_ms=(perf_counter() - metrics.started_at) * 1000,
        ttft_ms=metrics.ttft_ms,
        output_chars=metrics.output_chars,
        usage_received=usage is not None,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


@dataclass
class StreamMetrics:
    """Running metrics for one stream: time to first token, output, and usage."""

    model: AssistantModel
    reasoning_effort: ReasoningEffort
    started_at: float
    ttft_ms: float | None = None
    output_chars: int = 0
    usage: CompletionUsage | None = None

    def record(self, chunk: ChatCompletionChunk) -> str:
        """Fold `chunk` into the running metrics and return its text delta."""
        if chunk.usage is not None:
            self.usage = chunk.usage
        content: str = (chunk.choices[0].delta.content if chunk.choices else None) or ""
        if not content:
            return ""
        if self.ttft_ms is None:
            self.ttft_ms = (perf_counter() - self.started_at) * 1000
        self.output_chars += len(content)
        return content

    def log(self, status: StreamStatus) -> None:
        """Log the metrics as one structured event with the stream's outcome."""
        event: StreamMetricsEvent = _build_metrics_event(self, status)
        # Include JSON in the message so the default Loguru sink exposes every field.
        logger.bind(stream_metrics=event.model_dump()).info(
            "Azure OpenAI stream metrics: {}",
            event.model_dump_json(),
        )


class _MeasuredStream:
    """Context manager that times a stream and logs its metrics on exit."""

    def __init__(
        self,
        model: AssistantModel,
        reasoning_effort: ReasoningEffort,
    ) -> None:
        self._metrics: StreamMetrics = StreamMetrics(
            model=model,
            reasoning_effort=reasoning_effort,
            started_at=perf_counter(),
        )

    def __enter__(self) -> StreamMetrics:
        return self._metrics

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        _exc_value: BaseException | None,
        _traceback: TracebackType | None,
    ) -> None:
        status: StreamStatus = "error"
        if exc_type is None:
            status = "completed"
        elif issubclass(exc_type, GeneratorExit):
            status = "interrupted"
        self._metrics.log(status)


def measure_stream(
    model: AssistantModel,
    reasoning_effort: ReasoningEffort,
) -> _MeasuredStream:
    """Time a stream and log its metrics once it completes, fails, or is closed."""
    return _MeasuredStream(model, reasoning_effort)
