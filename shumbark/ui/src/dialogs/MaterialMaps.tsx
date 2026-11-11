import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import type { MaterialSlots } from "../app/materialSlots";
import { MAP_AMOUNTS, NORMAL_FLIP } from "../document/materials";
import type { DocumentSession } from "../app/session";
import { Parameters } from "../panel/Parameters";
import { Rollout } from "../panel/Rollout";
import { isMapType, LEVEL_PARAMS, LEVEL_SLOTS, MAP_LABELS, MAP_PARAMS, MAP_SLOTS, SLOT_LABELS, slotTypes, type MapSlot, type MapType } from "../textures/maps";
import { Choice } from "./Choice";
import { Tip } from "../chrome/Tip";

const NONE = "none";
const typeOptions = (slot: MapSlot) => [{ value: NONE, label: "None" }, ...slotTypes(slot).map((type) => ({ value: type, label: MAP_LABELS[type] }))];
/** A channel's own controls: how strongly its map shows, and for Normal maps which way their green points. */
const channelParams = (slot: MapSlot) => (slot === "normal" ? [MAP_AMOUNTS.normal, NORMAL_FLIP] : [MAP_AMOUNTS[slot]]);
/** A map's parameters as a channel uses them: a bitmap's Mono Channel and Invert only where it reads levels. */
const mapParams = (slot: MapSlot, type: MapType) => (LEVEL_SLOTS.has(slot) ? MAP_PARAMS[type] : MAP_PARAMS[type].filter((spec) => !LEVEL_PARAMS.has(spec.key)));

/**
 * The Maps rollout: the map in each channel and how strongly it shows, then a rollout of each chosen map's
 * own parameters. A bitmap names its picture and chooses another through the Branespace file dialog.
 */
export function MaterialMaps(props: { session: DocumentSession; slots: MaterialSlots }) {
  const { session, slots } = props;
  const material = () => slots.current().material;
  return <>
    <Rollout title="Maps">
      <For each={MAP_SLOTS}>{(slot) => <div class="sb-map-channel">
        <div class="sb-map-choice">
          <span>{SLOT_LABELS[slot]}:</span>
          <Choice label={`${SLOT_LABELS[slot]} map`} options={typeOptions(slot)} value={material().maps?.[slot]?.type ?? NONE}
            onChange={(value) => slots.setMap(slot, isMapType(value) ? value : undefined)} />
        </div>
        <Parameters session={session} specs={channelParams(slot)} values={material().params} lengthRate={1} change={slots.change()} remember={slots.remember} />
      </div>}</For>
    </Rollout>
    <For each={MAP_SLOTS}>{(slot) =>
      <Show when={material().maps?.[slot]}>{(map) => <Rollout title={`${SLOT_LABELS[slot]}: ${MAP_LABELS[map().type]}`}>
        <Show when={map().type === "bitmap"}>
          <div class="sb-bitmap">
            <Tip as="span" class="sb-bitmap-name" tip={map().image?.name}>{pictureText(map().image)}</Tip>
            <Button variant="secondary" size="small" disabled={!session.can("open")} onClick={() => void slots.chooseImage(slot)}>Choose Picture…</Button>
          </div>
        </Show>
        <Parameters session={session} specs={mapParams(slot, map().type)} values={map().params} lengthRate={1}
          change={slots.mapChange(slot)} remember={slots.mapRemember(slot)} />
      </Rollout>}</Show>}
    </For>
  </>;
}

function pictureText(image: { readonly name: string; readonly bytes?: Uint8Array } | undefined): string {
  if (!image) return "No picture yet";
  return image.bytes ? image.name : `${image.name} (not in the scene file)`;
}
