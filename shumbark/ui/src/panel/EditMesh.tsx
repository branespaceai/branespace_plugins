import { Button } from "@brane-uikit";
import { createSignal, For, Show } from "solid-js";
import { SUB_LABELS, SUB_LEVELS, type SubObjects } from "../app/subobjects";
import { editMesh } from "../document/editmesh";
import type { MeshNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../app/session";
import { bevelFaces, extrudeFaces, facesWithId, insetFaces, setFaceIds, type SubLevel } from "../geometry/mesh/editing";
import { MAX_MATERIAL_ID, materialId, type PolyMesh } from "../geometry/mesh/polymesh";
import { subObjects } from "../interaction/tools";
import { Rollout } from "./Rollout";
import { Spinner, type SpinnerDrag } from "./Spinner";
import { Tip } from "../chrome/Tip";

const LEVEL_KEYS: Readonly<Record<SubLevel, string>> = { vertex: "1", edge: "2", polygon: "4", element: "5" };
const LENGTH = 1e7;

/** An editable mesh's Selection and Edit Geometry rollouts, shown while its base entry is current. */
export function EditMeshRollouts(props: { session: DocumentSession; node: MeshNode; subs: SubObjects; lengthRate: number }) {
  const level = () => props.subs.level();
  const count = () => props.subs.context()?.items.size ?? 0;
  const onPolygons = () => level() === "polygon" || level() === "element";
  const [local, setLocal] = createSignal(false);
  const [height, setHeight] = createSignal(0);
  const [outline, setOutline] = createSignal(0);
  const [threshold, setThreshold] = createSignal(0.1);
  const [chosenId, setChosenId] = createSignal(1);
  /** The material ID the selected polygons share, for the Set ID spinner to show; the last one chosen when they differ. */
  const selectedId = () => {
    const ids = new Set([...props.subs.faces()].map((face) => materialId(props.node.mesh, face)));
    return ids.size === 1 ? [...ids][0]! : chosenId();
  };
  const setId = (id: number) => {
    setChosenId(id);
    const faces = props.subs.faces();
    if (faces.size > 0) props.session.apply(`Set ID ${id} on ${subObjects("polygon", faces.size)}`, (scene) => editMesh(scene, props.node.id, (mesh) => setFaceIds(mesh, faces, id)));
  };

  /** A spinner that changes the mesh live while it is dragged and then springs back to zero, like the classic Extrude. */
  const live = (verb: string, change: (mesh: PolyMesh, faces: ReadonlySet<number>, amount: number) => PolyMesh) => {
    const [value, setValue] = createSignal(0);
    let gesture: Gesture | undefined;
    let faces: ReadonlySet<number> = new Set();
    const applied = (amount: number) => (base: Scene) => editMesh(base, props.node.id, (mesh) => change(mesh, faces, amount));
    const label = () => `${verb} ${subObjects("polygon", faces.size)}`;
    return {
      value,
      commit: (amount: number) => {
        faces = props.subs.faces();
        if (faces.size > 0) props.session.apply(label(), applied(amount));
        setValue(0);
      },
      drag: (drag: SpinnerDrag) => {
        if (drag.phase === "start") {
          faces = props.subs.faces();
          gesture = faces.size > 0 ? props.session.gesture(label()) : undefined;
        } else if (drag.phase === "move") {
          setValue(drag.value);
          gesture?.update(applied(drag.value));
        } else {
          if (drag.keep) gesture?.commit(); else gesture?.cancel();
          gesture = undefined;
          setValue(0);
        }
      },
    };
  };
  const extrude = live("Extrude", (mesh, faces, amount) => extrudeFaces(mesh, faces, amount, local()));
  const inset = live("Inset", (mesh, faces, amount) => insetFaces(mesh, faces, amount, local()));
  const bevel = () => {
    const faces = props.subs.faces();
    if (faces.size > 0) props.session.apply(`Bevel ${subObjects("polygon", faces.size)}`, (scene) => editMesh(scene, props.node.id, (mesh) => bevelFaces(mesh, faces, height(), outline(), local())));
  };

  return <>
    <Rollout title="Selection">
      <div class="sb-choice-buttons sb-levels" role="group" aria-label="Sub-object level">
        <For each={SUB_LEVELS}>{(choice) =>
          <Tip as="button" type="button" class="sb-choice-button" aria-pressed={level() === choice} tip={`${SUB_LABELS[choice]} (${LEVEL_KEYS[choice]})`}
            onClick={() => props.subs.setLevel(level() === choice ? undefined : choice)}>{SUB_LABELS[choice]}</Tip>}
        </For>
      </div>
      <p class="sb-panel-note">{level() ? `${subObjects(level()!, count())} selected.` : "Choose a level to edit vertices, edges, polygons or elements."}</p>
    </Rollout>
    <Show when={level()}>
      <Rollout title="Edit Geometry">
        <div class="sb-stack-actions">
          <Button variant="secondary" size="small" disabled={count() === 0} onClick={() => props.subs.deleteItems()}>Delete</Button>
          <Button variant="secondary" size="small" disabled={count() === 0 || !onPolygons()} onClick={() => props.subs.detach()}>Detach</Button>
          <Button variant="secondary" size="small" disabled={count() === 0 || !onPolygons()} onClick={() => props.subs.flip()}>Flip</Button>
        </div>
        <Show when={onPolygons()}>
          <Spinner label="Extrude:" value={extrude.value()} min={-LENGTH} max={LENGTH} rate={props.lengthRate} onCommit={extrude.commit} onDrag={extrude.drag} />
          <Spinner label="Inset:" value={inset.value()} min={0} max={LENGTH} rate={props.lengthRate} onCommit={inset.commit} onDrag={inset.drag} />
          <label class="sb-check"><input type="checkbox" checked={local()} onChange={(event) => setLocal(event.currentTarget.checked)} /><span>Local Normals</span></label>
          <Spinner label="Bevel Height:" value={height()} min={-LENGTH} max={LENGTH} rate={props.lengthRate} onCommit={setHeight} />
          <Spinner label="Outline:" value={outline()} min={-LENGTH} max={LENGTH} rate={props.lengthRate} onCommit={setOutline} />
          <Button variant="secondary" size="small" disabled={count() === 0} onClick={bevel}>Bevel</Button>
        </Show>
        <Show when={onPolygons()}>
          <Spinner label="Set ID:" value={selectedId()} min={1} max={MAX_MATERIAL_ID} integer rate={0.1} onCommit={setId} />
          <Tip as={Button} variant="secondary" size="small" tip="Select the polygons of the material ID shown"
            onClick={() => props.subs.context()?.select([...facesWithId(props.node.mesh, selectedId())])}>Select ID</Tip>
        </Show>
        <Spinner label="Weld Threshold:" value={threshold()} min={0} max={LENGTH} rate={props.lengthRate / 10} onCommit={setThreshold} />
        <div class="sb-stack-actions">
          <Button variant="secondary" size="small" disabled={count() === 0} onClick={() => props.subs.weld(threshold())}>Weld Selected</Button>
          <Button variant="secondary" size="small" disabled={count() === 0} onClick={() => props.subs.collapse()}>Collapse</Button>
        </div>
      </Rollout>
    </Show>
  </>;
}
