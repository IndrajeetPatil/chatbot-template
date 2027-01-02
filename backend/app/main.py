"""FastAPI application: health check and the streaming chat endpoint."""

lazy from typing import TYPE_CHECKING, Annotated, Literal

lazy from fastapi import FastAPI, HTTPException, Request, status
lazy from fastapi.exceptions import RequestValidationError
lazy from fastapi.middleware.cors import CORSMiddleware
lazy from fastapi.responses import JSONResponse, StreamingResponse
lazy from limits.storage import MemoryStorage
lazy from limits.strategies import FixedWindowRateLimiter
lazy from loguru import logger
lazy from openai.types.chat import (
    ChatCompletionAssistantMessageParam,
    ChatCompletionSystemMessageParam,
    ChatCompletionUserMessageParam,
)
lazy from pydantic import BaseModel, ConfigDict, Field, model_validator

lazy from app.azure_client import stream_azure_openai_response
lazy from app.config import get_settings
lazy from app.entities import AssistantModel, OpenAIMessageRole, ReasoningEffort

if TYPE_CHECKING:
    lazy from openai.types.chat import ChatCompletionMessageParam

    lazy from app.config import Settings

_MAX_MESSAGES = 50
_MAX_MESSAGE_CHARS = 32_000
_MAX_PARTS = 50
# Requests without a client address, such as those served over a Unix socket,
# share one rate-limit bucket under this key.
_UNKNOWN_CLIENT_ADDRESS = "127.0.0.1"
RESPONSE_FORMAT_INSTRUCTIONS: str = (
    "Format replies in Markdown. Use language-tagged fenced blocks for code. "
    "For LaTeX math, use $...$ inline and $$ on separate lines for display math, "
    r"not \(...\) or \[...\]. Escape literal currency dollar signs as \$."
)

settings: Settings = get_settings()

limiter: FixedWindowRateLimiter = FixedWindowRateLimiter(MemoryStorage())

app: FastAPI = FastAPI(
    title="chatbot-template backend",
    description="Streaming backend API for the chatbot template.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin).rstrip("/") for origin in settings.cors_allowed_origins],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _redacted_validation_errors(
    exc: RequestValidationError,
) -> list[dict[str, object]]:
    # Strip `input`, `ctx`, and `url` so rejected payloads (up to 32k chars)
    # and internal Pydantic error details are not echoed back to callers.
    return [
        {"type": error["type"], "loc": list(error["loc"]), "msg": error["msg"]}
        for error in exc.errors()
    ]


@app.exception_handler(RequestValidationError)
def request_validation_exception_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Return HTTP 422 without echoing raw input, context, or documentation URLs."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": _redacted_validation_errors(exc)},
    )


class TextPart(BaseModel):
    """A text part of an AI SDK UI message."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    type: Literal["text"]
    text: Annotated[str, Field(max_length=_MAX_MESSAGE_CHARS)]


def _validate_ui_message(message: UIMessage) -> UIMessage:
    # `content` is already length-capped by its field and takes precedence
    # over `parts`, so only a parts-only message needs further checks.
    if message.content is not None:
        return message
    if not message.parts:
        msg: str = "At least one of 'content' or 'parts' must be provided."
        raise ValueError(msg)
    # Each part is capped individually, but the joined result must also stay
    # within the per-message limit so a request can't concatenate many parts
    # into an oversized payload forwarded to Azure. Sum the part lengths
    # instead of len(message.text) so an abusive payload is rejected without
    # first materializing the fully-joined string.
    if sum(len(part.text) for part in message.parts) > _MAX_MESSAGE_CHARS:
        msg = f"Joined message text must not exceed {_MAX_MESSAGE_CHARS} characters."
        raise ValueError(msg)
    return message


def _ui_message_text(message: UIMessage) -> str:
    if message.content is not None:
        return message.content
    return "".join(part.text for part in message.parts)


class UIMessage(BaseModel):
    """A chat message from the frontend, as text content or text parts."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    role: Annotated[OpenAIMessageRole, Field(strict=False)]
    content: str | None = Field(default=None, max_length=_MAX_MESSAGE_CHARS)
    parts: list[TextPart] = Field(default_factory=list, max_length=_MAX_PARTS)

    @model_validator(mode="after")
    def validate_content_or_parts(self) -> UIMessage:
        """Require content or parts, and cap the joined length of parts."""
        return _validate_ui_message(self)

    @property
    def text(self) -> str:
        """The message text: its content, else its parts joined."""
        return _ui_message_text(self)


class ChatRequest(BaseModel):
    """A chat request: the conversation, model, and reasoning effort."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    messages: Annotated[list[UIMessage], Field(min_length=1, max_length=_MAX_MESSAGES)]
    model: Annotated[AssistantModel, Field(strict=False)] = AssistantModel.ASTRA
    reasoning_effort: Annotated[ReasoningEffort, Field(strict=False)] = (
        ReasoningEffort.LOW
    )


class HealthResponse(BaseModel, frozen=True):
    """Health check response."""

    status: Literal["ok"] = "ok"


def _enforce_rate_limit(request: Request) -> None:
    # Called from the endpoint body rather than as a dependency so that requests
    # rejected by validation never consume the client's quota.
    client_address: str = (
        request.client.host if request.client else _UNKNOWN_CLIENT_ADDRESS
    )
    if not limiter.hit(settings.chat_rate_limit, client_address):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later.",
        )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that the service is up."""
    return HealthResponse()


def _stream_chat_response(request: Request, body: ChatRequest) -> StreamingResponse:
    _enforce_rate_limit(request)
    messages: list[ChatCompletionMessageParam] = _to_openai_messages(body.messages)
    logger.debug(
        "Received chat stream request with {} messages, model={}, reasoning_effort={}",
        len(messages),
        body.model.value,
        body.reasoning_effort.name,
    )

    return StreamingResponse(
        stream_azure_openai_response(
            messages=messages,
            model=body.model,
            reasoning_effort=body.reasoning_effort,
        ),
        media_type="text/plain; charset=utf-8",
    )


@app.post(
    "/api/v1/chat",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/plain": {}},
            "description": "Plain-text assistant response stream.",
        },
    },
)
def chat(request: Request, body: ChatRequest) -> StreamingResponse:
    """Stream the assistant's reply to the conversation as plain text."""
    return _stream_chat_response(request, body)


def _to_openai_message(message: UIMessage) -> ChatCompletionMessageParam:
    param: ChatCompletionMessageParam
    if message.role is OpenAIMessageRole.SYSTEM:
        param = ChatCompletionSystemMessageParam(
            role="system",
            content=message.text,
        )
    elif message.role is OpenAIMessageRole.USER:
        param = ChatCompletionUserMessageParam(
            role="user",
            content=message.text,
        )
    else:
        param = ChatCompletionAssistantMessageParam(
            role="assistant",
            content=message.text,
        )
    return param


def _to_openai_messages(
    messages: list[UIMessage],
) -> list[ChatCompletionMessageParam]:
    openai_messages: list[ChatCompletionMessageParam] = [
        _to_openai_message(message) for message in messages if message.text.strip()
    ]

    if not openai_messages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one text message is required.",
        )

    return [
        ChatCompletionSystemMessageParam(
            role="system",
            content=RESPONSE_FORMAT_INSTRUCTIONS,
        ),
        *openai_messages,
    ]
