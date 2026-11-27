# Shumbark Studio 3D: real-Shell checklist (0.0.43)

The harness (`ui/harness/studio.html`) stands in for Core's view API but not
for the Shell's sandbox, its content rules, its file dialogs, its worker
policy or its frame. This list checks those first, then takes one quick
look at each release since 0.0.6, the last one tried in the real Shell.
Allow 30 to 40 minutes. Note any step that differs by its number.

Have ready: a small OBJ or glTF file and a PNG picture.

## Before you start

1. Install, enable and activate the plugin, then open **+ View** >
   **Installed modules** > **Shumbark Studio 3D**. Help > About should say
   0.0.43.

## A. What only the Shell shows

- **A1 Frame.** Menus, the band under them (the status line's groups and
  the shelf with its buttons under its tabs; the status line's buttons in
  two rows and the shelf beside them where the frame is at least about
  1,050 pixels wide), the
  tool box, four viewports with their grids, the Command Panel, the time bar
  and the status bar all show, and nothing is cut off at the bottom. Note
  the frame's width.
- **A2 Skin.** Switch the Shell between light and dark: the Studio's bars
  and panels follow; the viewports stay grey.
- **A3 System Check** (Help menu): WebGL2 present, the background worker
  ready, and the viewport size.
- **A4 Keys in the frame.** Click a viewport, then press W, E, R and Q: the
  tool box shows each tool. F5 restricts moves to X and does not reload the
  Shell. Ctrl+Z (⌘Z) undoes. Click Snap on the status line, then press End
  and Home: the frame goes to the end and back to the start.
- **A5 Tab.** From the menu bar, Tab reaches the status line, the shelf
  and the tool box as one stop each; the arrow keys move along each.
- **A6 Save.** File > Save: a Branespace dialog, then "Saved" (or
  "Downloaded a copy" where the browser cannot write back). Save again and
  note whether Branespace asks again.
- **A7 Open and New.** File > Open the file just saved: the scene comes back
  as it was. Change something, then File > New: it asks before discarding.
- **A8 Import.** File > Import an OBJ or glTF file: the Import dialog, then
  the objects in the scene.
- **A9 Export.** File > Export... as glb: saved or downloaded. Then Copy to
  Clipboard as OBJ text, and paste it into a text editor.
- **A10 Render.** Rendering > Render (F9), then Save Image: a PNG.
- **A11 Frames and video.** Render Setup with a range of 10 frames, Render,
  then Save Frames (a ZIP of PNGs) and Save Video (a WebM that plays).
- **A12 Picture.** Material Editor (M): Diffuse Color > Bitmap, choose the
  PNG in the Branespace dialog: it shows in the slot and on the object.
- **A13 Close with unsaved changes.** Note what happens (the Studio cannot
  warn yet; that is a Core gap).

## B. One look per release

- **0.0.9 Maps and sky.** A sphere with Reflection 100; Environment with a
  sky: the render shows the sky in the sphere.
- **0.0.10 Rendering.** A light with soft shadows and Ambient Occlusion on:
  the render shows both.
- **0.0.11 Animation.** Auto Key on, frame 50, move a box, play (/): it
  moves, and the time bar marks its keys.
- **0.0.12 Track View** (status line, over the Material Editor): the box's
  curves; change a key's tangent and the motion changes.
- **0.0.13 Hierarchies.** With the status line's Link, drag from a sphere
  to the box; move the box and the sphere follows.
- **0.0.14 Shapes.** Shapes shelf > Star, drag it out; Modifiers shelf >
  Extrude: a solid star.
- **0.0.15 Lofts, controllers and IK.** Create > Compound > Loft a circle
  along a line. Animation shelf > Bones, click a chain; with the status
  line's IK on, moving the chain's end bends it.
- **0.0.16 Skin.** A cylinder: Add Skin and Add Bone (two bones of the
  chain); turn a bone and the cylinder bends.
- **0.0.17 Booleans.** A box and a sphere overlapping: select the box,
  Objects shelf > Boolean, Pick Operand B, click the sphere: a bite.
- **0.0.18 Particles.** Effects shelf > Spray, then play: drops fall. Add
  Gravity and a Deflector under them and bind both (Modify > Space Warps):
  the drops bounce, then rest on the deflector.
- **0.0.19 Multi/Sub-Object.** Material Editor > Multi/Sub-Object, 6
  sub-materials, assign it to a box: its sides differ.
- **0.0.20 and 0.0.30 Text.** Shapes shelf > Text, type "Žluťoučký kůň
  Çęşţ", then Extrude: solid letters with their accents, the cedillas and
  ogoneks of one piece with their letters (no seam or wall where they meet).
- **0.0.21 and 0.0.24 Unwrap UVW.** Modifiers shelf > Unwrap UVW on a sphere,
  then Edit UVWs in its rollout: Checker shows the sphere checkered;
  Flatten Mapping; Edge level, select seam edges and Stitch Selected; Relax.
- **0.0.23 Bars.** View > Shelf off and on again; the status line's Command
  Panel button hides the panel and the viewports widen; Single View and Four
  Views in the tool box; a status line handle folds its group.
- **0.0.27 Break and Unfold.** A sphere with Unwrap UVW: Edit UVWs, Flatten
  Mapping, Edge level, Select All, Stitch Selected (one closed island);
  select a run of edges from pole to pole, Break Selected, then Unfold: the
  island opens flat, and Checker shows even squares away from the poles.
  Ctrl+Z (⌘Z) in the window undoes.
- **0.0.28 glTF animation and skins.** Animate a box with Auto Key, and the
  bone chain of 0.0.15 with the skinned cylinder of 0.0.16. File > Export...
  as glb, open the file in another glTF viewer: the box moves and the
  cylinder bends. Import it back: the keys and the skin come along.
- **0.0.29 Typing, then a button.** Type a value into a spinner, then press
  Save on the status line before leaving the field: the file holds the
  typed value.
- **0.0.31 Painting textures.** On the sphere of 0.0.27: Stretch shows the
  faces blue where even, warmer where stretched; select two vertices, Pin
  Selected (yellow), drag one of them, Unfold: both stay where they are.
  Save Template... at 1024 by 1024, Fill faces Stretch: Branespace asks
  where to save a PNG of the layout.
- **0.0.32 Morph.** Clone a box as a copy, convert the copy to an editable
  mesh and move some of its vertices. Add Morph to the box, Pick Object,
  click the copy: a channel named after it. Set its amount to 50 and then
  100, the box going halfway and all the way. Key the amount with Auto Key,
  export as glb: another glTF viewer plays the shape changing. Import it
  back: a Morph with that channel and its keys.
- **0.0.33 Layout and navigation.** Open the Model menu: compact rows, and
  in a short frame a scrollbar reaching Convert to Editable Spline. Rest the
  pointer on a status line button: its name and key show at once. Drag the
  bar between the viewports and the Command Panel, and the knob where the
  viewports' splitters cross; double-click each to put it back. Resize the
  Material Editor from a corner and Scene Settings from an edge, and move
  Scene Settings by its title. In Perspective, Alt (Option) + drag orbits,
  Alt + middle-drag pans and Alt + right-drag zooms, with nothing selected
  or moved and no Shell menu or shortcut answering the Alt key. The Create
  tab's category is a dropdown.
- **0.0.34 Toolbar and one-button pan.** The status line's buttons are
  equal squares in two rows with no gaps; Save, IK and Render stand
  centred across both rows. With the left button only, Shift + Option +
  drag pans every viewport, while Shift + drag with Select and Move still
  makes a copy.
- **0.0.35 Path Tracer.** Help > System Check: Path Tracer says Ready, and
  note what WebGPU and the compute context's WebGL2 say. Make a box on a
  plane and an omni light above them with Light Radius 10; in Render Setup
  choose Path Tracer and Render. The Rendered Frame window shows Preparing
  the scene, then the samples coming in with Stop, and the box's shadow has
  a soft edge; the viewports still turn while it traces. Note the samples
  and seconds it reports. Stop keeps the picture, and Save Image exports it.
- **0.0.36 Maps, glow, noise filter and depth of field.** Give the box a
  Checker Diffuse Color map and a Noise Bump map and path trace it: both
  show as the viewports show them, and as strongly as a Scanline render.
  Give a plane Self-Illumination 100 and turn the omni off: the plane
  lights the box, with a soft shadow. Render 16 samples with Noise filter
  on and off, and with Depth of field at f/0.5 the plane's far edge blurs.
- **0.0.37 Status line in pairs.** Every status line group fills both of
  its rows, with no button alone: New over Open, Save over Save As; Link
  over Unlink, Bind to Space Warp over IK; Track View over the Material
  Editor, Render Setup over Render. There is no Command Panel button (View
  > Command Panel hides it). Make a Ripple, select a plane, press Bind to
  Space Warp and click the Ripple: the plane ripples.
- **0.0.38 Path Tracer: speed, area lights, frosted glass, fog, frames.**
  Path trace the 0.0.35 scene and note the time; switch to another window
  during a long trace and back: it went on at full pace. Click a Free Area
  light above a teapot in Top: a rectangle with an arrow; scanline and Path
  Tracer renders light the teapot about equally, the Path Tracer with soft
  shadows and the panel glowing where it is in view. A sphere with Refraction
  100 and Glossiness 30 renders frosted in both. With fog on, the two
  renderers' pictures match. A range of 5 frames path traced: each frame
  refines in turn; Cancel keeps the frame under way; Save Frames saves them.
- **0.0.39 Shadows from beside a light.** In Top, click a Free Spot with
  Cast Shadows and a Falloff of 150. Put a small sphere a little below it
  and well off to one side, and a large sphere further on the same way. A
  Scanline render shows the small sphere's shadow on the large one, as a
  Path Tracer render does; so does an Omni with Cast Shadows in the spot's
  place.
- **0.0.40 FFD and Displace.** Select a sphere, add FFD 3x3x3 in the
  Modifiers rollout and choose Control Points (or press 1): an orange
  lattice with blue points fits the sphere. Click the top middle point and
  drag it up with Move: the sphere's top follows smoothly, Undo takes it
  back and Reset puts every point back. Give a plane of many segments
  Displace with Strength 15 and Map Noise: it turns bumpy; Checker raises
  square blocks.
- **0.0.41 Daylight, HDRI and camera exposure.** On the Lights & Cameras
  shelf click Daylight, then a viewport: the prompt says renders now
  expose for daylight. Render with Scanline and with the Path Tracer: the
  shadows point the same way, and a chrome sphere shows a blue sky. Set
  Hour to 7, then 19: the light warms and the shadows lengthen. In
  Environment choose HDRI and Choose Picture: the Branespace dialog opens
  for an .hdr file, which then shows behind the objects, lights them and
  shows in the chrome sphere in both renderers. An Omni of Kelvin 3000
  lights warmer.
- **0.0.42 Physical materials and presets.** In the Material Editor open
  Presets and click Gold, then Assign to Selection on a sphere: it renders
  gold in both renderers. Put a Checker in a material's Opacity channel:
  the object renders with square holes, and its shadow too. In Render
  Setup choose Quality Draft, then Extra High: the samples, antialiasing
  and Shadow maps change, and editing one shows Custom. Import a glTF file
  with textures: its pictures show the right way up in the viewports and
  both renderers.
- **0.0.43 Review fixes.** Open Edit UVWs on an object with an Unwrap UVW,
  click in its view and press Delete: the object stays. In the Material
  Editor type in Glossiness and press Escape: the field goes back and the
  window stays open. Render a range of frames and close the Rendered Frame
  window: the range stops and the window stays closed. With an FFD as the
  current stack entry press 2: the Studio says the FFD has only its Control
  Points.
- **0.0.44 Light units, light profiles and renderer finesse.** Give an Omni
  Units Lumens and Intensity 1600, turn on Camera exposure at EV 8 in
  Render Setup and render: the light is as bright as a 100 W bulb's. Choose
  an IES file in its Light Profile rollout: both renderers shape its light
  as the fixture's. Give a light a Light Radius of a tenth of its distance
  and render with the scanline renderer: shadows are sharp where objects
  touch and soften away from them. Path trace with Quality Medium: the
  window shows the share of pixels still refining, falling as the picture
  clears. Set Glare to 30 on an overexposed render:
  bright light spreads round itself in both renderers.
- **0.0.45 A live path-traced viewport.** Choose Path Traced in the
  Perspective viewport's label menu: the picture refines there, its samples
  counted at its foot, with the selection and the Move gizmo drawn over it.
  Drag a light's Multiplier spinner: the picture follows without going
  back to ordinary shading. Orbit: it stays traced, coarser while you move.
  Drag an object: the viewport shows ordinary shading until you let go.
  Choose Path Traced in another viewport: the first goes back to Smooth +
  Highlights. Watch the other viewports' frame rate while it traces.
- **0.0.46 Change sets.** With the `shumbark-scenes` skill installed beside the
  Studio, choose File > Apply Changes… and press Copy Scene Description: the
  text pastes into a conversation (a sandboxed frame must allow this). Ask the
  agent for a warm afternoon and paste its answer whole into the window with
  an ordinary paste: Review lists its changes in plain words. Untick a group:
  the viewports follow, Path Traced too. Try to edit the scene: nothing
  changes, while orbiting does. Close the window: the scene is as it was.
  Review again and Apply: one undo step, and Undo takes it back. Choose File…
  takes a change-set file through Branespace's dialog.

## C. What to send back

For each step that differs: its number, what you saw, and the text of
Help > System Check.
