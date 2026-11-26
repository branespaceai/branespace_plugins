import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { StudioApplication } from "../../src/app/appHost";
import { pluginId, projectType, viewTypeId } from "../../src/app/config";
import type { BraneView } from "../../src/types/braneView";

const DIGEST = `sha256:${"b".repeat(64)}`;
const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

/** The shipped application entry over a host as the fixed bootstrap builds it, with or without the conversation call. */
async function mount(openConversation?: () => void) {
  const page = (typeId: string) => ({ schema_version: 1, declaring_plugin_id: pluginId, record_type_id: typeId, declaration_digest: DIGEST, corpus_revision: 1, records: [] });
  const view = {
    ready: Promise.resolve(), viewTypeId, fileAccess: ["export", "open", "save"], workerAccess: true,
    files: { open: vi.fn(), save: vi.fn(), export: vi.fn(), release: vi.fn() }, readAsset: vi.fn(), createWorker: vi.fn(),
    request: vi.fn(async (method: string, parameters?: { record_type_id?: string }) => method === "domain_records.query" ? page(parameters?.record_type_id ?? projectType.id) : undefined),
    subscribeAppearance: vi.fn(async () => () => undefined), dispose: vi.fn(),
    agent: { openDocument: () => ({ finishPreview: vi.fn(), close: vi.fn() }), ...(openConversation ? { openConversation } : {}) },
  } as unknown as BraneView;
  vi.stubGlobal("braneView", view);
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioApplication view={view} />, root));
  const trigger = await vi.waitFor(() => { const button = document.querySelector<HTMLElement>('[aria-label="AI menu"]'); expect(button).not.toBeNull(); return button!; });
  trigger.focus();
  trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  const item = await vi.waitFor(() => { const found = [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].find((node) => node.textContent === "Open Conversation"); expect(found).toBeDefined(); return found!; });
  return { trigger, item };
}

describe("the Studio's AI menu", () => {
  it("sits beside File and opens this window's conversation straight from the person's menu choice", async () => {
    const openConversation = vi.fn();
    const { trigger, item } = await mount(openConversation);
    // File first, then AI: the Studio's own menus, no row of Shell chrome above the app.
    const menus = [...document.querySelectorAll(".studio-toolbar-actions > .studio-workspace-trigger")].map((node) => node.getAttribute("aria-label"));
    expect(menus.slice(0, 2)).toEqual(["File menu", "AI menu"]);
    expect(trigger.textContent).toBe("AI");
    expect(item.hasAttribute("data-disabled")).toBe(false);
    item.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    // Called once and synchronously: the Shell honours it only during the person's own action.
    expect(openConversation).toHaveBeenCalledTimes(1);
  });

  it("keeps the item disabled on a Shell that has no conversation call", async () => {
    const { item } = await mount();
    expect(item.hasAttribute("data-disabled")).toBe(true);
    item.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    expect(document.querySelector(".studio-status-text")!.textContent).not.toContain("conversation");
  });
});
