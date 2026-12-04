# RFC: GP3.1, curves anchored on a mesh and pinned on each other

**State: draft, 4 December 2026, for discussion with Blender developers (Modeling and Grease Pencil
modules).** Author: Marc Gardent. Proof of concept: openclare, a GPL-3 retopology add-on and its Rust
engine ([DRAW_ON_MESH.md](DRAW_ON_MESH.md) is its design study).

## Summary

Add to Blender's curve data (`CurvesGeometry`, which Grease Pencil v3 and hair Curves share) two
things, both stored as ordinary point attributes:

1. **A surface anchor per point**: the face of a surface mesh the point lies on and its barycentric
   coordinates there. Positions follow the surface when it deforms, without UVs, and are found
   again when its faces change.
2. **Pins between curves**: an end of one curve resting on another (**T**), or two curves sharing a
   crossing point (**X**), kept when either curve moves.

We call the result **GP3.1**: the curves of Grease Pencil v3, anchored on a surface, pinned on each
other. It turns a set of strokes drawn on a model into a graph whose regions are patches, a common
base for retopology, masks, Geometry Nodes and painting without UVs.

## Motivation

Drawing on a model is common (Grease Pencil on surface, hair, retopology tools, add-ons such as
openclare), but what is drawn is not *held* by the model:

- **It does not follow the model.** A stroke projected on a surface is stored as 3D positions; sculpt
  the model and the stroke is left in the air or inside. Re-projecting by nearest point loses
  tangential motion: twist a sphere and nearest points do not move at all.
- **Curves do not hold each other.** An end drawn onto another curve, or a crossing of two curves, is
  so only by geometry; move one curve and the junction breaks. Graph-shaped drawings (layouts,
  cages, patch borders) cannot be edited as graphs.
- **What exists is partial.** Hair Curves attach roots by a UV coordinate (`surface_uv_coordinate`,
  `surface` object, UV map name) and follow deformation through *Deform Curves on Surface*: it needs
  a UV map and is lost when UVs change, and holds roots only. Surface Deform binds vertices to faces
  by index and is lost when the faces change. Face Sets partition a sculpt, but along mesh edges, a
  staircase at the mesh resolution.

## Proposal

### Data model

All on the point domain of `CurvesGeometry`, so layers, drawings, Geometry Nodes and the attribute
API keep working unchanged:

| Attribute | Type | Meaning |
|---|---|---|
| `position` | float3 | as now; for an anchored point, the last position evaluated from the anchor (kept: it re-anchors the point when the faces change) |
| `surface_face` | int | the face (or triangle, see Q1) of the surface the point lies on; −1: not anchored |
| `surface_bary` | float2 | barycentric coordinates in that triangle (the third is 1 − u − v) |
| `id` | int | a stable point id, unique in the drawing, never reused (the existing `id` attribute convention of Geometry Nodes) |
| `pin_kind` | int8 | 0 none, 1 T, 2 X |
| `pin_target` | int | T: the `id` of the control point that starts the segment of the other curve; X: the `id` of the other curve's point at the crossing |
| `pin_along` | float | T only: where along that segment, 0 to 1 by arc length |

The surface is the `surface` object already stored on hair Curves (an object per drawing or layer for
Grease Pencil). Handles of Bezier points, when anchored, are read in the frame of their triangle so
they turn with it.

**Pins as point attributes** keep the change to one domain. A point holds at most one pin; three
curves through one point are pinned as a cycle of X pins (A → B → C → A). If that proves too narrow,
a separate pin domain is the alternative (Q3).

### Evaluation

- **The surface deforms, faces unchanged** (sculpt without Dyntopo, shape keys, armature): each
  anchored point is evaluated from its triangle; Bezier segments are laid on the surface between
  anchored controls (in openclare: the planar cubic rolled on the mesh across its triangles).
- **The faces change** (Edit Mode, Dyntopo, remesh), detected by a key of the topology (counts and a
  checksum of the corner vertices): each point is re-anchored at the nearest place to its stored
  `position`, then its face and barycentric coordinates are computed again. There is one way, no
  second "projected" mode.
- **A point whose face was deleted** (nearest place further than a tolerance) is removed; a curve left
  under two points is removed; the rest of the curve stays editable through the points left.
- **Pins are imposed after anchoring**: a T end is put back at `pin_along` on its target segment; X
  points are moved together. A pin goes with any point it ties.

### Operations

- Drawing tools: place on surface *and* anchor (today Grease Pencil projects and forgets); an end
  stopped near a curve makes a T pin; a click on a crossing makes an X pin.
- Edit: moving a T end slides `pin_along`; moving an X point moves both curves; delete and dissolve
  keep pins consistent through `id`.
- Operators: Anchor to Surface, Re-anchor, Clear Anchors, Pin, Unpin.
- Geometry Nodes: read the anchor fields; a node that gives the graph of a drawing (nodes at pins and
  crossings, edges between them, closed regions as face sets or masks).

### Edge cases

- **Undo**: anchors and pins are attributes of the curves, restored with them; the surface mesh is
  another data-block, so undoing a sculpt stroke without the curves leaves them re-evaluated, which is
  idempotent.
- **Modifiers on the surface**: anchor on the evaluated mesh (what the artist sees) or the original
  (what Sculpt and Edit Mode change)? See Q2.
- **Multires**: changing the level changes the faces; anchoring on the base cage would avoid it (Q4).
- **Shared or linked surface meshes**: one anchor table per drawing; several drawings may anchor on
  one mesh.
- **Cost**: nothing runs while the faces stay the same beyond evaluating anchored points; after a
  topology change, a pass over the faces (key, BVH) plus one nearest query per point, lazily.

## Use cases

- **Retopology**: strokes as patch borders, regions filled with quads (by patterns, or by a global
  quad remesher constrained by the strokes).
- **Masks and regions**: closed regions as smooth borders independent of the mesh resolution, turned
  into Face Sets or masks on demand.
- **Painting and decals without UVs**, guides for rigging and animation that follow the model.
- **Hair** roots without a UV map.

## Proof of concept: openclare

openclare (GPL-3, [github.com/marcgardent/openclare](https://github.com/marcgardent/openclare)) implements
GP3.1 as an add-on over its own loop data, with the geometry in Rust (`openclare::surface`):

- anchoring per point, handles in the triangle's frame, a topology key, following Sculpt Mode and
  Edit Mode, re-anchoring after a change of faces and removing points whose faces went (add-on
  0.39.0, PRs #402 and #406), with tests: a twisted sphere carries the curves round within 2.5e-4, on
  the surface within 1e-7;
- Bezier segments rolled on the mesh, handles ended on the model by the exponential map
  ([SURFACE_BEZIER.md](SURFACE_BEZIER.md));
- the geometry of T pins, `at` and `along` on a segment (PR #409); pins themselves are milestone G1 bis
  of [DRAW_ON_MESH.md](DRAW_ON_MESH.md).

## Open questions

- **Q1.** Anchor on a face (polygon index, barycentric over which triangle?) or on a triangle of the
  tessellation (which can change with positions for non-planar quads)? openclare stores the three
  vertex indices of the triangle, independent of the tessellation.
- **Q2.** Original or evaluated surface mesh?
- **Q3.** Pins as point attributes (one pin per point) or a pin domain?
- **Q4.** Multires: base cage or displayed level?
- **Q5.** One implementation shared by hair Curves and Grease Pencil, or Grease Pencil first?
- **Q6.** Where the graph and patches live: a core feature, Geometry Nodes, or add-ons only?
