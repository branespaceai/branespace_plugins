import { createMemo, createSignal, For, onCleanup, Show } from "solid-js";
import { Button, Icon, PieChart, Select, Tabs, TextField } from "@brane-uikit";
import type { ContextBridge } from "../contextual/bridge";
import {
  display, displayValue, filterRows, groupCounts, hasPartialResults, initialGroup, label, readQueryResult,
  recordLabels, recordNameField, tableColumns, visibleColumns, type QueryResult,
} from "./model";

export function QueryResultApp(props: { bridge: ContextBridge }) {
  const [result, setResult] = createSignal<QueryResult>();
  const [group, setGroup] = createSignal(""), [search, setSearch] = createSignal("");
  const [category, setCategory] = createSignal<{ id: string; label: string }>();
  const [sort, setSort] = createSignal("");
  const [descending, setDescending] = createSignal(false), [error, setError] = createSignal("");
  const [tab, setTab] = createSignal("chart");
  let alive = true, loading = false;

  const columns = createMemo(() => tableColumns(visibleColumns(result()?.columns ?? [])));
  const rows = createMemo(() => filterRows(result()?.rows ?? [], search(), group(), category()?.id, sort(), descending()));
  const groups = createMemo(() => groupCounts(filterRows(result()?.rows ?? [], search(), group(), undefined, sort(), false), group()));
  const chart = createMemo(() => groupCounts(rows(), group()).map((entry, index) => ({
    ...entry, tone: (index % 4 + 1) as 1 | 2 | 3 | 4,
  })));
  const names = createMemo(() => recordLabels(result()?.record_type_id ?? ""));
  const plural = () => names().plural.toLowerCase();
  const unit = (count: number) => count === 1 ? names().singular : plural();
  const chartTitle = () => group() ? `${names().plural} by ${label(group()).replaceAll(" · ", " ").toLowerCase()}` : names().plural;
  const filtered = () => Boolean(search().trim()) || category() !== undefined;
  function emptyMessage() {
    const data = result();
    if (!data) return "";
    if (data.rows.length) return columns().length ? `No ${plural()} match these filters.` :
      "This result has no captured fields to display.";
    if (data.matched_in_window) return `This page contains no ${plural()}. ${data.matched_in_window} matched in this scan.`;
    if (data.scanned) return `No matches among the ${data.scanned} ${unit(data.scanned)} checked. The query included a filter.`;
    return `No ${plural()} in this result.`;
  }

  function searchRecords(value: string) {
    setSearch(value);
    if (value.trim()) setTab("table");
  }

  function sortBy(field: string) {
    if (sort() === field) setDescending(!descending());
    else { setSort(field); setDescending(false); }
  }

  async function load() {
    if (loading || !props.bridge.ready()) return;
    loading = true; setError("");
    try {
      const response = await props.bridge.request("context.read", { include_record_labels: true })
        .catch((error: unknown) => {
          if (error instanceof Error && error.message === "The view request is invalid.") return props.bridge.request("context.read");
          throw error;
        });
      if (!alive) return;
      const data = readQueryResult(response.result);
      setResult(data);
      setGroup(initialGroup(data, columns())); setSort(columns()[0] ?? ""); setCategory(undefined);
    } catch {
      if (alive) { setResult(undefined); setError("This CRM query snapshot could not be read. Reopen its card to check access."); }
    } finally { loading = false; }
  }
  const unsubscribe = props.bridge.subscribe(() => {
    if (props.bridge.ready()) void load();
    else { setResult(undefined); setError("The interface was closed. Reopen the card to continue."); }
  });
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load();

  return <main class="report-app query-result-app" aria-label="Captured CRM query result">
    <Show when={error()}><p role="alert">{error()}</p></Show>
    <Show when={result()} fallback={!error() ? <p role="status">Loading query snapshot…</p> : null}>{data => <>
      <header class="query-result-heading">
        <h1>{tab() === "chart" ? chartTitle() : names().plural}</h1>
        <Show when={hasPartialResults(data())}><span class="br-caption">Partial results</span></Show>
      </header>
      <Tabs class="br-tabs report-tabs" value={tab()} onChange={setTab}>
        <Tabs.List class="br-tab-list" aria-label="Query result display">
          <Tabs.Trigger class="br-tab" value="chart">Chart</Tabs.Trigger>
          <Tabs.Trigger class="br-tab" value="table">Table</Tabs.Trigger>
          <Tabs.Indicator class="br-tab-indicator" />
        </Tabs.List>
        <Show when={data().rows.length > 0 && columns().length > 0}>
          <div class="query-result-search">
            <TextField class="br-field" value={search()} onChange={searchRecords}>
              <TextField.Label class="br-label">Search {plural()}</TextField.Label>
              <TextField.Input class="br-input" type="search" maxLength={256}
                placeholder={columns().length === 1 ? label(columns()[0]) : "Name or another field"} />
            </TextField>
            <Show when={filtered()}>
              <div class="query-result-filter-status">
                <span role="status" class="br-caption">
                  Showing {rows().length} of {data().rows.length} captured {unit(data().rows.length)}.
                  <Show when={category()}>{item => <> {label(group())} · {item().label}</>}</Show>
                </span>
                <Button variant="quiet" size="small" onClick={() => { setSearch(""); setCategory(undefined); }}>
                  Clear filters
                </Button>
              </div>
            </Show>
          </div>
        </Show>
        <Tabs.Content class="br-tab-panel report-overview" value="chart">
          <Show when={rows().length > 0 && group()} fallback={<p class="report-empty">{emptyMessage()}</p>}>
            <PieChart label={chartTitle()} data={chart()} variant="donut" totalLabel={unit(rows().length)} />
            <Show when={groups().length > 1}>
              <div class="query-result-categories" aria-label="Filter chart categories">
                <For each={groups()}>{item =>
                  <Button variant="quiet" size="small" aria-pressed={category()?.id === item.id}
                    onClick={() => setCategory(category()?.id === item.id ? undefined : item)}>
                    {item.label} · {item.value}
                  </Button>}
                </For>
              </div>
            </Show>
            <Show when={columns().length > 1}>
              <Select class="br-field" options={columns()} value={group()}
                onChange={value => { if (value) { setGroup(value); setCategory(undefined); } }}
                disallowEmptySelection placement="bottom-start" sameWidth
                itemComponent={item => <Select.Item item={item.item} class="br-menu-item">
                  <Select.ItemLabel>{label(item.item.rawValue)}</Select.ItemLabel>
                  <Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator>
                </Select.Item>}>
                <Select.Label class="br-label">Group chart by</Select.Label>
                <Select.Trigger class="br-select">
                  <Select.Value<string>>{state => label(state.selectedOption() ?? "")}</Select.Value>
                  <Select.Icon><Icon name="chevron" /></Select.Icon>
                </Select.Trigger>
                <Select.Portal><Select.Content class="br-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
              </Select>
            </Show>
          </Show>
        </Tabs.Content>
        <Tabs.Content class="br-tab-panel report-table-panel" value="table">
          <Show when={columns().length} fallback={<p class="report-empty">{emptyMessage()}</p>}>
            <div class="report-table-scroll" tabIndex={0} role="region" aria-label={`Captured ${plural()}`}>
              <table class="report-table" aria-label={`Captured ${plural()}`}>
                <caption><Show when={columns().length === 1} fallback={<>{rows().length} {unit(rows().length)}</>}>
                  This query selected only {label(columns()[0]).toLowerCase()}.
                </Show></caption>
                <thead><tr><For each={columns()}>{field =>
                  <th scope="col" aria-sort={sort() === field ? descending() ? "descending" : "ascending" : "none"}>
                    <Button class="report-sort" variant="quiet" size="small" onClick={() => sortBy(field)}>
                      {label(field)}
                      <Show when={sort() === field}><Icon name="chevron" class="report-sort-direction" data-descending={descending()} /></Show>
                    </Button>
                  </th>}
                </For></tr></thead>
                <tbody><For each={rows()} fallback={<tr><td colSpan={columns().length}>{emptyMessage()}</td></tr>}>
                  {row => <tr><For each={columns()}>{field => <td>{field === recordNameField(data().record_type_id) && row.values[field] == null
                    ? "Name unavailable" : display(displayValue(row, field))}</td>}</For></tr>}
                </For></tbody>
              </table>
            </div>
          </Show>
        </Tabs.Content>
      </Tabs>
      <footer class="query-result-footnotes br-caption">
        <Show when={data().rows.length > 0 && data().rows.length < data().matched_in_window}>
          <p>This snapshot includes {data().rows.length} of {data().matched_in_window} {data().matched_in_window === 1 ? "match" : "matches"} in this scan.</p>
        </Show>
        <Show when={!data().scan_complete || (data().has_more && data().rows.length === data().matched_in_window)}>
          <p>More records may match this query.</p>
        </Show>
        <Show when={data().omitted_columns.length > 0}>
          <p>{data().omitted_columns.length} {data().omitted_columns.length === 1 ? "field omitted" : "fields omitted"} from this view.</p>
        </Show>
      </footer>
    </>}</Show>
  </main>;
}
