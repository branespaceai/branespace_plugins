import { createMemo, createSignal, For, onCleanup, Show } from "solid-js";
import { Button, Icon, PieChart, Select, Tabs, TextField } from "@brane-uikit";
import type { ContextBridge } from "../contextual/bridge";
import { caption, readReport, stageData, stages, visibleRows, type Report, type SortKey } from "./model";
const columns: { key: SortKey; label: string }[] = [
  { key: "full_name", label: "Full name" }, { key: "lifecycle_stage", label: "Stage" }, { key: "job_title", label: "Job title" },
];
export function QueryReportApp(props: { bridge: ContextBridge }) {
  const [report, setReport] = createSignal<Report>();
  const [stage, setStage] = createSignal("all_stages"), [search, setSearch] = createSignal("");
  const [sort, setSort] = createSignal<SortKey>("full_name"), [descending, setDescending] = createSignal(false);
  const [busy, setBusy] = createSignal(false), [connected, setConnected] = createSignal(props.bridge.ready());
  const [status, setStatus] = createSignal("Connecting to Branespace…"), [error, setError] = createSignal(false);
  let alive = true, loading = false;
  const rows = createMemo(() => visibleRows(report()?.document.rows ?? [], stage(), search(), sort(), descending()));
  const chart = createMemo(() => stageData(rows()));
  async function load() {
    if (loading || !props.bridge.ready()) return;
    loading = true; setBusy(true); setError(false); setStatus("Loading saved report…");
    try {
      const response = await props.bridge.request("context.read");
      if (!alive) return;
      if (response.outcome !== "completed") throw new Error("The saved report is unavailable.");
      setReport(readReport(response.result)); setStatus("Showing a saved snapshot. Filters apply only to these contacts.");
    } catch (failure) {
      if (alive) { setReport(undefined); setError(true); setStatus(failure instanceof Error ? failure.message : "Unable to read the saved report."); }
    } finally { loading = false; if (alive) setBusy(false); }
  }
  const unsubscribe = props.bridge.subscribe(() => {
    setConnected(props.bridge.ready());
    if (props.bridge.ready()) void load();
    else { setBusy(false); setError(true); setStatus("The host bridge closed. The displayed snapshot is unchanged."); }
  });
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load();
  const changeSort = (key: SortKey) => { if (sort() === key) setDescending(!descending()); else { setSort(key); setDescending(false); } };
  return <main class="report-app" aria-label="CRM contacts report" aria-busy={busy()}>
    <header class="report-heading"><p class="report-eyebrow">Simple CRM · Saved contacts report</p>
      <h1>{report()?.document.title ?? "Contacts report"}</h1>
      <Show when={report()}>{item => <><p class="report-description">{item().document.query_description}</p>
        <dl class="report-provenance"><div><dt>Snapshot saved</dt><dd><time dateTime={item().createdAt}>{new Date(item().createdAt).toLocaleString()}</time></dd></div></dl></>}</Show>
    </header>
    <Show when={report()}>{item => <>
      <p class="report-coverage" data-partial={!item().document.complete}>
        {item().document.complete ? "Complete query snapshot at the recorded source revision." : "Partial query snapshot. It does not represent every matching CRM contact."}
        {" "}{item().document.scanned} scanned; {item().document.matched_in_window} matched in that scan; {item().document.returned_count} selected (limit {item().document.limit}).
        {item().document.has_more ? " Further results were not included." : " No further results at this source revision."}
      </p>
      <section class="report-filters" aria-label="Filter saved contacts">
        <Select class="br-field" options={["all_stages", ...stages]} value={stage()} onChange={value => { if (value) setStage(value); }}
          disallowEmptySelection placement="bottom-start" sameWidth
          itemComponent={item => <Select.Item item={item.item} class="br-menu-item"><Select.ItemLabel>{caption(item.item.rawValue)}</Select.ItemLabel>
            <Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator></Select.Item>}>
          <Select.Label class="br-label">Lifecycle stage</Select.Label><Select.Trigger class="br-select">
            <Select.Value<string>>{state => caption(state.selectedOption() ?? "")}</Select.Value><Select.Icon><Icon name="chevron" /></Select.Icon></Select.Trigger>
          <Select.Portal><Select.Content class="br-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
        </Select>
        <TextField class="br-field" name="search" value={search()} onChange={setSearch}>
          <TextField.Label class="br-label">Search saved contacts</TextField.Label><TextField.Input class="br-input" type="text" maxLength={160} />
        </TextField>
        <Button variant="quiet" size="small" disabled={stage() === "all_stages" && !search()} onClick={() => { setStage("all_stages"); setSearch(""); }}>Clear filters</Button>
      </section>
      <p class="report-count" role="status">{rows().length} visible of {item().document.returned_count} selected contacts</p>
      <Tabs class="br-tabs report-tabs" defaultValue="overview">
        <Tabs.List class="br-tab-list" aria-label="Report display"><Tabs.Trigger class="br-tab" value="overview">Stage overview</Tabs.Trigger>
          <Tabs.Trigger class="br-tab" value="table">Contact table</Tabs.Trigger><Tabs.Indicator class="br-tab-indicator" /></Tabs.List>
        <Tabs.Content class="br-tab-panel report-overview" value="overview"><Show when={rows().length} fallback={<p class="report-empty" role="status">{item().document.returned_count ? "No saved contacts match these filters." : "No contacts were included in this saved snapshot."}</p>}>
          <PieChart label="Lifecycle stages of visible saved contacts" data={chart()} variant="donut" totalLabel="contacts" /></Show>
          <p class="report-note">Stage totals reflect the current filters. Open Contact table to inspect or sort the saved rows.</p></Tabs.Content>
        <Tabs.Content class="br-tab-panel report-table-panel" value="table">
          <div class="report-table-scroll" role="region" aria-label="Saved contact rows" tabIndex={0}><table class="report-table">
            <caption>{rows().length} visible contacts from this saved snapshot.</caption>
            <thead><tr><For each={columns}>{column => <th scope="col" aria-sort={sort() === column.key ? descending() ? "descending" : "ascending" : "none"}>
              <Button variant="quiet" size="small" class="report-sort" onClick={() => changeSort(column.key)} aria-label={`Sort by ${column.label.toLowerCase()}`}>
                {column.label}<Show when={sort() === column.key}><Icon name="chevron" class="report-sort-direction" data-descending={descending()} /></Show>
              </Button></th>}</For></tr></thead>
            <tbody><For each={rows()} fallback={<tr><td colSpan={columns.length}>No saved contacts match these filters.</td></tr>}>{row => <tr>
              <td>{row.full_name}</td><td>{caption(row.lifecycle_stage)}</td><td>{row.job_title || "—"}</td>
            </tr>}</For></tbody></table></div>
        </Tabs.Content>
      </Tabs>
    </>}</Show>
    <footer class="report-footer"><p class="report-status" role={error() ? "alert" : "status"} data-error={error()}>{status()}</p>
      <Show when={error() && connected()}><Button size="small" disabled={busy()} onClick={() => void load()}>Reload saved report</Button></Show></footer>
  </main>;
}
