import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import {
  MARKDOWN_REPLY,
  mockChatReply,
  openChat,
  sendMessage,
} from "./chat-fixture";

const KEYWORD_COLORS = {
  light: "rgb(207, 48, 64)",
  dark: "rgb(255, 123, 114)",
};
const OTHER_MODE = { light: "dark", dark: "light" } as const;

for (const colorScheme of ["light", "dark"] as const) {
  test.describe(colorScheme, () => {
    test.use({ colorScheme });

    test("renders colored syntax and math, including after a theme change", async ({
      page,
    }) => {
      await mockChatReply(page, MARKDOWN_REPLY);
      await openChat(page);
      await sendMessage(page, "Show code and an equation.");
      const keyword = page.locator(".hljs-keyword").first();

      await expect(keyword).toHaveCSS("color", KEYWORD_COLORS[colorScheme]);
      await expect(page.locator(".katex math")).toHaveCount(2);
      await expect(page.locator(".katex-display .katex-html")).toBeVisible();
      await expect(page.locator(".katex-error")).toHaveCount(0);

      await page.evaluate(async () => document.fonts.ready);

      expect(
        await page.evaluate(() =>
          [...document.fonts]
            .filter((font) => font.family === "KaTeX_Main")
            .map((font) => font.status),
        ),
      ).toContain("loaded");

      const { violations } = await new AxeBuilder({ page })
        .include(".markdown")
        .withRules(["color-contrast"])
        .analyze();

      expect(violations).toEqual([]);

      const otherMode = OTHER_MODE[colorScheme];
      await page
        .getByRole("button", { name: `Switch to ${otherMode} mode` })
        .click();

      await expect(keyword).toHaveCSS("color", KEYWORD_COLORS[otherMode]);
    });
  });
}

for (const width of [320, 390]) {
  test(`wide code and equations scroll within the reply at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 844 });
    const equation = Array.from(
      { length: 30 },
      (_term, index) => `x_{${index}}`,
    ).join(" + ");
    const reply = `\`\`\`python\nprint("${"wide code ".repeat(20)}")\n\`\`\`\n\n$$\n${equation}\n$$`;
    await mockChatReply(page, reply);
    await openChat(page);
    await sendMessage(page, "Show wide content.");

    await expect(page.locator(".katex-display")).toBeVisible();

    await page.evaluate(async () => document.fonts.ready);
    for (const selector of [".markdown pre", ".katex-display"]) {
      const block = page.locator(selector);

      await expect(block).toHaveCSS("overflow-x", "auto");
      expect(
        await block.evaluate(
          (element) => element.scrollWidth > element.clientWidth,
        ),
      ).toBe(true);

      await block.evaluate((element) => {
        element.scrollLeft = element.scrollWidth;
      });

      expect(
        await block.evaluate((element) => element.scrollLeft),
      ).toBeGreaterThan(0);
    }
    const { violations } = await new AxeBuilder({ page })
      .include(".markdown")
      .withRules(["scrollable-region-focusable"])
      .analyze();

    expect(violations).toEqual([]);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
  });
}
