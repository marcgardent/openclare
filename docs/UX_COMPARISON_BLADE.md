# Drawing curves on a mesh: openclare and Blade compared

*[Version française](UX_COMPARISON_BLADE.fr.md)*

<p class="subtitle">What openclare and Blade each do to draw curves on a mesh, row by row, where they differ, and how to make them one UX.</p>

One row per thing the user wants to do, what each project does for it, where they differ, and a proposal to make
them the same. The aim is one UX for both, so that an artist who learns one knows the other.

Sources, each read in full:

- openclare: [UX_USE_CASES.md](UX_USE_CASES.md) (PR #417, add-on 0.40.0 on `main`), cases cited as `LOOPS-DRAW` (now `CURVES-DRAW`),
  `KEYS-ADD`…; and [PINS.md](PINS.md) (PR #414, not merged yet), cases cited as `PIN-UC1`… Rows marked **(#414)**
  describe that PR, not `main`.
- Blade: `docs/ux/draw-on-mesh-use-cases.md` in the Blade repository (read from the code at `fcfe23d`), cases cited
  as `UC-DOM-05`… and its own gaps as `INC-nn`.

Both are written from the code, as Unified Process use cases. Where a row says "none", the two agree.

This comparison describes openclare as it was then. Since 16 December 2026 it follows rows 1 and
2.1: its loops are the curves of a **Mesh Overlay**, several to a mesh, one active
([MESH_OVERLAY.md](MESH_OVERLAY.md)), its tool is named *Draw on Mesh*, and its use cases
`LOOPS-*` are `CURVES-*`.

## 1. Words

| openclare | Blade | Proposal |
|---|---|---|
| loop | curve | **curve** for the thing drawn (it is a Bezier curve in both); *loop* only for a closed curve, as in Blender's edge loops |
| the object's list of loops (one per object) | Curve Layers (several per mesh, one active) | keep both ideas, one word: **Curve Layer**; openclare's list becomes the curves of its one layer until it needs more |
| control point, handle, line | control point, handle (end), line | none |
| chosen (points) | selected | **selected**, Blender's word |
| loop edited, point pressed (orange) | no such idea: every selected point shows its handles | see row 4.6 |
| hard pin, soft pin | T pin, X pin | see section 6 |

## 2. Getting to the tools

| Intent | openclare | Blade | Gap | Proposal |
|---|---|---|---|---|
| 2.1 Start drawing on a mesh | Toolbar of Object Mode: the tool *Loops*; works on the active selected mesh (`CURVES-TOOL`) | A mode of its own, *Draw on Mesh*, by Ctrl Tab or the Mode combo (`UC-DOM-01`) | A tool in Object Mode against a mode | Keep each: Blender gives an add-on no new mode. Name the openclare tool *Draw on Mesh* so both read the same |
| 2.2 The default state | No mode lit, the *keyboard mode*: click selects, drag edits, Blender's curve keys (`CURVES-TOOL`, `KEYS-*`) | Tool *Edit Curve*, lit (`UC-DOM-04`) | Same behaviour, but openclare also has a separate *Edit Loop* mode that drags without selecting | Make openclare's default a lit **Edit Curve** button, and drop the *Edit Loop* mode it duplicates (its Edge Snap and F radius move to Edit Curve) |
| 2.3 The tools offered | Column of 8 modes: Draw, Ring, Delete Loop; Edit, Slide; Add Point, Delete Point, Simplify; + Pin (#414) | Toolbar of 7: Draw Curve, Delete Curve; Edit Curve; Add Point, Delete Point; Pin, Unpin (`UC-DOM-04`) | openclare has Ring, Slide, Simplify; Blade has Unpin | One list, same order and names: Draw, Ring, Delete Curve; Edit, Slide; Add Point, Delete Point, Simplify; Pin, Unpin. Blade adds Ring, Slide, Simplify when it can; openclare adds Unpin (Alt P already does it) |
| 2.4 Go back to the default | Click the lit mode again, or the tool's button (`CURVES-TOOL` 5a) | No way but the toolbar; Ctrl P does not toggle (`INC-10`) | openclare toggles, Blade does not | Both: clicking the lit tool, or Esc outside a gesture, returns to Edit Curve |
| 2.5 Keys while another tool is lit | Handed to Blender's Object Mode: X deletes the object (UX_USE_CASES §8, item 2) | Every key of the mode works whatever the tool (`R2`) | openclare's is a trap | Blade's rule in both: G, X, A… act on the curves in every tool |
| 2.6 Choose a tool by key | None | Ctrl P for Pin only (`UC-DOM-27`) | — | Shift Space opens the tool list in both (Blender's toolbar popup); Ctrl P see 6.1 |
| 2.7 Help on a tool | Hover the button: name and help; the header shows the tool's settings (`CURVES-TOOL` 4, 6) | Hover: name and description (`UC-DOM-04`) | none | — |

## 3. Drawing and deleting curves

| Intent | openclare | Blade | Gap | Proposal |
|---|---|---|---|---|
| 3.1 Draw a curve | Draw: drag on the object; the point follows on a 30 px rope; drag back to erase; release fits a Bezier within *Fit* px (`CURVES-DRAW`) | Draw Curve: drag; samples every 3 px, simplified at 6 px, Automatic handles (`UC-DOM-24`) | No rope and no erase-back in Blade | openclare's stroke in both (rope, erase-back) |
| 3.2 Close a curve while drawing | A dashed ring round the start once the stroke is long; filled with "Close" when over it; release closes (`CURVES-DRAW` 4a, 7a) | Closes by itself if it ends within 12 px of its start, > 48 px long (`UC-DOM-24`) | Shown and chosen against silent | openclare's: the user sees it will close before letting go |
| 3.3 Go on from the end of a curve | Press within 15 px of an open end: the curve is taken up from there (`CURVES-DRAW` 3b) | Not done (`UC-DOM-24` 2a) | — | openclare's in both |
| 3.4 Press off the mesh | Nothing drawn, no word; and a bug stops every cue (UX_USE_CASES §8, item 1) | Says "Draw on the model" (`UC-DOM-24` 1a) | — | Blade's message in both; fix openclare's bug |
| 3.5 Keep a stroke on a crease or a hard edge | S menu, or V / R / E: Valley, Ridge, Edge; F sets the radius (`CURVES-DRAW-SNAP`, `CURVES-RADIUS`) | None (`INC-25`) | — | Blade takes openclare's snaps and keys |
| 3.6 Cross or end on another curve while drawing | **(#414)** Pinned at each crossing; an end that stops on a curve snaps and pins there (`PIN-UC7`) | Nothing (`UC-DOM-24` 2a) | — | openclare's in both |
| 3.7 Ring a limb | Ring: a line across the limb makes a closed curve all round it (`CURVES-RING`) | None | — | Blade adds it later |
| 3.8 Delete a curve | Delete Loop: hover lights it red with "Delete"; click (on release) deletes; 15 px (`CURVES-DELETE`) | Delete Curve: hover red; deletes **on press**; 12 px (`UC-DOM-25`) | Press against release; label; reach | On release in both (a press dragged away gives up, `INC-09`); the word beside the mouse in both |
| 3.9 Delete every curve | *Clear* in the panel, no confirmation (`LIST-CLEAR`) | − removes a whole layer (`UC-DOM-34`) | — | Both ask before deleting more than one curve |
| 3.10 Rename, hide, leave out a curve | Loops panel: rename, eye, checkbox (`LIST-CHOOSE`) | Per layer only: rename; no hide (`UC-DOM-34`, `INC-32`) | Per curve against per layer | Hide and rename per layer in both; openclare's per-curve settings (marks, mirror, locked) stay openclare's, they serve the remesh |

## 4. Selecting and editing

| Intent | openclare | Blade | Gap | Proposal |
|---|---|---|---|---|
| 4.1 Select a point | Click; Shift+click adds or takes away (`KEYS-SELECT`) | Same, within 12 px, a click moving under 6 px (`UC-DOM-05`) | none | — |
| 4.2 Select a whole curve | Click its line; Shift+click on a curve all selected takes it away (`KEYS-SELECT` 1a) | Click its line; Shift adds; inactive layers ignored (`UC-DOM-06`) | Shift on a selected curve | Shift+click toggles, as for a point; add L / Ctrl L (Select Linked, `INC-18`) in both |
| 4.3 Select none | Click on nothing; Alt A (`KEYS-SELECT`) | Click on nothing; Alt A (`UC-DOM-07`, `UC-DOM-09`) | none | — |
| 4.4 Select all, invert | A; no invert | A; Ctrl I (`UC-DOM-09`) | Ctrl I | openclare adds Ctrl I |
| 4.5 Select an area | **(#414)** Drag from nothing: a lasso; Shift adds, Ctrl takes away | Drag from nothing: a box; Shift adds, Ctrl takes away (`UC-DOM-08`) | Lasso against box | Lasso in both (a curve on a curved mesh fits a lasso better); B for a box later |
| 4.6 Whose handles are shown | The handles of the curve edited last; V sets the one point pressed last (`CURVES-EDIT` 2) | The handles of every selected point (`UC-DOM-05`) | Two ideas of "current" | Blade's (Blender's): handles of the selected points |
| 4.7 Drag a point | Drag it; it follows on the surface; Ctrl inverts Edge Snap (`CURVES-EDIT`, `KEYS-DRAG`) | Drag it; drags the whole selection (`UC-DOM-10`) | One point against the selection | Blade's: a drag moves the selection, as G would. Edge Snap goes to Blade |
| 4.8 Drag a handle | Drag its end on the surface; the other handle stays in line unless a corner (`CURVES-EDIT` 6) | Same; Automatic becomes Aligned, Vector becomes Free (`UC-DOM-13`) | Type change written only in Blade | The same rule in both, written; Alt breaks the alignment while held (`INC-26`) |
| 4.9 Bend the line between two points | Drag the line: it bends through the mouse (`CURVES-EDIT` 6) | Not possible: a press on a line selects | — | openclare's drag of the line in both |
| 4.10 Slide a whole curve | Slide: drag it along the surface (`CURVES-SLIDE`) | None | — | Blade adds it later |
| 4.11 Move, rotate, scale | G, R, S on the screen, each point laid on the surface; R/S on one point turns its handles; Enter, Space or click keep, Esc or right button put back (`KEYS-TRANSFORM`) | Same, and a header gizmo; Space not a confirm (`UC-DOM-11`, `UC-DOM-12`) | Space; gizmo | Space confirms in Blade too; gizmo stays Blade's (Blender's gizmos do not edit an add-on's curves) |
| 4.12 Set the handle type | V: Automatic, Vector, Aligned, Free; on the one point pressed last (`CURVES-HANDLE-TYPE`) | V: on every selected point; also in the N sidebar (`UC-DOM-21`, `UC-DOM-22`) | One point against the selection | Blade's: every selected point |
| 4.13 Where a curve cannot be laid | Kept as it was last laid; the header says "it stays where it was" (`CURVES-EDIT` 6a) | A point off the model stays; nothing said (`UC-DOM-11` 4a) | — | openclare's message in both |
| 4.14 Fewer control points | Simplify: each click removes some (`CURVES-SIMPLIFY`) | None | — | Blade adds it later |

## 5. Points

| Intent | openclare | Blade | Gap | Proposal |
|---|---|---|---|---|
| 5.1 Insert a point on a curve | Add Point: click the line (`CURVES-ADD-POINT`); keyboard mode: Ctrl+click on the line (`KEYS-ADD`); **(#414)** Alt+click (`PIN-UC5`) | Add Point: click; anywhere: **Alt + right button** on the line (`UC-DOM-23`) | Alt+left against Alt+right | **Alt+click** (left) in both, as PINS.md rules; Blade keeps Alt+right as an alias |
| 5.2 Extend an end to a click | One end selected alone, Ctrl+click off the curves (`KEYS-ADD` 1a; `PIN-UC4` 3a) | One end selected, Ctrl+click anywhere (`UC-DOM-14`) | none | — |
| 5.3 Start a new curve by clicks | **(#414)** Nothing selected, Ctrl+click: a lone point, a curve to extrude from (`PIN-UC4` 1a) | Nothing selected, Ctrl+click: a yellow *pending* point, not saved; a second Ctrl+click makes a 2-point curve (`UC-DOM-14`) | A real point against a pending one | openclare's (and Blender's): the first click makes the point (`INC-14`) |
| 5.4 Extrude: Ctrl+click OR E | Ctrl+click: one end selected alone; **(#414)** Ctrl+click OR E on an inner point: a new curve from it, its first point pinned (`PIN-UC4` 3b). E: one end alone; Esc keeps the new point; two undo steps (`KEYS-EXTRUDE`) | E: every selected point; from an inner point a new 2-point curve, X-pinned; Esc keeps them stacked; the step is "Move" (`UC-DOM-17`, `INC-11`); Ctrl+click does not branch | Ctrl+click and E differ; one point against many; Esc | Marc's rule, one case (DOM-13): Ctrl+click OR E extrude as in Blender, on every selected point; from an inner point the new curve is pinned to it, from an end the curve just grows; the click never catches on another curve; Esc removes what was made; one step "Extrude" |
| 5.5 Ctrl+drag | Nothing | A box that deselects (`UC-DOM-08` 1b); a shaky Ctrl+click becomes one (`INC-06`) | — | Ctrl+drag stays the subtracting lasso of 4.5 only after a drag threshold, in both |
| 5.6 Delete points: X OR Delete OR a click in Delete Point | X or Delete, at once; a curve under two points goes (`KEYS-DELETE`). Delete Point: click; warns if the curve would keep under two points (`CURVES-DELETE-POINT`) | X or Delete, the same; a closed curve left with two opens (`UC-DOM-20`). Delete Point: lights red, deletes on press, silent (`UC-DOM-26`) | Press; message | One case (DOM-15): X without a menu (Blender's would only offer *Vertices* here), on release, with openclare's message |
| 5.7 Close a curve, join two | **(#414)** F: the two ends of one curve close it; a point of each of two curves: one curve goes on with a new point at the other, pinned to it; nothing merged or moved (`PIN-UC3`) | F, Make Segment: two ends of two curves become one curve; Alt C toggles cyclic (`UC-DOM-18`, `UC-DOM-19`) | Two curves: extend and pin against merge; Alt C | openclare's F in both (the curves stay two, held by a pin); close: F OR Alt C, one case (DOM-14) |

## 6. Pins

The two projects differ most here: openclare pins **points to points**, Blade also pins **an end to a line**.

| Intent | openclare **(#414)** | Blade | Gap | Proposal |
|---|---|---|---|---|
| 6.1 Take the pin tool | Pin button in the column (`PIN-UC1`) | Pin in the toolbar, or Ctrl P (`UC-DOM-27`) | Ctrl P | Ctrl P pins the selected points at once, as F does (Blade's `INC-17`), not a tool switch |
| 6.2 What a pin is | Two or more points held as one place, never two of one curve (R1); a point and a curve: a point is put on the curve, then the two points pinned (R2) | X pin: two points held together. T pin: an end rests on a segment at a parameter and slides along it (`pin.rs`) | No T pin in openclare; no n-way pin in Blade | Marc's rule (PINS.md R2) in both: points only, n of them; Blade's T becomes a point put on the curve and pinned. Whether an end should slide along a curve is left open |
| 6.3 Pin by dragging a point | Drag onto a point of another curve (pin) or a curve (point put there, pin); an end onto an end **merges** (R3) (`PIN-UC1`) | Drag onto a point (X) or a line (T); an end onto an end gives an X pin (`UC-DOM-28`) | End on end: merge against pin | openclare's merge (R3): two ends taken alone are one curve the user wanted |
| 6.4 Pin by lasso | P in the keyboard mode, or a drag from nothing in Pin; takes every point inside and the curves running through; all pinned at their middle; two ends alone merge (`PIN-UC2`) | Drag from nothing in Pin; exactly two points, a point and a line, or crossings; else refused with a message (`UC-DOM-29`) | n points against 2; key P | openclare's n-way lasso and P key in both; Blade's refusal message for what cannot be pinned |
| 6.5 Pin at a crossing | Lasso round it (`PIN-UC2` 4a; `PIN-UC9`) | Ctrl+click on it, or a lasso (`UC-DOM-16`, `UC-DOM-29`) | Ctrl+click | **Alt+click** on a crossing pins it, in both; Ctrl+click never catches on another curve (Marc's rule: Ctrl+click is Blender's) |
| 6.6 Join the selected | F: a new point at the other point, pinned to it; more than two points: pinned as a lasso would (`PIN-UC3`) | F joins or closes ends only, no pin (`UC-DOM-18`) | F pins in openclare | openclare's F in both |
| 6.7 Unpin | Alt P on the selected points (`PIN-UC6`) | Alt P, also Y; Unpin tool, click (`UC-DOM-30`, `UC-DOM-31`) | Y; Unpin tool | Alt P in both; drop Y (Blender's Split, `INC-17`); the Unpin tool in both |
| 6.8 Crossings no pin holds | Shown as a pale dot, a *soft pin*, made hard by a lasso (`PIN-UC9`) | Not shown | — | openclare's soft pin in both |
| 6.9 Drag a pinned point | The others of its pin follow (`PIN-UC8`) | Same; a T end slides with its curve (`UC-DOM-10`, `R5`) | none | — |
| 6.10 How a pin is drawn | Not said in PINS.md | Pink dot, hidden when selected (`INC-28`) | — | A ring in both, kept on a selected point |

## 7. The mesh changes, undo, feedback

| Intent | openclare | Blade | Gap | Proposal |
|---|---|---|---|---|
| 7.1 Curves follow a sculpt or an edit | Same faces: move with their triangle; else nearest place, lost beyond 2 % of the size (`CURVES-FOLLOW`) | Same rule (`UC-DOM-33`) | openclare says the losses in the console only | Blade's: say how many points were lost, in the status bar |
| 7.2 Undo | Blender's undo, one step per gesture; selection is not a step | Named steps, selection included ("Select") (`UC-DOM-32`) | Selection in undo | Follow Blender: selection is an undo step in Edit Mode, so openclare too where Blender allows |
| 7.3 Cancel a gesture | Esc or right button in every drag (key table of §4) | Esc and right button in most; the box on Esc only (`INC-01`) | Blade uneven | Esc and right button everywhere |
| 7.4 Hints while a gesture runs | Header text in each gesture (Draw, Ring, G, radius…) | Status bar for G/R/S and handle drag only (`INC-02`) | — | Every gesture shows its keys, in the status bar |
| 7.5 What a click would do | Every mode rings the target and writes its word ("Edit", "Slide", "Delete") beside the mouse | Lit in some tools only (`INC-08`) | — | openclare's ring and word in both |
| 7.6 A gesture that does nothing | Most warn with a reason | Some silent (`INC-04`) | — | Always say why |
| 7.7 Reach of a pick | 12 px for points and lines, 15 px for delete and ends | 12 px everywhere (`PICK`) | 15 against 12 | One reach, 12 px |

## 8. What to do first

1. Same keys for the same act: Alt+click inserts a point and pins a crossing (5.1, 6.5), Ctrl+click extrudes as in Blender,
   pinned to its source only from an inner point (5.3, 5.4), Ctrl P pins the selection (6.1), Y freed (6.7).
2. One pin model, PINS.md's: points only, two or more, merge of two ends (6.2 to 6.4).
3. openclare: keys of the curves in every tool (2.5), one *Edit Curve* default (2.2), V and drag on the selection
   (4.7, 4.12).
4. Blade: openclare's stroke (rope, erase-back, close ring, take up an end, snaps, pins while drawing: 3.1 to 3.6).
5. Both: Esc and right button cancel everything, every gesture says its keys and why it did nothing (7.3 to 7.6).
