import { createMemo, createSignal, For, onCleanup, Show } from "solid-js";
import { Button, Icon, PieChart, Select, Tabs, TextField } from "@brane-uikit";
import type { ContextBridge } from "../contextual/bridge";
import { display, filterRows, groupCounts, label, readQueryResult, type QueryResult } from "./model";
export function QueryResultApp(props: { bridge: ContextBridge }) {
  const [result, setResult] = createSignal<QueryResult>();
  const [group, setGroup] = createSignal(""), [search, setSearch] = createSignal("");
  const [category, setCategory] = createSignal<string>(), [sort, setSort] = createSignal("");
  const [descending, setDescending] = createSignal(false), [error, setError] = createSignal("");
  let alive = true, loading = false;
  const rows = createMemo(() => filterRows(result()?.rows ?? [], search(), group(), category(), sort(), descending()));
  const groups = createMemo(() => groupCounts(filterRows(result()?.rows ?? [], search(), group(), undefined, sort(), false), group()));
  const chart = createMemo(() => groupCounts(rows(), group()).map((entry, index) => ({ ...entry, tone: (index % 4 + 1) as 1 | 2 | 3 | 4 })));
  async function load() {
    if (loading || !props.bridge.ready()) return;
    loading = true; setError("");
    try {
      const response = await props.bridge.request("context.read");
      if (!alive) return;
      const data = readQueryResult(response.result);
      setResult(data);
      const initial = ["lifecycle_stage", "billing_city", "city", "industry", "status"].find(field => data.columns.includes(field)) ?? data.columns[0] ?? "";
      setGroup(initial); setSort(data.columns[0] ?? ""); setCategory(undefined);
    } catch { if (alive) { setResult(undefined); setError("This CRM query snapshot could not be read. Reopen its card to check access."); } }
    finally { loading = false; }
  }
  const unsubscribe = props.bridge.subscribe(() => { if (props.bridge.ready()) void load(); else { setResult(undefined); setError("The interface was closed. Reopen the card to continue."); } });
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load();
  return <main class="report-app query-result-app" aria-label="Interactive CRM query result">
    <h1 class="br-sr-only">Explore CRM results</h1>
    <Show when={error()}><p role="alert">{error()}</p></Show>
    <Show when={result()} fallback={!error() ? <p role="status">Loading query snapshot…</p> : null}>{data => <>
      <p class="report-coverage" data-partial={!data().scan_complete || data().has_more || data().truncated}>
        {data().scan_complete && !data().has_more && !data().truncated && data().rows.length === data().matched_in_window ? "Complete selection at capture time." : "Partial selection; this chart does not count the whole CRM."}
        {" "}{data().rows.length} displayed of {data().selected_count} returned rows; {data().scanned} scanned.
        {data().has_more ? " More results are available through the query tool." : ""}
        {data().omitted_columns.length ? ` ${data().omitted_columns.length} long or structured columns are omitted from this view.` : ""}
      </p>
      <Tabs class="br-tabs report-tabs" defaultValue="chart"><Tabs.List class="br-tab-list" aria-label="Query result display"><Tabs.Trigger class="br-tab" value="chart">Chart</Tabs.Trigger><Tabs.Trigger class="br-tab" value="table">Table</Tabs.Trigger><Tabs.Indicator class="br-tab-indicator" /></Tabs.List>
        <Tabs.Content class="br-tab-panel report-overview" value="chart"><Show when={rows().length && group()} fallback={<p class="report-empty">No rows to chart.</p>}>
          <PieChart label={`CRM rows by ${label(group())}`} data={chart()} variant="donut" totalLabel="rows" />
          <div class="query-result-categories" aria-label="Filter chart categories"><For each={groups()}>{item => <Button variant="quiet" size="small" aria-pressed={category() === item.id} onClick={() => setCategory(category() === item.id ? undefined : item.id)}>{item.label} · {item.value}</Button>}</For></div>
        </Show><p class="report-note">Choose a category to filter the chart and table. Counts reflect only the captured rows.</p></Tabs.Content>
        <Tabs.Content class="br-tab-panel report-table-panel" value="table"><div class="report-table-scroll" tabIndex={0} role="region" aria-label="Captured CRM query rows"><table class="report-table"><caption>{rows().length} visible query rows</caption><thead><tr><For each={data().columns}>{field => <th scope="col" aria-sort={sort() === field ? descending() ? "descending" : "ascending" : "none"}><Button variant="quiet" size="small" onClick={() => { if (sort() === field) setDescending(!descending()); else { setSort(field); setDescending(false); } }}> {label(field)} </Button></th>}</For></tr></thead>
          <tbody><For each={rows()} fallback={<tr><td colSpan={Math.max(1, data().columns.length)}>No rows match these filters.</td></tr>}>{row => <tr><For each={data().columns}>{field => <td>{display(row.values[field])}</td>}</For></tr>}</For></tbody></table></div></Tabs.Content>
      </Tabs>
      <section class="report-filters" aria-label="Explore query results">
        <Select class="br-field" options={data().columns} value={group()} onChange={value => { if (value) { setGroup(value); setCategory(undefined); } }} disallowEmptySelection placement="bottom-start" sameWidth
          itemComponent={item => <Select.Item item={item.item} class="br-menu-item"><Select.ItemLabel>{label(item.item.rawValue)}</Select.ItemLabel><Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator></Select.Item>}>
          <Select.Label class="br-label">Group chart by</Select.Label><Select.Trigger class="br-select"><Select.Value<string>>{state => label(state.selectedOption() ?? "")}</Select.Value><Select.Icon><Icon name="chevron" /></Select.Icon></Select.Trigger>
          <Select.Portal><Select.Content class="br-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
        </Select>
        <TextField class="br-field" value={search()} onChange={setSearch}><TextField.Label class="br-label">Search results</TextField.Label><TextField.Input class="br-input" maxLength={256} /></TextField>
        <Button variant="quiet" size="small" disabled={!search() && category() === undefined} onClick={() => { setSearch(""); setCategory(undefined); }}>Clear filters</Button>
      </section>
      <p class="report-count" role="status">{rows().length} visible of {data().rows.length} captured rows</p>
      <p class="report-note">Snapshot only. Filtering and grouping do not change CRM records or rerun the query.</p>
    </>}</Show>
  </main>;
}
