# The add-on as use cases

What the Blender add-on (Community edition) does, gesture by gesture, written as use cases in the
manner of the Unified Process: a numbered dialogue between the user and the system, a main
scenario, its extensions, the preconditions it needs and the result it leaves. One case per
gesture or tool, grouped by tool.

It describes the code of `main` at add-on 0.40.0 (`blender/openclare/`), read line by line, not
the specifications: what a spec asks for and the code does not do is left out, and listed in
[section 7](#7-gaps-found-while-reading-the-code). The same document is to be written for Blade,
the web edition, so that the two can be brought together: the format is kept the same in every
case for that.

Not covered here: the pins of the curves (written in PR #414, to be added in this format once
merged), the PRO edition, the command line and the libraries.

## Contents

1. [Conventions](#1-conventions)
2. [The panel: remeshing](#2-the-panel-remeshing)
3. [Quad Picker](#3-quad-picker)
4. [The Draw on Mesh tool](#4-the-curves-tool)
5. [The Curves panel](#5-the-curves-panel)
6. [The Poles tool and panel](#6-the-poles-tool-and-panel)
7. [Gaps found while reading the code](#7-gaps-found-while-reading-the-code)

Index of the cases:

| Id | Case | Tool or place |
|---|---|---|
| [PANEL-SHOW](#panel-show--see-the-panel-of-an-object) | See the panel of an object | Properties, Modifiers |
| [PANEL-START](#panel-start--start-openclare-on-an-object) | Start openclare on an object | menu Add Modifier |
| [PANEL-REMOVE](#panel-remove--remove-openclare-from-an-object) | Remove openclare from an object | panel |
| [PANEL-PLACE](#panel-place--choose-where-the-panel-is) | Choose where the panel is: Modifiers, Object Data or the sidebar | preferences |
| [REMESH-RUN](#remesh-run--remesh-to-quads) | Remesh to Quads | panel |
| [REMESH-STOP](#remesh-stop--stop-a-run) | Stop a run | panel, Esc |
| [REMESH-AGAIN](#remesh-again--remesh-again) | Remesh Again | panel of a result |
| [REMESH-ORIGINAL](#remesh-original--select-the-original) | Select the original | panel of a result |
| [SET-OUTPUT](#set-output--choose-what-comes-out) | Choose what comes out | panel, Output |
| [SET-PRESET](#set-preset--apply-save-or-remove-a-shape-preset) | Apply, save or remove a shape preset | panel header |
| [SET-HARD-EDGES](#set-hard-edges--preview-the-hard-edges) | Preview the hard edges | panel, Input |
| [SET-DENSITY-SHAPE](#set-density-shape--density-from-shape) | Density from Shape | panel, Input |
| [PICK-SIZE](#pick-size--pick-a-quad-size-on-the-object) | Pick a quad size on the object | eyedropper |
| [CURVES-TOOL](#curves-tool--take-the-curves-tool-and-pick-a-mode) | Take the Draw on Mesh tool and pick a mode | toolbar, column |
| [CURVES-DRAW](#curves-draw--draw-a-curve) | Draw a curve | Draw Curve |
| [CURVES-DRAW-SNAP](#curves-draw-snap--keep-a-stroke-to-a-hard-edge) | Keep a stroke to a hard edge | Draw Curve |
| [CURVES-RADIUS](#curves-radius--set-the-snap-radius-with-the-mouse) | Set the snap radius with the mouse | Draw Curve, Edit Curve |
| [CURVES-RING](#curves-ring--ring-a-limb) | Ring a limb | Ring Curve |
| [CURVES-DELETE](#curves-delete--delete-a-curve) | Delete a curve | Delete Curve |
| [CURVES-EDIT](#curves-edit--drag-a-point-a-handle-or-the-line) | Drag a point, a handle or the line | Edit Curve |
| [CURVES-HANDLE-TYPE](#curves-handle-type--set-the-handles-of-a-point) | Set the handles of a point | Edit Curve, keys |
| [CURVES-SLIDE](#curves-slide--slide-a-curve) | Slide a curve | Slide Curve |
| [CURVES-PULL](#curves-pull--pull-curves-onto-the-hard-edges) | Pull curves onto the hard edges | Pull to Hard Edges |
| [CURVES-ADD-POINT](#curves-add-point--add-a-control-point) | Add a control point | Add Point |
| [CURVES-DELETE-POINT](#curves-delete-point--delete-a-control-point) | Delete or dissolve a control point | Delete Point |
| [CURVES-SIMPLIFY](#curves-simplify--simplify-a-curve) | Simplify a curve | Simplify Curve |
| [KEYS-SELECT](#keys-select--choose-points) | Choose points | keyboard mode |
| [KEYS-DRAG](#keys-drag--drag-what-is-pressed) | Drag what is pressed | keyboard mode |
| [KEYS-TRANSFORM](#keys-transform--move-turn-or-scale-the-chosen-points) | Move, turn or scale the chosen points | keyboard mode |
| [KEYS-DELETE](#keys-delete--delete-the-chosen-points) | Delete the chosen points | keyboard mode |
| [KEYS-DISSOLVE](#keys-dissolve--dissolve-the-chosen-points) | Dissolve the chosen points | keyboard mode |
| [KEYS-SPLIT](#keys-split--unpin-or-split-at-the-chosen-points) | Unpin, or split at the chosen points | keyboard mode, Split |
| [KEYS-PEN](#keys-pen--the-keys-gestures-with-a-pen) | The keys' gestures with a pen | header of the keyboard mode, Extrude |
| [KEYS-ADD](#keys-add--add-a-point-or-extend-an-end) | Add a point, or extend an end | keyboard mode |
| [KEYS-EXTRUDE](#keys-extrude--extrude-from-an-end) | Extrude from an end | keyboard mode |
| [CURVES-SEE](#curves-see--see-the-curves-and-the-quads-along-them) | See the curves and the quads along them | viewport |
| [CURVES-FOLLOW](#curves-follow--curves-follow-a-change-of-the-mesh) | Curves follow a change of the mesh | system |
| [CURVES-MIRROR](#curves-mirror--draw-with-a-mirror) | Draw with a mirror | header of the Draw on Mesh tool |
| [LIST-CHOOSE](#list-choose--choose-rename-leave-out-or-hide-a-curve) | Choose, rename, leave out or hide a curve | Curves panel |
| [CURVE-SET](#curve-set--set-a-curve) | Set a curve: locked, marks, mirror | Curve panel |
| [LIST-DELETE](#list-delete--delete-the-curve-chosen) | Delete the curve chosen | Curves panel |
| [LIST-CLEAR](#list-clear--clear-the-curves) | Clear the curves | Curves panel |
| [LIST-CONVERT](#list-convert--convert-old-curve-objects) | Convert old curve objects | Curves panel |
| [POLES-MOVE](#poles-move--drag-a-pole) | Drag a pole | Poles tool |
| [POLES-ADD](#poles-add--add-a-pole) | Add a pole | Poles tool |
| [POLES-PIN](#poles-pin--pin-or-free-a-pole) | Pin or free a pole | Poles tool |
| [POLES-REMOVE](#poles-remove--remove-a-pole) | Remove a pole | Poles tool |
| [POLES-PANEL](#poles-panel--free-all-clear-show) | Free all, clear, show | Poles panel |
| [PREFS-EXPERIMENTAL](#prefs-experimental--show-or-hide-the-experimental-features) | Choose the level of experimental features shown: Stable, Beta or Alpha | preferences |

## 1. Conventions

**Actors.** USER is the artist at the mouse and keyboard. SYSTEM is the add-on running in
Blender; where Blender itself acts (its undo, its menus), the case says BLENDER.

**Gestures.** A *press* is the left button going down, a *release* it coming up, a *click* a press
and a release with no move between them, a *drag* a press, moves and a release. A key is named as
Blender names it (`E`, `Ctrl+click`, `Esc`, `Enter`). *The mouse* is the pointer in the 3D
viewport.

**Words.** The *object* is the mesh the user works on (the source); a *result* is a mesh object
the add-on made from it. A *curve* is a line on the surface of the object, which the result is to
have edges along. A curve has *control points* with two *handles* each (a Bezier curve laid on the
surface); its *line* is the curve laid on the surface. *Laid* means the line could be put whole on
the surface; *torn*, that it could not. The *header* is the tool settings bar at the top of the
3D viewport; the *status bar* is Blender's, at the bottom.

**A case** has the same parts every time:

- a table: where it happens, the *preconditions* (what must hold before), the *result* (what
  holds after the main scenario), the *undo* (how many steps of Blender's undo it makes), and the
  code it is read from;
- the *main scenario*: the dialogue, numbered, USER and SYSTEM taking turns;
- *extensions*: what may happen instead at a step, numbered after it (`3a`), and how the case
  ends then;
- *variants*: other ways to start the same case.

## 2. The panel: remeshing

### PANEL-SHOW · See the panel of an object

| | |
|---|---|
| Place | Properties editor, Modifiers tab (the wrench), or where [PANEL-PLACE](#panel-place--choose-where-the-panel-is) puts it |
| Preconditions | The object shown in the Properties editor is a mesh openclare is used on ([PANEL-START](#panel-start--start-openclare-on-an-object)), or a result |
| Result | The panel *openclare* is shown between *Add Modifier* and the stack: Blender draws the panels of add-ons there |
| Undo | none |
| Code | `panels.py`: `OPENCLARE_PT_panel` and its sub-panels |

**Main scenario**

1. USER selects a mesh that is not a result and opens the Modifiers tab.
2. SYSTEM shows the panel *openclare*, with the preset menu in its header and four blocks:
   - *Input*: *Curves*, one row per overlay of the mesh with a checkbox, the remesh following the
     curves of every overlay ticked, *Density* (a vertex group) and its *Factor*, the button
     *Density from Shape* (Beta); the overlays themselves, their curves and the button
     *Convert to Mesh Overlay*, which makes the edges of the object curves, are on the Object
     Data tab, in the panel *Mesh Overlays*;
   - *Remesh*: *Symmetry* (None, X, Y, Z), *Adaptive Size*; with the Beta features shown,
     *Quads Around Thin Parts*, *Follow Curvature*, *Fewer Irregular Vertices*, *Volume Fit*;
   - *Output*: *Quads*, *Triangles*, *N-gons* (Beta) and *SubD Cage* (Alpha); for triangles, *For*:
     *Simulation* (Beta) or *Shape*; *Ask For*: *Number* or *Sizes*; then *Quads* (or
     *Triangles*) as a number and a percentage, or *Largest* with an eyedropper, *Smallest* as a length and as a share of
     *Largest*, and *Quads per Turn*;
     *Carry*: *Materials*, *Sharp*; *Shading*: *By Angle*, *Smooth*, *Flat*;
   - the button *Remesh to Quads*, twice as tall as the others.

**Extensions**

- 1a. The object is a result. 2. SYSTEM shows "Remeshed from *name*" with a button that selects the
  original ([REMESH-ORIGINAL](#remesh-original--select-the-original)), a box with the report of
  the run (faces made and time; what went wrong, with an error icon: pieces missing, fewer quads
  than asked, boxes, quads turned over, mended defects, triangles crossing), and *Remesh Again*.
- 2a. Output is *Triangles* for *Shape*: SYSTEM says "By Blender's Decimate (Collapse): closest
  to the shape", and greys the settings Decimate does not read (hard edges, density factor,
  *Ask For*, *Remesh*, *Carry*, *Shading*).
- 2b. *Ask For* is *Sizes*: *Adaptive Size* is greyed.
- 2c. Output is *N-gons*: *Creases* is replaced by "Creases: always, for N-gons".

### PANEL-START · Start openclare on an object

| | |
|---|---|
| Place | Properties editor, Modifiers tab, menu *Add Modifier* |
| Preconditions | The object is a mesh openclare is not used on, and *Show openclare In* is *Modifiers* |
| Result | The object has the Default settings, and its panel is shown |
| Undo | none |
| Code | `panels.py`: `draw_menu_entry`, `in_use`; `setup.py`: `OPENCLARE_OT_setup` |

**Main scenario**

1. USER opens *Add Modifier*. SYSTEM shows nothing else of openclare on the tab.
2. USER chooses *openclare*, last in the menu.
3. SYSTEM gives the object the Default settings and shows the panel; its button *Setup Wizard* asks
   the questions.

**Extensions**

- 1a. *Show openclare In* is *Object Data* or *3D View Sidebar*: the menu has no such entry. SYSTEM
  shows the panel there, with *Start Default* and the button of the questions.

### PANEL-REMOVE · Remove openclare from an object

| | |
|---|---|
| Place | panel, the × in its header, wherever the panel is |
| Preconditions | Object Mode; openclare is used on the object shown, or the object is a result; no run under way on it; its Forms are not being sculpted |
| Result | The object is as if openclare had never been used on it: its settings, its *Forms*, *Draft* and *Refined*, the modifier *openclare Show*, the report, the T-mesh and the poles are gone; its mesh, its other modifiers, its vertex groups and the curves drawn on it stay |
| Undo | one step |
| Code | `removal.py`: `OPENCLARE_OT_remove`, `remove`; `shown.py`: `release` |

**Main scenario**

1. USER clicks the ×.
2. SYSTEM says which models will be deleted and, if one is shown, that applying the modifier keeps it.
3. USER clicks *Remove*.
4. SYSTEM removes openclare from the object, which shows its own shape. With *Show openclare In* on
   *Modifiers*, the panel is gone and *Add Modifier* offers *openclare* again.

**Extensions**

- 1a. A precondition fails: the × is greyed and its tooltip says what to do first.
- 1b. The object holds no *Draft*, no *Refined* and no sculpted *Forms*: SYSTEM goes to 4 at once.
- 1c. Several objects are selected: only the one shown changes.
- 2a. USER cancels: nothing changes.
- 4a. A copy of the object: it keeps its settings and its models. The poles, kept on the mesh, stay
  while openclare is used on another object of the same mesh.
- 4b. The object is a result of an earlier version: it keeps its mesh, and forgets what it was made from.

### PANEL-PLACE · Choose where the panel is

| | |
|---|---|
| Place | Preferences, Add-ons, openclare |
| Preconditions | none |
| Result | The panel and its blocks are at the place chosen, for every object and every file |
| Undo | none |
| Code | `preferences.py`: `OpenclarePreferences.panel_place`; `place.py` |

**Main scenario**

1. USER sets *Show openclare In* to *Modifiers* (the default), *Object Data* or *3D View Sidebar*.
2. SYSTEM moves the panel at once: on the tab of the modifiers; on the tab of the mesh, under *Mesh
   Overlays*; or in the sidebar of the 3D viewport (N), tab *openclare*, above *Openclare Inspect*.

### REMESH-RUN · Remesh to Quads

| | |
|---|---|
| Place | panel, *Remesh to Quads* |
| Preconditions | Object Mode; the object is a mesh, not a result; no run under way |
| Result | A new object, `<name>.quads` (`.tris`, `.ngons`), next to the object, in its collections, selected and active; the object is unchanged; the poles of the result are kept on the object |
| Undo | one step |
| Code | `operators.py`: `OPENCLARE_OT_remesh`; `job.py`: `Background`; `remeshing.py`: `Remeshing.finish` |

**Main scenario**

1. USER clicks *Remesh to Quads*.
2. SYSTEM reads the object as it is seen (modifiers applied), its settings, its curves and its
   poles, and starts the engine in a thread of its own.
3. SYSTEM replaces the button by a progress bar naming the stage, with a stop button beside it,
   and writes "openclare: *stage*... (Esc to stop)" in the status bar at each stage.
4. USER goes on working in Blender meanwhile.
5. SYSTEM, once the engine is done, makes the new object, makes it the only one selected and the
   active one, and says in the status bar what was made ("openclare: 3012 quads in 4.2 s", and
   what went wrong, as a warning when part of the object is missing or far fewer quads came out).
6. SYSTEM shows the panel of the result ([PANEL-SHOW](#panel-show--see-the-panel-of-an-object),
   1a).

**Extensions**

- 2a. The engine's library cannot be loaded, or the object cannot be read (a density group that
  does not exist, a locked curve that no mesh can hold): SYSTEM reports the error; nothing is made.
- 2b. Output is *Triangles* for *Shape*: SYSTEM runs Blender's Decimate (Collapse) at once, with no
  thread and no bar, and goes to 5.
- 3a. USER presses Esc, or the stop button: [REMESH-STOP](#remesh-stop--stop-a-run).
- 5a. The engine fails: SYSTEM reports its error, naming a locked curve it could not hold; nothing
  is made.
- 5b. The object was deleted during the run: SYSTEM reports "the object was removed while it was
  being remeshed".
- 5c. An extension (the PRO edition) is installed: SYSTEM hands it the result; if it fails, SYSTEM
  warns and keeps the result.

**Variants**

- From a script, or Blender in the background: SYSTEM waits for the engine, with no thread.

### REMESH-STOP · Stop a run

| | |
|---|---|
| Place | panel (stop button beside the bar), or Esc |
| Preconditions | A run of REMESH-RUN or REMESH-AGAIN under way |
| Result | Nothing made; the object unchanged |
| Undo | none |
| Code | `operators.py`: `OPENCLARE_OT_stop`; `job.py`: `Background.modal` |

**Main scenario**

1. USER presses Esc in the window, or clicks the stop button.
2. SYSTEM asks the engine to stop, shows "Stopping..." on the bar and "openclare: stopping..." in
   the status bar.
3. SYSTEM, once the engine has stopped, warns "openclare: stopped, nothing made" and shows the
   button again.

**Extensions**

- 1a. Blender loads another file or closes: SYSTEM stops the engine and drops what it makes.

### REMESH-AGAIN · Remesh Again

| | |
|---|---|
| Place | panel of a result, *Remesh Again* |
| Preconditions | Object Mode; the object shown is a result whose original still exists; no run under way |
| Result | The result keeps its name, place and everything else, with the new mesh in place of its old one; the old mesh is removed if nothing else uses it |
| Undo | one step |
| Code | `operators.py`: `OPENCLARE_OT_remesh_again` |

**Main scenario**

1. USER changes settings on the original (or its curves, its poles), selects the result, and clicks
   *Remesh Again*.
2. SYSTEM remeshes the original with its settings as they are now, as in
   [REMESH-RUN](#remesh-run--remesh-to-quads), steps 2 to 4.
3. SYSTEM puts the new mesh into the result, which is selected and active, and shows its new
   report.

**Extensions**

- 1a. An extension says what the new mesh would lose (the PRO Multires levels): SYSTEM asks for a
  confirmation, listing it, with the button *Remesh Again*; USER cancels, and nothing runs.
- 3a. The result was deleted during the run: the new object stays as REMESH-RUN would leave it.

### REMESH-ORIGINAL · Select the original

| | |
|---|---|
| Place | panel of a result, the arrow button beside "Remeshed from *name*" |
| Preconditions | Object Mode; the original is in the view layer |
| Result | The original is shown (unhidden), the only one selected, and active |
| Undo | one step |
| Code | `operators.py`: `OPENCLARE_OT_select_original` |

**Main scenario**

1. USER clicks the arrow button.
2. SYSTEM unhides the original, selects it alone and makes it active; the Properties editor shows
   its panel.

### SET-OUTPUT · Choose what comes out

| | |
|---|---|
| Place | panel, *Output* |
| Preconditions | The object is not a result |
| Result | The settings of the object changed; nothing remeshed |
| Undo | Blender's, one step per change |
| Code | `panels.py`: `OPENCLARE_PT_output`, `draw_sizes`; `settings.py`: `OpenclareSettings` |

**Main scenario**

1. USER picks *Quads*, *Triangles* or *N-gons*.
2. SYSTEM shows the settings that go with it: *For* under *Triangles*; *Creases* fixed on under
   *N-gons*.
3. USER picks *Ask For*: *Number* or *Sizes*.
4. SYSTEM shows *Quads* (or *Triangles*) for *Number*, on one row as a number and as a
   percentage of the faces of the object as it is seen; for *Sizes*, *Largest* with an
   eyedropper ([PICK-SIZE](#pick-size--pick-a-quad-size-on-the-object)), *Smallest* on one row
   as a length and as a percentage of *Largest* (12.5 % at first), and *Quads per Turn*.
5. USER sets them, and *Carry* and *Shading*.

**Extensions**

- 1a. The Beta features are hidden: *N-gons* is not offered, and *For* neither (triangles
  are for *Shape*). The Alpha ones hidden, *SubD Cage* is not offered.
- 4a. *Sizes* is picked with *Largest* at 0, or USER types 0 in it: SYSTEM writes in *Largest* the
  edge of as many equal squares as *Quads*, and shows it. No size stands hidden behind a 0. A file
  that kept a *Largest* of 0 with *Sizes* gets it when it is opened; one that kept *Smallest* as a
  length gets the share of *Largest* it was.
- 4b. USER changes the length of *Smallest*, or the number of *Quads*: SYSTEM changes the
  percentage beside it to match, and the other way round. The percentage is what is kept: a new *Largest* (typed or picked) carries *Smallest*
  with it.

### SET-PRESET · Apply, save or remove a shape preset

| | |
|---|---|
| Place | the preset menu in the header of the panel |
| Preconditions | The object is not a result |
| Result | Applied: the settings of the shape set from the preset. Saved: a preset file in Blender's user folder, `presets/openclare_shape` |
| Undo | Blender's |
| Code | `panels.py`: `OPENCLARE_PT_shape_presets`; `operators.py`: `OPENCLARE_OT_shape_preset_add`; `settings.py`: `SHAPE_NAMES` |

**Main scenario**

1. USER opens the preset menu.
2. SYSTEM lists the presets shipped (*Animation*, *Default*, *Hard Surface*, *Low Poly*,
   *Organic*, *Scan*) and those USER saved, with a field and a + button to save one.
3. USER clicks a preset.
4. SYSTEM sets *Adaptive Size*, *Quads per Turn*, *Quads Around Thin Parts*, *Angle*,
   *Follow Curvature*, *Fewer Irregular Vertices*, *Volume Fit* and *Shading* from it.

**Variants**

- 3'. USER types a name and clicks +: SYSTEM saves those settings of the object under that name.
- 3''. USER clicks − beside a saved preset: SYSTEM removes it.

### SET-HARD-EDGES · Preview the hard edges

| | |
|---|---|
| Place | panel, *Input*, the eye beside *Angle* |
| Preconditions | The active object is a mesh, not a result |
| Result | Lines drawn over the object; nothing written into the mesh or the file |
| Undo | none (the toggle is not saved) |
| Code | `preview.py`; `panels.py`: `OPENCLARE_PT_input` |

**Main scenario**

1. USER clicks the eye.
2. SYSTEM waits until the object and its settings have been still for a moment (0.25 s after a
   change of shape, 0.1 s after a change of settings), then finds the hard edges in a thread, at
   the size of the quads asked for.
3. SYSTEM shows a turning ring beside the eye and "Computing…" under it, and draws the lines of
   before dimmed.
4. SYSTEM draws, in cyan, the edges the quads will follow, and in a fainter orange those sharper
   than the angle that are too small for the quads asked for; it shows a tick beside the eye and
   "*n* followed, *m* left out".
5. USER changes *Angle*, the size, the density or the shape: SYSTEM goes back to 2.

**Extensions**

- 3a. The search takes longer than 0.5 s: SYSTEM also writes "openclare: computing hard edges…"
  in the viewport.
- 4a. The engine fails: SYSTEM shows an error icon and its message.
- 5a. USER clicks the eye again: SYSTEM stops and draws nothing.

### SET-DENSITY-SHAPE · Density from Shape

| | |
|---|---|
| Place | panel, *Input*, *Density from Shape* (Beta) |
| Preconditions | Experimental features shown; the object is a mesh, not a result, not in Edit Mode |
| Result | A vertex group of the density the shape calls for, made the *Density*; *Adaptive Size* and *Quads per Turn* switched off |
| Undo | one step |
| Code | `density.py`: `OPENCLARE_OT_density_from_shape` |

**Main scenario**

1. USER clicks *Density from Shape*.
2. SYSTEM analyses the shape as it is seen, writes the sizes it calls for as weights into a vertex
   group, sets that group as the *Density*, switches *Adaptive Size* and *Quads per Turn* off, and
   says which setting the shape was read with and the range of the weights.
3. USER paints on the group in Weight Paint.

**Extensions**

- 1a. *Factor* is 1: SYSTEM reports "a Factor of 1 gives the paint no effect: raise it"; nothing
  written.
- 2a. Part of the shape asks for smaller quads than the *Factor* can paint: SYSTEM adds the share
  of it, and the *Factor* that would give them all.
- 2b. The group was written before by this button and the settings are still off: SYSTEM reads the
  shape with the *Adaptive Size* and *Quads per Turn* it switched off then.

## 3. Quad Picker

### PICK-SIZE · Pick a quad size on the object

| | |
|---|---|
| Place | panel, *Output*, the eyedropper beside *Largest* |
| Preconditions | Object Mode; the object shown is a mesh and is visible |
| Result | Kept: *Ask For* is *Sizes* and *Largest* is the side of the square. Dropped: nothing changed |
| Undo | one step when kept |
| Code | `picker.py`: `OPENCLARE_OT_quad_size` |

**Main scenario**

1. USER clicks the eyedropper beside *Largest*.
2. SYSTEM depresses the eyedropper, sets the cursor to an eyedropper, and writes "Press on a face
   and drag to size a quad    Release: use its size    Esc: cancel" in the status bar.
3. USER presses the left button on a face of the object.
4. SYSTEM draws a square flat on that face, of the *Largest* asked for now, its edges along the
   edge of the face if it has four sides, else along the axis of the object the face follows best;
   orange, filled lightly, fainter where the surface hides it; its length and "Drag, release: use
   this size   Esc: drop" beside it.
5. USER drags: SYSTEM resizes the square, its edge under the mouse, in the plane of the face.
6. USER releases the button.
7. SYSTEM sets *Ask For* to *Sizes* and *Largest* to the side, says "openclare: largest quad
   *length*", and ends. *Smallest*, a share of *Largest*, follows it.

**Extensions**

- 3a. USER clicks off the object: nothing is drawn; SYSTEM waits.
- 3b. USER presses elsewhere on the object with a square drawn: SYSTEM draws the square there, of
  the same size.
- 3c. USER presses on the edge of the square drawn: SYSTEM takes it up again, and goes on at 5.
- 4a. Nothing asked yet (*Largest* at 0): the square has the edge of as many equal squares as
  *Quads*.
- 5a. USER presses Esc or the right button during a drag: that drag only is undone.
- 5b. The plane of the square is seen edge on: no size is read.
- 5c. USER releases without having dragged (a click): SYSTEM leaves the square drawn, the size as
  it was, and waits (3b, 3c). Enter then keeps the square as it is, as at 7.
- 6a. USER presses Esc, or the right button over the viewport, or clicks the eyedropper again:
  SYSTEM ends and leaves the size as it was.
- 6c. The object leaves Object Mode or is deleted: SYSTEM ends with nothing changed.

**Variants**

- During the case the view turns, pans and zooms as usual, the panels work, Alt+drag orbits
  (Emulate 3 Button Mouse); every other key is held back from the object.

## 4. The Draw on Mesh tool

The tool *Draw on Mesh* is one button in the toolbar (T) of Object Mode. While it is
active, a column beside the toolbar holds its modes in three blocks: drawn (*Draw Curve*, *Ring
Curve*, *Delete Curve*), reshaped (*Edit Curve*, *Slide Curve*), points (*Add Point*, *Delete Point*,
*Simplify Curve*). No mode lit is the *keyboard mode*, where the keys of Blender's curves edit the
curves.

The tool works on the active object, if it is a selected mesh: the *target*. Curves hidden in the
list ([LIST-CHOOSE](#list-choose--choose-rename-leave-out-or-hide-a-curve)) are not drawn and no
mode takes them. While the active overlay is hidden, no mode draws in it nor takes its curves: the
status bar says to show it with its eye. A point or a handle hidden by the surface is not taken.

Keys at a glance (a key of a mode works only while that mode is picked; any other key goes to
Blender's Object Mode):

| Mode | Press, drag, click | Keys |
|---|---|---|
| keyboard | press and drag: as Edit Curve; click: choose a point or a curve; Shift+click: add or take away; Ctrl+click: add a point | A, Alt+A, G, R, S, X, Delete, E, V |
| Draw Curve | drag: draw | |
| Ring Curve | drag: line across a limb | |
| Delete Curve | click: delete | |
| Edit Curve | drag: point, handle or line; Ctrl held: Snap to Hard Edges the other way | V (handles) |
| Slide Curve | drag | |
| Pull to Hard Edges | drag over curves: the brush | |
| Add Point, Delete Point, Simplify Curve | click | |
| in every drag | | Esc or right button: put back |

### CURVES-TOOL · Take the Draw on Mesh tool and pick a mode

| | |
|---|---|
| Place | toolbar of the 3D viewport, the column beside it |
| Preconditions | Object Mode |
| Result | The tool active, in the mode picked; the mode is kept on the tool, one for each workspace |
| Undo | none |
| Code | `column.py`: `follow_cursor`; `tool_state.py`: `nothing_to_draw_on` |

**Main scenario**

1. USER clicks the button of the Draw on Mesh tool in the toolbar.
2. SYSTEM makes the tool active in its keyboard mode, draws the column of modes beside the
   toolbar (below the headers and the text of the view), and shows "Keys" in the header, with
   *Handle Type* and *Snap to Hard Edges*.
3. USER moves the mouse over a mode of the column.
4. SYSTEM lights the button and shows beside it the name of the mode and its help.
5. USER clicks the mode.
6. SYSTEM lights it in blue, shows its name and its settings in the header, and draws round the
   mouse what a press would do (see each mode).

**Extensions**

- 5a. USER clicks the mode already lit, or the button of the tool in the toolbar: SYSTEM goes back
  to the keyboard mode.
- 6a. The active object is not a selected mesh: SYSTEM gives the tool the cursor of a thing that
  cannot be done, and draws no cue. A click in the viewport selects what is under the mouse, as
  Blender's click does; a drag does nothing.

### CURVES-DRAW · Draw a curve

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Draw Curve* |
| Preconditions | The target exists |
| Result | A new curve, named "Curve *n*", with the marks of the header, kept as a Bezier curve laid on the surface; or the curve taken up, longer |
| Undo | one step |
| Code | `draw.py`: `OPENCLARE_OT_draw_loop`, `OPENCLARE_TL_loop_draw`; `trace.py`; `loops.py`: `made_curve` |

**Main scenario**

1. USER picks *Draw Curve*.
2. SYSTEM shows in the header *Sharp*, *Seam* (the marks of the curves to come), *Rope*,
   *Snap to Hard Edges* and a "..." menu (*Width*, *Spacing*, *Back*, *Close*, *Fit*);
   round the mouse, a dashed circle in the colour of the marks.
3. USER presses on the object and drags.
4. SYSTEM draws a ribbon on the surface in the colour of the marks, with a dot at each end; the
   point that draws follows the mouse on a rope (30 pixels), drawn from the point to the mouse,
   which leaves out the shake of the hand and rounds the turns.
5. USER drags back along the stroke.
6. SYSTEM takes the stroke back to there.
7. USER releases.
8. SYSTEM fits a Bezier curve within *Fit* pixels of the stroke, lays it on the surface, and adds
   the curve; the quads along it appear ([CURVES-SEE](#curves-see--see-the-curves-and-the-quads-along-them)).

**Extensions**

- 3a. USER presses off the object: nothing is drawn (see also
  [section 7](#7-gaps-found-while-reading-the-code), item 1).
- 3b. USER presses within *Close* pixels (15) of an end of an open curve: SYSTEM takes that curve
  up again from there, in its own colour; going back along it erases it from that end; at 8 the
  curve keeps its name and marks.
- 4a. The stroke is longer than four times *Close* and comes back near its start: SYSTEM draws a
  dashed ring round the start; with the mouse on the start, the ring is filled with "Close"
  beside it.
- 5a. USER crosses an older part of the stroke, further back than about three *Back* widths: the
  stroke is not taken back; a curve may cross itself.
- 7a. USER releases with the ring filled: the curve is closed.
- 7b. USER presses Esc or the right button: SYSTEM drops the stroke; nothing is made.
- 7c. The stroke has fewer than two points: nothing is made.
- 8a. No curve holds the stroke: SYSTEM keeps it as drawn, a line with no control points, fitted
  the first time it is edited.

**Variants**

- Snap: [CURVES-DRAW-SNAP](#curves-draw-snap--keep-a-stroke-to-a-hard-edge).
- *Rope* at 0: the point draws under the mouse.

### CURVES-DRAW-SNAP · Keep a stroke to a hard edge

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Draw Curve* |
| Preconditions | The target exists |
| Result | The snap of the tool set; it stays for the next strokes |
| Undo | none (a setting of the tool) |
| Code | `draw.py`: `edge_snap`, `edge_step`; `pixels.py`: `on_edge`; `edge_snap.py`; `mesh_surface.py`: `HardEdges`, `hard_edges`; `bridge/__init__.py`: `hard_edges_of` |

**Main scenario**

1. USER turns on *Snap to Hard Edges* in the header.
2. SYSTEM draws the circle round the mouse whole, with "Hard Edges" beside it, and shows *Radius*
   in the header.
3. USER draws a stroke ([CURVES-DRAW](#curves-draw--draw-a-curve), 3 to 8).
4. SYSTEM keeps the point that draws on the hard edge nearest it within the radius, and where it
   goes from one edge on to the next, through their corner, taking back the short way it cut
   across.

**Extensions**

- 4a. The object has *Forms* (a Detail Size, the Forms made): the hard edges are those found on
  them at the angle of *Hard Edges*, laid back on the source, as *Openclare Inspect* shows them;
  else where the faces of the mesh fold by more than 30 degrees. The edges marked sharp and the
  borders always.
- 4b. No hard edge within the radius: the point draws under the mouse.

### CURVES-RADIUS · Set the snap radius with the mouse

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Draw Curve* or *Edit Curve* |
| Preconditions | The mode is picked |
| Result | *Radius* of that mode set |
| Undo | none |
| Code | `draw.py`: `OPENCLARE_OT_snap_radius` |

**Main scenario**

1. USER presses F.
2. SYSTEM draws a white circle whose edge is under the mouse, and writes "Snap Radius: *n* px" in
   the header of the viewport.
3. USER moves the mouse: SYSTEM resizes the circle (3 pixels at least).
4. USER clicks, or presses Enter or Space.
5. SYSTEM keeps the radius.

**Extensions**

- 4a. USER presses Esc or the right button: SYSTEM puts the radius back.

### CURVES-RING · Ring a limb

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Ring Curve* |
| Preconditions | The target exists |
| Result | A new closed curve all round the limb, hidden side included, with the marks of the header |
| Undo | one step |
| Code | `draw.py`: `OPENCLARE_OT_ring_loop`, `Cutter`, `cut_plane`, `loop_under`; `cut.py` |

**Main scenario**

1. USER picks *Ring Curve*.
2. SYSTEM shows *Sharp*, *Seam* in the header.
3. USER presses on one side of a limb (on or off the object) and drags a line across it.
4. SYSTEM draws the line; cuts the object by the plane of the view through the line, in a thread
   of its own; and draws the curve of that cut under the line, all round the limb, as the mouse
   moves.
5. USER releases.
6. SYSTEM adds the curve that was shown, closed, fitted as a Bezier curve.

**Extensions**

- 4a. No curve for this line: SYSTEM draws the line faint and writes in the header "Ring Curve:"
  and why: "draw a line across the limb", "the line does not cross the object", "the cut finds
  no surface under the line", "the cut does not go round: it runs into a hole or a border".
- 5a. USER releases on a line with no curve: SYSTEM warns "openclare: no curve made: *why*";
  nothing is made.
- 5b. USER presses Esc or the right button: SYSTEM drops the line.

### CURVES-DELETE · Delete a curve

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Delete Curve* |
| Preconditions | The target exists |
| Result | The curve removed; the list keeps its place |
| Undo | one step |
| Code | `draw.py`: `OPENCLARE_OT_loop_delete`, `draw_doomed` |

**Main scenario**

1. USER picks *Delete Curve* and moves the mouse over a curve.
2. SYSTEM draws that curve over itself in red, with "Delete" beside the mouse.
3. USER clicks.
4. SYSTEM removes the curve.

**Extensions**

- 3a. Nothing within 15 pixels of the mouse: the click does nothing.

**Variants**

- The cross beside the list: [LIST-DELETE](#list-delete--delete-the-curve-chosen).

### CURVES-EDIT · Drag a point, a handle or the line

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Edit Curve* |
| Preconditions | The target has curves |
| Result | The curve reshaped, laid on the surface; it becomes the curve edited, and a point pressed becomes the point whose handles V sets |
| Undo | one step |
| Code | `edit.py`: `OPENCLARE_OT_loop_edit`, `Drag`, `draw_controls`, `draw_hover`; `pixels.py`: `pick` |

**Main scenario**

1. USER picks *Edit Curve*.
2. SYSTEM draws the control points of every curve shown (white), and the handles of the curve
   edited last (lines to yellow dots, which end on the surface); the point pressed last is
   orange. The header shows *Handle Type* and *Edge Snap*.
3. USER moves the mouse near a point, a handle or the line.
4. SYSTEM rings what a press would take (a point first, then a handle of the curve edited, then the
   line), with "Edit" beside the mouse.
5. USER drags it.
6. SYSTEM, at each move, lays the curve again on the surface: a point follows the mouse on the
   surface; a handle ends under the mouse on the model and turns the curve at its point, its
   other handle in line unless the point is a corner; the line between two points bends through
   the mouse.
7. USER releases: SYSTEM keeps the curve.

**Extensions**

- 3a. Nothing within 12 pixels: no ring; a press does nothing.
- 2a. A curve has no control points yet (a stroke kept as drawn, a line an
  older version converted from edges):
  SYSTEM draws its two ends as points.
- 5a. USER presses on the line or an end of a curve that has no curve yet: SYSTEM fits one first,
  its line left where it is.
  If none can be fitted, SYSTEM warns "No curve holds this curve: draw it again".
- 6a. The curve cannot be laid whole there: SYSTEM keeps it as it was the last time it could, and
  writes "The curve cannot be laid there: it stays where it was" in the header.
- 6b. *Edge Snap* is on (E switches it, or the header) and USER drags a point: the point lands on
  the hard edge near the mouse within *Radius*, on a corner of them first, and the header says
  "Edge Snap: the point is on the edge". Holding Ctrl during the drag turns the snap the other
  way.
- 5b. The point pressed is one of several chosen, here or in *Select*: they all go as far on the
  screen as the mouse, as G moves them, with the points pinned to them. With *Edge Snap*, the point
  pressed lands on the edge and the others go as far as it does. A curve just drawn is chosen whole:
  a drag of one of its points moves it all; a click on the point first takes it alone.
- 5c. The curve crosses the cut of the mirror, turned on after it was drawn: the first move keeps
  the side where it lies most ([CURVES-MIRROR](#curves-mirror--draw-with-a-mirror)).
- 7a. USER presses Esc or the right button: SYSTEM puts back every curve as before the drag.

### CURVES-HANDLE-TYPE · Set the handles of a point

| | |
|---|---|
| Place | Draw on Mesh tool, *Edit Curve* or keyboard mode: V, or *Handle Type* in the header |
| Preconditions | A control point has been pressed (or chosen) in the curve edited last |
| Result | That point's handles of the type picked |
| Undo | one step |
| Code | `edit.py`: `OPENCLARE_OT_handle_type`, `OPENCLARE_MT_handle_type` |

**Main scenario**

1. USER presses V.
2. SYSTEM opens *Handle Type*: *Automatic*, *Vector*, *Aligned*, *Free*.
3. USER picks one.
4. SYSTEM sets the handles of the orange point and lays the curve again.

**Extensions**

- 1a. No point pressed yet: the items are greyed.
- 4a. The curve cannot be laid with them: SYSTEM warns that it stays where it was.

### CURVES-SLIDE · Slide a curve

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Slide Curve* |
| Preconditions | The target has curves |
| Result | The whole curve moved along the surface |
| Undo | one step |
| Code | `edit.py`: `Drag.to` (action SLIDE) |

**Main scenario**

1. USER picks *Slide Curve* and moves near a curve.
2. SYSTEM rings what a press would take, with "Slide".
3. USER drags the curve.
4. SYSTEM moves the whole curve along the surface with the mouse; a curve that goes round a limb
   moves along the limb only.
5. USER releases: SYSTEM keeps it.

**Extensions**

- 4a. The curve cannot be laid there: as CURVES-EDIT 6a.
- 5a. Esc or the right button: put back.

### CURVES-PULL · Pull curves onto the hard edges

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Pull to Hard Edges*, an experimental Alpha feature: in the column only while those are shown |
| Preconditions | The target has curves and hard edges |
| Result | The curves under the brush on the hard edges, or nearer them |
| Undo | one step per stroke |
| Code | `pull.py`: `OPENCLARE_OT_loop_pull`, `pull_curves`; `edge_pull.py`: `pulled` |

**Main scenario**

1. USER picks *Pull to Hard Edges*, sets *Radius* and *Strength* in the header.
2. SYSTEM draws the circle of the brush round the mouse, with "Pull" beside it.
3. USER drags over curves.
4. SYSTEM, at each fifth of the radius the mouse goes, moves the part of each curve under the
   circle toward the hard edge nearest it (those of CURVES-DRAW-SNAP), by *Strength* at the centre
   and less toward the rim; a part that comes near enough is put on the edge; the part moved is
   fitted again, with a corner where two edges meet.
5. USER releases: SYSTEM keeps the curves.

**Extensions**

- 1a. The mesh has no hard edge: SYSTEM says so; nothing moves.
- 4a. Control points outside the circle, and pinned points, stay where they are.
- 4b. A curve cannot be laid there: it stays as it was at the last dab.
- 5a. Esc or the right button: the curves put back.

### CURVES-ADD-POINT · Add a control point

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Add Point* |
| Preconditions | The target has curves |
| Result | A control point on the curve where it was clicked, the shape kept |
| Undo | one step |
| Code | `edit.py`: `clicked` (ADD) |

**Main scenario**

1. USER picks *Add Point* and moves over the line of a curve.
2. SYSTEM rings it, with "Add Point".
3. USER clicks.
4. SYSTEM puts a control point on the curve there.

**Extensions**

- 4a. The click falls on a control point already there (the ends of a segment), or the curve
  cannot be laid: SYSTEM warns "Add Point: nothing to do there, or the curve could not be laid".

### CURVES-DELETE-POINT · Delete a control point

| | |
|---|---|
| Place | Draw on Mesh tool, modes *Dissolve Point* (Ctrl X) and *Delete Point* (X) |
| Preconditions | The target has curves |
| Result | The control point dissolved (KEYS-DISSOLVE) or deleted (KEYS-DELETE); a gesture for a pen, with no key |
| Undo | one step |
| Code | `edit.py`: `OPENCLARE_OT_loop_edit` (REMOVE, DISSOLVE), `point_edits.py`: `dissolve_points`, `delete_points` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), SUP-01, SUP-05 |

**Main scenario**

1. USER picks *Dissolve Point* or *Delete Point* and moves over a control point.
2. SYSTEM rings it, with "Dissolve".
3. USER clicks: SYSTEM dissolves the point: the curve closes between its neighbours and keeps its
   line.

**Extensions**

- 1a. USER picks *Delete Point* instead. 2. SYSTEM rings the point with "Delete". 3. USER clicks:
  SYSTEM deletes the point with its two segments: the curve is cut there, a closed one opened.
- 3a. A curve left with fewer than two points goes, or a piece of it.

### CURVES-SIMPLIFY · Simplify a curve

| | |
|---|---|
| Place | Draw on Mesh tool, mode *Simplify Curve* |
| Preconditions | The target has curves |
| Result | Fewer control points; the shape a little smoother |
| Undo | one step |
| Code | `edit.py`: `clicked` (SIMPLIFY); `bezier.py`: `simplified` |

**Main scenario**

1. USER picks *Simplify Curve* and moves over a curve (a point or its line).
2. SYSTEM rings it, with "Simplify".
3. USER clicks: SYSTEM fits the curve again with fewer control points.
4. USER clicks again: fewer still, until nothing more can go.

**Extensions**

- 3a. Nothing can go: SYSTEM warns "Simplify: nothing to do there, or the curve could not be laid".
- 3b. Points of the curve are pinned: they stay where they are, with their pins.

### KEYS-SELECT · Choose points

| | |
|---|---|
| Place | Draw on Mesh tool, keyboard mode |
| Preconditions | The target has curves |
| Result | Points chosen, drawn orange; kept while Blender runs, not saved in the file |
| Undo | none |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_select`, `OPENCLARE_OT_loops_select_all` |

**Main scenario**

1. USER clicks a control point.
2. SYSTEM chooses it alone; its curve becomes the curve edited, and the point the one V sets.
3. USER Shift+clicks another.
4. SYSTEM adds it to those chosen (or takes it away if it was).

**Extensions**

- 1a. USER clicks the line of a curve: SYSTEM chooses all its points; Shift+click on a curve all
  chosen takes them away.
- 1b. USER clicks on nothing: SYSTEM chooses none.

**Variants**

- A: SYSTEM chooses every point of the curves shown. Alt+A: none.

### KEYS-DRAG · Drag what is pressed

| | |
|---|---|
| Place | Draw on Mesh tool, keyboard mode |
| Preconditions | The target has curves |
| Result | As [CURVES-EDIT](#curves-edit--drag-a-point-a-handle-or-the-line) |
| Undo | one step |
| Code | `edit.py`: `OPENCLARE_OT_loop_edit` (in the keyboard mode) |

**Main scenario**

1. USER moves near a point, a handle or a line.
2. SYSTEM rings it, with "Select".
3. USER drags it: SYSTEM does as CURVES-EDIT 6 and 7; a point dragged that was not chosen becomes
   the one chosen.

**Extensions**

- As CURVES-EDIT; *Edge Snap* is set in the header (E extrudes in this mode), Ctrl held turns it
  the other way.

### KEYS-TRANSFORM · Move, turn or scale the chosen points

| | |
|---|---|
| Place | Draw on Mesh tool, keyboard mode |
| Preconditions | The target has curves |
| Result | The chosen points moved; each laid on the surface under its place on the screen |
| Undo | one step |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_transform` |

**Main scenario**

1. USER chooses points ([KEYS-SELECT](#keys-select--choose-points)) and presses G.
2. SYSTEM moves the points with the mouse on the screen, lays each on the surface under where it
   falls, and writes "Move: click or Enter to keep, Esc to put back".
3. USER clicks, or presses Enter or Space: SYSTEM keeps them.

**Extensions**

- 1a. No point chosen: SYSTEM takes the point under the mouse, chosen; none: nothing happens.
- 2a. A point leaves the object: it stays where it was last on it.
- 2b. A curve cannot be laid: the header says it stays where it was.
- 3a. USER presses Esc or the right button: SYSTEM puts every curve back.

**Variants**

- R turns the points round their middle on the screen; S scales them from it ("Rotate", "Scale").
- R or S with one point alone: SYSTEM turns or scales its handles instead.

### KEYS-DELETE · Delete the chosen points

| | |
|---|---|
| Place | Draw on Mesh tool, any mode, X or Delete |
| Preconditions | Points chosen |
| Result | The points and their segments removed: the curves cut there; a piece left with fewer than two points, or that cannot be laid, removed |
| Undo | one step |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_delete`; `point_edits.py`: `delete_points`; `bezier.py`: `pieces` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), SUP-01 to SUP-04 |

**Main scenario**

1. USER presses X.
2. SYSTEM removes the chosen points and the segments on either side of each: a curve is cut there
   in pieces, each a curve of its own with the settings of the first (marks, mirror, locked), a
   closed curve opened there; a piece left with fewer than two points goes. The pins of the points
   left stay on them. SYSTEM chooses none.

**Extensions**

- 1a. Nothing chosen: nothing happens.
- 1b. Any mode of the tool: the same (MESH_OVERLAY.md GES-03).

### KEYS-DISSOLVE · Dissolve the chosen points

| | |
|---|---|
| Place | Draw on Mesh tool, any mode, Ctrl+X |
| Preconditions | Points chosen |
| Result | The points removed, the curves closed between the points left, their line kept |
| Undo | one step |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_dissolve`; `bezier.py`: `dissolved` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), SUP-05, SUP-06 |

**Main scenario**

1. USER presses Ctrl+X.
2. SYSTEM removes the chosen points; each run of points removed between two points left becomes one
   segment, whose two handles keep their way and take the lengths that fit the old line best, as
   Blender's Dissolve Vertices. SYSTEM chooses none.

**Extensions**

- 1a. Nothing chosen: nothing happens.
- 2a. An end of an open curve: cut off, the rest as it was.
- 2b. A curve left with fewer than two points goes; the pins of the points dissolved go with them.

### KEYS-SPLIT · Unpin, or split at the chosen points

| | |
|---|---|
| Place | Draw on Mesh tool, any mode, Y; with a pen, the mode *Split* (a click) |
| Preconditions | Points chosen, or a point under the mouse in *Split* |
| Result | Each pinned point unpinned; each curve split at its other points chosen that are not ends |
| Undo | one step |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_split`, `OPENCLARE_TL_loop_split`; `point_edits.py`: `split_points`; `bezier.py`: `split_runs` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), SUP-08 to SUP-12 |

**Main scenario**

1. USER presses Y.
2. SYSTEM takes the pinned points chosen out of their pins (a mirror pin too), where they are.
3. SYSTEM cuts each curve at its other points chosen, but its ends: two curves meeting there, the
   second with a point of its own and the settings of the first; a closed curve opens there. The
   line does not move. SYSTEM chooses none.

**Extensions**

- 1a. Alt+P: only 2.
- 1b. USER, in *Split*, moves over a point: SYSTEM rings it with "Unpin" or "Split"; a click does
  2 or 3 to that point alone.
- 3a. Nothing to do (no pin, only ends): SYSTEM says so in the status bar.

### KEYS-PEN · The keys' gestures with a pen

| | |
|---|---|
| Place | Draw on Mesh tool: the header of the keyboard mode; the Extrude mode; Shift Space |
| Preconditions | The target is a mesh |
| Result | Every key of the keyboard mode has a gesture with no key held (docs/MESH_OVERLAY.md, "Shortcuts") |
| Undo | one step each, as its key |
| Code | `tool_state.py`: `pen_mode`; `selection.py`: `click_choose`; `keyboard.py`: `draw_header`, `OPENCLARE_MT_loops_select`, `OPENCLARE_MT_loops_curve`, `OPENCLARE_OT_loops_transform_button`, `OPENCLARE_OT_loops_select_linked`, `OPENCLARE_OT_loops_cyclic`, `OPENCLARE_TL_loop_extrude`; `column.py`: `OPENCLARE_MT_loops_modes` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), RAC-01 to RAC-38 |

**Main scenario**

1. USER sets **Extend** in the header, then taps points and lines: SYSTEM adds each to the choice;
   **Subtract** takes them away; a lasso does the same; **Set** is the plain choice.
2. USER picks All, None, Invert or Linked in the menu **Select** (keys A, Alt A, Ctrl I, Ctrl L).
3. USER taps **Move**, **Rotate** or **Scale**: SYSTEM starts G, R or S on the points chosen; a tap
   keeps, the side button puts back.
4. USER picks *Toggle Cyclic* in the menu **Curve** (Alt C): SYSTEM closes the curve, or opens it.
5. USER, in **Extrude**, taps an end, then taps on: each tap a new point after the last (Ctrl+click).

**Extensions**

- 1a. Shift or Ctrl held: they add or take away whatever the header says.
- 2a. L with the mouse on a curve chooses it whole; Shift L takes it away.
- 5a. Shift Space lists the modes; a click takes one.

### KEYS-ADD · Add a point, or extend an end

| | |
|---|---|
| Place | Draw on Mesh tool, keyboard mode, Ctrl+click |
| Preconditions | The target has curves |
| Result | A new control point, chosen alone |
| Undo | one step |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_add` |

**Main scenario**

1. USER Ctrl+clicks on the line of a curve.
2. SYSTEM puts a control point on the curve there and chooses it.

**Extensions**

- 1a. USER Ctrl+clicks off the curves with one end of an open curve chosen alone: SYSTEM adds a
  point there after that end, the handles of both made smooth, and chooses it.
- 1b. No end chosen: SYSTEM warns "Choose the end of an open curve first, or click on a curve".
- 2a. The curve cannot be laid: SYSTEM warns that it stays where it was.

### KEYS-EXTRUDE · Extrude from an end

| | |
|---|---|
| Place | Draw on Mesh tool, keyboard mode, E |
| Preconditions | One end of an open curve chosen alone |
| Result | The curve one point longer at that end |
| Undo | two steps: the point added, then its move |
| Code | `keyboard.py`: `OPENCLARE_OT_loops_add` (extrude), `OPENCLARE_OT_loops_transform` (follow) |

**Main scenario**

1. USER chooses the end point of an open curve and presses E.
2. SYSTEM adds a point a little out from that end, chooses it, and starts moving it with the
   mouse ([KEYS-TRANSFORM](#keys-transform--move-turn-or-scale-the-chosen-points), 2).
3. USER clicks: SYSTEM keeps it.

**Extensions**

- 1a. No end chosen alone: SYSTEM warns "Choose the end of an open curve first, or click on a curve".
- 3a. Esc or the right button: the move is put back; the added point stays at its first place.

### CURVES-SEE · See the curves and the quads along them

| | |
|---|---|
| Place | 3D viewport, any tool |
| Preconditions | The active object, or the original of the active result, has curves, in a Mesh Overlay that is shown (its eye in *Mesh Overlays*) |
| Result | Drawn only; nothing written |
| Undo | none |
| Code | `overlay.py`: `draw_loops`, `draw_rows`; `loop_rows.py`: `SizeField`, `quads_along` |

**Main scenario**

1. USER makes the object, or one of its results, active.
2. SYSTEM draws each curve shown on the object, and on the active result if it is elsewhere:
   orange red if it is a seam, else violet if it is sharp or creased, else cyan; grey if it is
   left out of the remesh; with its mirrors.
3. SYSTEM draws a row of quads either side of each curve the remesh follows, of the size the
   project asks for: the size the shape calls for where the row lies, smaller in bends and round
   thin parts, as the engine reads it for *Quads* or for *Sizes*; until that is read, a moment
   after a change of the shape or its settings, one size for the whole surface, the *Largest*
   with *Sizes*, else the edge of as many equal squares as *Quads*, and the panel says so; beside
   a closed curve, the number of edges round it.
4. SYSTEM fills in red the quads that cannot be laid (a bend tighter than a quad; another curve, a
   border or the curve itself closer than a quad), and puts a red dot at each open end.
5. USER edits a curve: SYSTEM works the rows out again a moment later, showing those of before
   meanwhile.

### CURVES-FOLLOW · Curves follow a change of the mesh

| | |
|---|---|
| Place | the object, in Sculpt Mode, Edit Mode or Object Mode |
| Preconditions | The object has curves |
| Result | The curves on the surface as it now is |
| Undo | with the change that caused it |
| Code | `anchor.py` |

**Main scenario**

1. USER sculpts the object (no Dyntopo), moves vertices in Edit Mode, or changes a shape key or
   an armature: the faces stay the same.
2. SYSTEM, once the change has stopped (a stroke ended, a move confirmed), moves each control point
   of each curve with the triangle it lies on, turns its handles with it, and lays again on the
   surface the line of the segments it changed. The curves of every overlay follow, the active one or
   not, shown or not.

**Extensions**

- 1a. The faces change (a cut, a dissolve, a subdivide). 2. SYSTEM, at the end of the action in
  Edit Mode, lays each point on the nearest place of the surface; no point goes.
- 1b. USER deletes faces under a curve, however (Delete Faces, Vertices or Edges, a whole part,
  one face or two). 2. SYSTEM, at the end of the action, still in Edit Mode, takes away what of
  the curve was drawn on the faces deleted, as a drawing goes with a piece cut out of a sheet, and
  cuts the curve on the rim of what is left, where its line leaves it: a control point is put
  there, at the end of each piece left, the shape of the line kept up to it. A closed curve opens;
  an open one falls in pieces, each a curve with the settings of the first; a curve all on the faces
  deleted goes, and so does a piece with fewer than two points. A control point left keeps its
  pins; a pin on a point that went goes with it. Faces cut (Subdivide, Knife) or merged (Dissolve)
  take nothing away; of a face cut in pieces, a piece deleted takes what was drawn on it. SYSTEM says
  how many points and curves went in the console only.
- 1c. USER opens a file saved when only the active overlay followed, its other curves left behind.
  2. SYSTEM lays them on the mesh as it is now, takes none away, and says so in the status bar.

### CURVES-MIRROR · Draw with a mirror

| | |
|---|---|
| Place | 3D viewport, the Draw on Mesh tool, any mode; the panel *Remesh* |
| Preconditions | A mesh with or without curves is the active object |
| Result | The curves kept on one side of the plane of symmetry, points pinned on its cut; the remesh follows each curve and its image |
| Undo | each gesture, as without the mirror |
| Code | `mirror.py` (the cut, the clip, the mirror pins), called by `edit_session.Session.take`, `draw`, `pins` |
| Proposal | [MESH_OVERLAY.md](MESH_OVERLAY.md), MIR-01 to MIR-27 |

**Main scenario**

1. USER clicks X, Y or Z beside *Mirror* in the header of the Draw on Mesh tool (the same setting as
   *Symmetry* in the panel *Remesh*).
2. SYSTEM draws the cut, where the plane through the origin of the object across that axis cuts the
   mesh, in the colour of the axis, and each curve's image across the plane.
3. USER draws a stroke across the cut.
4. SYSTEM, before the release, rings the place where the stroke meets the cut with "Mirror"; at the
   release, keeps the part of the stroke on the side it started on, its end on the cut and pinned there
   (a ring round the point).
5. USER drags that end, or any point, beyond the cut (Edit, G, R, S, Slide), or Ctrl+clicks or presses
   E beyond it.
6. SYSTEM stops the point on the cut, at its nearest place, and pins it there; a point pinned on the
   cut slides along it.

**Extensions**

- 3a. The stroke ends within 12 pixels of the cut: its end is snapped onto it and pinned there.
- 3b. Ring Curve round a body the plane cuts: the side holding most of the ring is kept, an open curve
  with both ends pinned on the cut.
- 5a. In Pin, a point dropped on the cut, or a lasso round a point and a stretch of the cut: the point
  goes onto the cut and is pinned there.
- 5b. Alt+P, or Unpin: the mirror pin goes; the point stays where it is.
- 5c. The mesh changes (CURVES-FOLLOW): the points pinned on the cut are put back on it.
- 1a. The same button again: the mirror is off, its pins kept but not imposed.
- 2a. A curve drawn before the mirror was on crosses the cut, or the mesh changed under it: it stays
  whole, also when a pin moves it, until the first gesture that takes it. That gesture cuts it, keeps
  what is on the side where it lies most, its ends pinned on the cut, each part left a curve; Esc
  puts it back whole.

## 5. The Curves panel

A sub-panel of *Input*, closed at first, for an object that is not a result.

### LIST-CHOOSE · Choose, rename, leave out or hide a curve

| | |
|---|---|
| Place | panel, *Curves*, the list |
| Preconditions | The object has curves |
| Result | As the gesture says; the curve chosen shows its handles in the viewport and its *Curve* panel |
| Undo | Blender's |
| Code | `panels.py`: `OPENCLARE_UL_loops`, `OPENCLARE_PT_loops`; `loops.py`: `summary`; `loop_rows.py`: `row_text` |

**Main scenario**

1. USER opens *Curves*.
2. SYSTEM says "*n* curves: *c* closed, *o* open" (and how many left out and hidden), "Quad size
   *h* everywhere", and lists the curves, one row each: a checkbox, the name with an icon (red
   error icon if quads along it are red), "*n* round" or "*n* along" (with "*r* red", "2 ends"),
   a mirror icon if mirrored, and an eye; then *Clear*.
3. USER clicks a row: SYSTEM makes that curve the one chosen (and the curve edited).

**Variants**

- Double click on the name: rename it.
- The checkbox off: the curve is left out of the remesh, kept and drawn grey, with no quads along
  it; the row says "left out".
- The eye: the curve is hidden in the viewport; no tool takes it; the remesh still follows it.
- The eye of the overlay off, in *Mesh Overlays*: none of its curves is drawn.
- With no curves, the panel says "Draw with the Draw Curve tool (T)".

### CURVE-SET · Set a curve

| | |
|---|---|
| Place | panel, *Curve*, under the list |
| Preconditions | A curve chosen in the list |
| Result | The curve's settings changed; the next remesh reads them |
| Undo | Blender's |
| Code | `panels.py`: `OPENCLARE_PT_loop`; `loops.py`: `OpenclareLoop`, `mirrors` |

**Main scenario**

1. USER chooses a curve in the list.
2. SYSTEM shows its *Name*, *Follow*: *Strict* (the default) or *Loose*, *Mark*: *Sharp*, *Seam*, and
   *Mirror* X, Y, Z; all greyed while the curve is left out.
3. USER sets them.
4. SYSTEM draws the curve in the colour of its marks, and its mirrors across the planes of the
   object through its origin.

**Extensions**

- 3a. USER switches on *Mirror* across a plane the curve crosses: SYSTEM makes no copy across it
  and says "It crosses the *X* plane: it is its own mirror there".

### LIST-DELETE · Delete the curve chosen

| | |
|---|---|
| Place | panel, *Curves*, the cross beside the list |
| Preconditions | A curve chosen |
| Result | The curve removed; the list stays on the curve after, or the last |
| Undo | one step |
| Code | `draw.py`: `OPENCLARE_OT_loop_delete` (index given) |

**Main scenario**

1. USER clicks the cross: SYSTEM removes the curve chosen.

### LIST-CLEAR · Clear the curves

| | |
|---|---|
| Place | panel, *Curves*, *Clear* |
| Preconditions | The object has curves |
| Result | No curve left |
| Undo | one step |
| Code | `loops.py`: `OPENCLARE_OT_loops_clear` |

**Main scenario**

1. USER clicks *Clear*: SYSTEM removes every curve of the object, with no confirmation.

### LIST-CONVERT · Convert old curve objects

| | |
|---|---|
| Place | panel, *Curves*, a box under the list |
| Preconditions | The object has curve objects drawn by an openclare from before the Mesh Overlays |
| Result | One curve of the active overlay per stretch of those curve objects, marks kept; the curve objects deleted |
| Undo | one step |
| Code | `loops.py`: `OPENCLARE_OT_curves_to_loops` |

**Main scenario**

1. USER opens a file from before the Mesh Overlays.
2. SYSTEM says "*n* curve objects of an older openclare, no longer read", with *Convert Old Curves*.
3. USER clicks it: SYSTEM makes the curves, deletes the curve objects, and says "*l* curves made of
   *n* curve objects".

## 6. The Poles tool and panel

Beta: shown only with the Beta features. The poles are the irregular vertices of
the last result, kept on the object it was made from; those *touched* (moved, added or pinned)
are kept by the next remesh, which places the others round them.

They are drawn and edited on the result, never on the object: the curves drawn on the object
change the next remesh, and with it its poles. A pole that is a vertex of the result is drawn as
its own edges, coloured from the vertex to half their length, with a small circle round it; one
moved or added by hand, where the result has no vertex of its valence, as a circle with as many
spokes as its valence. Valence 3 is orange, 5 blue; a touched pole has a white ring. None is a
dot, which would be taken for a point of a curve. While the Draw on Mesh tool is active, no pole is drawn.

The tool *Poles (openclare)* works on the active result.

| Gesture | Does |
|---|---|
| drag a pole | move it |
| 3, 5 | add a pole of that valence under the mouse |
| P | pin or free the pole under the mouse |
| X, Delete | remove the pole under the mouse |

### POLES-MOVE · Drag a pole

| | |
|---|---|
| Place | Poles tool |
| Preconditions | The active object is a result whose object has poles |
| Result | The pole where it was let go, touched |
| Undo | one step |
| Code | `poles.py`: `OPENCLARE_OT_pole_move`, `under_mouse` |

**Main scenario**

1. USER takes the Poles tool.
2. SYSTEM shows in the header "*n* poles: *a* of valence 3, *b* of 5; *t* touched" and *Free
   All*, and draws the poles while the tool is active.
3. USER drags a pole (within 15 pixels; of several, the nearest to the surface under the mouse).
4. SYSTEM moves it along the surface with the mouse.
5. USER releases: SYSTEM keeps it, touched.

**Extensions**

- 2a. The active object is not such a result: the header says "Select a result of the remesh to
  edit its poles", and the tool does nothing.
- 3a. No pole under the mouse: the press goes to Blender.
- 4a. USER presses Esc or the right button: SYSTEM puts it back, touched as it was.

### POLES-ADD · Add a pole

| | |
|---|---|
| Place | Poles tool, 3 or 5 |
| Preconditions | The active object is a result whose object has poles |
| Result | A new touched pole of that valence on the surface under the mouse |
| Undo | one step |
| Code | `poles.py`: `OPENCLARE_OT_pole_add` |

**Main scenario**

1. USER points at the surface and presses 3 (or 5): SYSTEM adds the pole there.

**Extensions**

- 1a. The mouse is off the object: nothing happens.

### POLES-PIN · Pin or free a pole

| | |
|---|---|
| Place | Poles tool, P |
| Preconditions | The active object is a result whose object has poles |
| Result | The pole touched if it was free, free if it was touched |
| Undo | one step |
| Code | `poles.py`: `OPENCLARE_OT_pole_pin` |

**Main scenario**

1. USER points at a pole and presses P: SYSTEM switches it, and rings it or takes its ring away.

### POLES-REMOVE · Remove a pole

| | |
|---|---|
| Place | Poles tool, X or Delete |
| Preconditions | The active object is a result whose object has poles |
| Result | The pole removed |
| Undo | one step |
| Code | `poles.py`: `OPENCLARE_OT_pole_remove` |

**Main scenario**

1. USER points at a pole and presses X: SYSTEM removes it.

### POLES-PANEL · Free all, clear

| | |
|---|---|
| Place | panel of a result, *Poles* (closed at first); *Free All* also in the header of the tool |
| Preconditions | Experimental features shown; a result is shown |
| Result | As the button says |
| Undo | one step |
| Code | `panels.py`: `OPENCLARE_PT_poles`; `poles.py` |

**Main scenario**

1. USER opens *Poles*.
2. SYSTEM shows the count of the poles, "The Poles tool moves, adds, pins and removes them", *Free
   All* and *Clear*.
3. USER clicks *Free All*: SYSTEM frees every pole; the next remesh places them all.

**Variants**

- *Clear*: SYSTEM forgets every pole; the next remesh starts the project again.
- A result of triangles, which has no poles: the panel says "A result of triangles has no poles".

### INSPECT-DISPLAY · Show the project outside its tools

| | |
|---|---|
| Place | sidebar of the 3D viewport (N), tab *openclare*, panel *Openclare Inspect* |
| Preconditions | none |
| Result | The viewport draws what is ticked, outside the tools that edit it |
| Undo | not an undo step: a checkbox of the scene, kept in the file |
| Code | `base/inspect.py`, `bridge/inspect.py`: `OPENCLARE_PT_inspect`; `mesh_overlay/overlay.py`: `parts_drawn`; `remesh/poles.py`: `drawn`; `remesh/helices.py`; `remesh/tmesh.py` |

**Main scenario**

1. USER opens the panel: SYSTEM shows *Display*, all off: *Poles*, *Curves* with *Seam*, *Hard*
   and *Soft* under it, *Helices*, *Patches*, *Symmetry*.
2. USER ticks *Curves*: SYSTEM draws the curves on the object and on its results, whatever tool is
   active.
3. USER unticks *Seam*: SYSTEM no longer draws the curves marked Seam alone.

**Extensions**

- 2a. The Draw on Mesh tool is active and draws on the object: SYSTEM draws every curve and the cut
  of their mirror, whatever is ticked.
- 2b. The Poles tool is active: SYSTEM draws the poles, whatever is ticked.
- 2c. The model shown was applied: SYSTEM draws neither the curves, nor the poles, nor the cut, ticked
  or not; the Draw on Mesh tool draws the curves again.
- 2d. *Poles* ticked while a tool of the curves is active: the poles are not drawn, as they would be
  taken for its points.
- *Symmetry*: SYSTEM draws the cut of the mirror of the curves on the object.
- *Patches*: SYSTEM draws the T-mesh of the last remesh of the object, its rectangles in soft colours
  with their borders and cuts, as the run showed it; with no remesh since Blender started, the panel
  says "Patches: remesh the object to see its T-mesh".
- *Helices*: SYSTEM draws in red the edges of the mesh the active object shows that are on helices,
  loops that come back beside themselves along a whole turn, and says how many.
- Experimental features hidden, Stable chosen: every checkbox is still shown and draws, none is experimental.

## 7. Gaps found while reading the code

What the code of `main` does that looks unintended, or what the documents say that it does not do.

1. **A press of Draw Curve off the object stops every cue of the tool.** `OPENCLARE_OT_draw_loop.invoke`
   adds itself to `tool_state.DRAWING` before it looks for the target and the surface under the mouse,
   and leaves without taking itself out when there is none (no selected mesh, or the press off
   the object). `draw_cursor` and the tooltips of the column draw nothing while `DRAWING` is not
   empty: after such a press, the snap circle, the red of Delete Curve, the rings of the editing
   modes and the help of the column are gone until Blender is restarted or the add-on reloaded.
2. **Keys of another mode go to Blender.** In a mode of the column, a key that mode does not have
   is handed to Blender's Object Mode: X in Draw Curve opens Blender's menu to delete the object,
   A selects every object. In the keyboard mode the same keys act on the curves.
3. **Clear and the cross of the list act on the active object, not on the one the panel shows.**
   `OPENCLARE_OT_loops_clear` and `OPENCLARE_OT_loop_delete` (index given) take
   `loops.owner_shown` (the active object, or the original of the active result), while the panel
   shows `context.object`: with the Properties editor pinned to another object, they act on
   another object's curves. *Clear* asks for no confirmation.
4. **Points lost under deleted faces are said only in the console** (`anchor.py`), not in the
   status bar or the panel.
5. **CURVE_EDITING.md lists modes the code does not have.** Section 3 of
   [CURVE_EDITING.md](CURVE_EDITING.md) has *Cut Curve*, *Redraw Curve*, *Pick Curve* and *Join,
   Close*; none is in the column. Closing at the start of a stroke and taking up an end
   ([CURVES-DRAW](#curves-draw--draw-a-curve), 3b and 7a) are there; joining two curves is not.
6. **The states of a curve after a remesh are not shown.** Section 5 of CURVE_EDITING.md asks for
   *held*, *broken* and *let go* per curve in the list and on the strip; the list shows the quads
   along each curve, and the report of a result counts the edges along all the curves together.

7. **Ctrl+Z after faces deleted in Edit Mode is not checked.** The curves are cut there at the end
   of the action ([CURVES-FOLLOW](#curves-follow--curves-follow-a-change-of-the-mesh), 1b), and they
   are data of the mesh that an undo step of Edit Mode may not hold: whether Ctrl+Z brings back the
   curve with the faces is not yet tested.