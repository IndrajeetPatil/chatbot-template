import type { UIMessage } from "@ai-sdk/react";
import { z } from "zod";

const INITIAL_MESSAGE_ID = "initial-message";
const CHAT_API_URL = "/api/v1/chat";

// Mirror the backend's request limits (`_MAX_*` in app/main.py) so the client
// can enforce the same boundaries and give instant feedback.
const MAX_MESSAGES = 50;
const MAX_PARTS = 50;
const MAX_MESSAGE_CHARS = 32_000;
const MAX_UTF16_UNITS_PER_CODE_POINT = 2;

function countCodePoints(text: string): number {
  const iterator = text[Symbol.iterator]();
  let count = 0;
  while (iterator.next().done !== true) {
    count += 1;
  }
  return count;
}

function isWithinCodePointLimit(text: string, maxCodePoints: number): boolean {
  if (text.length <= maxCodePoints) {
    return true;
  }
  if (text.length > maxCodePoints * MAX_UTF16_UNITS_PER_CODE_POINT) {
    return false;
  }
  return countCodePoints(text) <= maxCodePoints;
}

// Same rule the server enforces: non-empty after trimming, within the size cap
// measured in Unicode code points (matching Python `len()`).
// Client-side validation is for UX; the server still validates for security.
const ChatMessageTextSchema = z
  .string()
  .trim()
  .nonempty("Enter a message before sending.")
  .refine((text) => isWithinCodePointLimit(text, MAX_MESSAGE_CHARS), {
    error: `Message is too long (max ${MAX_MESSAGE_CHARS.toLocaleString("en-US")} characters).`,
  });
const INITIAL_MESSAGES: UIMessage[] = [
  {
    id: INITIAL_MESSAGE_ID,
    role: "assistant",
    parts: [
      { type: "text", text: "Hi, I am a chat bot. How can I help you today?" },
    ],
  },
];

export {
  CHAT_API_URL,
  ChatMessageTextSchema,
  INITIAL_MESSAGE_ID,
  INITIAL_MESSAGES,
  MAX_MESSAGES,
  MAX_MESSAGE_CHARS,
  MAX_PARTS,
  countCodePoints,
  isWithinCodePointLimit,
};
