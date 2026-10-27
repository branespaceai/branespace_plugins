/**
 * Viewports that look through cameras: which camera each one shows and the view it then shows. Navigating
 * such a viewport moves its camera, one undo step per drag or per burst of wheel turns, as in the classic
 * modeller. A camera that leaves the scene leaves its viewport a Perspective view of what it last saw.
 */
import { createEffect, createMemo, createSignal, type Accessor } from "solid-js";
import { updateObject } from "../document/edits";
import type { CameraNode } from "../document/nodes";
import type { DocumentSession, Gesture } from "../document/session";
import { inWorld } from "../hierarchy/links";
import { cameraView, viewedCameraIn } from "../viewports/cameraViews";
import type { PerspectiveState, ViewState } from "../viewports/views";

/** How long after the last wheel turn a camera move is recorded. */
export const WHEEL_SETTLE_MS = 400;

/** `keep` receives the last view of a camera that left the scene, for the viewport to go on showing. */
export function createCameraSlots(
  session: DocumentSession, views: Accessor<readonly ViewState[]>, aspects: Accessor<readonly number[]>, keep: (slot: number, state: PerspectiveState) => void,
) {
  const [slots, setSlots] = createSignal<readonly (string | undefined)[]>(views().map(() => undefined));
  const cache: ({ node: CameraNode; aspect: number; state: PerspectiveState } | undefined)[] = [];
  let navigation: { slot: number; id: string; gesture: Gesture; timer?: ReturnType<typeof setTimeout> } | undefined;

  const cameraNode = (id: string | undefined): CameraNode | undefined => {
    const node = id === undefined ? undefined : session.scene().nodes.find((item) => item.id === id);
    return node?.type === "camera" ? node : undefined;
  };
  const shown = createMemo(() => views().map((state, slot): ViewState => {
    const stored = cameraNode(slots()[slot]);
    if (!stored) return state;
    // A linked camera follows its parents, so the view is worked out from where it stands in the world.
    const node = inWorld(session.scene(), stored);
    const aspect = aspects()[slot] ?? 1;
    const last = cache[slot];
    if (last && last.node === node && last.aspect === aspect) return last.state;
    const view = cameraView(node, aspect);
    cache[slot] = { node, aspect, state: view };
    return view;
  }));
  const finish = () => {
    if (!navigation) return;
    clearTimeout(navigation.timer);
    navigation.gesture.commit();
    navigation = undefined;
  };
  const assign = (slot: number, id: string | undefined) => setSlots((list) => list.map((item, index) => (index === slot ? id : item)));
  /** Stops showing a camera; returns its last view without the roll, for the viewport to keep. */
  const release = (slot: number): PerspectiveState | undefined => {
    if (slots()[slot] === undefined) return undefined;
    finish();
    assign(slot, undefined);
    const last = cache[slot]?.state;
    cache[slot] = undefined;
    return last && { kind: "perspective", target: last.target, distance: last.distance, yaw: last.yaw, pitch: last.pitch, fov: last.fov };
  };
  createEffect(() => {
    slots().forEach((id, slot) => {
      if (id === undefined || cameraNode(id)) return;
      const state = release(slot);
      if (state) keep(slot, state);
    });
  });

  return {
    /** Per viewport, the id of the camera it shows. */
    slots,
    /** The views the viewports show: their own, or their camera's. */
    shown,
    cameraOf: (slot: number) => cameraNode(slots()[slot]),
    show(slot: number, id: string) { finish(); assign(slot, id); },
    release,
    releaseAll() { finish(); setSlots((list) => list.map(() => undefined)); cache.length = 0; },
    /** Moves the camera of a camera viewport to see `state`; false for a viewport without one. */
    navigate(slot: number, state: ViewState, settle: boolean): boolean {
      const node = cameraNode(slots()[slot]);
      if (!node || state.kind !== "perspective") return false;
      if (!navigation || navigation.slot !== slot || navigation.id !== node.id || !navigation.gesture.isOpen()) {
        finish();
        navigation = { slot, id: node.id, gesture: session.gesture(`Move ${node.name}`) };
      }
      const { id } = navigation;
      navigation.gesture.update((scene) => updateObject(scene, id, (current) => (current.type === "camera" ? viewedCameraIn(scene, current, state) : current)));
      clearTimeout(navigation.timer);
      if (settle) navigation.timer = setTimeout(finish, WHEEL_SETTLE_MS);
      return true;
    },
    /** A navigation drag ended. */
    done(slot: number) { if (navigation?.slot === slot) finish(); },
  };
}

export type CameraSlots = ReturnType<typeof createCameraSlots>;
