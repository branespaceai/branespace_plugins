import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { QueryResultApp } from "../src/query_result/App";
import { filterRows, groupCounts, readQueryResult, recordLabels, type QueryResult } from "../src/query_result/model";
import type { ContextBridge } from "../src/contextual/bridge";
const cleanups: (() => void)[] = [];
beforeEach(() => vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }));
afterEach(() => { cleanups.splice(0).forEach(fn => fn()); document.body.replaceChildren(); vi.unstubAllGlobals(); });
const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
function data(): QueryResult { return { schema_version: 1, record_type_id: "crm.contact.v2", columns: ["full_name", "lifecycle_stage", "score"], omitted_columns: ["notes"], source_corpus_revision: 9,
  scanned: 3, matched_in_window: 3, selected_count: 3, scan_complete: true, has_more: false, truncated: false,
  rows: [["Zoë Novák", "lead", 20], ["Alice Smith", "customer", 100], ["Boris Černý", "lead", 3]].map(([full_name, lifecycle_stage, score], n) => ({ record_id: uuid(n), revision: 1, values: { full_name, lifecycle_stage, score } })) }; }
const context = (value = data()) => ({ schema_version: 1, subject: { kind: "tool_result" }, data: value });
async function mount(value = data(), recordLabels?: readonly (string | null)[]) {
  const bridge: ContextBridge = { ready: () => true, request: vi.fn().mockResolvedValue({ outcome: "completed", result: { ...context(value), ...(recordLabels ? { record_labels: recordLabels } : {}) } }), subscribe: () => () => {}, dispose: () => {} };
  const root = document.createElement("div"); document.body.append(root); cleanups.push(render(() => <QueryResultApp bridge={bridge} />, root));
  await vi.waitFor(() => expect(document.querySelector("h1")).not.toBeNull()); return bridge;
}
function button(label: string) { return [...document.querySelectorAll<HTMLButtonElement>("button")].find(item => item.textContent?.trim() === label)!; }
it("charts actual SELECT rows with honest coverage, local category filters and no extra tool calls", async () => {
  const bridge = await mount();
  expect(document.querySelector("h1")?.textContent).toBe("Contacts by lifecycle stage");
  expect(document.body.textContent).not.toMatch(/complete selection|returned rows|scanned|partial results/i);
  expect(document.querySelector("footer")?.textContent).toContain("1 field omitted from this view.");
  expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("3");
  expect(document.querySelector(".br-pie__center span")?.textContent).toBe("contacts");
  button("lead · 2").click(); expect(document.querySelector('[role="status"]')?.textContent).toContain("Showing 2 of 3 captured contacts.");
  button("Table").click(); await Promise.resolve(); expect(document.querySelector("tbody")?.textContent).not.toContain("Alice Smith");
  expect(document.querySelector("h1")?.textContent).toBe("Contacts");
  expect(document.querySelector("caption")?.textContent).toBe("2 contacts");
  button("Score").click(); expect(document.querySelector("tbody tr td")?.textContent).toBe("Boris Černý");
  button("Score").click(); expect(document.querySelector("tbody tr td")?.textContent).toBe("Zoë Novák");
  button("Clear filters").click(); expect(document.querySelector("caption")?.textContent).toBe("3 contacts");
  expect(document.querySelector(".query-result-filter-status")).toBeNull();
  expect(bridge.request).toHaveBeenCalledExactlyOnceWith("context.read", { include_record_labels: true });
});
it("search folds accents and partial results never claim a whole CRM count", async () => {
  const value = data(); value.scan_complete = false; value.has_more = true;
  const bridge = await mount(value);
  expect(document.querySelector("header")?.textContent).toContain("Partial results");
  expect(document.querySelector("footer")?.textContent).toContain("More records may match this query.");
  const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
  input.focus(); input.value = "ZOE NOVAK"; input.dispatchEvent(new Event("input", { bubbles: true }));
  expect(button("Table").getAttribute("aria-selected")).toBe("true");
  expect(document.activeElement).toBe(input);
  expect(document.querySelector('[role="status"]')?.textContent).toContain("Showing 1 of 3 captured contacts.");
  expect([...document.querySelectorAll("tbody td")].map(cell => cell.textContent)).toEqual(["Zoë Novák", "lead", "20"]);
  button("Chart").click();
  expect(document.querySelector(".br-pie__center span")?.textContent).toBe("contact");
  expect(document.querySelector(".br-pie__center strong")?.textContent).toBe("1");
  expect(bridge.request).toHaveBeenCalledTimes(1);
});
it("shows the actual captured values for a stage-only selection, including no matches and reset", async () => {
  const value = data();
  value.columns = ["lifecycle_stage"];
  value.rows = value.rows.map(row => ({ ...row, values: { lifecycle_stage: row.values.lifecycle_stage } }));
  const bridge = await mount(value);
  button("Table").click();
  expect(document.querySelector("caption")?.textContent).toContain("only lifecycle stage");
  expect([...document.querySelectorAll("tbody td")].map(cell => cell.textContent)).toEqual(["customer", "lead", "lead"]);
  const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
  const type = (text: string) => { input.value = text; input.dispatchEvent(new Event("input", { bubbles: true })); };
  button("Chart").click(); type("m");
  expect(document.querySelector("tbody")?.textContent).toBe("customer");
  expect(document.querySelector('select, [aria-haspopup="listbox"]')).toBeNull();
  type("Morgan");
  expect(document.querySelector("tbody")?.textContent).toBe("No contacts match these filters.");
  button("Clear filters").click();
  expect(input.value).toBe("");
  expect(document.querySelectorAll("tbody tr")).toHaveLength(3);
  expect(bridge.request).toHaveBeenCalledExactlyOnceWith("context.read", { include_record_labels: true });
});
it("puts the captured record name first and keeps every projected column", async () => {
  const value = data();
  value.record_type_id = "crm.opportunity.v1";
  value.columns = ["account_id.name", "amount_cents", "name", "stage"];
  value.rows = [{ ...value.rows[0], values: { "account_id.name": "Acme", amount_cents: 900, name: "Renewal", stage: "proposal" } }];
  value.scanned = value.matched_in_window = value.selected_count = 1;
  await mount(value); button("Table").click();
  expect([...document.querySelectorAll("thead th")].map(cell => cell.textContent?.trim())).toEqual(["Name", "Account name", "Amount cents", "Stage"]);
  expect([...document.querySelectorAll("tbody td")].map(cell => cell.textContent)).toEqual(["Renewal", "Acme", "900", "proposal"]);
});
it("changes grouping through the keyboard-operated UIKit/Kobalte select", async () => {
  await mount(); const trigger = document.querySelector<HTMLButtonElement>('button[aria-haspopup="listbox"]')!;
  trigger.focus(); trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
  await vi.waitFor(() => expect(document.querySelector('[role="listbox"]')).not.toBeNull());
  const option = [...document.querySelectorAll<HTMLElement>('[role="option"]')].find(item => item.textContent === "Score")!;
  option.focus(); option.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await vi.waitFor(() => expect(button("100 · 1")).toBeDefined()); expect(button("20 · 1")).toBeDefined();
  expect(document.querySelector("h1")?.textContent).toBe("Contacts by score");
});
it("distinguishes accounts and opportunities and labels a single captured record", async () => {
  const value = data();
  value.record_type_id = "crm.opportunity.v1";
  value.columns = ["stage"];
  value.omitted_columns = [];
  value.rows = [{ ...value.rows[0], values: { stage: "proposal" } }];
  value.scanned = value.matched_in_window = value.selected_count = 1;
  await mount(value);
  expect(document.querySelector("h1")?.textContent).toBe("Opportunities by stage");
  expect(document.querySelector(".br-pie__center span")?.textContent).toBe("opportunity");
  expect(document.querySelector("footer")?.textContent?.trim()).toBe("");
  expect(recordLabels("crm.account.v1").plural).toBe("Accounts");
  expect(recordLabels("crm.query_report.v2").plural).toBe("Query reports");
  expect(recordLabels("crm.unknown.v1").plural).toBe("Records");
});
it.each(["truncated", "query limit"])("keeps %s coverage visible without the routine scan banner", async cause => {
  const value = data();
  value.rows.pop();
  if (cause === "truncated") value.truncated = true;
  else value.selected_count = 2;
  await mount(value);
  expect(document.querySelector("header")?.textContent).toContain("Partial results");
  expect(document.querySelector("footer")?.textContent).toContain("2 of 3 matches");
  expect(document.body.textContent).not.toContain("scanned");
});
it.each([
  [0, 0, "No contacts in this result."],
  [2, 0, "No matches among the 2 contacts checked. The query included a filter."],
  [2, 2, "This page contains no contacts. 2 matched in this scan."],
] as const)("distinguishes a filtered scan from an empty page (%i checked, %i matches)", async (scanned, matched, message) => {
  const bridge = await mount({ ...data(), scanned, matched_in_window: matched, selected_count: 0, rows: [], columns: [] });
  expect(document.querySelector(".report-empty")?.textContent).toBe(message);
  button("Table").click();
  expect(document.querySelector(".report-empty")?.textContent).toBe(message);
  expect(bridge.request).toHaveBeenCalledTimes(1);
});
it("names empty results without inventing a grouping or a complete count", async () => {
  const value = data();
  value.record_type_id = "crm.account.v1";
  value.rows = []; value.columns = []; value.omitted_columns = [];
  value.matched_in_window = value.selected_count = 0;
  await mount(value);
  expect(document.querySelector("h1")?.textContent).toBe("Accounts");
  expect(document.querySelector(".report-empty")?.textContent).toBe("No matches among the 3 accounts checked. The query included a filter.");
  expect(document.querySelector(".br-pie__center")).toBeNull();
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

it("shows the saved contact name beside the selected stage and searches without another read", async () => {
  const value = data();
  value.columns = ["lifecycle_stage"];
  value.rows = value.rows.slice(0, 2).map(row => ({ ...row, values: { lifecycle_stage: row.values.lifecycle_stage } }));
  value.scanned = value.matched_in_window = value.selected_count = 2;
  const bridge = await mount(value, ["Boris Černý", "Marie Siváková"]);
  button("Table").click();
  expect([...document.querySelectorAll("th")].map(cell => cell.textContent?.trim())).toEqual(["Full name", "Lifecycle stage"]);
  const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
  for (const search of ["m", "marie sivakova", "customer"]) {
    input.value = search; input.dispatchEvent(new Event("input", { bubbles: true }));
    expect([...document.querySelectorAll("tbody td")].map(cell => cell.textContent)).toEqual(["Marie Siváková", "customer"]);
  }
  button("Clear filters").click(); expect(document.querySelectorAll("tbody tr")).toHaveLength(2);
  expect(bridge.request).toHaveBeenCalledTimes(1);
  expect(value.rows[1].values).toEqual({ lifecycle_stage: "customer" });
});
it("uses the original name if present and never guesses a missing or misaligned name", () => {
  const value = data();
  value.columns = ["lifecycle_stage"];
  value.rows = value.rows.map(row => ({ ...row, values: { lifecycle_stage: row.values.lifecycle_stage } }));
  value.rows[0].record_label = "Original name";
  const partial = readQueryResult({ ...context(value), record_labels: ["Later name", "Other contact", null] });
  expect(partial.rows.map(row => row.values.full_name)).toEqual(["Original name", "Other contact", null]);
  const misaligned = readQueryResult({ ...context(value), record_labels: ["Unrelated"] });
  expect(misaligned.rows.map(row => row.values.full_name)).toEqual(["Original name", null, null]);
  expect(readQueryResult({ ...context(data()), record_labels: ["Wrong", "Wrong", "Wrong"] }).rows[0].values.full_name).toBe("Zoë Novák");
});

it("uses captured account names for grouping, filtering, sorting and the table", async () => {
  const value = data();
  value.record_type_id = "crm.opportunity.v1";
  value.columns = ["account_id", "account_id.name", "name", "stage"];
  value.rows = ["North", "Harbour"].map((account, i) => ({
    record_id: uuid(i), revision: 1,
    values: { account_id: uuid(i + 10), "account_id.name": account, name: i ? "Renewal" : "Expansion", stage: "proposal" },
  }));
  value.scanned = value.matched_in_window = value.selected_count = 2;
  const bridge = await mount(value);
  expect(document.querySelector("h1")?.textContent).toBe("Opportunities by account");
  expect(button("North · 1")).toBeDefined();
  expect(document.body.textContent).not.toMatch(/00000000-|account id/i);
  button("Harbour · 1").click();
  button("Table").click();
  expect([...document.querySelectorAll("th")].map(cell => cell.textContent?.trim())).toEqual(["Name", "Account", "Stage"]);
  expect([...document.querySelectorAll("td")].map(cell => cell.textContent)).toEqual(["Renewal", "Harbour", "proposal"]);
  button("Clear filters").click();
  button("Account").click();
  expect([...document.querySelectorAll("td:first-child")].map(cell => cell.textContent)).toEqual(["Renewal", "Expansion"]);
  const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
  input.value = "north"; input.dispatchEvent(new Event("input", { bubbles: true }));
  expect([...document.querySelectorAll("td")].map(cell => cell.textContent)).toEqual(["Expansion", "North", "proposal"]);
  input.value = uuid(10); input.dispatchEvent(new Event("input", { bubbles: true }));
  expect(document.querySelector("tbody")?.textContent).toBe("No opportunities match these filters.");
  expect(bridge.request).toHaveBeenCalledTimes(1);
});

it("keeps an unresolved reference distinct from an unset one and uses an available grouping", async () => {
  const value = data();
  value.record_type_id = "crm.activity.v1"; value.columns = ["contact_id", "subject"];
  value.rows = [uuid(11), null].map((contact, i) => ({
    record_id: uuid(i), revision: 1, values: { contact_id: contact, subject: i ? "Call" : "Visit" },
  }));
  value.scanned = value.matched_in_window = value.selected_count = 2;
  await mount(value);
  expect(document.querySelector("h1")?.textContent).toBe("Activities by subject");
  button("Table").click();
  expect([...document.querySelectorAll("tbody td")].map(cell => cell.textContent)).toEqual(["Call", "Not set", "Visit", "Name unavailable"]);
  expect(document.body.textContent).not.toContain(uuid(11));
});

it("keeps distinct named accounts with the same name and groups only unresolved names together", () => {
  const rows = ["North", "North", null, null].map((name, index) => ({
    record_id: uuid(index), revision: 1, values: { account_id: uuid(index + 10), "account_id.name": name },
  }));
  const groups = groupCounts(rows, "account_id");
  expect(groups.map(group => [group.label, group.value])).toEqual([["Name unavailable", 2], ["North", 1], ["North", 1]]);
  for (const group of groups) {
    expect(filterRows(rows, "", "account_id", group.id, "", false)).toHaveLength(group.value);
  }
});
