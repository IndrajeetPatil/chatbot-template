import { expect, test, describe } from "vite-plus/test";

import {
  CHAT_API_URL,
  ChatMessageTextSchema,
  INITIAL_MESSAGES,
  MAX_MESSAGE_CHARS,
} from "./chatConstants";

describe("chatConstants", () => {
  test("sends chat requests through the same-origin proxy path", () => {
    expect(CHAT_API_URL).toBe("/api/v1/chat");
  });

  test("starts the conversation with one assistant greeting", () => {
    expect(INITIAL_MESSAGES).toStrictEqual([
      {
        id: "initial-message",
        role: "assistant",
        parts: [
          {
            type: "text",
            text: "Hi, I am a chat bot. How can I help you today?",
          },
        ],
      },
    ]);
  });

  test("accepts trimmed messages up to the 32,000-character limit and rejects longer ones", () => {
    const exactLimit = "x".repeat(MAX_MESSAGE_CHARS);
    const exactEmojiLimit = "😀".repeat(MAX_MESSAGE_CHARS);

    expect(ChatMessageTextSchema.safeParse(` ${exactLimit} `).data).toBe(
      exactLimit,
    );
    expect(ChatMessageTextSchema.safeParse(exactEmojiLimit)).toMatchObject({
      success: true,
    });
    expect(
      ChatMessageTextSchema.safeParse("x".repeat(MAX_MESSAGE_CHARS + 1)),
    ).toMatchObject({ success: false });
    expect(
      ChatMessageTextSchema.safeParse("😀".repeat(MAX_MESSAGE_CHARS + 1)),
    ).toMatchObject({ success: false });
    expect(ChatMessageTextSchema.safeParse("   ")).toMatchObject({
      success: false,
    });
  });
});
