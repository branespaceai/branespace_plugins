import { createMemo, createSignal, For, onCleanup, Show } from "solid-js";
import { Button, Icon, Tabs } from "@brane-uikit";
import type { ContextBridge } from "../contextual/bridge";
import { ChoiceField, InputField } from "../contextual/fields";
import { display, fields, label, readQueryResult, recordLabels, type QueryResult } from "./model";

export function QueryResultApp(props: { bridge: ContextBridge }) {
  const [data, setData] = createSignal<QueryResult>();
  const [error, setError] = createSignal(false);
  let alive = true;
  async function load() {
    if (!props.bridge.ready()) { setData(undefined); setError(true); return; }
    try {
      const response = await props.bridge.request("context.read", { include_record_labels: true });
      if (alive && props.bridge.ready()) setData(readQueryResult(response.result));
    } catch { if (alive) setError(true); }
  }
  const unsubscribe = props.bridge.subscribe(load);
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load();
  return <main aria-label="ERP query result">
    <Show when={!error()} fallback={<p role="alert">This ERP snapshot is unavailable. Reopen the card to check access.</p>}>
      <Show when={data()} keyed fallback={<p role="status">Loading results…</p>}>
        {snapshot => <Results data={snapshot} />}
      </Show>
    </Show>
  </main>;
}

const fold = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
function Results({ data }: { data: QueryResult }) {
  const columns = fields(data), type = recordLabels(data.record_type_id);
  const title = type.plural, plural = title.toLowerCase();
  const partial = !data.scan_complete || data.has_more || data.truncated || data.rows.length < data.matched_in_window;
  const [tab, setTab] = createSignal("chart");
  const [search, setSearch] = createSignal("");
  const [group, setGroup] = createSignal(["category", "status", "item_kind", "role", "country", "method"]
    .find(key => columns.includes(key) && data.rows.some(row => row.values[key])) ?? columns[0]);
  const [selected, setSelected] = createSignal<{ key: string; caption: string }>();
  const [sort, setSort] = createSignal(columns[0]), [reverse, setReverse] = createSignal(false);
  const matches = createMemo(() => {
    const query = fold(search().trim());
    return data.rows.filter(row => !query || columns.some(field => fold(display(row.values[field])).includes(query)));
  });
  const groups = createMemo(() => {
    const counts = new Map<string, { key: string; caption: string; count: number }>();
    for (const row of matches()) {
      const value = row.values[group()], key = JSON.stringify(value);
      const item = counts.get(key) ?? { key, caption: display(value), count: 0 };
      item.count++;
      counts.set(key, item);
    }
    return [...counts.values()].sort((a, b) => b.count - a.count || a.caption.localeCompare(b.caption));
  });
  const rows = createMemo(() => matches().filter(row => !selected() || JSON.stringify(row.values[group()]) === selected()?.key)
    .sort((a, b) => {
      const x = a.values[sort()], y = b.values[sort()];
      const order = typeof x === "number" && typeof y === "number" ? x - y : display(x).localeCompare(display(y), undefined, { numeric: true });
      return reverse() ? -order : order;
    }));
  function empty() {
    if (data.rows.length) return "No displayable fields in these rows.";
    if (data.matched_in_window) return `This page contains no rows. ${data.matched_in_window} matched in this scan.`;
    if (data.scanned) return `No matches among the ${data.scanned} records checked. The query included a filter.`;
    return `No ${plural} in this result.`;
  }
  return <>
    <header>
      <h1>{title} <span>{data.rows.length}</span></h1>
      <Show when={partial}><span class="br-caption">Partial results · {data.rows.length} of {data.matched_in_window} matches in this scan</span></Show>
    </header>
    <Show when={data.rows.length && columns.length} fallback={<p class="empty">{empty()}</p>}>
      <Tabs value={tab()} onChange={value => { setTab(value); if (value === "chart") setSelected(undefined); }}>
        <Tabs.List class="br-tab-list" aria-label="Query result display">
          <Tabs.Trigger class="br-tab" value="chart">Chart</Tabs.Trigger>
          <Tabs.Trigger class="br-tab" value="table">Table</Tabs.Trigger>
          <Tabs.Indicator class="br-tab-indicator" />
        </Tabs.List>
        <div class="controls">
          <InputField name="search" label={`Search ${plural}`} value={search()} disabled={false} maxLength={256}
            change={v => { setSearch(v); if (v.trim()) setTab("table"); }} />
          <Show when={tab() === "chart" && columns.length > 1}>
            <ChoiceField label="Group by" value={group()} options={columns} disabled={false} change={setGroup} />
          </Show>
        </div>
        <Show when={selected() || search().trim()}>
          <div class="filter">
            <span role="status">{selected() && `${selected()?.caption} · `}{rows().length} of {data.rows.length} shown</span>
            <Button size="small" variant="quiet" onClick={() => {setSelected(undefined); setSearch("");}}>Clear filters</Button>
          </div>
        </Show>
        <Tabs.Content value="chart" class="br-tab-panel">
          <div class="bars" aria-label={`${title} by ${label(group())}`}>
            <For each={groups()} fallback={<p class="empty">No results match this search.</p>}>{item =>
              <Button variant="quiet" class="bar" onClick={() => { setSelected(item); setTab("table"); }}>
                <span>{item.caption}</span>
                <span class="track" aria-hidden="true"><span style={{ width: (item.count / matches().length * 100) + "%" }} /></span>
                <strong>{item.count}</strong>
                <Icon name="chevron" class="open-rows" />
              </Button>}
            </For>
          </div>
        </Tabs.Content>
        <Tabs.Content value="table" class="br-tab-panel">
          <div class="grid" role="region" aria-label={title} tabIndex={0}>
            <table aria-label={title}>
              <thead><tr><For each={columns}>{key =>
                <th scope="col" aria-sort={sort() === key ? reverse() ? "descending" : "ascending" : "none"}>
                  <Button size="small" variant="quiet" onClick={() => { setReverse(key === sort() && !reverse()); setSort(key); }}>
                    {label(key)}{sort() === key && (reverse() ? " ↓" : " ↑")}
                  </Button>
                </th>}</For></tr></thead>
              <tbody><For each={rows()} fallback={<tr><td colSpan={columns.length}>No records match these filters.</td></tr>}>
                {row => <tr><For each={columns}>{key => <td>{display(row.values[key])}</td>}</For></tr>}
              </For></tbody>
            </table>
          </div>
        </Tabs.Content>
      </Tabs>
    </Show>
    <footer class="br-caption">
      <Show when={!data.scan_complete || data.has_more}>More records may match this query. </Show>
      <Show when={data.omitted_columns.length}>Some fields were omitted from this view.</Show>
    </footer>
  </>;
}
