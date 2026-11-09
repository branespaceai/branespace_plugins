/**
 * Placing lights, cameras and dummies: each click puts one in front of the construction plane, looking into it,
 * as free lights and cameras are made in the classic modeller. They stand ten grid squares off the plane, so a
 * light made in the Top view shines down on the grid from above, and always on the line from the eye through
 * the pointer, so a new one appears exactly where it was clicked in every view. A dummy stands on the plane,
 * centred where it was clicked, and so do space warps; a particle system stands as high as a light, emitting down. Target lights and cameras stand where the press was, as free ones would, and
 * the drag takes their target across the plane to where the button comes up; they look at it with Look At.
 */
import { Matrix4, Vector3 } from "three";
import { defaults, num } from "../geometry/objects/params";
import { MOTION_PARAMS } from "../document/animation";
import { addNode } from "../document/edits";
import type { Scene } from "../document/scene";
import { AIMED, BONE_KIND, BONE_PARAMS, BONE_PREFIX, CAMERA_KIND, CAMERA_PARAMS, DUMMY_KIND, placeLabel, placePrefix, targetName, type AimedKind, type PlaceKind } from "../document/lights";
import {
  fileCoordinate, nextNodeId, nextNodeName, WIRE_COLORS, type BoneNode, type CameraNode, type DummyNode, type LightNode, type ParticlesNode, type TargetNode, type Transform,
  type Vec3, type WarpNode,
} from "../document/nodes";
import { isParticleKind } from "../geometry/particles/systems";
import { isWarpKind } from "../geometry/particles/warps";
import { matrixTransform } from "../document/transforms";
import type { Gesture } from "../app/session";
import { viewRay } from "../viewports/camera";
import { constructionPlane, planePoint, planeRotation, snap } from "./creation";
import { isOrtho, ndc, type PointerTool, type ToolContext, type ViewportPointer } from "./tools";

/** How far in front of the construction plane a new light or camera stands, in grid squares. */
export const PLACE_HEIGHT = 10;

/** "a Free Spot", "an Omni". */
export const withArticle = (label: string) => `${/^[aeiou]/i.test(label) ? "an" : "a"} ${label}`;
export const placePrompt = (kind: PlaceKind) => `Click in a viewport to place ${withArticle(placeLabel(kind))}.`;
export const aimPrompt = (kind: AimedKind) => `Drag in a viewport from where ${withArticle(AIMED[kind].label)} stands to its target.`;

/**
 * Where the pointer puts something `height` grid squares off the construction plane (snapped with grid snap),
 * turned to look into the plane, and the point on the plane under it; undefined off the plane.
 */
function placement(context: ToolContext, pointer: ViewportPointer, height: number): { transform: Transform; ground: Vec3 } | undefined {
  const plane = constructionPlane(pointer.state);
  const ray = viewRay(pointer.camera, ndc(pointer));
  const hit = planePoint(ray, plane, isOrtho(pointer));
  if (!hit) return undefined;
  const spacing = context.grid().spacing;
  const [u, v] = context.snapping() ? [snap(hit[0], spacing), snap(hit[1], spacing)] : hit;
  // Back along the ray towards the eye until ten grid squares off the plane; in orthographic views the ray
  // runs along the plane's normal, so this is straight out of the plane. A low eye stops halfway to the plane.
  const rise = -(ray.direction.x * plane.normal[0] + ray.direction.y * plane.normal[1] + ray.direction.z * plane.normal[2]);
  const ground = [0, 1, 2].map((axis) => plane.right[axis]! * u + plane.up[axis]! * v);
  const reach = isOrtho(pointer) ? Infinity : 0.5 * Math.hypot(ground[0]! - ray.origin.x, ground[1]! - ray.origin.y, ground[2]! - ray.origin.z);
  const back = Math.min((height * spacing) / Math.max(rise, 1e-6), reach);
  const at = (axis: 0 | 1 | 2) => fileCoordinate(ground[axis]! - [ray.direction.x, ray.direction.y, ray.direction.z][axis]! * back);
  return {
    transform: { position: [at(0), at(1), at(2)], rotation: planeRotation(plane), scale: [1, 1, 1] },
    ground: [fileCoordinate(ground[0]!), fileCoordinate(ground[1]!), fileCoordinate(ground[2]!)],
  };
}

/**
 * A scene taking its first Daylight while its camera still takes classic light: renders then expose as a camera
 * does at EV 15, a sunny day, and roll bright light off with AgX in place of no tone mapping.
 */
export const daylit = (scene: Scene): Scene => (scene.render.physicalCamera ? scene
  : { ...scene, render: { ...scene.render, physicalCamera: true, ev: 15, toneMapping: scene.render.toneMapping === "none" ? "agx" : scene.render.toneMapping } });

export function placeTool(context: ToolContext, kind: Exclude<PlaceKind, AimedKind>): PointerTool {
  return {
    down(pointer) {
      // Dummies and space warps stand on the plane; a particle system stands above it, as lights do, to emit down onto it.
      const placed = placement(context, pointer, kind === DUMMY_KIND || isWarpKind(kind) ? 0 : PLACE_HEIGHT);
      if (!placed) return false;
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, placePrefix(kind));
      const common = { id, name, params: context.creationParams(kind), transform: placed.transform, hidden: false, frozen: false, extraParams: {}, extra: {} };
      const node: LightNode | CameraNode | DummyNode | WarpNode | ParticlesNode = kind === CAMERA_KIND ? { type: "camera", ...common }
        : kind === DUMMY_KIND ? { type: "dummy", ...common } : isWarpKind(kind) ? { type: "warp", kind, ...common }
        : isParticleKind(kind) ? { type: "particles", kind, ...common, color: WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, modifiers: [] }
        : { type: "light", kind, ...common };
      const exposing = kind === "sun" && !scene.render.physicalCamera;
      context.session.apply(`Create ${name}`, (base) => (kind === "sun" ? daylit(addNode(base, node)) : addNode(base, node)), [id]);
      context.created?.(id);
      context.prompt(exposing ? `Created ${name}; renders now expose for daylight (Render Setup: camera EV 15).`
        : `Created ${name}. Click to place another ${placeLabel(kind)}, or right-click to stop.`);
      return false;
    },
    move: () => undefined,
    up: () => undefined,
    cancel: () => false,
    engaged: () => false,
  };
}

/** A target light or camera and its target, made in one undo step: a camera looks along its -Z, as Look At with Z and Flip turns it. */
export function aimTool(context: ToolContext, kind: AimedKind): PointerTool {
  const { base, label } = AIMED[kind];
  let active: { readonly gesture: Gesture; readonly node: LightNode | CameraNode; target: TargetNode } | undefined;
  const show = () => { const { node, target } = active!; active!.gesture.update((scene) => addNode(addNode(scene, target), node)); };
  const aimAt = (pointer: ViewportPointer) => {
    const ground = placement(context, pointer, 0)?.ground;
    if (ground) active!.target = { ...active!.target, transform: { ...active!.target.transform, position: ground } };
  };
  return {
    down(pointer) {
      const placed = placement(context, pointer, PLACE_HEIGHT);
      if (!placed) return false;
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, placePrefix(kind));
      const targetId = nextNodeId([...scene.nodes, { type: "foreign", id, name, kind: "", raw: {} }]);
      // A camera keeps a Target Distance of its own for when it stops looking at its target.
      const params = base === CAMERA_KIND ? { ...defaults(CAMERA_PARAMS), ...context.creationParams(kind) } : context.creationParams(kind);
      const look = { node: targetId, params: { ...defaults(MOTION_PARAMS.rotation), axis: "z", flip: true }, extraParams: {}, extra: {} };
      const common = { id, name, params, transform: placed.transform, hidden: false, frozen: false, motion: { rotation: look }, extraParams: {}, extra: {} };
      active = {
        gesture: context.session.gesture(`Create ${name}`, [id]),
        node: base === CAMERA_KIND ? { type: "camera", ...common } : { type: "light", kind: base, ...common },
        target: { type: "target", id: targetId, name: targetName(name), transform: { position: placed.ground, rotation: [0, 0, 0], scale: [1, 1, 1] }, hidden: false, frozen: false, extra: {} },
      };
      show();
      context.prompt(`Drag to where ${name} should look, then release.`);
      return true;
    },
    move(pointer) {
      if (!active) return;
      aimAt(pointer);
      show();
    },
    up(pointer) {
      if (!active) return;
      aimAt(pointer);
      show();
      active.gesture.commit();
      context.created?.(active.node.id);
      context.prompt(`Created ${active.node.name}. Drag to create another ${label}, or right-click to stop.`);
      active = undefined;
    },
    cancel() {
      if (!active) return false;
      active.gesture.cancel();
      active = undefined;
      context.prompt(aimPrompt(kind));
      return true;
    },
    engaged: () => active !== undefined,
  };
}

export const BONES_PROMPT = "Click in a viewport for the first joint, then once for each joint after it; right-click ends the chain.";

/**
 * Bones, as the classic Systems category made them: the first click places the chain's first joint, each click after
 * it the next, each bone running from its joint to the next with its X along the way and its Z towards the view, and
 * linked to the bone before it. A right-click ends the chain, leaving its last bone a short nub; one joint makes none.
 */
export function boneTool(context: ToolContext): PointerTool {
  let chain: { readonly gesture: Gesture; bones: BoneNode[]; readonly joints: Vec3[]; readonly up: Vector3 } | undefined;
  const params = () => ({ ...defaults(BONE_PARAMS), ...context.creationParams(BONE_KIND) });
  const jointAt = (pointer: ViewportPointer) => placement(context, pointer, 0)?.ground;
  /** World matrix of a bone at `from`, its X towards `to` and its Z as near the view's up as that allows. */
  const aim = (from: Vec3, to: Vec3, up: Vector3) => {
    const x = new Vector3(to[0] - from[0], to[1] - from[1], to[2] - from[2]);
    if (x.lengthSq() < 1e-12) x.set(1, 0, 0);
    x.normalize();
    const z = up.clone().addScaledVector(x, -up.dot(x));
    if (z.lengthSq() < 1e-12) z.set(0, 1, 0).addScaledVector(x, -x.y);
    z.normalize();
    return new Matrix4().makeBasis(x, z.clone().cross(x), z).setPosition(...from);
  };
  /** The chain's bones placed: each from its joint towards the next, the last towards `tip`, each under the one before. */
  const show = (tip: Vec3) => {
    const state = chain!;
    let parent: Matrix4 | undefined;
    state.bones = state.bones.map((bone, index) => {
      const from = state.joints[index]!, to = state.joints[index + 1] ?? tip;
      const world = aim(from, to, state.up);
      const length = Math.hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]);
      const transform = matrixTransform(parent ? parent.clone().invert().multiply(world) : world);
      parent = world;
      return { ...bone, transform, params: { ...bone.params, length: Math.max(1e-3, length || num(bone.params, "width")) } };
    });
    state.gesture.update((scene) => state.bones.reduce(addNode, scene));
  };
  const add = (joint: Vec3) => {
    const state = chain!;
    const nodes = [...context.session.scene().nodes, ...state.bones];
    const id = nextNodeId(nodes);
    const previous = state.bones.at(-1);
    state.bones.push({
      type: "bone", id, name: nextNodeName(nodes, BONE_PREFIX), params: params(), transform: { position: joint, rotation: [0, 0, 0], scale: [1, 1, 1] },
      hidden: false, frozen: false, ...(previous ? { parent: previous.id } : {}), extraParams: {}, extra: {},
    });
    state.joints.push(joint);
  };
  return {
    down(pointer) {
      const joint = jointAt(pointer);
      if (!joint) return false;
      if (!chain) {
        const plane = constructionPlane(pointer.state);
        chain = { gesture: context.session.gesture("Create Bones"), bones: [], joints: [], up: new Vector3(...plane.normal) };
        add(joint);
      } else {
        // The bone that followed the pointer ends here; the next starts here.
        add(joint);
      }
      show(joint);
      context.prompt("Click for the next joint; right-click ends the chain.");
      return false;
    },
    move(pointer) {
      const joint = chain && jointAt(pointer);
      if (joint) show(joint);
    },
    up: () => undefined,
    cancel() {
      if (!chain) return false;
      const state = chain;
      chain = undefined;
      if (state.joints.length < 2) {
        state.gesture.cancel();
        context.prompt(BONES_PROMPT);
        return true;
      }
      // The last bone, at the last joint, is a nub along the bone before it.
      const last = state.joints.length - 1, before = state.joints[last - 1]!, at = state.joints[last]!;
      const width = num(state.bones[last]!.params, "width");
      const along = new Vector3(at[0] - before[0], at[1] - before[1], at[2] - before[2]).normalize().multiplyScalar(width);
      chain = state;
      show([at[0] + along.x, at[1] + along.y, at[2] + along.z]);
      chain = undefined;
      state.gesture.commit();
      context.session.select(state.bones.map((bone) => bone.id));
      context.created?.(state.bones[0]!.id);
      context.prompt(`Created ${state.bones.length} bones. Click to start another chain, or right-click to stop.`);
      return true;
    },
    engaged: () => chain !== undefined,
  };
}
