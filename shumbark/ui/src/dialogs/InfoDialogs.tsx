import { Button } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createResource, For, Show } from "solid-js";
import { PRODUCT_NAME, VERSION } from "../app/version";

export interface InfoRow { readonly label: string; readonly value: string }

function Rows(props: { rows: readonly InfoRow[]; caption: string }) {
  return <table class="sb-info-table">
    <caption class="sb-visually-hidden">{props.caption}</caption>
    <tbody><For each={props.rows}>{(row) => <tr><th scope="row">{row.label}</th><td>{row.value}</td></tr>}</For></tbody>
  </table>;
}

const close = (onClose: () => void) => <Button variant="primary" onClick={() => onClose()}>Close</Button>;

/** Real measurements of this browser and host; nothing is estimated. */
export function SystemCheckDialog(props: { run(): Promise<InfoRow[]>; onClose(): void }) {
  const [rows] = createResource(() => props.run());
  return <DialogWindow title="System Check" size="medium" onClose={props.onClose} footer={close(props.onClose)}>
    <Show when={!rows.loading} fallback={<p role="status">Running the checks…</p>}>
      <Show when={rows()} fallback={<p role="alert">The checks could not run.</p>}>
        {(value) => <Rows rows={value()} caption="System check results" />}
      </Show>
    </Show>
  </DialogWindow>;
}

export function ShortcutsDialog(props: { rows: readonly InfoRow[]; onClose(): void }) {
  return <DialogWindow title="Keyboard Shortcuts" size="small" onClose={props.onClose} footer={close(props.onClose)}>
    <Rows rows={props.rows} caption="Keyboard shortcuts" />
    <p class="sb-dialog-note">Click a viewport first so the Studio receives the keys.</p>
  </DialogWindow>;
}

export function AboutDialog(props: { onClose(): void }) {
  return <DialogWindow title={`About ${PRODUCT_NAME}`} size="small" onClose={props.onClose} footer={close(props.onClose)}>
    <p><strong>{PRODUCT_NAME}</strong> {VERSION}, an R&D preview.</p>
    <p>Named after Šumbark, a district of Havířov in the Czech Republic, where its author learned programming and OpenGL.</p>
    <p>Scenes are .shumbark files on your computer. Each file action is confirmed in Branespace, and nothing is stored in Branespace.</p>
    <p class="sb-dialog-note">First-party code is AGPL-3.0-only. Bundled libraries (three.js, SolidJS, Kobalte and the Branespace UIKit) keep their own licences.</p>
  </DialogWindow>;
}

export function DiscardDialog(props: { documentLabel: string; onDiscard(): void; onClose(): void }) {
  return <DialogWindow title="Discard unsaved changes?" size="small" role="alertdialog" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Keep Editing</Button>
      <Button variant="danger" onClick={() => props.onDiscard()}>Discard Changes</Button>
    </>}>
    <p>{props.documentLabel} has changes that are not saved. They will be lost.</p>
  </DialogWindow>;
}
