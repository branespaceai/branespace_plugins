import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { QueryReportApp } from "../src/query_report/App";
import { readReport, stageData, visibleRows, type ReportDocument } from "../src/query_report/model";
import { applyAppearance, validateAppearance } from "../src/common/appearance";
import type { ContextBridge } from "../src/contextual/bridge";
const cleanups: (() => void)[] = [];
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(() => { cleanups.splice(0).forEach(cleanup => cleanup()); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
function reportDocument(): ReportDocument {
  return { schema_version: 2, title: "Contacts associated with Havířov accounts", query_description: "Contacts whose associated organization's billing city is Havířov.",
    source_record_type: "crm.contact.v2", query: { conditions: [], order_by: [] }, row_projection: "crm.contact.summary.v1", source_corpus_revision: 8,
    selected_fields: ["full_name", "lifecycle_stage", "job_title"], scanned: 30, matched_in_window: 3, returned_count: 3, offset: 0, limit: 50,
    order_scope: "scanned_window", scan_complete: false, complete: false, has_more: true, semantic_summary: "Three saved contact rows associated with Havířov accounts. Partial query snapshot.",
    rows: [{ record_id: uuid(1), revision: 2, full_name: "Zoë Novák", lifecycle_stage: "lead", job_title: "Buyer" },
      { record_id: uuid(2), revision: 1, full_name: "Alice Smith", lifecycle_stage: "customer", job_title: "Director" },
      { record_id: uuid(3), revision: 3, full_name: "Boris Černý", lifecycle_stage: "lead" }] };
}
function context(doc = reportDocument()) {
  const binding = { declaring_plugin_id: "ai.branespace.crm.simple", record_type_id: "crm.query_report.v2", record_id: uuid(99), declaration_digest: `sha256:${"a".repeat(64)}` };
  return { schema_version: 1, subject: { kind: "domain_record", ...binding, observed_revision: 1 }, record: { schema_version: 1, corpus_revision: 10, document: doc,
    record: { ...binding, revision: 2, lifecycle_state: "active", label: doc.title, created_at: "2026-09-28T12:30:00+00:00" } }, host: { theme: "light", display_mode: "inline" } };
}
function fakeBridge(doc = reportDocument()): ContextBridge {
  return { ready: () => true, request: vi.fn<ContextBridge["request"]>().mockResolvedValue({ outcome: "completed", result: context(doc) }), subscribe: () => () => {}, dispose: () => {} };
}
async function mount(bridge = fakeBridge()) {
  const root = document.createElement("div"); document.body.append(root);
  cleanups.push(render(() => <QueryReportApp bridge={bridge} />, root));
  await vi.waitFor(() => expect(document.querySelector("h1")?.textContent).not.toBe("Contacts report"));
  return bridge;
}
function namedButton(name: string): HTMLButtonElement { return document.querySelector<HTMLButtonElement>(`button[aria-label="${name}"]`)!; }
function tab(name: string) { return [...document.querySelectorAll<HTMLButtonElement>('[role="tab"]')].find(item => item.textContent === name)!; }
// These controls have text-only labels. Resolve their emitted label references,
// including any self-reference that would duplicate a redundant aria-label.
function linkedName(element: Element): string {
  return (element.getAttribute("aria-labelledby") ?? "").split(/\s+/).filter(Boolean)
    .map(id => { const label = document.getElementById(id)!; return label.getAttribute("aria-label") ?? label.textContent; }).join(" ").trim();
}
function search(value: string) { const input = document.querySelector<HTMLInputElement>('input[name="search"]')!; input.value = value; input.dispatchEvent(new Event("input", { bubbles: true })); return input; }
const flush = () => new Promise(resolve => setTimeout(resolve, 0));

describe("saved contacts report with real UIKit controls", () => {
  it("shows saved provenance and explicit partial coverage with chart counts from the actual rows", async () => {
    const bridge = await mount();
    expect(document.body.textContent).toContain("Partial query snapshot");
    expect(document.body.textContent).toContain("30 scanned; 3 matched in that scan; 3 selected (limit 50)");
    expect(document.body.textContent).toContain("Further results were not included");
    expect(document.querySelector("time")?.dateTime).toBe("2026-09-28T12:30:00+00:00");
    expect(document.body.textContent).not.toContain("Source corpus revision");
    expect(document.querySelector(".br-pie__center > span")?.textContent).toBe("contacts");
    expect([...document.querySelectorAll(".br-pie__legend-row strong")].map(item => item.textContent)).toEqual(["2", "0", "1", "0"]);
    expect(bridge.request).toHaveBeenCalledExactlyOnceWith("context.read");
  });
  it("folds diacritics, retains filters across appearance updates, and never reads broader data", async () => {
    const bridge = await mount(); const input = search("ZOE NOVAK"); input.focus();
    expect(document.querySelector(".report-count")?.textContent).toBe("1 visible of 3 selected contacts");
    expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("1");
    applyAppearance(validateAppearance({ schema_version: 1, skin: "eclipse", density: "compact", motion: "reduced", glass: false, roundness: 80 }));
    expect(document.querySelector('input[name="search"]')).toBe(input);
    expect(input.value).toBe("ZOE NOVAK"); expect(document.activeElement).toBe(input);
    expect(bridge.request).toHaveBeenCalledTimes(1);
  });
  it("filters stages through the keyboard-operated Kobalte select and resets locally", async () => {
    const bridge = await mount(); const trigger = document.querySelector<HTMLButtonElement>('button[aria-haspopup="listbox"]')!;
    expect(linkedName(trigger)).toBe("Lifecycle stage All stages");
    expect(linkedName(document.querySelector('input[name="search"]')!)).toBe("Search saved contacts");
    expect(trigger.hasAttribute("aria-label")).toBe(false);
    expect(document.querySelector('input[name="search"]')!.hasAttribute("aria-label")).toBe(false);
    trigger.focus();
    trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(document.querySelector('[role="listbox"]')).not.toBeNull());
    const option = [...document.querySelectorAll<HTMLElement>('[role="option"]')].find(node => node.textContent === "Customer")!;
    option.focus(); option.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(document.querySelector(".report-count")?.textContent).toBe("1 visible of 3 selected contacts"));
    expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("1");
    expect(linkedName(trigger)).toBe("Lifecycle stage Customer");
    [...document.querySelectorAll<HTMLButtonElement>("button")].find(node => node.textContent === "Clear filters")!.click();
    expect(document.querySelector(".report-count")?.textContent).toBe("3 visible of 3 selected contacts");
    expect(bridge.request).toHaveBeenCalledTimes(1);
  });
  it("sorts a semantic table while preserving filters, and displays hostile text without markup", async () => {
    const doc = reportDocument(); doc.rows[0].job_title = '<img src=x onerror="alert(1)">';
    await mount(fakeBridge(doc)); tab("Contact table").click(); await flush();
    expect([...document.querySelectorAll("tbody tr td:first-child")].map(item => item.textContent)).toEqual(["Alice Smith", "Boris Černý", "Zoë Novák"]);
    namedButton("Sort by full name").click();
    expect(document.querySelector('th[aria-sort="descending"]')?.textContent).toContain("Full name");
    expect(document.querySelector("tbody tr td")?.textContent).toBe("Zoë Novák");
    expect(document.querySelector("img")).toBeNull(); expect(document.body.textContent).toContain(doc.rows[0].job_title);
    search("buyer"); expect(document.querySelector("tbody")?.textContent).toContain("No saved contacts match these filters");
    tab("Stage overview").click(); await flush(); expect(document.querySelector(".report-empty")?.textContent).toContain("No saved contacts match");
  });
  it("distinguishes an empty complete snapshot from a filtered empty view", async () => {
    const doc = reportDocument(); Object.assign(doc, { rows: [], returned_count: 0, matched_in_window: 0, scanned: 0, has_more: false, scan_complete: true, complete: true });
    await mount(fakeBridge(doc));
    expect(document.body.textContent).toContain("Complete query snapshot"); expect(document.body.textContent).toContain("No further results at this source revision");
    expect(document.querySelector(".report-empty")?.textContent).toBe("No contacts were included in this saved snapshot.");
  });
  it("recovers from a rejected read only when the user reloads", async () => {
    const bridge = fakeBridge(); vi.mocked(bridge.request).mockRejectedValueOnce(Error("Report temporarily unavailable"));
    const root = document.createElement("div"); document.body.append(root); cleanups.push(render(() => <QueryReportApp bridge={bridge} />, root));
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("Report temporarily unavailable"));
    expect(bridge.request).toHaveBeenCalledTimes(1);
    [...document.querySelectorAll<HTMLButtonElement>("button")].find(node => node.textContent === "Reload saved report")!.click();
    await vi.waitFor(() => expect(document.querySelector(".report-count")?.textContent).toBe("3 visible of 3 selected contacts"));
    expect(bridge.request).toHaveBeenCalledTimes(2);
  });
});

describe("report boundary validation", () => {
  it("accepts typed literals and ordered boolean query facts", () => {
    const doc = reportDocument();
    doc.query = { conditions: [
      { kind: "predicate", field: "notes", operator: "in", text_mode: "exact", values: [
        { kind: "null" }, { kind: "integer", integer_value: 3 }, { kind: "boolean", boolean_value: false },
        { kind: "float", float_negative: true, float_coefficient: 0, float_exponent: -53 },
      ] },
      { kind: "not", operand_count: 1 },
    ], order_by: [{ field: "full_name", direction: "desc" }] };
    expect(readReport(context(doc)).document.query).toEqual(doc.query);
  });
  it.each([
    { conditions: [{ kind: "and", operand_count: 2 }], order_by: [] },
    { conditions: [{ kind: "predicate", field: "notes", operator: "eq", text_mode: "exact", values: [] }], order_by: [] },
    { conditions: [{ kind: "predicate", field: "notes", operator: "is_null", text_mode: "exact", values: [{ kind: "string", string_value: "true" }] }], order_by: [] },
    { conditions: [{ kind: "predicate", field: "notes", operator: "eq", text_mode: "exact", values: [{ kind: "string", string_value: "x", hidden: "x" }] }], order_by: [] },
    { conditions: [], order_by: [{ field: "full_name", direction: "sql" }] },
  ])("rejects invalid query structure %#", query => {
    const doc = reportDocument(); doc.query = query;
    expect(() => readReport(context(doc))).toThrow();
  });
  it("accepts a newer bound record revision without confusing report corpus with contact corpus", () => {
    const result = readReport(context()); expect(result.revision).toBe(2); expect(result.document.source_corpus_revision).toBe(8);
    expect(stageData(visibleRows(result.document.rows, "all_stages", "", "full_name", false)).map(item => item.value)).toEqual([2, 0, 1, 0]);
  });
  it.each([
    ["wrong plugin", (value: ReturnType<typeof context>) => { value.subject.declaring_plugin_id = "other.plugin"; }],
    ["wrong type", (value: ReturnType<typeof context>) => { value.subject.record_type_id = "crm.contact.v2"; }],
    ["changed digest", (value: ReturnType<typeof context>) => { value.record.record.declaration_digest = `sha256:${"b".repeat(64)}`; }],
    ["tombstone", (value: ReturnType<typeof context>) => { value.record.record.lifecycle_state = "tombstoned"; }],
    ["missing timestamp", (value: ReturnType<typeof context>) => { value.record.record.created_at = ""; }],
    ["nested schema", (value: ReturnType<typeof context>) => { value.record.schema_version = 2; }],
  ] as const)("rejects %s", (_, change) => { const value = context(); change(value); expect(() => readReport(value)).toThrow(); });
  it.each([
    ["false completeness", (doc: ReportDocument) => { doc.complete = true; }],
    ["count drift", (doc: ReportDocument) => { doc.returned_count = 2; }],
    ["hidden continuation", (doc: ReportDocument) => { doc.has_more = false; }],
    ["unselected fields", (doc: ReportDocument) => { doc.selected_fields.reverse(); }],
    ["duplicate identities", (doc: ReportDocument) => { doc.rows[1].record_id = doc.rows[0].record_id; }],
    ["unsafe revision", (doc: ReportDocument) => { doc.rows[0].revision = Number.MAX_SAFE_INTEGER + 1; }],
    ["unknown stage", (doc: ReportDocument) => { Object.assign(doc.rows[0], { lifecycle_stage: ["lead"] }); }],
    ["unadmitted row field", (doc: ReportDocument) => { Object.assign(doc.rows[0], { email: "private@example.test" }); }],
    ["unpaired unicode", (doc: ReportDocument) => { doc.rows[0].full_name = "\ud800"; }],
    ["oversize summary bytes", (doc: ReportDocument) => { doc.semantic_summary = "界".repeat(700); }],
    ["oversize snapshot bytes", (doc: ReportDocument) => { Object.assign(doc, { rows: Array.from({ length: 50 }, (_, index) => ({ record_id: uuid(index), revision: 1, full_name: "界".repeat(160), lifecycle_stage: "lead", job_title: "界".repeat(160) })), returned_count: 50, matched_in_window: 50, scanned: 50 }); }],
  ] as const)("rejects %s", (_, change) => { const doc = reportDocument(); change(doc); expect(() => readReport(context(doc))).toThrow(); });
});
