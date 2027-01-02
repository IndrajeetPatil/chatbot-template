import { describe, expect, test } from "vite-plus/test";

import { MAX_MESSAGES, MAX_MESSAGE_CHARS, MAX_PARTS } from "./chatConstants";
import {
  BackendMessageSchema,
  ChatRequestSchema,
  getModelDisplay,
  getReasoningEffortDisplay,
  toBackendMessages,
} from "./helpers";
import { AssistantModel, ReasoningEffort } from "./types/assistant";

test("preserves conversation text while removing SDK step markers", () => {
  expect(
    toBackendMessages([
      { id: "user", role: "user", parts: [{ type: "text", text: "Hello" }] },
      {
        id: "assistant",
        role: "assistant",
        parts: [
          { type: "step-start" },
          { type: "text", text: "First", state: "done" },
          { type: "step-start" },
          { type: "text", text: " second" },
        ],
      },
    ]),
  ).toStrictEqual([
    { role: "user", parts: [{ type: "text", text: "Hello" }] },
    {
      role: "assistant",
      parts: [
        { type: "text", text: "First" },
        { type: "text", text: " second" },
      ],
    },
  ]);
});

test("labels every supported model", () => {
  const labels = Object.values(AssistantModel).map((model) =>
    getModelDisplay(model),
  );

  expect(labels).toStrictEqual(["GPT-6 Astra", "GPT-5.6 Sol"]);
});

test("labels every supported reasoning effort", () => {
  const labels = Object.values(ReasoningEffort).map((effort) =>
    getReasoningEffortDisplay(effort),
  );

  expect(labels).toStrictEqual(["Low", "Medium", "High"]);
});

describe("backendMessageSchema and ChatRequestSchema", () => {
  const validMessage = {
    role: "user" as const,
    parts: [{ type: "text" as const, text: "Hello" }],
  };

  test("returns a frozen request object for valid payloads", () => {
    const parsed = ChatRequestSchema.parse({
      messages: [validMessage],
      model: AssistantModel.ASTRA,
      reasoning_effort: ReasoningEffort.LOW,
    });

    expect(Object.isFrozen(parsed)).toBe(true);
    expect(Object.isFrozen(parsed.messages[0])).toBe(true);
    expect(Object.isFrozen(parsed.messages[0]?.parts[0])).toBe(true);
  });

  test("rejects unknown fields on request, message, and part objects", () => {
    expect(
      ChatRequestSchema.safeParse({
        messages: [validMessage],
        model: AssistantModel.ASTRA,
        reasoning_effort: ReasoningEffort.LOW,
        extra: true,
      }),
    ).toMatchObject({ success: false });

    expect(
      BackendMessageSchema.safeParse({
        ...validMessage,
        id: "msg-1",
      }),
    ).toMatchObject({ success: false });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [{ type: "text", text: "Hi", state: "done" }],
      }),
    ).toMatchObject({ success: false });
  });

  test("enforces message, part, and joined character boundaries", () => {
    const half = "x".repeat(MAX_MESSAGE_CHARS / 2);

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [
          { type: "text", text: half },
          { type: "text", text: half },
        ],
      }),
    ).toMatchObject({ success: true });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [
          { type: "text", text: half },
          { type: "text", text: `${half}x` },
        ],
      }),
    ).toMatchObject({ success: false });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: Array.from({ length: MAX_PARTS + 1 }, () => ({
          type: "text",
          text: "x",
        })),
      }),
    ).toMatchObject({ success: false });

    expect(
      ChatRequestSchema.safeParse({
        messages: [],
        model: AssistantModel.ASTRA,
        reasoning_effort: ReasoningEffort.LOW,
      }),
    ).toMatchObject({ success: false });

    expect(
      ChatRequestSchema.safeParse({
        messages: Array.from({ length: MAX_MESSAGES + 1 }, () => validMessage),
        model: AssistantModel.ASTRA,
        reasoning_effort: ReasoningEffort.LOW,
      }),
    ).toMatchObject({ success: false });
  });

  test("counts Unicode code points rather than UTF-16 code units", () => {
    const halfEmoji = "😀".repeat(MAX_MESSAGE_CHARS / 2);

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [
          { type: "text", text: halfEmoji },
          { type: "text", text: halfEmoji },
        ],
      }),
    ).toMatchObject({ success: true });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [
          { type: "text", text: halfEmoji },
          { type: "text", text: `${halfEmoji}😀` },
        ],
      }),
    ).toMatchObject({ success: false });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [{ type: "text", text: "😀".repeat(MAX_MESSAGE_CHARS) }],
      }),
    ).toMatchObject({ success: true });

    expect(
      BackendMessageSchema.safeParse({
        role: "user",
        parts: [{ type: "text", text: "😀".repeat(MAX_MESSAGE_CHARS + 1) }],
      }),
    ).toMatchObject({ success: false });
  });
});
