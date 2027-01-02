import type { UIMessage } from "@ai-sdk/react";
import ArrowDownwardIcon from "@mui/icons-material/ArrowDownward";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import type { TextUIPart } from "ai";
import { isTextUIPart } from "ai";
import type { ReactElement } from "react";
import { z } from "zod";

import { INITIAL_MESSAGE_ID } from "@/client/chatConstants";
import { useConversationScroll } from "@/client/useConversationScroll";
import AssistantMessage from "@/components/messages/AssistantMessage";
import UserMessage from "@/components/messages/UserMessage";

const NonEmptyStringSchema = z.string().trim().min(1);

const ValidationIssueSchema = z.object({
  msg: NonEmptyStringSchema,
});

const BackendErrorPayloadSchema = z.object({
  detail: z.union([
    NonEmptyStringSchema,
    z.array(ValidationIssueSchema).nonempty(),
  ]),
});

function renderMessage(message: UIMessage) {
  const content = message.parts
    .filter((part): part is TextUIPart => {
      if (!isTextUIPart(part)) {
        if (import.meta.env.DEV) {
          // oxlint-disable-next-line no-console -- dev-only diagnostic for SDK part types this UI cannot render yet
          console.warn(
            `[MessageList] Unexpected non-text message part type: "${part.type}"`,
          );
        }
        return false;
      }
      return true;
    })
    .map((part) => part.text)
    .join("");

  return message.role === "user" ? (
    <UserMessage
      key={message.id}
      content={content}
    />
  ) : (
    <AssistantMessage
      key={message.id}
      content={content}
      isFirstMessage={message.id === INITIAL_MESSAGE_ID}
    />
  );
}

function parseHtmlErrorTitle(message: string): string | undefined {
  if (!/^\s*(?:<!doctype\s+html|<html\b)/iu.test(message)) {
    return undefined;
  }

  const titleElement = new DOMParser()
    .parseFromString(message, "text/html")
    .querySelector("title");
  const title = titleElement?.textContent.trim();

  return title === undefined || title.length === 0
    ? "The server returned an HTML error page."
    : title;
}

function tryParseJson(message: string): unknown {
  try {
    return JSON.parse(message);
  } catch {
    return undefined;
  }
}

function parseJsonErrorDetail(message: string): string | undefined {
  if (!message.startsWith("{")) {
    return undefined;
  }

  const result = BackendErrorPayloadSchema.safeParse(tryParseJson(message));
  if (!result.success) {
    return undefined;
  }

  const { detail } = result.data;
  return typeof detail === "string"
    ? detail
    : detail.map((issue) => issue.msg).join("; ");
}

function errorDetails(error: Error): string {
  const message = error.message.trim();
  return (
    parseHtmlErrorTitle(message) ?? parseJsonErrorDetail(message) ?? message
  );
}

interface MessageListProps {
  messages: UIMessage[];
  assistantIsLoading: boolean;
  error: Error | undefined;
  welcome?: ReactElement | undefined;
}

const VIEWPORT_SX = {
  width: "100%",
  // Contain absolutely positioned descendants, such as visually hidden live
  // regions, so they scroll and clip with the conversation, not the document.
  position: "relative",
  overflowY: "auto",
  overscrollBehavior: "none",
  scrollbarWidth: "thin",
  "&:focus-visible": {
    outline: "2px solid",
    outlineColor: "primary.main",
    outlineOffset: -2,
  },
} as const;

const JUMP_BUTTON_SX = {
  position: "absolute",
  bottom: 12,
  left: "50%",
  transform: "translateX(-50%)",
  borderRadius: 8,
  minHeight: 44,
} as const;

function ResponseStatus({
  assistantIsLoading,
  error,
}: Pick<MessageListProps, "assistantIsLoading" | "error">) {
  return (
    <>
      {assistantIsLoading && (
        <Stack
          component="output"
          aria-live="polite"
          direction="row"
          spacing={1}
          sx={{ alignItems: "center" }}
        >
          <CircularProgress
            aria-hidden
            size={20}
          />
          <Typography variant="body2">Generating…</Typography>
        </Stack>
      )}
      {error && (
        <Alert severity="error">
          Something went wrong. Try sending your message again. Details:{" "}
          {errorDetails(error)}
        </Alert>
      )}
    </>
  );
}

function MessageList({
  messages,
  assistantIsLoading,
  error,
  welcome,
}: MessageListProps): ReactElement {
  const {
    viewportRef,
    contentRef,
    onScroll,
    scrollToBottom,
    showScrollButton,
  } = useConversationScroll(!welcome);
  return (
    <Box sx={{ flex: 1, minHeight: 0, position: "relative", display: "flex" }}>
      <Box
        component="section"
        aria-label="Chat conversation"
        tabIndex={0}
        ref={viewportRef}
        onScroll={welcome ? undefined : onScroll}
        sx={VIEWPORT_SX}
      >
        <Stack
          ref={contentRef}
          spacing={3}
          sx={{ minHeight: "100%", py: 3, px: 1 }}
        >
          {welcome ?? (
            <Stack
              spacing={3}
              aria-live="polite"
              aria-busy={assistantIsLoading}
            >
              {messages
                .filter((message) => message.id !== INITIAL_MESSAGE_ID)
                .map((message) => renderMessage(message))}
            </Stack>
          )}
          <ResponseStatus
            assistantIsLoading={assistantIsLoading}
            error={error}
          />
        </Stack>
      </Box>
      {showScrollButton && (
        <Button
          variant="contained"
          startIcon={<ArrowDownwardIcon />}
          onClick={scrollToBottom}
          sx={JUMP_BUTTON_SX}
        >
          Jump to latest
        </Button>
      )}
    </Box>
  );
}

export default MessageList;
