import type { UIMessage } from "@ai-sdk/react";
import { z } from "zod";

import {
  MAX_MESSAGES,
  MAX_MESSAGE_CHARS,
  MAX_PARTS,
} from "@/client/chatConstants";

import {
  AssistantModel,
  AssistantModelSchema,
  ReasoningEffort,
  ReasoningEffortSchema,
} from "./types/assistant.ts";

const MODEL_LABELS: Record<AssistantModel, string> = {
  [AssistantModel.ASTRA]: "GPT-6 Astra",
  [AssistantModel.SOL]: "GPT-5.6 Sol",
};

const REASONING_EFFORT_LABELS: Record<ReasoningEffort, string> = {
  [ReasoningEffort.LOW]: "Low",
  [ReasoningEffort.MEDIUM]: "Medium",
  [ReasoningEffort.HIGH]: "High",
};

const getModelDisplay = (model: AssistantModel): string => MODEL_LABELS[model];

const getReasoningEffortDisplay = (reasoningEffort: ReasoningEffort): string =>
  REASONING_EFFORT_LABELS[reasoningEffort];

const TextPartSchema = z
  .strictObject({
    type: z.literal("text"),
    text: z.string().max(MAX_MESSAGE_CHARS),
  })
  .readonly();

const BackendMessageSchema = z
  .strictObject({
    role: z.enum(["system", "user", "assistant"]),
    parts: z.array(TextPartSchema).min(1).max(MAX_PARTS),
  })
  .refine(
    (message) =>
      message.parts.reduce((total, part) => total + part.text.length, 0) <=
      MAX_MESSAGE_CHARS,
    {
      error: `Joined message text must not exceed ${MAX_MESSAGE_CHARS} characters.`,
    },
  )
  .readonly();

const ChatRequestSchema = z
  .strictObject({
    messages: z.array(BackendMessageSchema).min(1).max(MAX_MESSAGES),
    model: AssistantModelSchema,
    reasoning_effort: ReasoningEffortSchema,
  })
  .readonly();

type BackendMessage = z.infer<typeof BackendMessageSchema>;

// The text-only backend must not receive SDK metadata such as step-start parts.
const toBackendMessages = (messages: UIMessage[]): BackendMessage[] =>
  messages.map(({ role, parts }) =>
    BackendMessageSchema.parse({
      role,
      parts: parts
        .filter((part) => part.type === "text")
        .map(({ type, text }) => ({ type, text })),
    }),
  );

export {
  BackendMessageSchema,
  ChatRequestSchema,
  getModelDisplay,
  getReasoningEffortDisplay,
  toBackendMessages,
};
