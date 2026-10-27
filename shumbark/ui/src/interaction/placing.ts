/**
 * Placing lights, cameras and dummies: each click puts one in front of the construction plane, looking into it,
 * as free lights and cameras are made in the classic modeller. They stand ten grid squares off the plane, so a
 * light made in the Top view shines down on the grid from above, and always on the line from the eye through
 * the pointer, so a new one appears exactly where it was clicked in every view. A dummy stands on the plane,
 * centred where it was clicked.
 */
import { addNode } from "../document/edits";
import { CAMERA_KIND, DUMMY_KIND, placeLabel, placePrefix, type PlaceKind } from "../document/lights";
import { fileCoordinate, nextNodeId, nextNodeName, type CameraNode, type DummyNode, type LightNode, type Transform } from "../document/nodes";
import { viewRay } from "../viewports/camera";
import { constructionPlane, planePoint, planeRotation, snap } from "./creation";
import { isOrtho, ndc, type PointerTool, type ToolContext } from "./tools";

/** How far in front of the construction plane a new light or camera stands, in grid squares. */
export const PLACE_HEIGHT = 10;

/** "a Free Spot", "an Omni". */
export const withArticle = (label: string) => `${/^[aeiou]/i.test(label) ? "an" : "a"} ${label}`;
export const placePrompt = (kind: PlaceKind) => `Click in a viewport to place ${withArticle(placeLabel(kind))}.`;

export function placeTool(context: ToolContext, kind: PlaceKind): PointerTool {
  return {
    down(pointer) {
      const plane = constructionPlane(pointer.state);
      const ray = viewRay(pointer.camera, ndc(pointer));
      const hit = planePoint(ray, plane, isOrtho(pointer));
      if (!hit) return false;
      const spacing = context.grid().spacing;
      const [u, v] = context.snapping() ? [snap(hit[0], spacing), snap(hit[1], spacing)] : hit;
      // Back along the ray towards the eye until ten grid squares off the plane; in orthographic views the ray
      // runs along the plane's normal, so this is straight out of the plane. A low eye stops halfway to the plane.
      const rise = -(ray.direction.x * plane.normal[0] + ray.direction.y * plane.normal[1] + ray.direction.z * plane.normal[2]);
      const ground = [0, 1, 2].map((axis) => plane.right[axis]! * u + plane.up[axis]! * v);
      const reach = isOrtho(pointer) ? Infinity : 0.5 * Math.hypot(ground[0]! - ray.origin.x, ground[1]! - ray.origin.y, ground[2]! - ray.origin.z);
      const back = kind === DUMMY_KIND ? 0 : Math.min(PLACE_HEIGHT * spacing / Math.max(rise, 1e-6), reach);
      const at = (axis: 0 | 1 | 2) => fileCoordinate(ground[axis]! - [ray.direction.x, ray.direction.y, ray.direction.z][axis]! * back);
      const transform: Transform = { position: [at(0), at(1), at(2)], rotation: planeRotation(plane), scale: [1, 1, 1] };
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, placePrefix(kind));
      const common = { id, name, params: context.creationParams(kind), transform, hidden: false, frozen: false, extraParams: {}, extra: {} };
      const node: LightNode | CameraNode | DummyNode = kind === CAMERA_KIND ? { type: "camera", ...common }
        : kind === DUMMY_KIND ? { type: "dummy", ...common } : { type: "light", kind, ...common };
      context.session.apply(`Create ${name}`, (base) => addNode(base, node), [id]);
      context.created?.(id);
      context.prompt(`Created ${name}. Click to place another ${placeLabel(kind)}, or right-click to stop.`);
      return false;
    },
    move: () => undefined,
    up: () => undefined,
    cancel: () => false,
    engaged: () => false,
  };
}
