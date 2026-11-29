// The read-only device tile: one context.read per load or Refresh, nothing else.
import { For, Show, createSignal, onCleanup } from "solid-js";
import { Button } from "../../vendor/brane_uikit/components/button/button";
import { BridgeError, type TileBridge } from "./bridge";
import { ChartView } from "./chart";
import { attributeLabel, readEntity, time, type Reading } from "./model";

export function failureText(failure: unknown): string {
  const code = failure instanceof BridgeError ? failure.code : "";
  if (code === "not_current") return "The source changed. Close and reopen this tile.";
  if (code === "not_found") return "This entity is no longer available.";
  if (code === "deadline_exceeded") return "Home Assistant did not answer in time. Try Refresh.";
  if (code === "rate_limited") return "Too many requests. Wait a moment, then try Refresh.";
  return "Source unavailable. If the plugin settings changed, close and reopen this tile.";
}

export function TileApp(props: { bridge: TileBridge }) {
  const [reading, setReading] = createSignal<Reading>();
  const [status, setStatus] = createSignal("Connecting to Branespace...");
  const [failed, setFailed] = createSignal(false);
  const [busy, setBusy] = createSignal(false);
  let alive = true;
  async function load() {
    if (!props.bridge.ready() || busy()) return;
    setBusy(true); setFailed(false); setStatus("Reading Home Assistant...");
    try {
      const reply = await props.bridge.request("context.read");
      if (!alive) return;
      const next = readEntity(reply.result);
      setReading(next);
      setStatus(`Read live at ${next.observedAt.replace("T", " ").replace("Z", " UTC")}.`);
    } catch (failure) {
      if (!alive) return;
      setFailed(true);
      setStatus(failure instanceof BridgeError ? failureText(failure) : "The entity record could not be shown.");
    } finally { if (alive) setBusy(false); }
  }
  const unsubscribe = props.bridge.subscribe(() => {
    if (props.bridge.ready()) void load();
    else { setFailed(true); setStatus("The host bridge closed. Reopen this tile."); }
  });
  onCleanup(() => { alive = false; unsubscribe(); });
  if (props.bridge.ready()) void load();
  const place = () => [reading()?.area, reading()?.device].filter(Boolean).join(" / ");
  const observed = () => time(reading()?.observedAt ?? "") ?? Date.now();
  return <main class="tile" aria-label="Home Assistant device tile">
    <header class="tile-heading">
      <p class="tile-eyebrow">Home Assistant</p>
      <h1>{reading()?.name ?? "Loading..."}</h1>
      <p class="tile-muted">{place() || reading()?.entityId || ""}</p>
    </header>
    <Show when={reading()}>{current => <>
      <section class="tile-state" aria-label="Current state">
        <p class="tile-value" data-availability={current().availability}>
          <span>{current().state || "(empty)"}</span><Show when={current().unit}><span class="tile-unit">{current().unit}</span></Show>
        </p>
        <p class="tile-muted">{current().availability === "available" ? "Available" : current().availability === "unavailable" ? "Unavailable" : "State unknown"}<Show when={current().changedAgo}>, {current().changedAgo}</Show></p>
      </section>
      <Show when={current().attributes.length}>
        <dl class="tile-attributes" aria-label="Attributes">
          <For each={current().attributes}>{pair => <div><dt>{attributeLabel(pair.name)}</dt><dd>{pair.value}</dd></div>}</For>
        </dl>
      </Show>
      <Show when={current().chart?.points.length} fallback={<p class="tile-muted tile-note">{
        current().chart ? "No numeric readings in the last 24 hours." :
          current().numeric ? "No 24 hour chart: the history was unavailable." : "No chart: this state is not a number."
      }</p>}>
        <ChartView chart={current().chart!} observedAt={observed()} />
      </Show>
    </>}</Show>
    <footer class="tile-actions">
      <Button onClick={() => void load()} disabled={busy() || !props.bridge.ready()}>Refresh</Button>
      <p class="tile-muted">Read only. Nothing here changes Home Assistant or a device.</p>
    </footer>
    <p class="tile-status" data-error={failed()} role="status" aria-live="polite">{status()}</p>
  </main>;
}
