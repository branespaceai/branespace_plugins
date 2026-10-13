import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { QueryResultApp } from "../src/query_result/App";
import { filterRows, groupCounts, readQueryResult, type QueryResult } from "../src/query_result/model";
import type { ContextBridge } from "../src/contextual/bridge";
const cleanups: (() => void)[] = [];
beforeEach(() => vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }));
afterEach(() => { cleanups.splice(0).forEach(fn => fn()); document.body.replaceChildren(); vi.unstubAllGlobals(); });
const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
function data(): QueryResult { return { schema_version: 1, record_type_id: "crm.contact.v2", columns: ["full_name", "lifecycle_stage", "score"], omitted_columns: ["notes"], source_corpus_revision: 9,
  scanned: 3, matched_in_window: 3, selected_count: 3, scan_complete: true, has_more: false, truncated: false,
  rows: [["Zoë Novák", "lead", 20], ["Alice Smith", "customer", 100], ["Boris Černý", "lead", 3]].map(([full_name, lifecycle_stage, score], n) => ({ record_id: uuid(n), revision: 1, values: { full_name, lifecycle_stage, score } })) }; }
const context = (value = data()) => ({ schema_version: 1, subject: { kind: "tool_result" }, data: value });
async function mount(value = data()) {
  const bridge: ContextBridge = { ready: () => true, request: vi.fn().mockResolvedValue({ outcome: "completed", result: context(value) }), subscribe: () => () => {}, dispose: () => {} };
  const root = document.createElement("div"); document.body.append(root); cleanups.push(render(() => <QueryResultApp bridge={bridge} />, root));
  await vi.waitFor(() => expect(document.querySelector(".report-count")?.textContent).toContain("3 visible")); return bridge;
}
function button(label: string) { return [...document.querySelectorAll<HTMLButtonElement>("button")].find(item => item.textContent?.trim() === label)!; }
it("charts actual SELECT rows with honest coverage, local category filters and no extra tool calls", async () => {
  const bridge = await mount(); expect(document.body.textContent).toContain("Complete selection at capture time");
  expect(document.body.textContent).toContain("1 long or structured columns are omitted");
  expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("3");
  button("lead · 2").click(); expect(document.querySelector(".report-count")?.textContent).toContain("2 visible");
  button("Table").click(); await Promise.resolve(); expect(document.querySelector("tbody")?.textContent).not.toContain("Alice Smith");
  button("Score").click(); expect(document.querySelector("tbody tr td")?.textContent).toBe("Boris Černý");
  button("Score").click(); expect(document.querySelector("tbody tr td")?.textContent).toBe("Zoë Novák");
  button("Clear filters").click(); expect(document.querySelector(".report-count")?.textContent).toContain("3 visible");
  expect(bridge.request).toHaveBeenCalledExactlyOnceWith("context.read");
});
it("search folds accents and partial results never claim a whole CRM count", async () => {
  const value = data(); value.scan_complete = false; value.has_more = true;
  const bridge = await mount(value); expect(document.body.textContent).toContain("does not count the whole CRM");
  const input = document.querySelector<HTMLInputElement>("input")!; input.value = "ZOE NOVAK"; input.dispatchEvent(new Event("input", { bubbles: true }));
  expect(document.querySelector(".report-count")?.textContent).toContain("1 visible");
  expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("1"); expect(bridge.request).toHaveBeenCalledTimes(1);
});
it("changes grouping through the keyboard-operated UIKit/Kobalte select", async () => {
  await mount(); const trigger = document.querySelector<HTMLButtonElement>('button[aria-haspopup="listbox"]')!;
  trigger.focus(); trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
  await vi.waitFor(() => expect(document.querySelector('[role="listbox"]')).not.toBeNull());
  const option = [...document.querySelectorAll<HTMLElement>('[role="option"]')].find(item => item.textContent === "Score")!;
  option.focus(); option.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await vi.waitFor(() => expect(button("100 · 1")).toBeDefined()); expect(button("20 · 1")).toBeDefined();
});
it("rejects duplicate rows, unsafe numbers, false coverage and oversized snapshots", () => {
  const changes = [(v: QueryResult) => { v.rows[1].record_id = v.rows[0].record_id; }, (v: QueryResult) => { v.rows[0].values.score = 2 ** 60; },
    (v: QueryResult) => { v.selected_count = 2; }, (v: QueryResult) => { v.truncated = true; }, (v: QueryResult) => { v.rows[0].values.full_name = "X".repeat(257); }];
  for (const change of changes) { const value = data(); change(value); expect(() => readQueryResult(context(value))).toThrow(); }
});
it("does not merge typed category values and sorts numeric columns numerically", () => {
  const rows = data().rows;
  expect(filterRows(rows, "", "lifecycle_stage", undefined, "score", false).map(row => row.values.score)).toEqual([3, 20, 100]);
  rows[0].values.score = "3"; expect(groupCounts(rows, "score")).toHaveLength(3);
});
