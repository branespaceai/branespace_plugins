import { Button, Icon, Pagination, Tabs, TextField, Tooltip, type IconName } from "@brane-uikit";
import { createMemo, createSignal, For, onCleanup, onMount, Show } from "solid-js";
import type { PresentationMethod, WorkspaceBridge } from "./bridge";
import { recordTypes, subtitle, title } from "./config";
import type { RecordSummary } from "./validation";

function IconAction(props: {
  label: string;
  icon: IconName;
  disabled: boolean;
  tone?: "primary" | "danger";
  onClick: () => void;
}) {
  return <Tooltip openDelay={350} placement="top">
    <Tooltip.Trigger type="button" class="br-button br-icon-button workspace-icon-action"
      data-variant={props.tone === "primary" ? "primary" : "quiet"}
      data-tone={props.tone} data-size="small" aria-label={props.label}
      disabled={props.disabled} onClick={props.onClick}>
      <Icon name={props.icon} />
    </Tooltip.Trigger>
    <Tooltip.Portal><Tooltip.Content class="br-tooltip">{props.label}</Tooltip.Content></Tooltip.Portal>
  </Tooltip>;
}

function displayTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(parsed);
}

export function WorkspaceApp(props: { bridge: WorkspaceBridge }) {
  const [recordTypeId, setRecordTypeId] = createSignal(recordTypes[0].id);
  const currentType = createMemo(() => recordTypes.find((type) => type.id === recordTypeId())!);
  const [records, setRecords] = createSignal<RecordSummary[]>([]);
  const [search, setSearch] = createSignal("");
  const [ready, setReady] = createSignal(props.bridge.isReady());
  const [closed, setClosed] = createSignal(false);
  const [loading, setLoading] = createSignal(false);
  const [presenting, setPresenting] = createSignal(false);
  const [loaded, setLoaded] = createSignal(false);
  const [failed, setFailed] = createSignal(false);
  const [status, setStatus] = createSignal("Connecting to Branespace…");
  const [statusIsError, setStatusIsError] = createSignal(false);
  const [currentCursor, setCurrentCursor] = createSignal<string | null>(null);
  const [nextCursor, setNextCursor] = createSignal<string | null>(null);
  const [history, setHistory] = createSignal<(string | null)[]>([]);
  const disabled = () => !ready() || loading() || presenting();
  let loadGeneration = 0;
  let disposed = false;
  let grid: HTMLDivElement | undefined;
  let searchInput: HTMLInputElement | undefined;
  let refreshButton: HTMLButtonElement | undefined;

  const filtered = createMemo(() => {
    const term = search().trim().toLocaleLowerCase();
    return !term ? records() : records().filter((record) =>
      `${record.label}\n${record.summary}`.toLocaleLowerCase().includes(term));
  });
  const countLabel = createMemo(() => {
    if (closed()) return "The view connection closed.";
    if (!ready()) return "Connecting to Branespace…";
    if (loading()) return `Loading ${currentType().plural.toLowerCase()}…`;
    if (failed()) return loaded() ? "Refresh failed. Previously loaded records are shown." : "Records are unavailable.";
    if (!loaded()) return "";
    if (!records().length) return currentType().empty;
    return filtered().length === records().length ? `${records().length} on this page`
      : `${filtered().length} of ${records().length} on this page`;
  });

  function updateStatus(message: string, error = false) {
    setStatus(message);
    setStatusIsError(error);
  }

  function restoreFocus(element: Element | null | undefined) {
    if (!element || element === document.body || disposed) return;
    queueMicrotask(() => {
      if (disposed || !ready()) return;
      const target = element instanceof HTMLElement && element.isConnected
        && !("disabled" in element && element.disabled) ? element : grid;
      target?.focus();
    });
  }

  async function loadRecords(cursor: string | null, nextHistory: (string | null)[], focus = document.activeElement) {
    const type = currentType();
    const generation = ++loadGeneration;
    setLoading(true);
    setFailed(false);
    try {
      const result = await props.bridge.query(type.id, cursor);
      if (disposed || generation !== loadGeneration || type !== currentType()) return;
      setRecords(result.records);
      setCurrentCursor(cursor);
      setNextCursor(result.next_cursor || null);
      // A failed page request must leave both the visible page and its cursor history intact.
      setHistory(nextHistory);
      setLoaded(true);
      updateStatus(`Loaded ${result.records.length} ${type.plural.toLowerCase()}.`);
    } catch (error) {
      if (disposed || generation !== loadGeneration || type !== currentType()) return;
      setFailed(true);
      if (ready()) updateStatus(error instanceof Error ? error.message : "Records could not be loaded.", true);
    } finally {
      if (!disposed && generation === loadGeneration && type === currentType()) {
        setLoading(false);
        restoreFocus(focus);
      }
    }
  }

  function switchType(value: string) {
    if (disabled() || value === recordTypeId() || !recordTypes.some((type) => type.id === value)) return;
    setRecordTypeId(value);
    setRecords([]);
    setSearch("");
    setLoaded(false);
    setCurrentCursor(null);
    setNextCursor(null);
    setHistory([]);
    void loadRecords(null, []);
  }

  function pageChanged(page: number) {
    if (disabled()) return;
    const oldHistory = history();
    const currentPage = oldHistory.length + 1;
    if (page === currentPage - 1 && oldHistory.length) {
      void loadRecords(oldHistory[oldHistory.length - 1], oldHistory.slice(0, -1));
    } else if (page === currentPage + 1 && nextCursor()) {
      void loadRecords(nextCursor(), [...oldHistory, currentCursor()]);
    }
  }

  async function present(method: PresentationMethod, recordId?: string) {
    if (disabled()) return;
    const type = currentType();
    const invokingControl = document.activeElement;
    let confirmed = false;
    setPresenting(true);
    updateStatus(method === "domain_records.present_create" ? `Opening new ${type.singular} form…`
      : method === "domain_records.present_update" ? `Opening ${type.singular} editor…`
        : "Opening delete confirmation…");
    try {
      const result = await props.bridge.present(method, type.id, recordId);
      if (disposed || type !== currentType()) return;
      if (result.outcome === "completed") {
        confirmed = true;
        setPresenting(false);
        // Mutation may invalidate a cursor. Restart at the first page after the host confirms completion.
        await loadRecords(null, [], refreshButton);
        return;
      }
      const messages = {
        cancelled: "Operation cancelled.",
        conflict: "The record changed. Refresh before trying again.",
        unavailable: "This operation is currently unavailable.",
        outcome_unknown: "The operation outcome is unknown. Check its exact state in Branespace before deciding what to do.",
      };
      updateStatus(messages[result.outcome], result.outcome !== "cancelled");
    } catch (error) {
      if (!disposed && ready()) updateStatus(error instanceof Error ? error.message : "The operation is unavailable.", true);
    } finally {
      if (!disposed) { setPresenting(false); if (!confirmed) restoreFocus(invokingControl); }
    }
  }

  const removeReady = props.bridge.onReady(() => {
    setReady(true);
    void loadRecords(null, []);
  });
  const removeClosed = props.bridge.onClosed((message) => {
    setReady(false);
    setClosed(true);
    updateStatus(presenting()
      ? `${message} The operation may have completed; check its state in Branespace before trying again.`
      : message, true);
  });
  onMount(() => { if (ready()) void loadRecords(null, []); });
  onCleanup(() => { disposed = true; loadGeneration++; removeReady(); removeClosed(); });

  return <main class="workspace-app" aria-label={`${title} workspace`}>
    <header class="workspace-header">
      <div class="workspace-title"><h1>{title}</h1><p class="br-caption">{subtitle}</p></div>
      <div class="workspace-toolbar-actions">
        <Button variant="primary" size="small" disabled={disabled()}
          onClick={() => void present("domain_records.present_create")}>
          <Icon name="plus" />Create {currentType().singular}
        </Button>
        <Tooltip openDelay={350}>
          <Tooltip.Trigger as={Button} ref={refreshButton} variant="quiet" size="small"
            class="br-icon-button" aria-label="Refresh records" disabled={disabled()}
            onClick={() => void loadRecords(currentCursor(), history())}>
            <Icon name="reset" />
          </Tooltip.Trigger>
          <Tooltip.Portal><Tooltip.Content class="br-tooltip">Refresh records</Tooltip.Content></Tooltip.Portal>
        </Tooltip>
      </div>
    </header>

    <Tabs class="br-tabs workspace-tabs" value={recordTypeId()} onChange={switchType}>
      <Tabs.List class="br-tab-list" aria-label={`${title} record types`}>
        <For each={recordTypes}>{(type) => <Tabs.Trigger class="br-tab" value={type.id}
          disabled={disabled()}>{type.plural}</Tabs.Trigger>}</For>
        <Tabs.Indicator class="br-tab-indicator" />
      </Tabs.List>
      <Tabs.Content class="br-tab-panel workspace-content" value={recordTypeId()}>
        <div class="workspace-grid-toolbar">
          <TextField class="br-field workspace-search" value={search()} onChange={setSearch} disabled={disabled()}>
            <TextField.Label class="br-label">Search this page</TextField.Label>
            <div class="workspace-search-control">
              <TextField.Input ref={searchInput} class="br-input" type="search" autocomplete="off"
                placeholder={`Search loaded ${currentType().plural.toLowerCase()}`} />
              <IconAction label="Clear record search" icon="close" disabled={disabled() || !search()}
                onClick={() => { setSearch(""); searchInput?.focus(); }} />
            </div>
          </TextField>
          <p class="br-caption workspace-count" role="status">{countLabel()}</p>
        </div>
        <div ref={grid} class="workspace-grid-scroll" tabindex="0" role="region"
          aria-label={`${currentType().plural} records`} aria-busy={loading()}>
          <table class="workspace-table">
            <caption class="br-sr-only">{currentType().plural} records</caption>
            <thead><tr><th scope="col">{currentType().labelColumn}</th>
              <th scope="col">{currentType().summaryColumn}</th><th scope="col">Updated</th>
              <th scope="col" class="workspace-revision">Revision</th>
              <th scope="col" class="workspace-actions-heading">Actions</th></tr></thead>
            <tbody><For each={filtered()} fallback={<tr><td colspan="5" class="workspace-empty">
              <Show when={!loading()} fallback="Loading records…">
                {failed() ? "Records could not be loaded. Refresh to try again."
                  : records().length ? "No loaded records match this search."
                    : loaded() ? currentType().empty : "Connecting to Branespace…"}
              </Show>
            </td></tr>}>
              {(record) => <tr><th scope="row" class="workspace-record-label">{record.label}</th>
                <td class="workspace-record-summary">{record.summary ? record.summary.replaceAll("\n", " · ") : "Not set"}</td>
                <td class="workspace-time"><time datetime={record.changed_at}>{displayTimestamp(record.changed_at)}</time></td>
                <td class="workspace-revision">{record.revision}</td>
                <td><div class="workspace-row-actions">
                  <IconAction icon="edit" label={`Edit ${record.label.slice(0, 160)}`} tone="primary"
                    disabled={disabled()} onClick={() => void present("domain_records.present_update", record.record_id)} />
                  <IconAction icon="trash" label={`Delete ${record.label.slice(0, 160)}`} tone="danger"
                    disabled={disabled()} onClick={() => void present("domain_records.present_delete", record.record_id)} />
                </div></td></tr>}
            </For></tbody>
          </table>
        </div>
        <footer class="workspace-footer">
          <p classList={{ "br-caption": true, "br-error": statusIsError() }} role="status" aria-live="polite">{status()}</p>
          <Pagination class="br-pagination workspace-pagination" page={history().length + 1}
            count={history().length + 1 + (nextCursor() ? 1 : 0)} onPageChange={pageChanged}
            disabled={disabled()} itemComponent={() => null} ellipsisComponent={() => null}
            aria-label="Record pages">
            <Pagination.Previous class="br-icon-button" aria-label="Previous page"><Icon name="left" /></Pagination.Previous>
            <li class="br-caption workspace-page-label">Page {history().length + 1}</li>
            <Pagination.Next class="br-icon-button" aria-label="Next page"><Icon name="right" /></Pagination.Next>
          </Pagination>
        </footer>
      </Tabs.Content>
    </Tabs>
  </main>;
}
