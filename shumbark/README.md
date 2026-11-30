# Shumbark Studio 3D

A 3D modelling studio for Branespace, in the spirit of the classic desktop
modellers of the late 1990s: a main menu, four viewports on a home grid,
and scenes kept in ordinary files on your computer.

Release 0.0.57 is an R&D preview: you can build scenes from the standard
primitives, draw shapes and splines and extrude, lathe, bevel or loft them
into objects, cut and join objects with booleans, move, rotate, scale, copy, instance, mirror and array them,
shape them with a modifier stack and blend them between shapes, edit them as meshes, give them materials
with maps in every channel, reflections, glass, coats and sheen (or pick ready-made ones), light them with
lights in real units, real fixtures' light profiles and a sky, place
cameras and aim them at targets, link objects into hierarchies, groups and
bone chains you pose with IK and skin meshes to, spray particles and
ripple surfaces with space warps, send objects along paths, animate them with
keys and shape the animation in Track View, render images and frame
sequences with soft shadows, ambient occlusion and fog, path trace them
with light that bounces between surfaces (also live in a viewport as you
work), bring models in from and out to other programs, and review and apply
changes an agent proposes for a scene.

Choose **AI > Open Conversation** to ask the Agent for changes to objects,
materials or lighting. Branespace opens a conversation that belongs to this
window and scene; your other conversations are never used. The menu item
needs a Branespace that offers it, and Help > System Check says whether
yours does. The studio previews the proposal in its viewports.
You can orbit, zoom and move in time to inspect it. Choose Apply to keep
exactly what you see as one undo step, or Discard to continue editing.
Saving the scene is a separate action.

In any conversation, ask the Agent to show a scene with Shumbark, such as
"show me a gold cube using Shumbark". The Agent prepares the scene and asks for your approval.
When you allow the tool call, Branespace shows the scene as a live 3D card beside
the conversation. Drag to turn it, click and scroll to zoom, or double-click to fit.
The tool reads no file and changes nothing. A saved `.shumbark` file that a
conversation holds opens the same way, with a Text | 3D switch in its card.

## What works in 0.0.57

- **Objects**: Box, Cone, Sphere, GeoSphere, Cylinder, Tube, Torus,
  Pyramid, Teapot and Plane. Choose one in the Command Panel's Create tab
  (or the Model menu), then drag in a viewport: the first drag sets the
  base or radius, and each further click sets the height or second radius.
  Objects build on the plane each view faces, or on the home grid in
  Perspective.
- **Command Panel**: Create, Modify, Hierarchy and Motion tabs with Name and Color and the
  object's parameters as spinners. Click an arrow to step, drag on the
  arrows to change the value live, right-click them to reset, or type a
  value. The Create tab chooses its category (Geometry to Systems) from a
  dropdown and keeps your values for the next object. Drag the splitter
  between the viewports and the panel to widen or narrow it (the arrow keys
  move it too, and a double-click puts it back).
- **Status line, shelf and tool box**: one band under the menus holds the
  status line's groups of the commands used all the time (files, undo and
  redo, linking, space warps and IK, the axis restrictions, snaps, and Track
  View with the Material Editor and rendering) and the shelf; the small
  handle before each group folds it away. The shelf's tabs, one for each
  kind of work (Objects, Shapes, Modifiers, Lights & Cameras, Animation,
  Effects, Tools and Rendering), choose the row of buttons under them, which
  start creating an object, add a modifier to the selected object (opening
  its Modify tab) or run a command. The status line's buttons, squares as
  large as the shelf's, stand in two rows, which leaves the shelf's tabs the
  room; every group fills both rows, its pairs one above the other (New and
  Open, Save and Save As; Select and Link and Unlink Selection, Bind to
  Space Warp and Interactive IK; Track View and the Material Editor, Render
  Setup and Render). In frames narrower than about 1,050 pixels the shelf takes a
  row of its own under them. Pressing a button with the pointer leaves the keyboard where it was,
  so the Studio's keys go on working. The tool box down the viewports' left side holds Select, Move,
  Rotate and Scale, Zoom Extents All, Zoom, Pan View and Arc Rotate, and Single
  View and Four Views. Every button, and most other controls, names itself in
  a tooltip the moment the pointer reaches it, with its key; the navigation
  buttons' tooltips add their mouse gestures. While the pointer rests on a
  button, the prompt says what it does too. View shows and hides the Status Line, Shelf, Tool Box and
  Command Panel, which give their room to the viewports. Each bar is one
  stop for Tab, and the arrow keys move along it.
- **Selection**: click an object, drag a region, add with Ctrl (⌘ on a
  Mac; a Ctrl-click on a selected object takes it out) and take away with
  Ctrl+Shift (⇧⌘); Select All, None and Invert, Select by Name, and Delete.
  Alt belongs to navigation.
- **Transforms**: Select and Move, Select and Rotate, and Select and
  Uniform Scale. Press on an object and drag; rotating and scaling follow
  the pointer up or down. Restrict moves and rotations to the view's X, Y
  or Z axis or its XY, YZ or ZX plane (F8 goes round the planes), and turn
  in 5° steps with Angle Snap. A single object turns and scales about its
  pivot, several about their shared centre. Shift-drag transforms clones:
  on release, Clone Options asks whether they are copies, instances or
  references, and how many, each set a step further. Edit > Clone clones in
  place, asking the same.
- **Transform gizmo**: with Move, Rotate or Scale on, the selection shows
  a gizmo at its pivot in every viewport: arrows and plane squares for
  Move, rings for Rotate, a triangle for Scale. The chosen constraint shows
  yellow and the handle under the pointer white; drag a handle to move,
  turn or scale along it, which also makes it the constraint. Handles a
  view sees edge-on are left out of it.
- **Modifier stack** (Modify tab): Bend, Taper, Twist, Noise, Skew,
  Stretch, Spherify, FFD 2x2x2, FFD 3x3x3, FFD 4x4x4, Displace, Morph,
  MeshSmooth and UVW Map, and Extrude, Lathe and Bevel for shapes, with
  their classic parameters. A new
  modifier goes just above the current stack entry; switch modifiers off,
  move them up or down, or remove them, and pick any entry, the object at
  the bottom included, to edit its parameters. Deformers work along an
  axis through the object's pivot, optionally within limits; MeshSmooth
  subdivides up to four times and stops before a million faces. An FFD
  fits a lattice of control points, 2, 3 or 4 a side, to the object as it
  reaches the modifier: choose Control Points (1, or the button in its
  rollout; an FFD has no other level, so 2 to 5 only say so) to pick them
  as you pick vertices and move, rotate or scale
  them, and the object bends smoothly inside the lattice; Reset puts them
  back. Displace pushes the object by the brightness of a procedural map,
  or the whole Strength without one, from a Planar, Cylindrical,
  Spherical or Shrink Wrap gizmo fitted to the object, with Decay and
  Luminance Center; the map's own rollout sets its parameters and tiling.
  Both work on shapes too, which stay shapes.
- **Editable meshes**: choose Vertex, Edge, Polygon or Element (1, 2, 4, 5,
  or the Selection rollout in the Modify panel) and a parametric object
  becomes an editable mesh in one undo step, ready to edit; Convert to
  Editable Mesh in the Modifier Stack or the Model menu does the same
  without choosing a level. Select by clicking or dragging a region, with
  what a click would pick highlighted under the pointer; Move, Rotate and
  Scale then work on the selected sub-objects. Edit Geometry offers Delete, Detach, Flip, live Extrude and
  Inset spinners (drag them and watch), Bevel, Weld Selected and Collapse.
  Editable meshes are saved in the scene file as binary mesh data.
- **Shapes**: Line, Rectangle, Circle, Ellipse, Arc, Donut, NGon, Star, Text
  and Helix under Shapes in the Create tab. Drag in a viewport as for objects:
  a rectangle or ellipse from corner to corner, a circle or polygon from its
  centre, an arc from one end to the other and then out to its middle, and
  a donut, star or helix with a further click for each further size. Line
  places a knot at each click (Initial Type) or pulls a curve's handles out
  as you drag (Drag Type); a click on the first knot closes the line, and
  right-click or Esc ends it. Shapes draw as lines in every viewport, white
  while selected. Every shape has Rendering (Renderable, Thickness, Sides,
  Angle) and Interpolation (Steps, Optimize, Adaptive) rollouts.
- **Editable splines**: choose Vertex, Segment or Spline (1, 2, 3, or the
  Selection rollout) and a shape becomes an editable spline, its modifiers
  kept; Convert to Editable Spline (Modifier Stack or Model menu) does the
  same. Knots are Corner, Smooth, Bezier or Bezier Corner. Move, Rotate and
  Scale work on the selected sub-objects, and a selected Bezier knot shows
  green handles to drag (a Bezier knot keeps its two in line and as long as
  each other). Geometry: Attach (click shapes to join their splines to this
  one), Refine (click a segment to add a vertex without moving the curve),
  Weld, Break, Make First and Delete for vertices, Divide and Delete for
  segments, and Outline (with Center), Close, Reverse, Detach and Delete for
  splines. Editable splines are saved in the scene file, knot by knot.
- **Shape modifiers**: Extrude (Amount, Segments, Cap Start and Cap End,
  Smooth), Lathe (Degrees, Segments, Weld Core, Flip Normals, Direction X,
  Y or Z, Align Min, Center or Max, and caps when it turns less than all
  the way) and Bevel (Start Outline and up to three levels of Height and
  Outline) make meshes of shapes. Closed splines fill the classic way: a
  spline inside an odd number of others is a hole. Deformers bend shapes
  as shapes, and a mesh modifier above a shape fills it flat first.
- **Text**: click to place it, centred where you click; its Text box takes
  several lines (Enter starts a line; the text is taken when you leave the
  box, tabs and other control characters as spaces), Size is the font's em, Kerning and Leading add space between
  characters and lines, and Align sets the lines left, centred or right.
  The font is built in: Shumbark Sans, the outlines of DejaVu Sans 2.37 for
  Latin, Latin-1 and Latin Extended-A (Czech included), under the free
  Bitstream Vera and Arev licences (LICENSES/DejaVu-Fonts.txt); characters
  it lacks show as a question mark. Extrude or Bevel it for solid letters;
  a letter whose cedilla or ogonek crosses it (Ç, ş, ę, Ų and the like) is
  one outline, so it fills and extrudes as one solid.
- **Renderable shapes**: with Renderable on, a shape renders and exports as
  a tube Thickness across, with Sides sides turned by Angle.
- **Lofts** (Create > Compound > Loft): select a shape for the path, choose
  Loft, then Get Shape and click the section shapes (or the other way round
  with Get Path). Each shape stands at Path per cent along the path, the
  skin blending from one to the next; Move, Copy or Instance says whether
  the loft takes the shapes away, copies them, or copies them and follows
  their later edits. Skin Parameters set the steps, caps, contour, banking
  and smoothing; the Shapes rollout moves or deletes each section; Scale
  and Twist deformations follow curves you edit in their own windows.
- **Booleans** (Create > Compound > Boolean): select operand A, choose
  Boolean, then Pick Operand B and click the other object. A becomes a
  boolean of the two, keeping its name, place and material; Move takes B
  out of the scene, Copy leaves it. The operation (Union, Intersection,
  Subtraction A-B or B-A) can change or be keyed later in the Modify tab,
  and a boolean can be picked as an operand of the next. Operands should
  be closed solids of at most 5,000 faces each; faces bent out of their
  plane and mirrored operands cut as they show, and a boolean that would
  take more than a few seconds to work out stops and says so. Made at a
  frame where A is animated, A keeps its keys and their out-of-range types.
- **Lights**: Target Spot, Free Spot, Target Direct, Free Direct, Target
  Area, Free Area, Omni and Daylight
  under Lights in the Create tab (or the Model menu). Click in a viewport to
  place a free one where you click, ten grid squares in front of the
  construction plane (or halfway to the eye, if that is nearer), shining
  into it; drag for a target one, from where it stands to the target on the
  plane that it then always shines at. Each has
  On, Color, Kelvin (a colour temperature that tints the colour: 6500
  leaves it as it is, lower is warmer), Units, Intensity, Multiplier and
  Cast Shadows (General Parameters). Units give its strength by the classic
  Multiplier, or as Intensity in real units: candela (the light of its
  brightest direction) or lumens (all the light it gives; a spot light's
  go into its cone), or lux for a direct light, which the Multiplier then
  dims. A light in real units falls off with the square of the distance in
  metres, whatever its Decay, as a real one does, and a camera exposure
  (EV) shows it as a camera would; changing between candela and lumens
  keeps it as bright. For renders each light also has Shadow Map Size and
  Sample Range (Shadow Parameters), which softens shadow edges, and Light
  Radius (omni and spot) or Spread in degrees (direct): the size the light
  shines from, which softens its shadows in both renderers as a real
  lamp's or the sun's do, sharp where objects touch and softer further
  away (area lights and the sun soften by their own size); a spot light
  also has Hotspot and Falloff, and a
  selected spot shows its cones. Omni and spot lights fade with distance
  only when their Decay (Attenuation) is Inverse or Inverse Square, and then
  only beyond Decay Start. An area light shines from one side of its Width
  by Length panel (Area Light Parameters), as a lit panel or a softbox does:
  it gives as much light as an Inverse Square light lighting a white surface
  fully at Decay Start, so a larger panel softens its shadows without giving
  more light, and its light falls off with distance as a panel's does. Show
  in Renders shows its glowing face where a render sees it (mirrors always
  do). The viewports and the scanline renderer light with it as a spot light
  shining across a half turn from the panel's middle; the Path Tracer shines
  it from the whole panel. A Daylight is the sun and the clear sky round
  it in real units, the sun in lux and the sky in candela per square
  metre. Place it anywhere (its icon shows the way its light goes): the
  sun stands where a latitude, a month and day and an hour of solar time
  put it, or where an azimuth and an altitude say (Manual), with north
  along +Y turned by North Direction, and its light reddens and weakens
  low in the sky as it crosses more air (Turbidity sets the haze). Its
  Sky lights the scene and shows behind the objects in place of the
  background colour or the environment's sky. The first Daylight in a
  scene sets Render Setup to a camera exposure of EV 15 and AgX tone
  mapping, as a sunny day needs, and the viewports follow that exposure.
  The Path Tracer shines the sun from its half-degree disc. Omni and spot
  lights can shine by a light profile (Light Profile > Choose Profile…):
  an IES file of a real fixture, chosen through the Branespace dialog and
  saved in the scene, which shapes the light in renders as the fixture
  measured it. Its brightest direction gets the light's intensity, a light
  in candela or lumens takes the file's own, and on a spot light the
  profile takes the place of the cone; the viewports show the light
  without it. This release reads type C photometry, which nearly every
  luminaire's file has, and leaves a lamp's tilt out. Hidden lights
  still shine. Once the scene has a
  light, or a sky that lights it, the viewports and renders use those
  instead of the default lights.
- **Dummies**: Dummy under Helpers in the Create tab (or the Model menu).
  Click in a viewport to place one on the construction plane, a box as
  wide as its Size every way. A dummy never renders; it is there for other
  objects to hang from, to move, turn or animate them together.
- **Cameras**: Target and Free under Cameras in the Create tab, or Model >
  Create Camera From View (Ctrl+C, ⌘C on a Mac), which matches the
  Perspective view. A camera has a horizontal field of view and a target
  distance; a target camera, made by a drag like a target light, looks at
  its target wherever either moves and sees out to it. A target goes with
  its light or camera: deleting or cloning either takes both. Show a camera in a viewport from the viewport's label menu or
  with C; wheel zoom, pan and arc rotate then move the camera, one undo
  step per drag. A selected camera shows its field of view.
- **Materials**: the Material Editor (M) has six sample slots and the
  rollouts Presets, Basic Parameters (Diffuse colour, Specular Level,
  Glossiness, Self-Illumination, Opacity and Metalness), Reflection and
  Refraction (with an Absorption Color that light inside glass or water
  turns to after the Absorption Depth, in scene units), Coat and Sheen, and
  Maps. Coat lays a clear varnish over the surface, with its own Coat
  Glossiness; Sheen gives cloth a soft light at grazing angles in its Sheen
  Color. Presets fills the slot's material with one of twenty ready-made
  ones, each shown as a swatch: Clear and Frosted Glass, Water, Diamond,
  Chrome, Mirror, Gold, Copper, Brushed Aluminium, Car Paint, Glossy and
  Matte Plastic, Rubber, Wall Paint, Glazed Ceramic, Polished Marble,
  Varnished Wood, Concrete, Brick and Velvet, as one undo step; a material
  still named "Material #n" takes the preset's name, one you named keeps
  yours. Assign to Selection puts the active slot's material on
  the selected objects; Get from Selection takes an object's material into
  the slot. Slots whose material is in the scene have white corners, and
  editing them changes the objects at once, as an undo step. Materials >
  Remove Material from Selection takes them off again. The scene keeps
  the materials its objects wear; the slots belong to the window and are
  not saved.
- **Multi/Sub-Object materials**: the Material Editor's Multi/Sub-Object
  button turns the slot's material into one that shows a sub-material per
  material ID; Set Number says how many, and each ID takes a scene material
  or another slot's (which then joins the scene); a Multi/Sub-Object that
  joins the scene brings the sub-materials only the slots still hold. Faces
  whose ID is past the last wrap round, and an ID with no material shows the
  wire colour. Every face has an ID: a box's sides are 1 to 6, other
  objects 1. Edit Mesh sets them on the selected polygons (Set ID) and
  selects by them (Select ID); the Material modifier gives a whole object
  one ID. Extrusions, MeshSmooth and booleans keep the IDs of the faces
  they come from; exports carry one part per sub-material.
- **Maps**: the Diffuse Color, Glossiness, Metalness, Self-Illumination,
  Opacity, Bump and Normal channels each take a Bitmap or a procedural
  Checker, Noise, Gradient, Bricks, Marble or Wood map (Normal a bitmap
  only), with its own parameters and U and V tiling, and an amount for how
  strongly it shows. Glossiness and Metalness maps set those values, white
  full, blended with the material's own below full amount; a
  Self-Illumination map colours the glow; an Opacity map cuts the surface
  away where it is darker than half, its shadows too, as leaves and fences
  need; a Normal map bends the surface by the directions its picture holds
  (Flip Green (Y) for maps whose green points down) and takes the place of a Bump
  map. A bitmap in a channel that reads levels can read one channel of its
  picture (Mono Channel) and Invert it. Glossiness and Metalness maps show
  in renders and the sample slots, the others in the viewports too. A
  bitmap's picture (PNG, JPEG, WebP, GIF, BMP or AVIF) is chosen in
  Branespace's dialog and kept, as chosen, inside the scene file.
  Objects come with mapping coordinates: primitives their natural ones and
  editable meshes a box projection. The UVW Map modifier sets planar,
  cylindrical (with caps), spherical or box mapping with tiling instead;
  deformers above it keep its coordinates, and MeshSmooth goes back to box
  mapping.
- **Unwrap UVW** (a modifier): lays a map onto a complex model by hand.
  It passes on the mapping it receives until you edit it. Collapse and
  Convert to Editable Mesh keep the mapping a UVW Map or Unwrap UVW gave,
  on an Unwrap UVW over the new mesh. Flatten Mapping
  (in the modifier's rollout or the window) cuts the mesh into charts of
  faces within Angle of each other, lays each flat and packs them into the
  0-1 square with Spacing between them. Edit UVWs opens a window that draws
  the coordinates over the object's Diffuse Color map, the seams (open
  edges) in green. Select vertices, edges or faces: click one (Shift adds,
  Ctrl or Cmd takes away) or drag across empty space to select by area, and
  drag the selection to move it; vertices and edges carry every face that
  shares them, while moved faces come away from the rest. Rotate, Mirror and
  Scale turn the selection about its middle, Planar Map projects selected
  faces flat, and Select Element grows the selection to whole islands. Weld
  Selected joins the selected vertices of one model vertex across a seam;
  Stitch Selected brings the island across a seam to the selected open
  edges, turned and scaled to fit, and welds them; Relax evens out
  stretching (the selection, or everything, by Iterations and Amount,
  optionally keeping the boundary fixed). Break Selected cuts seams along a
  run of selected shared edges, and Unfold lays islands flat (those the
  selection touches, or all of them) keeping their angles, so a closed
  surface opens along its cuts; it says when an island has no seam to open
  from, or when faces fold over where too few seams are cut, or when an island
  is too large to unfold at once (Break it into smaller ones). Pin Selected
  keeps the selected vertices (drawn yellow) where they are when Unfold or
  Relax runs: two pins or more on an island hold it in place and set its
  size, one keeps its vertex where it was; Unpin Selected lets go. Checker
  shows the object checkered in the viewports while the window is open, and
  Stretch colours the faces by how far the mapping stretches them against
  the mesh's own scale, from blue (even) to red (twice over or more). Save
  Template saves the 0-1 square as a PNG to paint a texture over, at the
  width and height you give, its faces left clear, filled grey or coloured
  by their stretch, its edges white or black (the seams twice as thick), on
  a clear, black or white background. The wheel
  zooms and a middle or Alt drag pans. Every change is one undo step (undo
  and redo work from inside the window too) and is saved in the scene, pins
  included. If the faces below it change (a MeshSmooth added under it, or
  other segments), the modifier says so and Reset UVWs or Flatten Mapping
  starts again.
- **Morph** (a modifier): blends the mesh towards other shapes of it, such
  as a face's expressions. Pick Object, then click an object with as many
  vertices as the mesh the Morph receives (a copy edited by its vertices,
  say): it becomes a channel, named after it, which keeps how far it moves
  each vertex, so the object it came from may go. Each channel's amount, in
  percent from -100 to 200, adds its share of the move; amounts key like any
  parameter, and Track View names them by their channels. Delete takes a
  channel out, its keys with it. A channel made for a mesh with other
  vertices is left out, and the modifier says so. Up to 100 channels.
- **Reflection and refraction**: Reflection turns a surface into a mirror,
  sharp at full Glossiness and blurred below it. In renders, each
  reflective object mirrors the other objects and the environment, seen
  from the middle of its bounding box, one bounce deep. Refraction makes
  glass that bends what lies behind it by the Index of Refraction, tinted
  by the diffuse colour's hue, so grey gives clear glass. Metals mirror the
  environment. Viewports show reflections of the sky, or of a neutral
  studio gradient when the scene has none, and show refractive objects
  see-through.
- **Animation**: the time slider under the viewports spans the active time
  segment and carries the current frame. Drag along it, type a frame, or
  use Go to Start (Home), Previous and Next Frame (, and .), Go to End (End)
  and Play (/), which loops in real time at the scene's frame rate. With
  Auto Key on (N), the active viewport is framed in red and every change to
  an object's position, rotation, scale, parameters or modifier parameters
  becomes a key at the current frame; at any frame but 0, a value's first
  key also keys frame 0 with the value it had. With Auto Key off, changing
  a value that has keys moves all of them by the change. Between keys,
  values follow the keys' tangents (see Track View); switches and choices
  hold. The track bar marks the selection's keys: drag a mark to move those
  keys, or right-click it to delete them or to give them Smooth, Linear,
  Step, Fast or Slow tangents. Values with a key
  at the current frame show in red in the Command Panel. Animation > Time
  Configuration sets the frame rate (NTSC, PAL, Film or a custom rate) and
  the active time segment. Keys and the time settings are saved with the
  scene.
- **Track View** (Animation > Track View, or its button in the status line
  or the Animation shelf): the animated objects and their tracks in a tree, beside a
  dope sheet of their keys or their function curves, under a time ruler you
  drag to change the current frame. In the dope sheet, click a key to
  select it (Ctrl or ⌘ adds or takes away) or drag across the lanes to
  select the keys inside; an object's row stands for all its keys at a
  frame. Drag keys to move them in time, with Shift to copy them, or with
  Scale Keys to scale their times about the current frame. Function Curves
  draws the chosen tracks' numbers over time, X, Y and Z in red, green and
  blue: drag keys in time and value (Shift keeps to one of the two), and
  drag a selected key's tangent handles to shape the curve, both sides
  together unless you hold Shift. Each key has an In and an Out tangent,
  set for the selected keys from the toolbar: Smooth runs on through the
  key (level at the first and last), Linear heads straight for the
  neighbouring key, Step holds the value until the next key, Fast leaves
  and arrives quickly, Slow eases out and in, and Custom keeps the slopes
  you give it. Key Info shows one key in full: its place in its track with
  arrows to the previous and next key, its time, its value number by
  number, its tangents and the slopes of Custom ones. The wheel zooms (in
  Function Curves, with Shift in value only) and Zoom Extents fits the
  keys. Undo, Redo and Delete work inside the window, every edit is an undo
  step of its own, and tangents are saved with the keys. Scenes saved by
  0.0.11 open with their keys as they were. Out-of-Range Types sets what the
  chosen tracks (or the tracks of the selected keys) do before their first
  key and after their last: Constant, Cycle, Loop (blending back to the
  start), Ping Pong, Linear or Relative Repeat; Function Curves draws them
  past the keys, and they are saved with the keys.
- **Hierarchies**: Select and Link (the status line's Link button, or Edit >
  Select and Link): press on an object, or on the selection, drag to the
  object it should hang from and let go there; a line follows the pointer
  and the prompt names the parent under it. Unlink Selection lets the selected
  objects hang from nothing again. An object that hangs from another
  follows it wherever it moves, turns, scales or is animated to, in the
  viewports, renders and exports. Linking and unlinking keep each object
  where it stands, keys included: its keys are carried into the new
  parent's space, so while the parents keep still the object moves exactly
  as before, and a spin stays a spin. Links never become keys, whatever
  Auto Key says, and a link that would loop is refused. Moving, turning or
  scaling a selection moves the objects whose parents are not selected, and
  the rest follow. Deleting an object lets what hung from it hang from the
  next object above, where it stands; copies hang where their originals
  hang, or from the copy of a parent copied with them. The Transform
  rollout's values are relative to the parent, and says so. Select by Name
  (Display Subtree) and Track View list objects under the objects they
  hang from.
- **Pivots** (Hierarchy tab, Adjust Pivot): Affect Pivot Only makes Move
  and Rotate change only the selection's pivots, leaving the geometry and
  what hangs from it where they stand; Affect Object Only makes Move, Rotate
  and Scale change only the geometry, about its pivot, which stays, as do
  the children. Alignment centres the pivot on the geometry (Center to
  Object), or the geometry on the pivot (Center to Pivot), and turns either
  to the other's axes or to the world's; Reset Pivot puts the pivot back at
  the geometry's own centre and axes. Pivot changes never key: an animated
  pivot's keys move with it. Leaving the Hierarchy tab turns both modes
  off. Link Info says what the selected object hangs from and how many
  objects hang from it.
- **Groups** (Group menu): Group… gathers the selection under a new closed
  group head, named in a dialog, at the middle of its geometry and turned
  with the world. A click on any member then selects the whole group,
  which moves, turns, scales, hides, copies and deletes as one; the status
  line counts it as one group. Open lets its members be picked one by one
  and shows the group as a pink box, which a click selects; Close makes it
  one object again. Attach waits for a click on the group the selection
  should join, Detach takes selected members out of an open group, Ungroup
  takes the head away and Explode takes away every group inside as well,
  each object staying where it stands. A group whose members all leave
  goes too.
- **Motion** (Motion tab): Assign Controller gives the selected object a
  Path controller for its position or Look At for its rotation instead of
  its own keys, which wait until the controller goes. Path stands the
  object % Along Path of a shape (keyed 0 to 100 over the active time
  segment when assigned), segment by segment or at Constant Velocity, and
  with Follow turns it along the path and with Bank leans it into the turns.
  Look At turns the chosen axis towards a target, with Roll. Pick Path and
  Pick Target choose another object; a controller that would loop is
  refused, and deleting what it places by leaves the object where it stood.
  Track View lists % Along Path and Roll with the other tracks.
- **Instances and references**: an instance shares its object and its
  modifiers with the objects it was cloned with, a reference only its
  object: change the parameters (or the modifiers) of any of them and the
  others follow, each keeping its own transform, name, colour and material.
  Make Unique (Modify tab) ends the sharing.
- **Tools** (Tools menu): Mirror flips the selection, or clones of it,
  through its centre along an axis or a plane, with an offset; Array clones
  it in one, two or three dimensions, each copy moved, turned and scaled
  from the one before; Align lines it up with an object you click, by
  minimum, centre, pivot or maximum on the axes you choose, and can turn
  and scale it to match; Snapshot leaves still copies (or editable meshes)
  where it stands at this frame or over a range; the Spacing Tool stands
  copies evenly along a path you click. Mirror, Array, Align and the
  Spacing Tool show the result while their dialog is open, as one undo
  step. Named Selection Sets keeps selections under names, saved in the
  scene.
- **Bones and IK**: Bones under Systems in the Create tab (or the Model
  menu) makes a chain a click at a time, each bone linked to the one before;
  a right-click ends it. With IK on (the status line's IK button), moving the
  end of a chain turns its joints after it, rigid parts that never stretch.
  The Hierarchy tab sets each joint's active and limited axes, marks
  terminators where chains end, binds a chain's end to an object to follow,
  and Apply IK keys the chain at every frame of a range as it follows.
- **Skin** (Modify tab): Add Skin binds a mesh where it stands, and Add Bone
  then takes the bones (or any objects) it should bend with, each bound
  where it stands. Every vertex follows the bones whose envelopes reach it,
  fully within Inner of a bone and fading out by Outer, or the nearest bone
  alone; as the bones turn, by hand, by keys or by IK, the mesh bends with
  them in the viewports, renders and exports. Collapsing or converting a
  skinned (or rippled) object bakes what the viewports show, and deleting a
  bone lets go of it. A skin imported from glTF keeps the file's weights in
  place of the envelopes (a vertex whose bones all went follows the
  envelopes, which an import sizes to the model); Use Envelopes goes back
  to them.
- **Particle systems** (Create > Particles): Spray and Snow. Click to
  place the emitter (it stands above the construction plane, emitting down
  its arrow); from Start on, Count particles are born over each Life frames
  and each lives Life frames, at Speed units a frame, Variation spreading
  their speed and direction, Seed choosing their places. Spray's drops are
  slim tetrahedra along their flight, Snow's flakes six-pointed stars that
  Tumble turns. Any frame shows at once, in viewports, renders, frame
  sequences and exports; particles start from where the emitter stands now.
  Convert to Editable Mesh leaves a particle system as it is; Snapshot with
  Mesh keeps its particles as they stand.
- **Space warps** (Create > Space Warps): Gravity and Wind push bound
  particles along their arrow (Strength 1 is 0.1 units a frame per frame;
  Wind's Turbulence shakes each particle its own way), a Deflector bounces
  them off its rectangle by Bounce (particles that can no longer leave it
  rest on it, sliding as the other forces push them, until they slide off
  its edge), and Ripple and Wave
  lift the surfaces of
  bound objects in rings or lines (Amplitude, Wave Length, Phase, Decay; key
  Phase to make them run). Bind the selected object with Bind to Space Warp
  (in the status line, or its Modify tab's Space Warps rollout) and a click
  on the warp, and Unbind it in the rollout; deleting a space warp unbinds
  what it acted on.
- **Rendering** (Rendering menu): Render (Shift+Q or F9) draws the active
  viewport into the Rendered Frame window, with shadows from lights that
  cast them and smooth edges; Save Image exports a PNG, confirmed in
  Branespace. Render Setup's Time Output renders the current frame, the
  active time segment or a range, every Nth frame; a sequence draws frame by
  frame with its progress and Cancel in the window, which then shows any of
  its frames on a slider and saves them all as PNG images in one ZIP
  archive (Save Frames) or as a WebM video at the scene's frame rate (Save
  Video, VP9 or VP8, where the browser can encode video). A viewport looking through a camera follows the
  camera's keys. Render Setup's Quality (Draft, Low, Medium, High or Extra
  High) fills the settings that trade time for quality: the Path Tracer's
  noise threshold, samples, bounces and noise filter, and the scanline renderer's
  antialiasing, ambient occlusion and Shadow maps, which make every light's
  shadow map half, double or four times the size it sets; changing one of
  them shows Custom. Render Setup (F10) also sets the output size, shadows,
  antialiasing (up to four times the pixels each way, as the size allows),
  a transparent background, tone mapping (None, Neutral, AgX or Filmic)
  with an exposure in stops, a camera exposure in EV (at ISO 100) for
  light in real units, Glare (a share of the light, in percent, spreading
  round bright light as it does in a lens; 0 for none), and ambient occlusion, which darkens creases
  and contacts within a radius (worked out from the scene's size unless
  you set one) at a strength. Environment (8) sets the background colour,
  a sky (its zenith, horizon and ground colours), which can light the
  scene at a level, or an HDRI: a Radiance .hdr picture of a place, chosen
  through the Branespace dialog, turned and scaled, which lights the scene
  (the Path Tracer picks its bright parts most, a small sun among them); a
  picture this release cannot read shows as none, and Environment says
  so. Reflections mirror what
  it shows. It also sets fog for Perspective and
  camera renders (linear from Near to Far, or exponential towards Far, its
  colour behind the objects), and the ambient light. Both are saved with
  the scene. A render keeps the width the viewport shows, so another output
  shape shows more or less height. A direct light's or a Daylight's shadow
  map in scanline renders covers what the camera sees of the scene, so
  large scenes keep the detail of their sun shadows (scenes with
  reflections keep a map of all of it).
- **Path Tracer** (Render Setup > Renderer): instead of the Scanline
  renderer, Render can trace the light through the scene, bouncing up to
  Bounces times: every light casts shadows, softened by its Light Radius,
  Spread or panel, light bounces off surfaces onto others in their colour,
  glossy surfaces reflect and highlight as the materials say, glass refracts
  (frosted as its Glossiness is low, as in scanline renders), catches the
  lights' highlights and lets light through its shadow, fog lies over
  Perspective and camera views as in scanline renders, maps in every
  channel, coats and sheen show as they do there, absorbing glass and water
  darken by how far light travels inside them, rough metals keep the light
  that bounces between their facets, self-illuminated surfaces are lights too (a glowing
  panel lights a room, with soft shadows), and a sky that lights the scene
  lights it from the sky, the ambient light from everywhere. Noise filter
  (on at first) smooths the noise left in the picture, guided by the
  surfaces' colours, angles and depths and less as samples come in. Depth
  of field blurs what lies off a Perspective or camera view's target, as a
  36 mm film camera's lens does at the F-stop you set (generic units count
  as inches, so open the stop or work closer for more blur). The picture
  refines in the Rendered Frame
  window, the samples so far and Stop under it, until it has its Samples
  per pixel or its Time limit, each pixel stopping once the noise left in
  it is below the Noise threshold (Medium's 0.02; 0 refines every pixel to
  its samples, as scenes from before 0.0.44 do), the window showing how
  many pixels still refine. It seeks light from each light as often as its
  share of the light, so a sun beside a few lamps gets most of the shadow
  rays, and it holds back the rare bright specks (fireflies) that diffuse
  surfaces gather by way of others, while light seen directly and each
  surface's own direct light stay as bright as they are. Stop keeps the picture, which Save Image
  exports as for any render. The Studio stays usable while it traces, and
  the trace keeps its pace while the Studio is hidden or covered. A range of
  frames (Time Output) traces each frame in turn to its samples or time,
  each refining in the window; Cancel, or closing the window, ends the
  frame under way, keeping it (one stopped before its first sample is left
  out), and renders no more.
- **Import** (File > Import…): OBJ, STL (binary or text), glTF 2.0
  (`.glb`, or `.gltf` with its data embedded), `.3ds` and SVG files. Choose the
  file in Branespace's dialog, check what it holds, pick its up axis (Y up
  suits most OBJ and glTF files, Z up most STL and `.3ds` files) and a
  scale, and its objects join the scene as editable meshes, selected, in
  one undo step. Polygons stay polygons, smoothing comes from the file's
  smoothing groups or normals, objects keep the transforms the file gives
  them, and glTF and `.3ds` materials, lights (`.3ds`) and cameras come
  along. glTF materials bring their textures as bitmap maps (base colour,
  metal and roughness, normals, glow and alpha masks), their texture
  coordinates on an Unwrap UVW, and their clear coat, sheen, transmission,
  volume and index of refraction. glTF objects keep the tree they hang in; a node with nothing of
  its own to show but something hanging from it, or with several parts,
  becomes a dummy. glTF's first animation keys the objects it moves from the
  time segment's start, at the scene's frame rate (every few frames for a
  clip of more than 10,000; the segment grows to hold it, up to frame
  1,000,000), what it holds
  still set rather than keyed; skinned meshes come with their bones (dummies
  where nothing else stands for them) and their weights; and morph targets
  become a Morph's channels, with their names, weights and how the weights
  move. Other animations, data in separate files (pictures among them),
  compressed geometry and textures, ambient occlusion maps, and texture
  offsets, turns and mirroring are left out, as is an animation channel,
  skin or morph target the file holds in a form that cannot be read or
  that reaches beyond the scene's limits, and the Studio says what was. An SVG drawing's
  paths, rectangles, circles, ellipses, lines and polygons become editable
  splines, lying on the ground (Z up) or standing up (Y up), one SVG unit to
  one scene unit at a scale of 1; text, pictures and `<use>` copies are
  left out.
- **Export** (File > Export…): glTF binary (`.glb`), glTF text (`.gltf`,
  data embedded), OBJ or binary STL, of the shown objects or the shown
  selected ones, through Branespace's export dialog. glTF keeps transforms,
  links (dummies and group heads become nodes of their own; geometry apart
  from its pivot is written where it sits), materials (with the PNG and
  JPEG bitmaps glTF reads as they are: base colour, metal and roughness as
  imports make them, normals, glow and alpha masks, with texture
  coordinates; and coats, sheen, transmission, volume and index of
  refraction),
  cameras, how the objects move over the time segment (sampled at every
  frame, or every few frames for a segment of more than 10,000), skins (the
  mesh where it was bound, its bones and each vertex's four strongest
  weights) and Morph targets (a Morph at the top of a stack goes as targets
  on the mesh it receives, named, its amounts as the weights and keyed
  amounts in the animation), with Y up and one unit as one meter; an object exported
  without its parent stands where it stands in the world. OBJ writes
  normals and smoothing groups, Y or Z up; STL writes triangles, Z up.
  Lights are not exported. A shape exports as a mesh once a modifier made
  one of it, or as its tubes with Renderable on. Text formats can also be
  copied to the clipboard.
- **Transform rollout** (Modify tab): position, rotation and scale of the
  selected object as spinners, relative to its parent when it hangs from
  one.
- **Hold and Fetch** (Edit menu): keep the scene in memory and bring it
  back later, as one undo step.
- **Hide and Freeze** (View menu): hide the selection or everything else,
  freeze the selection so it stays visible in grey but cannot be picked,
  and bring all back.
- **Undo and Redo** of every change, each step named in the Edit menu. A
  spinner drag or a transform is one step, and undo brings the selection
  back.
- **Grid snap**: snap creation and moves to the home grid's points.
- **Shading per viewport**: Smooth + Highlights, Facets + Highlights or
  Wireframe, and Edged Faces. Orthographic views start as wireframes and
  Perspective shaded, with default lights that follow each view until the
  scene has lights. Objects show their material, or else their colour, and
  a sky that lights the scene shows as light from above and the ground.
- **Path Traced viewport** (a viewport's label menu, or View > Path
  Traced): one viewport at a time shows the Path Tracer's picture in place
  of its shading, refining while the scene stands still to Render Setup's
  samples, time limit or noise threshold, with its noise filter, exposure
  and glare; the line at its foot says how far it has come. The selection's
  brackets, the transform gizmo and the icons of lights and cameras stay
  drawn over it, so you can work in the picture. A change to a material, a
  light, the sky or Render Setup starts it over at once; while changes keep
  coming, as when you drag a spinner or move the view, it traces a quarter
  of the pixels, and the whole picture once they stop. While you move
  objects or change their shape the viewport shows its ordinary shading,
  and the picture comes back when you let go. Playback shows ordinary
  shading too, and a render pauses it. The picture has a pixel for each of
  the viewport's screen points, so a larger viewport takes longer.
- **Working with an agent**. AI > Open Conversation gives the agent access
  to this document. It can inspect the scene, stage a preview and read it back
  while you review it. Each page of the description gives the exact names of
  the objects shown and the offset for the next page. For a multipart piece,
  its main object can carry the piece name and its separately named parts can
  move with it through parent links. For manual use, copy
  the scene's description from File > Apply Changes… or use File > Export
  Scene Description. Paste the resulting change set into the window or choose
  its file. The window lists every change in plain words,
  group by group, from comparing the scene before and after, flags what is not
  as the agent read it or what was limited to its range, and says why a group
  cannot apply. Show Result shows the scene with and without what is ticked,
  in every viewport, Path Traced too; until the window closes nothing else can
  change the scene, while you can still look around and move in time. Apply
  makes what is ticked one undo step and sets no animation keys. A change set
  holds data only, and the description holds names and values but no meshes or
  pictures.
- **Main menu**: File, Edit, Tools, Group, View, Model, Animation,
  Materials, Rendering and Help, a line a row; a menu longer than the room
  under it scrolls. Once a menu is open, moving the pointer over another title
  opens that one, and the arrow keys move between menus.
- **Viewports**: Top, Front, Left and Perspective on a home grid, any of
  them switchable to Top, Bottom, Front, Back, Left, Right or Perspective,
  with Single View and Four Views and Zoom Extents All (in the tool box and
  the View menu). Drag the splitters between the four (or the knob where
  they cross, for both) to make some larger than others; a double-click
  puts them back.
- **Navigation**, whatever tool is on, with the Alt drags many modellers
  share: Alt (⌥) + drag orbits (Arc Rotate, in Perspective), Alt +
  middle-drag pans and Alt + right-drag zooms (right or up zooms in). The
  wheel zooms about the cursor and a middle drag alone pans, as in the
  classic modeller. Without a middle button, Shift+Alt (⇧⌥) + drag pans;
  on a Mac ⌥⌘ + drag pans too, and ⌃⌥ + drag zooms without a right button.
  Shift held as a middle-button drag starts, or with the tool box's Pan View
  or Arc Rotate, keeps the drag to one direction; Shift + drag alone stays
  the transform tools' copy. Zoom, Pan View and Arc Rotate in the tool box
  work with the left button alone.
- **Windows**: every window resizes from its edges and corners, and the
  dialogs move by their title bars as the floating windows do. Edit UVWs'
  view, Track View's editors, the rendered frame and the loft curves grow
  with their windows.
- **Scene files**: New, Open, Save, Save As and Export Scene Description
  (JSON). Scene Settings edits the scene name, units and grid spacing.
  Imported files are read once and never written back. A scene with links
  or pivots apart from their geometry is saved as scene version 2, which
  0.0.12 and earlier refuse to open rather than show its objects in the
  wrong place; one with controllers or targets as version 3, which 0.0.14
  and earlier refuse for the same reason; other scenes stay version 1.
- **System Check** (Help menu): measured facts about the browser, the
  graphics (whether the Path Tracer can run, and WebGPU) and the background
  worker.

## Requirements

- Branespace Core with the bridge v6 workspace profile for installed apps
  (physical files, packaged workers and live document previews). The AI
  menu also needs a Branespace that lets an app open its own conversation.
- For scene cards in a conversation: a Branespace with tool-result cards, a
  model that can call tools, and the Shumbark scene tool granted to the
  conversation's profile.
- For file cards: a Branespace with contextual bridge version 7 (file
  previews in related cards).
- A browser with WebGL2. Chromium-based browsers are the primary target;
  Safari and Firefox are not yet verified.

## Using it

Install, enable and activate the plugin, then open **+ View** >
**Installed modules** > **Shumbark Studio 3D** and confirm the exact
release Branespace shows you.

Scenes are `.shumbark` files on your computer, or on any file system your
browser can reach. Every Open, Save, Save As and Export is confirmed in a
Branespace dialog; the Studio cannot read or write a file by itself.

- Browsers that can write back to a chosen file save in place.
- Other browsers download a copy instead. The Studio then says
  "Downloaded a copy", never "Saved", and the file you opened stays as it
  was.

The Studio stores nothing in Branespace: no records, no uploads and no
artifacts. Closing or refreshing the view discards unsaved changes, and the
status bar shows when there are some.

### Scenes in a conversation

After installing this release, grant the Shumbark scene tool
(`shumbark_show_scene`) to the profile a conversation uses. Then ask for a
scene in your own words. The Agent writes it as a change set on an empty
scene (objects, lights, a camera, materials and presets, modifiers and the
environment); the tool checks it with the Studio's own kinds, parameters and
ranges and, when something is wrong, hands the Agent every problem with the
valid keys so it can correct itself. A scene that passes opens as a card
beside the conversation, live and read-only, built by the Studio's own
operations. Branespace keeps the card's snapshot (the change set, at most
30 KB) with the conversation, as it keeps any tool result card; the tool
itself reads and writes nothing and sends nothing anywhere.

### Saved scene files in a conversation

When a conversation holds a `.shumbark` file (you attached it, or you
approved the Agent's request to read it), its card can show the scene in 3D.
The first such card opens in 3D; the card header and its particle menu switch
between Text and 3D, only one card shows 3D at a time, and the browser
remembers the choice for each conversation and file version. Branespace hands
the card only that exact saved file (up to 16 MiB), after checking its type,
suffix, signature and size; the card reads it once and cannot change it.
Sending the file to a model still needs its own approval.

## Keys and mouse

| Action | Key or mouse |
| --- | --- |
| Open, Save, Save As | Ctrl+O, Ctrl+S, Ctrl+Shift+S (⌘ on a Mac) |
| Undo, Redo | Ctrl+Z, Ctrl+Y (⌘Z, ⇧⌘Z on a Mac) |
| Select Object, Move, Rotate, Scale | Q, W, E, R |
| Restrict to X, Y or Z; go round the XY, YZ and ZX planes | F5, F6, F7; F8 |
| Move, rotate or scale a copy | Shift + drag |
| Clone the selection | Ctrl+V (⌘V on a Mac) |
| Vertex, Edge, Polygon, Element (editable meshes) | 1, 2, 4, 5 |
| Vertex, Segment, Spline (shapes) | 1, 2, 3 |
| Control Points (an FFD that is the current stack entry) | 1 |
| Select All, None, Invert | Ctrl+A, Ctrl+D, Ctrl+I (⌘ on a Mac) |
| Select by Name | H |
| Delete the selection | Delete |
| Snap to grid points, Angle Snap | S, A |
| Wireframe or shaded, Edged Faces (active viewport) | F3, F4 |
| Add to the selection (a click on a selected object takes it out) | Ctrl + click or drag (⌘ on a Mac) |
| Take from the selection | Ctrl+Shift + click or drag (⇧⌘ on a Mac) |
| Square base while creating | Ctrl + drag |
| Cancel creating or moving | Right-click or Esc |
| Maximize Viewport Toggle | Alt+W |
| Top, Front, Left, Perspective, Bottom | T, F, L, P, B |
| Look through the selected (or only) camera | C |
| Create Camera From View | Ctrl+C (⌘C on a Mac) |
| Material Editor | M |
| Render, Render Setup, Environment | Shift+Q or F9, F10, 8 |
| Auto Key | N |
| Play or Stop | / |
| Previous Frame, Next Frame (hold to keep going) | , and . |
| Go to Start, Go to End | Home, End |
| Show or hide the home grid | G |
| Zoom Extents All | Z |
| Zoom | Mouse wheel; Alt + right-drag (⌃⌥ + drag on a Mac); Ctrl+Alt + middle-drag; or Zoom and drag |
| Pan | Middle-button drag; Alt + middle-drag; Shift+Alt + drag (⇧⌥ or ⌥⌘ + drag on a Mac); or Pan View and drag |
| Arc Rotate (Perspective) | Alt + drag (⌥ on a Mac), or Arc Rotate and drag |
| Keep a pan or an arc rotation to one direction | Shift with a middle-button drag or a navigation tool's drag |
| Leave Zoom, Pan View or Arc Rotate | Esc or right-click |

Click a viewport first so the Studio receives the keys. Inside the Studio,
F5 restricts to X and never reloads the page; a browser may still keep F6,
F7 or F10 for itself.

## Privacy and security

The Studio and its scene cards run inside Branespace's sandboxed frames for installed views.
It has no network access and no storage of its own, and it receives files
only through Branespace's trusted dialogs. Its background worker runs
inside the same sandbox and ends when the view closes. Installing a plugin
is still a trust decision: the sandbox reduces what installed code can
reach, but it is not a guarantee against malicious code.

## Development

Use Node 24 for the UI and Python 3.14 with `unittest` and Ruff:

```sh
cd ui && npm ci && npm run build && npm test
python3.14 -I -B scripts/verify.py --ruff /path/to/ruff
```

`scripts/build_manifest.py` generates `plugin.json`. `ui/harness/` runs
the Studio in a plain page with a stand-in for the Branespace host, for
fast loops without Core. Bump the version in `scripts/build_manifest.py`,
`pyproject.toml`, `ui/src/app/version.ts` and this README whenever the
built assets change, then rebuild and activate the new release.

Design notes live in `docs/design/`, and `docs/testing/real-shell-checklist.md`
lists what to try in the real Shell.

## Licence

First-party code is AGPL-3.0-only; see `LICENSE` and `NOTICE` for the
bundled third-party libraries.

## The name

Šumbark is a district of Havířov in the Czech Republic, where the author
grew up and, as a twelve-year-old, learned programming and OpenGL.
