import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { StudioApplication } from "../../src/app/appHost";
import { pluginId, projectType, viewTypeId } from "../../src/app/config";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

const DIGEST = `sha256:${"b".repeat(64)}`;
const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

type Handler = AppAgentDocument<{ offset: number }, { page: string }, unknown>;
let handlers: Handler | undefined;
/** Opens the AI menu from the keyboard and returns its items by their text. */
async function openMenu(trigger: HTMLElement) {
  trigger.focus();
  trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  return vi.waitFor(() => {
    const items = new Map([...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].map((node) => [node.textContent ?? "", node]));
    expect(items.has("Open Conversation")).toBe(true);
    return items;
  });
}
/** The shipped application entry over a host as the fixed bootstrap builds it, with or without the conversation call. */
async function mount(openConversation?: () => void) {
  const page = (typeId: string) => ({ schema_version: 1, declaring_plugin_id: pluginId, record_type_id: typeId, declaration_digest: DIGEST, corpus_revision: 1, records: [] });
  const view = {
    ready: Promise.resolve(), viewTypeId, fileAccess: ["export", "open", "save"], workerAccess: true,
    files: { open: vi.fn(), save: vi.fn(), export: vi.fn(), release: vi.fn() }, readAsset: vi.fn(), createWorker: vi.fn(),
    request: vi.fn(async (method: string, parameters?: { record_type_id?: string }) => method === "domain_records.query" ? page(parameters?.record_type_id ?? projectType.id) : undefined),
    subscribeAppearance: vi.fn(async () => () => undefined), dispose: vi.fn(),
    agent: { openDocument: (document: Handler) => { handlers = document; return { finishPreview: vi.fn(), close: vi.fn() }; }, ...(openConversation ? { openConversation } : {}) },
  } as unknown as BraneView;
  vi.stubGlobal("braneView", view);
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioApplication view={view} />, root));
  const trigger = await vi.waitFor(() => { const button = document.querySelector<HTMLElement>('[aria-label="AI menu"]'); expect(button).not.toBeNull(); return button!; });
  const items = await openMenu(trigger);
  return { trigger, item: items.get("Open Conversation")!, items };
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

  it("offers Apply and Discard for the Agent's preview, so the decision is in reach whatever the layout shows", async () => {
    const { trigger, items } = await mount(vi.fn());
    // Nothing staged: the two items are there and inert.
    expect([...items.keys()]).toEqual(["Open Conversation", "Apply Preview", "Discard Preview"]);
    expect(items.get("Apply Preview")!.hasAttribute("data-disabled")).toBe(true);
    expect(items.get("Discard Preview")!.hasAttribute("data-disabled")).toBe(true);
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(handlers).toBeDefined());
    const call = (previewId: string) => ({ revision: handlers!.revision(), signal: new AbortController().signal, previewId });
    const bar = () => document.querySelector('[aria-label="Agent preview"]');
    const stage = async (id: string) => { expect(await handlers!.propose({ edits: [{ op: "add_title", text: "From the menu", start_ms: 0 }] }, call(id))).toEqual({ status: "previewed" }); await vi.waitFor(() => expect(bar()).not.toBeNull()); };
    await stage("one");
    const discard = (await openMenu(trigger)).get("Discard Preview")!;
    expect(discard.hasAttribute("data-disabled")).toBe(false);
    discard.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(document.querySelectorAll(".studio-clip")).toHaveLength(0);
    await stage("two");
    const apply = (await openMenu(trigger)).get("Apply Preview")!;
    apply.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(document.querySelectorAll(".studio-clip")).toHaveLength(1);
    expect(document.querySelector(".studio-status-text")!.textContent).toContain("One Undo reverts it.");
  });

  it("keeps the item disabled on a Shell that has no conversation call", async () => {
    const { item } = await mount();
    expect(item.hasAttribute("data-disabled")).toBe(true);
    item.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    expect(document.querySelector(".studio-status-text")!.textContent).not.toContain("conversation");
  });
});
