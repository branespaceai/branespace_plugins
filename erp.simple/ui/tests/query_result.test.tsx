import { afterEach, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { QueryResultApp } from "../src/query_result/App";
import { readQueryResult } from "../src/query_result/model";

const items = () => ({
  schema_version: 1, record_type_id: "erp.item.v1", columns: ["category", "status"], omitted_columns: [],
  source_corpus_revision: 23, scanned: 11, matched_in_window: 11, selected_count: 11,
  scan_complete: true, has_more: false, truncated: false,
  rows: Array.from({length: 11}, (_, i) => ({
    record_id: `00000000-0000-4000-8000-${String(i).padStart(12, "0")}`, revision: 1,
    values: { category: i < 7 ? "Parts" : "Tools", status: "Active" }, record_label: i ? `Item ${i}` : "Příruba",
  })),
});
const context = (data: unknown) => ({ schema_version: 1, subject: { kind: "tool_result" }, data });
let dispose: () => void;
afterEach(() => { dispose?.(); document.body.replaceChildren(); vi.unstubAllGlobals(); });
async function mount(data = items()) {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  const request = vi.fn().mockResolvedValue({ outcome: "completed", result: context(data) });
  const root = document.createElement("div"); document.body.append(root);
  dispose = render(() => <QueryResultApp bridge={{ ready: () => true, request, subscribe: () => () => {}, dispose() {} }} />, root);
  await vi.waitFor(() => expect(root.querySelector("h1")).not.toBeNull());
  return request;
}
const button = (text: string) => [...document.querySelectorAll("button")].find(b => b.textContent?.includes(text))!;
it("drills into the captured category and searches display labels without another read", async () => {
  const request = await mount();
  expect(document.querySelector("h1")!.textContent).toContain("11");
  expect(button("Parts").querySelector("strong")?.textContent).toBe("7");
  button("Parts").click();
  expect(document.querySelectorAll("tbody tr")).toHaveLength(7);
  expect(document.querySelector("tbody")?.textContent).toContain("Příruba");
  button("Clear filters").click();
  expect(document.querySelectorAll("tbody tr")).toHaveLength(11);
  const input = document.querySelector("input")!;
  input.value = "priruba"; input.dispatchEvent(new Event("input", { bubbles: true }));
  expect(document.querySelectorAll("tbody tr")).toHaveLength(1);
  expect(document.querySelector("tbody td")?.textContent).toBe("Příruba");
  button("Chart").click(); expect(button("Parts").querySelector("strong")?.textContent).toBe("1");
  expect(request).toHaveBeenCalledExactlyOnceWith("context.read", {include_record_labels: true});
});
it("distinguishes a partial filtered window from an empty inventory", async () => {
  await mount({...items(), matched_in_window: 0, selected_count: 0, scan_complete: false, has_more: true, rows: []});
  expect(document.body.textContent).toContain("No matches among the 11 records checked.");
  expect(document.body.textContent).toContain("More records may match");
});
it("rejects foreign, contradictory and duplicate-row snapshots", () => {
  const data = items();
  for (const patch of [{ record_type_id: "other.item.v1" }, { scanned: 10 }, { columns: ["status"] },
    { rows: [...data.rows.slice(1), data.rows[1]] }, { truncated: true }]) {
    expect(() => readQueryResult(context({ ...data, ...patch }))).toThrow();
  }
});
