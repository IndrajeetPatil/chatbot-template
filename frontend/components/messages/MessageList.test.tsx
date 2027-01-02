import { screen } from "@testing-library/react";
import { vi, expect, test } from "vite-plus/test";

import { makeTextMessage, renderWithTheme } from "@/client/testUtils";

import MessageList from "./MessageList";

const messages = [
  makeTextMessage("initial-message", "assistant", "Welcome"),
  makeTextMessage("user-1", "user", "Question"),
  makeTextMessage("assistant-1", "assistant", "Reply"),
];

test.each(["light", "dark"] as const)(
  "only replies expose a copy action in %s mode",
  (mode) => {
    renderWithTheme(
      <MessageList
        messages={messages}
        assistantIsLoading={false}
        error={undefined}
      />,
      { mode },
    );

    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  },
);

test("announces loading and request failures", () => {
  const { rerender } = renderWithTheme(
    <MessageList
      messages={[]}
      assistantIsLoading
      error={undefined}
    />,
  );

  expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");

  rerender(
    <MessageList
      messages={[]}
      assistantIsLoading={false}
      error={new Error("Network error")}
    />,
  );

  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.getByRole("alert")).toBeVisible();
});

test("summarizes HTML error pages without rendering their markup", () => {
  renderWithTheme(
    <MessageList
      messages={[]}
      assistantIsLoading={false}
      error={
        new Error(
          "<html><head><title>405 Not Allowed</title></head><body><h1>405 Not Allowed</h1></body></html>",
        )
      }
    />,
  );

  expect(screen.getByRole("alert")).toHaveTextContent("405 Not Allowed");
  expect(screen.queryByRole("heading")).not.toBeInTheDocument();
});

test.each([
  [
    JSON.stringify({ detail: "Rate limit exceeded. Please try again later." }),
    "Rate limit exceeded. Please try again later.",
  ],
  [
    JSON.stringify({
      detail: [
        {
          type: "string_too_long",
          loc: ["body", "messages", 0, "content"],
          msg: "String should have at most 32000 characters",
        },
      ],
    }),
    "String should have at most 32000 characters",
  ],
  [
    JSON.stringify({
      detail: [{ msg: "First issue" }, { msg: "Second issue" }],
    }),
    "First issue; Second issue",
  ],
  ['{"unexpected": "shape"}', '{"unexpected": "shape"}'],
  ["{not valid json", "{not valid json"],
])(
  "extracts human-readable details from JSON error payloads (case %#)",
  (rawMessage, expectedDetail) => {
    renderWithTheme(
      <MessageList
        messages={[]}
        assistantIsLoading={false}
        error={new Error(rawMessage)}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(expectedDetail);
  },
);

test("filters non-text parts and joins text parts in order", async () => {
  const warn = vi.spyOn(console, "warn").mockReturnValue(undefined);
  renderWithTheme(
    <MessageList
      messages={[
        {
          id: "reply",
          role: "assistant",
          parts: [
            { type: "text", text: "First " },
            { type: "step-start" },
            { type: "text", text: "second" },
          ],
        },
      ]}
      assistantIsLoading={false}
      error={undefined}
    />,
  );

  // This is a data contract, not a comparison of product copy.
  await expect(screen.findByText("First second")).resolves.toBeVisible();
  expect(warn).toHaveBeenCalledExactlyOnceWith(
    '[MessageList] Unexpected non-text message part type: "step-start"',
  );
});
