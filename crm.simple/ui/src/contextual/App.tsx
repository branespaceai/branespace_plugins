import { createMemo, createSignal, onCleanup, Show } from "solid-js";
import { Button, Slider } from "@brane-uikit";
import type { ContextBridge } from "./bridge";
import { ChoiceField, InputField, NumericField } from "./fields";
import { clone, controls, integer, money, proposal, readRecord, stages, statuses, type Config, type ContextRecord } from "./model";
export function ContextualApp(props: { bridge: ContextBridge; config: Config }) {
  const [record, setRecord] = createSignal<ContextRecord>();
  const [fields, setFields] = createSignal<Record<string, string>>({});
  const [busy, setBusy] = createSignal(true), [conflict, setConflict] = createSignal(false), [uncertain, setUncertain] = createSignal(false);
  const [connected, setConnected] = createSignal(props.bridge.ready());
  const [status, setStatus] = createSignal("Connecting to Branespace…");
  const [error, setError] = createSignal(false);
  let alive = true, loading = false;
  const message = (text: string, failure = false) => { setStatus(text); setError(failure); };
  const draft = createMemo(() => proposal(record()?.document, fields(), props.config.kind));
  const edited = createMemo(() => !!record() && JSON.stringify(fields()) !== JSON.stringify(controls(record()!.document, props.config.kind)));
  const changed = createMemo(() => !!draft() && JSON.stringify(draft()) !== JSON.stringify(record()?.document));
  const disabled = () => busy() || uncertain() || !record() || !connected();
  const update = (name: string, value: string) => {
    if (disabled()) return;
    setFields(previous => ({ ...previous, [name]: value }));
    if (!conflict()) message(!draft() ? "Enter valid values before saving." : changed() ? "Unsaved changes. Review before saving." : "No unsaved record changes.", !draft());
  };
  async function load(explicit: boolean) {
    if (!props.bridge.ready() || loading || (busy() && record())) return;
    loading = true; setBusy(true); message("Loading current record…");
    try {
      const response = await props.bridge.request("context.read");
      if (!alive) return;
      const next = readRecord(response.result, props.config);
      setRecord(next); setFields(controls(next.document, props.config.kind));
      if (explicit) setConflict(false);
      message(uncertain() ? "The previous save outcome is unknown. Saving stays blocked; reconcile it in Branespace." : "Explore this record, then review your changes before saving.", uncertain());
    } catch (failure) { if (alive) message(failure instanceof Error ? failure.message : "Unable to read the record.", true); }
    finally { loading = false; if (alive) setBusy(false); }
  }
  async function save() {
    if (disabled() || conflict() || !draft() || !changed()) return;
    const document = clone(draft()!); const revision = record()!.record.revision;
    setBusy(true); message("Review the proposed changes in Branespace…");
    try {
      const response = await props.bridge.request("domain_records.propose_update", { expected_revision: revision, document });
      if (!alive) return;
      if (response.outcome === "completed") { setBusy(false); await load(false); return; }
      if (response.outcome === "conflict") { setConflict(true); message("This record changed elsewhere. Your draft is preserved. Discard it and reload the latest revision before saving.", true); }
      else if (response.outcome === "outcome_unknown") { setUncertain(true); message("The save may have been applied. Do not repeat it. Reconcile the operation in Branespace before further changes.", true); }
      else if (response.outcome === "cancelled") message("Save cancelled. Your draft is preserved.");
      else message("Saving is unavailable. Your draft is preserved.", true);
    } catch {
      if (alive) { setUncertain(true); message("The save response is unavailable. Your draft is preserved. Do not repeat this save until Branespace reconciles the outcome.", true); }
    } finally { if (alive) setBusy(false); }
  }
  const unsubscribe = props.bridge.subscribe(() => {
    setConnected(props.bridge.ready());
    if (props.bridge.ready()) void load(false);
    else { setBusy(false); message("The host bridge closed. Your draft is preserved.", true); }
  });
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load(false);
  const probability = () => integer(fields().probability ?? "", 100);
  const weighted = () => draft() ? money(Number((BigInt(Number(draft()!.amount_cents)) * BigInt(Number(draft()!.probability_percent)) + 50n) / 100n)) : "—";
  const quantity = () => integer(fields().quantity ?? "", 1e9);
  const reorder = () => integer(fields().reorder ?? "", 1e9);
  const target = () => integer(fields().target ?? "", 1e9);
  return <main class="context-app" aria-label={props.config.label}>
    <header class="context-heading"><p class="context-eyebrow">{props.config.title}</p><h1>{record()?.record.label ?? "Loading…"}</h1>
      <p class="context-muted">{record() ? `Revision ${record()!.record.revision}` : "Connecting to Branespace"}</p></header>
    <form class="context-editor" onSubmit={event => event.preventDefault()} onKeyDown={event => {
      // The opaque iframe deliberately lacks allow-forms. Invoke the bridge directly.
      if (event.key === "Enter" && !event.isComposing && event.target instanceof HTMLInputElement && event.target.type !== "range") {
        event.preventDefault(); void save();
      }
    }} noValidate>
      <Show when={props.config.kind === "crm"} fallback={<>
        <dl class="context-metrics" aria-label="Stock planning estimate"><div><dt>Above reorder point</dt><dd>{quantity() !== undefined && reorder() !== undefined ? `${(quantity()! - reorder()!).toLocaleString()} units` : "—"}</dd></div>
          <div><dt>Planned replenishment</dt><dd>{quantity() !== undefined && target() !== undefined ? `${Math.max(0, target()! - quantity()!).toLocaleString()} units` : "—"}</dd></div></dl>
        <section class="context-stock" aria-label="Stock coverage">
          <p class="context-muted">{fields().status === "on_hold" ? "Stock is on hold" : fields().status === "inactive" ? "Position is inactive" : quantity() !== undefined && reorder() !== undefined && quantity()! < reorder()! ? `${(reorder()! - quantity()!).toLocaleString()} units below reorder point` : "At or above reorder point"}</p>
          <meter class="context-stock-meter" aria-label="Stock against planning target" min={0} max={Math.max(1, quantity() ?? 0, reorder() ?? 0, target() ?? 0)} low={reorder() ?? 0} high={Math.max(reorder() ?? 0, target() ?? 0)} optimum={Math.max(1, quantity() ?? 0, reorder() ?? 0, target() ?? 0)} value={quantity() ?? 0} />
          <p class="context-muted">{quantity()?.toLocaleString() ?? "—"} on hand · target {target()?.toLocaleString() ?? "—"}</p>
        </section>
        <NumericField name="quantity_on_hand" label="Quantity on hand" value={fields().quantity ?? ""} max={1e9} disabled={disabled()} change={value => update("quantity", value)} />
        <NumericField name="reorder_point" label="Reorder point" value={fields().reorder ?? ""} max={1e9} disabled={disabled()} change={value => update("reorder", value)} />
        <NumericField name="planning_target" label="Planning target (local estimate)" value={fields().target ?? ""} max={1e9} disabled={disabled()} change={value => update("target", value)} />
        <ChoiceField label="Stock status" value={fields().status ?? "available"} options={statuses} disabled={disabled()} change={value => update("status", value)} />
        <InputField name="last_count_date" label="Last count date" type="date" value={fields().last_count_date ?? ""} disabled={disabled()} change={value => update("last_count_date", value)} />
        <p class="context-muted">Planning target stays in this view. Saving updates the stock record; it does not create a purchase order.</p>
      </>}>
        <dl class="context-metrics" aria-label="Opportunity estimate"><div><dt>Weighted potential</dt><dd>{weighted()}</dd></div><div><dt>Full opportunity</dt><dd>{draft() ? money(Number(draft()!.amount_cents)) : "—"}</dd></div></dl>
        <InputField name="amount" label="Opportunity value" decimal value={fields().amount ?? ""} disabled={disabled()} change={value => update("amount", value)} />
        <NumericField name="probability_percent" label="Win probability (%)" value={fields().probability ?? ""} max={100} disabled={disabled()} change={value => update("probability", value)} />
        <Slider class="br-slider" minValue={0} maxValue={100} step={1} value={[probability() ?? 0]} onChange={value => update("probability", String(value[0]))} disabled={disabled()}>
          <Slider.Label class="br-label">Adjust probability</Slider.Label><Slider.Track class="br-slider__track"><Slider.Fill class="br-slider__fill" /><Slider.Thumb class="br-slider__thumb"><Slider.Input aria-label="Adjust probability" /></Slider.Thumb></Slider.Track>
          <span class="context-muted">{probability() !== undefined ? `${probability()}% chance of winning` : "Enter a probability from 0 to 100"}</span>
        </Slider>
        <ChoiceField label="Pipeline stage" value={fields().stage ?? "prospecting"} options={stages} disabled={disabled()} change={value => update("stage", value)} />
        <InputField name="next_step" label="Next step" maxLength={512} value={fields().next_step ?? ""} disabled={disabled()} change={value => update("next_step", value)} />
        <p class="context-muted">Weighted potential = opportunity value × win probability, in the opportunity’s currency. This estimate does not change pipeline stage automatically.</p>
      </Show>
      <footer class="context-actions"><Button variant="primary" type="button" onClick={() => void save()} disabled={disabled() || conflict() || !draft() || !changed()}>Review &amp; save</Button>
        <Button disabled={busy() || !connected()} onClick={() => void load(true)}>{edited() ? "Discard draft & reload" : "Reload latest"}</Button></footer>
    </form><p class="context-status" data-error={error()} role="status" aria-live="polite">{status()}</p>
  </main>;
}
