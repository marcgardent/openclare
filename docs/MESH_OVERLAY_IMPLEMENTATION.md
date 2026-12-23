# Mesh Overlay in openclare and Blade: implementation notes

[MESH_OVERLAY.md](MESH_OVERLAY.md) ([French](MESH_OVERLAY.fr.md)) is the specification itself: the numbered requirements of
Draw On Mesh, with no program in it. This file keeps what is specific to the programs that implement
it: where each case lives in their code and their own use cases, what they add or name otherwise, and
the proof of concept behind the proposal.

Related documents: [UX_USE_CASES.md](UX_USE_CASES.md) (what the add-on does, case by case, in the
same Unified Process format), Blade's `docs/ux/draw-on-mesh-use-cases.md` (the same for Blade),
[UX_COMPARISON_BLADE.md](UX_COMPARISON_BLADE.md) (what each program does today, and why each choice of
the proposal was made), [PINS.md](PINS.md) (the pins of openclare, the spec its code follows),
[DRAW_ON_MESH.md](DRAW_ON_MESH.md) (the design study), [SURFACE_BEZIER.md](SURFACE_BEZIER.md) (curves
on the surface).

## Names

- The Mesh Overlay was first named **GP3.1** (the curves of Grease Pencil v3, plus anchors and
  pins), then **DOM**, Draw On Mesh, the name its gestures keep.
- In openclare a Mesh Overlay is data of the mesh (`Mesh.mesh_overlays`, several to a mesh),
  drawn in by the tool *Draw on Mesh* in the toolbar of Blender's Object Mode. Its curves were
  called curves until the add-on was cut in modules. In Blade, *Draw On Mesh* is a mode of its own, entered by Ctrl Tab.

## Cases in each program

| Requirements | Case | openclare now | Blade now |
|---|---|---|---|
| OUT-01 to OUT-03 | Start drawing on a mesh | `LOOPS-TOOL` | `UC-DOM-01`, `UC-DOM-02` |
| OUT-04, RAC-01 | Choose a tool | `LOOPS-TOOL` | `UC-DOM-04` |
| DES-01 to DES-10 | Draw a curve | `LOOPS-DRAW` | `UC-DOM-24` |
| DES-11 to DES-13 | Keep a stroke on a hard edge | `LOOPS-DRAW-SNAP`, `LOOPS-RADIUS` | — |
| DES-14 | Ring a limb | `LOOPS-RING` | — |
| SEL-01, SEL-06, RAC-05 to RAC-12 | Select | `KEYS-SELECT` | `UC-DOM-05` to `UC-DOM-09` |
| SEL-02, RAC-13 | Select by lasso | PINS.md (#414) | `UC-DOM-08` (box) |
| EDI-01 to EDI-04 | Move, rotate, scale the selection | `LOOPS-EDIT`, `KEYS-DRAG`, `KEYS-TRANSFORM` | `UC-DOM-10` to `UC-DOM-12` |
| EDI-05 to EDI-08 | Reshape a segment | `LOOPS-EDIT` | `UC-DOM-13` |
| EDI-12 | Slide a curve | `LOOPS-SLIDE` | — |
| EDI-09 | Set the handle type | `LOOPS-HANDLE-TYPE` | `UC-DOM-21`, `UC-DOM-22` |
| EDI-10, EDI-11 | Insert a point | `LOOPS-ADD-POINT`, `KEYS-ADD` | `UC-DOM-23` |
| EXT-01 to EXT-08, EXT-10, MIR-26 | Extrude | `KEYS-ADD`, `KEYS-EXTRUDE`, PINS UC4 | `UC-DOM-14`, `UC-DOM-17` |
| CON-15, CON-16, CON-21, EXT-09 | Join, close | PINS UC3 | `UC-DOM-18`, `UC-DOM-19` |
| SUP-01 to SUP-07 | Delete, dissolve | `KEYS-DELETE`, `KEYS-DISSOLVE`, `LOOPS-DELETE-POINT`, `LOOPS-DELETE` | `UC-DOM-20`, `UC-DOM-25`, `UC-DOM-26` |
| EDI-13 | Simplify a curve | `LOOPS-SIMPLIFY` | — |
| CON-17 | Pin by dragging a point | PINS UC1 | `UC-DOM-28` |
| PIN-09 | Pin a crossing | PINS UC2, UC9 | `UC-DOM-16`, `UC-DOM-29` |
| CON-18, CON-19 | Pin by lasso | PINS UC2 | `UC-DOM-29` |
| SUP-08 to SUP-13 | Unpin, split | PINS UC6 | `UC-DOM-30`, `UC-DOM-31` |
| PIN-04, PIN-10 to PIN-12 | Drag or pin a pinned point | PINS UC8 | `UC-DOM-10` |
| SUI-01 to FAC-09 | Curves follow the mesh | `LOOPS-FOLLOW` | `UC-DOM-33` |
| CAL-01 to CAL-07, CAL-09 to CAL-11 | Manage Curve Layers | `LIST-*` | `UC-DOM-03`, `UC-DOM-34` |
| MIR-01 to MIR-27 | Draw with a mirror | `LOOPS-MIRROR` | — |
| OUT-05 to OUT-07 | Choose what to select | `KEYS-FILTER` (header *Points*, *Curves*, *Pins*; 1, 2, 3) | — |
| EDI-14 to EDI-17 | Pull curves onto the hard edges | `CURVES-PULL` | — |

## What openclare does its own way

- **The keyboard mode.** The tools of the proposal are the modes of the column of the Draw on Mesh tool.
  The proposal's *Select* is the tool's keyboard mode (`keyboard.py`): the first button of the
  column, lit when the tool is taken. Shift Space lists the modes of the column, *Select* first, and
  a click takes one (RAC-01). The "header" of the specification's table *Shortcuts*
  is the header of that keyboard mode.
- **The mirror** (MIR-01 to MIR-27) is the plane of the remesh's *Symmetry*: one setting for both, the same
  button in the header of the tool and in the panel *Remesh*.
- **Settings per curve** outside the specification (CAL-08): openclare's marks, mirror and *Locked* for the
  remesh. The marks *Sharp* and *Seam* are set on the curves of the selection by the header menu
  *Curve* > *Mark* of *Select*, or Ctrl E, as Blender's Edge menu; one curve at a time in the panel
  *Curve*.
- **Alt+click and Emulate 3 Button Mouse** (EDI-10, EDI-11). In Blender, *Emulate 3 Button Mouse*
  on Alt makes Alt+click a middle click before any tool sees it. openclare takes that middle click,
  on a line or a soft pin, as the Alt+click; an Alt+drag, or a press elsewhere, still turns the view.
  With the emulation on the OS key, Alt+click comes through as it is.
- **The anchor** (ARR-01) stores the three vertex indices of the triangle, independent of the
  tessellation.
- **Requirements not followed, to stay as Blender does** (Marc, 23 December 2026):
  - CAL-05: an overlay is cleared or removed at once, as the minus button of Blender's lists does; undo brings it back.
  - GES-15: a change of selection is no undo step, for the selection is not in the file.
  - OUT-02: the tool is not greyed out, which Blender's toolbar does not do; the cursor shows it cannot act.
  - OUT-04: Esc outside a gesture does not go back to *Select*.
  - RAC-12: Shift L only takes the curve out of the selection, and L adds it.
  - GRA-01 to GRA-03: the curves are not given to Geometry Nodes, which cannot read them where they are kept.
- **Bezier segments** are the planar cubic rolled on the mesh across its triangles, handles ended on
  the model by the exponential map ([SURFACE_BEZIER.md](SURFACE_BEZIER.md)).
- **The curves are properties of the mesh**, not data of their own. Set as attributes with an
  update function, or by `foreach_set`, they make Blender take each write for a change of the
  mesh's geometry and evaluate the object again: a quarter of a second for a Multires of 680,000
  faces, at each move of the mouse. The tools write them as the ID properties they are stored in
  (`loops.put`), and Blender is told of nothing; `bench/dom_profile.py` counts the evaluations of
  each gesture. In Blender the curves are a `CurvesGeometry` of their own: a write tags them, not
  the surface.
- **Blade's T pin** lets an end pinned on a curve slide along it, where a pin of the proposal holds
  points only (PIN-03).

## Proof of concept: openclare

openclare (GPL-3, [github.com/marcgardent/openclare](https://github.com/marcgardent/openclare)) implements
the Mesh Overlay as an add-on over its own curve data, with the geometry in Rust (`openclare::surface`):

- anchoring per point, handles in the triangle's frame, a topology key, following Sculpt Mode and
  Edit Mode, re-anchoring after a change of faces and removing points whose faces went (add-on
  0.39.0, PRs #402 and #406), with tests: a twisted sphere carries the curves round within 2.5e-4, on
  the surface within 1e-7;
- Bezier segments rolled on the mesh, handles ended on the model by the exponential map
  ([SURFACE_BEZIER.md](SURFACE_BEZIER.md));
- `at` and `along` on a segment (PR #409), and the pins themselves (milestone G1 bis of
  [DRAW_ON_MESH.md](DRAW_ON_MESH.md), PRs #414 and #421): stable point ids, pins of two or more
  points as a cycle of point attributes, never two of one curve; a point pinned on a curve by a
  control point put on the curve there; one connection rule (CON-01 to CON-06) behind every gesture that brings
  two points together (F, Ctrl P, the end of a Draw stroke, drag and drop, lasso, Alt+click, Ctrl+click
  or E landing on a point), checked by a test that crosses each gesture with each case; F and the
  other keys of the curves in every mode of the tool (GES-03); in Draw, where the stroke will connect
  lit under the mouse with "Pin" or "Fuse"; soft pins shown at the crossings no pin holds; pins
  imposed again after every edit, sculpt and re-anchoring;
- the mirror (MIR-01 to MIR-27): the cut drawn on the mesh, every gesture clipped there by the one function
  that writes a curve, mirror pins imposed with the other pins, checked by a test that crosses each
  gesture with the cut.
