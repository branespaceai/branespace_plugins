import { For } from "solid-js";
import type { MaterialSlots } from "../app/materialSlots";
import { MAX_SUB_MATERIALS } from "../document/materials";
import type { DocumentSession } from "../document/session";
import { Rollout } from "../panel/Rollout";
import { Spinner } from "../panel/Spinner";
import { Choice, type ChoiceOption } from "./Choice";

/**
 * Multi/Sub-Object Basic Parameters: Set Number, and per material ID the material it shows, chosen from the
 * scene's materials or the other sample slots (a slot's draft joins the scene when chosen).
 */
export function MultiMaterial(props: { session: DocumentSession; slots: MaterialSlots }) {
  const { slots } = props;
  const subs = () => slots.current().material.subs ?? [];
  const options = (): ChoiceOption[] => {
    const scene = props.session.scene().materials.filter((material) => !material.subs);
    const shown = new Set(scene.map((material) => material.id));
    const drafts = slots.slots().flatMap((slot, index) => (index !== slots.active() && !slot.material.subs && !(slot.inScene && shown.has(slot.material.id))
      ? [{ value: `slot:${index}`, label: `Slot ${index + 1}: ${slot.material.name}` }] : []));
    return [{ value: "none", label: "None" }, ...scene.map((material) => ({ value: `scene:${material.id}`, label: material.name })), ...drafts];
  };
  const choose = (index: number, value: string) => slots.setSub(index, value === "none" ? undefined
    : value.startsWith("slot:") ? { slot: Number(value.slice(5)) } : { scene: value.slice(6) });
  return <Rollout title="Multi/Sub-Object Basic Parameters">
    <Spinner label="Set Number:" value={subs().length} min={1} max={MAX_SUB_MATERIALS} integer rate={0.1} onCommit={(count) => slots.setSubCount(count)} />
    <ul class="sb-sub-materials" aria-label="Sub-materials">
      <For each={subs()}>{(sub, index) =>
        <li class="sb-sub-material">
          <span class="sb-sub-id">ID {index() + 1}</span>
          <Choice label={`Material for ID ${index() + 1}`} options={options()} value={sub.material ? `scene:${sub.material}` : "none"}
            onChange={(value) => choose(index(), value)} />
        </li>}
      </For>
    </ul>
    <p class="sb-panel-note">Faces show the material of their ID (Edit Mesh's Set ID, or a Material modifier); IDs past the last wrap round.</p>
  </Rollout>;
}
