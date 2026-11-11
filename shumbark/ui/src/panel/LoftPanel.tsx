import { Button } from "@brane-uikit";
import { For, Index, Show } from "solid-js";
import { hasKeyAt } from "../document/animation";
import { LOFT_MODES, moveLoftShape, removeLoftShape, setDeformation, type LoftMode } from "../document/compound";
import { setParam } from "../document/edits";
import { evaluateNode } from "../document/evaluate";
import type { LoftNode } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import { LOFT_PARAMS } from "../geometry/shapes/loft";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { Spinner } from "./Spinner";
import { Tip } from "../chrome/Tip";

/** Get Path and Get Shape, as the Studio's editing state offers them. */
export interface LoftCommands {
  mode(): LoftMode;
  setMode(mode: LoftMode): void;
  /** Where along the path, in per cent, the next shape goes. */
  at(): number;
  setAt(at: number): void;
  getPath(): void;
  getShape(): void;
  /** The pick waiting for a click, such as get_shape, if any. */
  picking(): string | undefined;
  /** Opens the Scale or Twist curve of a loft. */
  editCurve(loft: string, kind: "scale" | "twist"): void;
}

/** Creation Method and Path Parameters: how Get Path and Get Shape take shapes, and where the next one stands. */
export function LoftCreation(props: { commands: LoftCommands }) {
  const { commands } = props;
  return <>
    <Rollout title="Creation Method">
      <div class="sb-stack-actions">
        <Tip as={Button} variant="secondary" size="small" aria-pressed={commands.picking() === "get_path"} tip="Click the shape the loft runs along"
          onClick={() => commands.getPath()}>Get Path</Tip>
        <Tip as={Button} variant="secondary" size="small" aria-pressed={commands.picking() === "get_shape"} tip="Click shapes to stand along the path"
          onClick={() => commands.getShape()}>Get Shape</Tip>
      </div>
      <div class="sb-choice-buttons sb-levels" role="group" aria-label="How shapes are taken">
        <For each={LOFT_MODES}>{([mode, label]) =>
          <button type="button" class="sb-choice-button" aria-pressed={commands.mode() === mode} onClick={() => commands.setMode(mode)}>{label}</button>}
        </For>
      </div>
      <p class="sb-panel-note">Move takes the shapes themselves, Copy a copy of each, and Instance a copy that follows the shape as it is edited.</p>
    </Rollout>
    <Rollout title="Path Parameters">
      <Spinner label="Path:" value={commands.at()} min={0} max={100} rate={0.5} onCommit={(value) => commands.setAt(value)} />
    </Rollout>
  </>;
}

/** A loft's rollouts at the bottom of its stack: its shapes along the path, Skin Parameters and Deformations. */
export function LoftRollouts(props: { session: DocumentSession; node: LoftNode; commands: LoftCommands; lengthRate: number }) {
  const name = (id: string | undefined) => (id === undefined ? undefined : props.session.scene().nodes.find((node) => node.id === id)?.name);
  const note = () => evaluateNode(props.node).baseNote;
  return <>
    <LoftCreation commands={props.commands} />
    <Rollout title="Shapes">
      <p class="sb-panel-note">Path: {name(props.node.path.node) ?? "its own copy"}{props.node.path.node && name(props.node.path.node) ? " (followed)" : ""}</p>
      <ul class="sb-loft-shapes" aria-label="Shapes along the path">
        {/* Rows by position: every edit of a loft makes new sections, and the rows (with a field being typed in) stay. */}
        <Index each={props.node.sections}>{(section, index) =>
          <li class="sb-loft-shape">
            <span class="sb-loft-shape-name">{name(section().node) ?? "Own copy"}</span>
            <Spinner label="At %:" value={section().at} min={0} max={100} rate={0.5}
              onCommit={(at) => props.session.apply("Move Loft Shape", (scene) => moveLoftShape(scene, props.node.id, index, at))} />
            <Tip as={Button} variant="quiet" size="small" tip="Take this shape off the path"
              onClick={() => props.session.apply("Delete Loft Shape", (scene) => removeLoftShape(scene, props.node.id, index))}>Delete</Tip>
          </li>}
        </Index>
      </ul>
      <Show when={note()}><p class="sb-panel-note">{note()}</p></Show>
    </Rollout>
    <Rollout title="Skin Parameters">
      <Parameters session={props.session} specs={LOFT_PARAMS} values={props.node.params} lengthRate={props.lengthRate}
        change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
        keyed={(key) => hasKeyAt(props.node.animation?.params?.[key], props.session.frame())} />
    </Rollout>
    <Rollout title="Deformations">
      <For each={[["scale", "Scale"], ["twist", "Twist"]] as const}>{([kind, label]) =>
        <div class="sb-deformation">
          <label class="sb-check">
            <input type="checkbox" checked={props.node.deformations[kind]?.on ?? false}
              onChange={(event) => {
                const on = event.currentTarget.checked;
                props.session.apply(`Turn ${label} Deformation ${on ? "On" : "Off"}`, (scene) => setDeformation(scene, props.node.id, kind, { on }));
              }} />
            <span>{label}</span>
          </label>
          <Button variant="secondary" size="small" onClick={() => props.commands.editCurve(props.node.id, kind)}>Edit…</Button>
        </div>}
      </For>
    </Rollout>
  </>;
}
