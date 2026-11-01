// @vitest-environment node
/** Tooltips never stand in the pointer's way: jsdom finds no element under a point, so the rules that see to it are read. */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const chrome = readFileSync(new URL("../../src/chrome/chrome.css", import.meta.url), "utf8");

describe("tooltips", () => {
  it("let the pointer through, their content and the positioner Kobalte holds them in alike", () => {
    // Kobalte sets the content's pointer events inline, which only an important rule outweighs.
    expect(chrome).toContain(".sb-tip.br-tooltip { padding: 4px 8px; font-size: 12px; line-height: 16px; pointer-events: none !important; }");
    expect(chrome).toContain("[data-popper-positioner]:has(> .sb-tip) { pointer-events: none; }");
  });
});
