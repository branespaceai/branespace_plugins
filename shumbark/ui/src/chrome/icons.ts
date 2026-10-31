/**
 * The toolbars' icons, drawn for Shumbark in the UIKit's 24-unit line style (1.5 strokes, round ends and joins,
 * no fills): plain pictures of what a command makes or does, so they read from 18 to 24 pixels in every skin.
 * Each icon is a list of SVG path strings.
 */
const dot = (x: number, y: number, r = 1) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
const ring = (x: number, y: number, rx: number, ry = rx) => `M${x - rx} ${y}a${rx} ${ry} 0 1 0 ${2 * rx} 0a${rx} ${ry} 0 1 0 ${-2 * rx} 0`;
const square = (x: number, y: number, size: number) => `M${x} ${y}h${size}v${size}h${-size}Z`;

export const TOOL_ICONS = {
  // Files and history
  new: ["M6 3h8l4 4v14H6Z", "M14 3v4h4", "M12 10.5v6M9 13.5h6"],
  open: ["M3 18V6h6l2 2h8v3", "M3 18l3-7h16l-3 7Z"],
  save: ["M5 4h11l3 3v13H5Z", "M8 4v5h7V4", "M8 20v-6h8v6"],
  save_as: ["M11 17H3.5V3h10l3 3v5", "M6.5 3v4h6V3", "M6.5 17v-4h5.5", "M12.5 21l.8-3.3 6.2-6.2a1.75 1.75 0 0 1 2.5 2.5l-6.2 6.2Z", "M13.3 17.7l2.5 2.5"],
  undo: ["M9 4.5 4 9.5l5 5", "M4 9.5h10.5a5.25 5.25 0 0 1 0 10.5H11"],
  redo: ["M15 4.5l5 5-5 5", "M20 9.5H9.5a5.25 5.25 0 0 0 0 10.5H13"],

  // Selecting and transforming
  select: ["M6 3.5v15l4-3.7 2.7 5.9 2.4-1.1-2.7-5.8h5.1L6 3.5Z"],
  move: ["M12 3v18M3 12h18", "m9 6 3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"],
  rotate: ["M19.5 12a7.5 7.5 0 1 1-2.2-5.3", "M17.3 3.2v3.5h-3.5", dot(12, 12, 0.75)],
  scale: ["M4 4h16v16H4Z", "M4 12h8v8", "M12 12l6-6M13.5 6H18v4.5"],
  select_by_name: ["M4 5h16M4 10h16M4 15h8M4 20h8", "M15 13v8l2-1.8 1.4 2.8 1.3-.6-1.4-2.8H21Z"],
  named_sets: ["M8 4H7a2 2 0 0 0-2 2v3.5a2.5 2.5 0 0 1-2 2.5 2.5 2.5 0 0 1 2 2.5V18a2 2 0 0 0 2 2h1",
    "M16 4h1a2 2 0 0 1 2 2v3.5a2.5 2.5 0 0 0 2 2.5 2.5 2.5 0 0 0-2 2.5V18a2 2 0 0 1-2 2h-1", dot(9, 12, 0.6), dot(12, 12, 0.6), dot(15, 12, 0.6)],
  link: ["M10.6 13.4a4 4 0 0 1 0-5.65l2.8-2.8a4 4 0 0 1 5.65 5.65l-1.4 1.4", "M13.4 10.6a4 4 0 0 1 0 5.65l-2.8 2.8a4 4 0 0 1-5.65-5.65l1.4-1.4"],
  unlink: ["M11.2 6.8l2.2-2.2a4 4 0 0 1 5.65 5.65L16.9 12.4", "M12.8 17.2l-2.2 2.2a4 4 0 0 1-5.65-5.65L7.1 11.6", "M8 3.5l1 2.2M3.5 8l2.2 1M16 20.5l-1-2.2M20.5 16l-2.2-1"],
  // Bind to Space Warp: Link's upper half holding a wave.
  bind_warp: ["M10.6 13.4a4 4 0 0 1 0-5.65l2.8-2.8a4 4 0 0 1 5.65 5.65l-1.4 1.4", "M2.5 17c1.75 3 3.5 3 5.25 0s3.5-3 5.25 0 3.5 3 5.25 0"],
  ik: ["M5 19.5 10.5 10l6.5 1.5", dot(5, 19.5, 1.5), dot(10.5, 10, 1.5), ring(19.5, 12, 2.5), "M19.5 7v2.5M19.5 14.5V17"],
  snap: ["M7 3v7.5a5 5 0 0 0 10 0V3", "M10 3v7.5a2 2 0 0 0 4 0V3", "M7 6.5h3M14 6.5h3", dot(7, 20.5, 0.7), dot(12, 20.5, 0.7), dot(17, 20.5, 0.7)],
  angle_snap: ["M4 19.5h16", "M4 19.5 15.5 6", "M10.5 19.5a6.5 6.5 0 0 0-2.3-4.9", dot(17, 15, 0.7), dot(19, 10.5, 0.7)],

  // Viewports
  pan: ["M8 13V6a1.5 1.5 0 0 1 3 0v5", "M11 10.5V4.5a1.5 1.5 0 0 1 3 0v6.5", "M14 10.5V6a1.5 1.5 0 0 1 3 0v5.5",
    "M17 9.5a1.5 1.5 0 0 1 3 0V15a6 6 0 0 1-6 6h-1.5a6 6 0 0 1-4.6-2.2L4.5 15.3a1.5 1.5 0 0 1 2.3-1.9L8 14.8"],
  orbit: [ring(12, 12, 3), "M19.5 4.5c2.5 2.5 1.2 8-3 12s-9.5 5.5-12 3-1.2-8 3-12 9.5-5.5 12-3Z"],
  zoom: [ring(10.5, 10.5, 6.5), "M15.2 15.2 20.5 20.5", "M8 10.5h5M10.5 8v5"],
  extents: ["M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", "M9 9h6v6H9Z"],
  single_view: ["M4 4h16v16H4Z", "M7 7h4"],
  four_views: ["M4 4h7v7H4ZM13 4h7v7h-7ZM4 13h7v7H4ZM13 13h7v7h-7Z"],

  // Objects
  box: ["M12 3 20 7.5v9L12 21l-8-4.5v-9L12 3Z", "M4 7.5 12 12l8-4.5M12 12v9"],
  cone: ["M12 3 5 18M12 3l7 15", ring(12, 18, 7, 2.5)],
  sphere: [ring(12, 12, 8.5), "M3.5 12a8.5 3 0 0 0 17 0", "M12 3.5a3 8.5 0 0 0 0 17"],
  geosphere: [ring(12, 12, 8.5), "M12 3.5 6 10l6 4 6-4-6-6.5", "M6 10l-2.4 3.4M18 10l2.4 3.4M6 10l2.5 9.3M18 10l-2.5 9.3M8.5 19.3 12 14l3.5 5.3"],
  cylinder: [ring(12, 6, 7, 2.5), "M5 6v12M19 6v12", "M5 18a7 2.5 0 0 0 14 0"],
  tube: [ring(12, 6, 7, 2.5), ring(12, 6, 3.5, 1.1), "M5 6v12M19 6v12", "M5 18a7 2.5 0 0 0 14 0"],
  torus: [ring(12, 12, 9.5, 5.5), "M7.5 11.2c1.5 1.7 7.5 1.7 9 0", "M8.8 12.3c1.4-1 5-1 6.4 0"],
  pyramid: ["M12 3 3.5 17l8.5 4 8.5-4L12 3Z", "M12 3v18"],
  teapot: ["M5 11h12c0 5-2.5 8-6 8s-6-3-6-8Z", "M8 11a3 3 0 0 1 6 0", "M11 8V7", "M16.7 13.8c1.7-.3 2.6-1.4 3.3-3.6", "M5.2 13.3C3 13.4 2.5 11 3.9 10"],
  plane: ["M3 16 8 8h13l-5 8H3Z", "M5.5 12h13M11 8l-2.5 8M16 8l-2.5 8"],
  boolean: [ring(9, 12, 5.5), ring(15, 12, 5.5)],
  loft: ["M4 19C9 18 10 8 20 5", ring(4.5, 18.5, 1.2, 2.4), ring(11.5, 11.5, 1.6, 2.6), ring(19, 5.5, 1.2, 2.2)],

  // Shapes
  line: ["M4 18 9 7l5 8 6-10", square(3, 17, 2), square(8, 6, 2), square(13, 14, 2), square(19, 4, 2)],
  rectangle: ["M4 6h16v12H4Z"],
  circle: [ring(12, 12, 8)],
  ellipse: [ring(12, 12, 9.5, 6)],
  arc: ["M5 18a8 8 0 1 1 14 0"],
  donut: [ring(12, 12, 8.5), ring(12, 12, 4.5)],
  ngon: ["M12 3.5l8.1 5.9-3.1 9.6H7L3.9 9.4Z"],
  star: ["m12 3 2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.6l-5.4 2.9 1.2-6-4.5-4.2 6.1-.7Z"],
  text: ["M5 7V5h14v2", "M12 5v14", "M9 19h6"],
  helix: ["M8 3.5h9l-10 4h10l-10 4h10l-10 4h10l-10 4h9"],
  editable_spline: ["M4 18C4 9 20 15 20 6", "M4 18l4.5-5M20 6l-4.5 5", square(3, 17, 2), square(19, 5, 2), dot(8.5, 13, 0.8), dot(15.5, 11, 0.8)],

  // Modifiers
  bend: ["M6 21v-9a6 6 0 0 1 6-6h9", "M10 21v-9a2 2 0 0 1 2-2h9"],
  taper: ["M9 3h6l3 18H6L9 3Z"],
  twist: ["M8 3c0 4.5 8 4.5 8 9s-8 4.5-8 9", "M16 3c0 4.5-8 4.5-8 9s8 4.5 8 9"],
  noise: ["M3 20h18", "M3 20v-8l3-3 3 4 3-6 3 5 3-3 3 4v7"],
  skew: ["M8 4h12l-4 16H4L8 4Z"],
  stretch: ["M7 3h10M7 21h10", "M8.5 3c0 5 2.5 6 2.5 9s-2.5 4-2.5 9M15.5 3c0 5-2.5 6-2.5 9s2.5 4 2.5 9"],
  spherify: ["M4 4h16v16H4Z", ring(12, 12, 6)],
  // FFDs: a lattice of one, two or three cells a side, its top bulged by a control point.
  ffd2: ["M5 6q7-3 14 0v13H5Z", dot(5, 6), dot(19, 6), dot(5, 19), dot(19, 19)],
  ffd3: ["M5 6q7-3 14 0v13H5Z", "M12 4.5V19M5 12.5h14", dot(12, 4.5)],
  ffd4: ["M5 6q7-3 14 0v13H5Z", "M9.7 4.7V19M14.3 4.7V19M5 10.5h14M5 14.8h14"],
  displace: ["M3 20h18", "M3 15.5c2.2 0 2.8-6.5 5.5-6.5s3.3 6.5 5.5 6.5 2.8-3.5 4-3.5 2 3.5 3 3.5", "M8.5 6V2.5m-2 2 2-2 2 2"],
  morph: ["M3 4h10v10H3Z", ring(15, 15, 5.5)],
  meshsmooth: ["M12 3.5c3 0 8 2.5 8 5V15c0 2.5-5 5.5-8 5.5S4 17.5 4 15V8.5c0-2.5 5-5 8-5Z", "M4.5 8.5c2.5 2 5 3 7.5 3s5-1 7.5-3M12 11.5v9"],
  uvwmap: ["M3 3h12v12H3Z", "M3 9h12M9 3v12", "M3 20h12m-2-2 2 2-2 2", "M20 15V3m-2 2 2-2 2 2"],
  unwrap: ["M9 3h6v6H9ZM3 9h18v6H3ZM9 15h6v6H9Z", "M9 9v6M15 9v6"],
  material_id: [ring(12, 12, 8.5), "M10.5 8l-1 8M14.5 8l-1 8M8 10.5h8.5M7.5 13.5h8.5"],
  extrude: ["M4 18l4-3h12l-4 3H4Z", "M12 12.5V4m-3 3 3-3 3 3"],
  lathe: ["M9.5 9h5M10.5 9c0 2.5-3 4-3 7s2 4.5 4.5 4.5 4.5-1.5 4.5-4.5-3-4.5-3-7", "M4 5.5a8 2.5 0 0 0 16 0", "m17.6 8.6 2.4-3.1-3.8-.6"],
  bevel: ["M4 20h16", "M5 20v-5l3-3h8l3 3v5", "M9 12V6h6v6"],
  editable_mesh: ["M4 4h16v16H4Z", "M4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16"],

  // Lights, cameras and helpers
  target_spot: [ring(5.5, 5.5, 2), "M7 7l13 6M7 7l6 13", "M20 13a9 9 0 0 1-7 7", square(15.5, 15.5, 2)],
  spot: [ring(5.5, 5.5, 2), "M7 7l13 6M7 7l6 13", "M20 13a9 9 0 0 1-7 7"],
  target_direct: ["M3.5 9.5l8 8M9.5 3.5l8 8", "M11.5 17.5h-3.5M11.5 17.5V14M17.5 11.5H14M17.5 11.5V8", square(18, 18, 2.5)],
  directional: ["M3.5 9.5l8 8M9.5 3.5l8 8M3.5 3.5l14 14", "M11.5 17.5h-3.5M11.5 17.5V14M17.5 11.5H14M17.5 11.5V8M17.5 17.5H14M17.5 17.5V14"],
  omni: [ring(12, 12, 3.5), "M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"],
  // Area lights: a panel seen from below, shining down; the target one at a target.
  target_area: ["M3 4.5h14l-2.5 4h-9Z", "M6.5 11.5 5 18M10 11.5v6", square(15.5, 15.5, 2)],
  area: ["M3.5 4.5h17l-2.5 4h-12Z", "M7.5 11.5 6 19M12 11.5V20M16.5 11.5 18 19"],
  // Daylight: the sun rising over the horizon.
  sun: ["M2.5 18.5h19", "M7 18.5a5 5 0 0 1 10 0", "M12 10.5V7.5M7.1 12.6 5 10.5M16.9 12.6 19 10.5M4.7 16.2H2.5M19.3 16.2h2.2"],
  target_camera: ["M3 8h10v8H3Z", "M13 10.5 18 8v8l-5-2.5", square(19.5, 18.5, 2)],
  camera: ["M3 8h11v9H3Z", "M14 11l6-3v9l-6-3"],
  camera_from_view: ["M3 7V3h4M17 3h4v4M21 17v4h-4M7 21H3v-4", "M7 10h6.5v5H7Z", "M13.5 11.5 17 10v5l-3.5-1.5"],
  dummy: ["M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4", "M12 8l4 2.2v4.6L12 17l-4-2.2v-4.6L12 8Z"],
  bones: [ring(6, 18, 2), "M7.4 16.6 10 11.4 17.6 6.4 12.6 14Z", ring(18.8, 5.2, 1.2)],

  // Animation
  auto_key: [ring(7.5, 8, 4), "M10.5 11l9.5 9.5M16.5 17l2-2M14 14.5l1.5-1.5"],
  previous_key: [ring(15, 8, 3), "M17 10.5 21 15", "M3 17h8M6 14l-3 3 3 3"],
  next_key: [ring(9, 8, 3), "M7 10.5 3 15", "M13 17h8M18 14l3 3-3 3"],
  delete_keys: [ring(7.5, 8, 4), "M10.5 11l6 6M13.5 14l1.5-1.5", "M16 4l5 5M21 4l-5 5"],
  track_view: ["M3 20.5h18", "M4 16c3-9 5-10 8-5s5 4 8-6", dot(4, 16, 0.8), dot(12, 11, 0.8), dot(20, 5, 0.8)],
  time_config: [ring(12, 12, 8.5), "M12 7v5l3.5 2"],
  snapshot: ["M3 15h8v6H3Z", "M6.5 15v-4h8v6H11", "M10 11V7h8v6h-3.5", "M13.5 7V3h7v6H18"],

  // Particles and space warps
  spray: ["M5 4h14", "M8 8v2.5M12 8.5v3M16 8v2.5M9.5 14v2.5M14.5 14.5v2.5M12 18.5V21"],
  snow: ["M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9", "M10 4.5l2 2 2-2M10 19.5l2-2 2 2"],
  gravity: ["M12 3v12.5m-4-4 4 4 4-4", "M4 20h16"],
  wind: ["M3 8h10a3 3 0 1 0-3-3", "M3 12h15a3 3 0 1 1-3 3", "M3 16h7"],
  deflector: ["M3 19h18", "M5 5l6 11.5 6-8.5", "M17 8h-3.5M17 8v3.5"],
  ripple: [ring(12, 14, 2.2, 0.9), ring(12, 14, 5.5, 2.4), ring(12, 14, 9, 4)],
  wave: ["M2.5 12c2.4-4.5 4.8-4.5 7.2 0s4.8 4.5 7.2 0 3.6-4.5 4.6-2.3", "M3 19h18"],

  // Tools
  mirror: ["M12 3v2.5M12 8v2.5M12 13.5V16M12 18.5V21", "M9 6v12L3 18Z", "M15 6v12h6Z"],
  array: [square(4, 4, 4), square(10, 4, 4), square(16, 4, 4), square(4, 10, 4), square(10, 10, 4), square(16, 10, 4), square(4, 16, 4), square(10, 16, 4), square(16, 16, 4)],
  align: ["M4 3v18", "M8 7h12M8 12h7M8 17h10"],
  spacing: ["M3 19C8 7 16 7 21 19", ring(6.3, 13.2, 1.8), ring(12, 10, 1.8), ring(17.7, 13.2, 1.8)],
  clone: ["M8 8h12v12H8Z", "M16 8V4H4v12h4"],
  group: ["M3 7V3h4M17 3h4v4M21 17v4h-4M7 21H3v-4", "M7 7h5v5H7ZM12 12h5v5h-5Z"],
  ungroup: ["M3 3h6v6H3ZM15 15h6v6h-6Z", "M10.5 13.5 13.5 10.5M10.5 10.5h3v3"],
  hide: ["M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z", ring(12, 12, 3), "M4 4l16 16"],
  unhide: ["M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z", ring(12, 12, 3)],
  freeze: ["M6 11h12v9H6Z", "M8.5 11V8a3.5 3.5 0 0 1 7 0v3"],
  unfreeze: ["M6 11h12v9H6Z", "M8.5 11V8a3.5 3.5 0 0 1 6.8-1.2"],
  delete: ["M4 7h16", "M9 7V4h6v3", "M6 7l1 13h10l1-13", "M10 11v5M14 11v5"],

  // Rendering
  render: ["M3 5h18v14H3Z", "m12 8.5 1.2 2.8 2.8 1.2-2.8 1.2-1.2 2.8-1.2-2.8L8 12.5l2.8-1.2Z"],
  render_setup: ["M4 7h16M4 12h16M4 17h16", "M9 5v4M15 10v4M7 15v4"],
  last_rendering: ["M3 5h18v14H3Z", "m3 16 5-5 4 4 3-3 6 6", dot(16, 9, 1)],
  environment: ["M3 17h18", "M7 17a5 5 0 0 1 10 0", "M12 7.5V5M5.6 10.1 4 8.5M18.4 10.1 20 8.5", "M6 21h12"],
  material_editor: [ring(12, 12, 8.5), "M3.5 12a8.5 3 0 0 0 17 0", "M8.5 7.5a4.5 4.5 0 0 1 3-1.6"],
  remove_material: [ring(10.5, 11.5, 7.5), "M3 11.5a7.5 2.6 0 0 0 15 0", "M16 19h6"],
} as const satisfies Record<string, readonly string[]>;

export type ToolIconName = keyof typeof TOOL_ICONS;
