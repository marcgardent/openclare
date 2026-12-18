# Draw on Mesh: a retopology drawn on the model

*[Version française](DRAW_ON_MESH.fr.md)*

<p class="subtitle">The design study of December 2026: curves that cross on the model make a graph whose regions are patches filled with quads, from a fully automatic remesh to a retopology drawn by hand.</p>

**State: study, 3 December 2026. The principle below and every decision of section 9 are settled
(Marc); section 10 gives the milestones.** UVs are out of scope (openclare PRO).

*Words of that date: the loops are now the curves of a Mesh Overlay
([MESH_OVERLAY.md](MESH_OVERLAY.md)); Draw on Mesh names the tool that draws them.*

**Principle (Marc, 3 December 2026): the engine stays, from 0 to 100.** Retopology runs on one
continuum. With nothing drawn, it is fully automatic, as openclare is today. The more the artist
draws (loops, crossings, closed patches), the more the engine follows their intent. With everything
drawn, it is a fully manual retopology, but accelerated: closed patches are filled by the Grid and
Pattern fillers. At every point of the continuum the engine chooses the quad counts of the whole
mesh, drawn and undrawn together, and meshes what is not drawn.

Marc's idea: the surface curves of openclare (`openclare::surface`, [SURFACE_BEZIER.md](SURFACE_BEZIER.md)),
taken to their end, are a retopology drawn on the model. Curves that cross make a graph laid on the
source mesh: its crossings are vertices anchored on the surface (a face and barycentric coordinates,
as `SurfacePoint`), its curves are edges (rolled Beziers), and the regions they close are patches
filled with quads. The quad mesh then lives *on* the source mesh, not beside it: a **mesh on a mesh**.

The field calls the graph a *curve network on a surface* or a *surface-embedded graph*, and the
coarse partition it makes a *patch layout* (a *quad layout* when every patch has four sides). The
product name is **Draw on Mesh** (decision M1, Marc): what is stored is a drawing, curves on the
model (section 3), not a mesh; the quad mesh is what the drawing produces. It is built in two layers (section 2 bis):
the layout, shared by every use, and a filler chosen per patch.

## 1. What the literature gives

**Takayama, Panozzo, A. Sorkine-Hornung, O. Sorkine-Hornung, *Sketch-based generation and editing of
quad meshes*, SIGGRAPH 2013** ([paper](https://la.disneyresearch.com/wp-content/uploads/Sketch-Based-Generation-and-Editing-of-Quad-Meshes-Paper.pdf)).
The reference for this proposal. The artist sketches strokes on the source; the strokes and their
crossings make a network whose faces are patches; each patch, of two to six sides, is filled by a
quad pattern chosen among patterns enumerated by hand, parameterized by the number of edges on each
of its sides. Those numbers are the artist's handle on density; singularities are put inside patches
by the pattern where the counts demand them, and the artist can move them. The quad mesh is the
result of the network, so editing a stroke edits the mesh. Two limits we take over as questions:
patterns exist only up to six sides, and the network is the artist's sole guide (no field).

**Its follow-ups.** Takayama, Panozzo, Sorkine-Hornung, *Pattern-based quadrangulation for N-sided
patches*, SGP 2014 ([paper](https://cims.nyu.edu/gcl/papers/pattern-based-quadrangulation.pdf)):
any number of sides, any prescribed counts, with few singularities, replacing the hand-made table.
Marcias, Takayama, Pietroni, Panozzo, Sorkine-Hornung, Puppo, Cignoni, *Data-driven interactive
quadrangulation*, SIGGRAPH 2015 ([page](https://vcg.isti.cnr.it/Publications/2015/MTPPSPC15)): the
patterns are learnt from artists' meshes, and a sketched patch is filled by the closest one.

**Laying the layout out.** Campen and Kobbelt, *Dual strip weaving*, SIGGRAPH Asia 2014
([page](https://graphics.rwth-aachen.de/publication/03247)): the artist draws whole dual loops
(strips of quads) instead of patch borders, so every layout drawn is a valid quad layout by
construction. The lesson for us: drawing primal curves freely makes patches that cannot be filled
(odd counts, five sides with bad counts, annuli), so the tool must say so as the artist draws.
Bessmeltsev, Wang, Sheffer, Singh, *Design-driven quadrangulation of closed 3D curves*, SIGGRAPH Asia
2012 ([page](https://www.cs.ubc.ca/labs/imager/tr/2012/Quadrangulation)): a closed cycle of curves is
quadrangulated by pairing its segments into flow lines; it needs no surface, which makes it a
fallback filler for patches whose pattern is poor.

**Layouts with a field.** Pietroni, Nuvoli, Alderighi, Cignoni, Tarini, *Reliable feature-line driven
quad-remeshing*, SIGGRAPH 2021 ([QuadWild](https://github.com/nicopietroni/quadwild)): feature lines
are patch borders by construction, patches need not have four sides, and an integer program chooses
the counts so that every patch admits a T-junction-free quad filling. Lyon, Campen, Kobbelt, *Quad
layouts via constrained T-mesh quantization*, Eurographics 2021: the integer lengths of a T-mesh under
constraints, the problem openclare's M6 solves. Together they say how a drawn network and the global
engine meet (section 5).

**Curves on a mesh, robustly.** Sharp, Soliman, Crane, *Navigating intrinsic triangulations* (2019)
and Gillespie, Sharp, Crane, *Integer coordinates for intrinsic geometry processing* (2021,
[arXiv](https://arxiv.org/abs/2106.00220)): a curve on a triangle mesh is stored exactly by how many
times it crosses each edge and in what order. That is the combinatorial half of what section 4 needs.
Mancinelli et al., b/Surf (2022), is already the reference of the curve model.

**In Blender.** The Curves data-block (hair) is attached to a mesh: a `surface` object, a UV map name,
and a `surface_uv_coordinate` per curve ([manual](https://www.blender.org/manual/en/modeling/geometry_nodes/hair/utility/attach_hair_curves_to_surface.html));
when the UVs change, the curves must be attached again. The Surface Deform modifier binds the
vertices of one mesh to the faces of another. Neither carries edges *on* the surface.

## 2. Where openclare stands

Three pieces exist, and Draw on Mesh joins them.

- **Curves on the surface** (`openclare::surface`, add-on 0.38.0): controls anchored by face and
  barycentric coordinates, segments rolled across the triangles, `exp`, `log`, `lay`, `reanchor`.
  A loop is a list of controls; loops do not store their face yet (S2).
- **Loops as constraints** (`Guides::curves`, imprinted by `preprocess::imprint` as hard edges of the
  work mesh): the global engine already makes a line of edges along each loop.
- **A T-mesh and its quantization** (`tmesh`, M5; `quantization`, M6): nodes, arcs, patches, and a
  whole length per arc, equal on opposite sides of each rectangle. Walls (`tmesh/walls.rs`) are cuts
  present before the race: borders, hard edges, guide curves.

What is missing is the graph: loops today are independent lines, their crossings are not nodes, and
nothing knows the regions they close.

## 2 bis. Two layers

Marc, 3 December 2026: the drawing on the mesh is the common base that opens the door to every use, and
each patch can have its own algorithm. So the proposal has two layers, and only the first is fixed:

1. **The layout**, shared data: curves, and nothing else (section 3); nodes, edges and patches are
   derived from them. It knows nothing of quads. Every tool reads and writes it: the drawing tools, the engine, Blade, a future
   Blender data type (section 7), uses that are not retopology at all (decals, cuts, regions for
   sculpt masks or materials).
2. **Fillers**, interchangeable per patch: each patch names the filler that meshes it (section 5). A
   filler gets the patch and the counts on its sides, and returns quads whose border vertices are the
   ones the counts fix. Because every filler honours the same counts on a shared edge, patches filled
   by different fillers still meet edge to edge: one conforming mesh.

A whole retopology is then a layout plus a filler per patch, with a default for the patches the
artist did not set.

## 3. The model: curves only

Marc, 3 December 2026: the drawing is stored as curves, on the model of Grease Pencil v3. In
Blender 4.3 and later a Grease Pencil drawing is a `CurvesGeometry`: points and curves, each domain
with generic attributes, gathered in layers. The layout is exactly that, and nothing more:

| Domain | Attribute | What |
|---|---|---|
| point | `position`, `handle_left`, `handle_right`, `handle_type_*` | the Bezier controls, as any Curves (handles read as tangent vectors, SURFACE_BEZIER.md) |
| point | `surface_face` (int), `surface_bary` (float2) | the anchor of the control (C13 of Blade) |
| point | `count` (int, 0 = free) | quads from this control to the next control that is a crossing, pinned when not 0 |
| curve | `cyclic`, `locked`, `sharp`, `seam`, `crease` | as loops today |
| curve | `filler` (enum) | on a *label*: a one-point curve put inside a patch, which names the filler of the patch that holds it |
| layer | name, visibility, default `filler` | one retopology; several layers are several retopologies of the same source |

**Everything else is derived, on the fly**: crossings and junctions (nodes), the spans between them
(edges), the regions they close (patches, with their kind and sides), recomputed after every change
by section 4. Nothing derived is stored, so nothing derived can fall out of date, and no id scheme is
needed: a setting lives on the curve or point it is about. A pinned count sits on a control at the
crossing (the tool adds one when the artist pins a count); a patch's filler sits on its label, which
is anchored like any point and so follows the sculpt.

- **Sides.** A patch's sides are the runs of its border between *corners*: nodes where the border turns
  by more than a threshold, or that the artist marked. A T-junction on a straight run is not a corner.
  This is how Takayama counts sides, and how a crossing of three strokes stays a four-sided patch.
- **Counts** are per edge. A stroke's count is the sum along it, which is what the artist sets when
  they ask for "eight quads around the eye".
- **Blade and the engine** read the same curves: Blade's Curve Sets are this model without the count
  and filler attributes; the engine reads the curves and derives the graph itself.
- **In the add-on** the loops (`mesh.openclare_loops`) gain `surface_face`, `surface_bary`, `count`
  and the labels; moving them to a real Curves or Grease Pencil object later changes the container,
  not the model.

The derived graph, in Rust, for the code that needs it:

```rust
// openclare::surface::network (proposed), computed from the curves, never stored
pub struct Node  { pub at: SurfacePoint, pub kind: NodeKind }     // crossing, junction, end, border
pub struct Edge  { pub curve: u32, pub span: [f64; 2], pub nodes: [u32; 2], pub count: Option<u32> }
pub struct Patch { pub boundary: Vec<HalfEdge>, pub kind: PatchKind, pub filler: Filler }
pub enum PatchKind { Disk { sides: u8 }, Annulus, Other { genus: u32, holes: u32 }, Open }
```

## 3 bis. Pins: curves held on curves

Marc, 4 December 2026: the Grease Pencil v3 model has no way to hold a curve on another. An end that
rests on a curve, or two curves that cross, are so only by geometry: move the second curve and the
end stays behind, or the crossing slides away. The drawing adds one thing to the curves: **pins**. Marc names the whole model **GP3.1** (renamed **DOM**, Draw On Mesh, on 5 December 2026): the curves of
Grease Pencil v3, anchored on the surface by face and barycentric coordinates, and held on each other
by pins.

| Field | What |
|---|---|
| `id` (point attribute, int) | a number per point, unique in the layer and never reused, so that a pin outlives the points added or removed before it |
| pin `kind` | **T**: an end of curve A rests on curve B; **X**: curves A and B cross at a point they share |
| pin `a` | the id of the point of A: its end (T) or its point at the crossing (X) |
| pin `b` | T: the id of the control point that starts the segment of B, and the parameter `s` along that segment: the share of the segment's length laid on the surface (0 to 1, `Surface::at` and `Surface::along`), not the Bezier parameter; X: the id of B's point at the crossing |

- **T.** A's end is put at B(segment, `s`), laid on B's rolled segment. When B moves or is reshaped,
  A's end follows and A is laid again; dragging A's end slides `s` along B.
- **X.** Pinning a crossing gives each curve a control point there; the pin ties the two. Dragging
  one drags the other, so the curves keep crossing there.
- **No position in a pin.** The points it ties are anchored on the surface like any other (face and
  barycentric coordinates); the pin only says which are held together. After a topology change the
  points are found again (section 6), then the pins are imposed again (a T end put back on B).
- **Lost ends.** A pin goes with any point it ties (its face deleted, the point removed); when B is
  deleted, the T pins on it go and A keeps its end where it was.

Pins make the graph explicit: every pin is a node, without a snapping tolerance. Crossings found by
section 4 that are not pinned are still nodes; the tools pin what the artist means (an end stopped on
a curve is pinned as it is drawn, section 4 step 3). From the graph come the patches, and from the
patches the fillers and masks.

## 4. Crossings and patches while the artist draws

The rolled segments already give, for each stroke, a polyline whose every point knows its triangle,
and the points where it crosses a mesh edge (the trace walks triangle by triangle). This makes the
problem local and exact:

1. **Bucket by triangle.** Each laid piece of polyline is cut at mesh edges, so every piece lies in
   one triangle, in that triangle's barycentric coordinates. Crossings between strokes are found only
   between pieces in the same triangle: a handful at most.
2. **Decide in barycentric coordinates, with exact predicates.** Two pieces in one triangle are 2D
   segments in a common frame; whether they cross is an orientation test, done exactly (Shewchuk's
   adaptive predicates, or rationals), not with a 3D distance tolerance. A crossing on a mesh edge
   itself is decided once, on the edge parameter shared by both triangles. The graph is then a planar
   arrangement per triangle glued along edges: consistent by construction, whatever the floats.
3. **Pin what is meant, in screen space.** An end that stops within a few pixels of another stroke
   is pinned on it (a T pin, section 3 bis); within a few pixels of a node, it joins the node. Two strokes running
   along each other within that distance are flagged, not crossed a hundred times. The tolerance is
   the artist's (pixels at the time of drawing); what is stored is exact.
4. **Faces by the rotation system.** At each node the edges are ordered around it in the tangent
   plane of its face; walking "next edge clockwise" gives every face of the graph. Each face is then
   flooded over the triangles it covers, cut along the strokes, and its Euler characteristic says what
   it is: a disk (a patch), an annulus (two parallel rings on a limb: it needs one more stroke across),
   something with a handle, or the part of the surface no stroke closes (`Open`).
5. **Only what moved.** A gesture lays again two segments (S1); only triangles those segments leave
   or enter are bucketed again, and only faces touching them are walked again. The cost of a move does
   not grow with the network.

The probe for this milestone has answers known in advance: three great circles on a sphere make
eight three-sided patches; the three mid rings of a cube make 24 four-sided patches; a ring round a
torus's tube makes one annulus; a stroke ending a pixel short of another still makes a junction.

## 5. Filling the patches

**The filler contract.** Counts are a property of the layout, not of a filler: they are solved once
for the whole layout (pinned ones kept), each filler adding the conditions it needs on its patch's
counts (a grid needs equal opposite sides, a pattern needs an even total, the global engine accepts
any). Then each filler meshes its patch alone:

```rust
pub trait Filler {
    fn name(&self) -> &'static str;
    /// The conditions this filler puts on the counts of a patch's sides (for the global solve).
    fn conditions(&self, patch: &PatchView) -> Vec<CountCondition>;
    /// The quads of the patch, its border vertices exactly those the counts give.
    fn fill(&self, patch: &PatchView, counts: &[u32], surface: &Surface) -> Result<PatchMesh>;
}
```

The fillers foreseen, each a small module: **Grid** (four sides, a transfinite grid relaxed on the
source), **Pattern** (Takayama 2013/2014, two sides or more), **Engine** (openclare's field, T-mesh
and extraction confined to the patch, or to several patches at once), **Manual** (quads the artist
places, kept as they are), and later **Curves** (Bessmeltsev 2012) or **Learnt** (Marcias 2015). A
patch with no filler set takes the default (decision M3).

The three strategies below are then ways to use fillers, not three products. The principle settles
it: C, since only C keeps the engine at every point of the continuum (A drops it, B ignores the
fillers).

**A. Each patch by a pattern, as Takayama.** The counts come first: a small integer program over the
edges, minimizing the squared difference between each count and the edge's length over the asked size
`h`, under the constraints that make every patch fillable (the number of edges round a quad-meshed
disk is even; a four-sided patch without singularity needs equal opposite counts; the patterns of
Takayama 2014 give the conditions for other sides). Pinned counts are constants. Then each patch is
filled by its pattern, its inner vertices placed by a harmonic map of the patch onto the pattern and
relaxed on the source with the border held on the strokes. Interactive, local, exactly what was
drawn; but the quality is the layout's, and undrawn parts have no mesh.

**B. The network as constraints of the global engine.** Every stroke is a guide curve, as loops are
today; the field aligns to it, the T-mesh takes it as walls, the quantization chooses every count.
The best quads openclare can make, singularities where the shape wants them; but seconds to minutes
on a sculpt, not while drawing, and the engine may add singularities inside a patch the artist
closed.

**C. The network as a partial T-mesh (settled by the principle).** A drawn network *is* a T-mesh in the sense of
M5: nodes, arcs, patches. So:

- patches the artist closed and that are disks of two to six sides are filled by patterns, at once,
  with counts from a quick local solve (A): this is the preview while drawing;
- at remesh, the drawn arcs enter M5 as walls whose nodes are fixed, the field and the race fill the
  undrawn rest, and M6 solves *all* counts together, drawn and undrawn, with pinned counts fixed and
  a closed patch allowed no extra singularity unless the artist said so;
- each closed patch is then filled by its pattern with the counts M6 chose, and the rest by the
  engine's own extraction; the two meet on the strokes with the same counts, so the result is one
  conforming quad mesh.

The artist can then draw the face and leave the back of the head to the engine, or draw everything,
or nothing (today's openclare). What M6 needs that it has not: arcs with a pinned length, and a
patch marked "no singularity inside". Both are constraints of the kind it already takes (#360).

## 6. Surviving the sculpt and Edit Mode

Strokes, not quads, are what must survive: the quad mesh is recomputed from them. An anchor is a face
index and barycentric coordinates, plus the 3D position it had. Sculpt Mode is the easy case (vertices
move, faces stay, except with Dyntopo); Edit Mode is the hard one.

**What goes wrong in Edit Mode.**

- Leaving Edit Mode rebuilds the mesh from BMesh: as soon as the topology changed, face indices are
  renumbered, so `surface_face` points at the wrong face, silently.
- Faces are cut (Knife, Bisect, Loop Cut, Subdivide), merged (Dissolve), deleted, or new ones made
  (Extrude, Fill). Blender keeps no stable id per face.
- Anchors refer to the mesh as seen (S2), so a modifier that changes the topology (Multires, Subdivision)
  changes the faces too: changing its level is a topology change (decision M5).
- Undo restores the mesh and its loops together (the loops are data of the mesh), so undo is safe.
  Shape keys and armatures only move vertices.

**Three levels of defence.**

1. **Vertices moved, faces kept** (sculpt without Dyntopo, Grab in Edit Mode, shape keys, an
   armature): nothing to do. The anchor follows the face, the strokes are laid again, the counts and
   fillers stay on their points. Handles are read in the face's own edge frame (M4), so they turn with
   it. The drawing follows an animation, as Surface Deform does.
2. **Topology changed: detected, then re-anchored from the 3D position** (Marc, 4 December 2026: the
   only way; there is no second, "projected" mode of anchoring). A hash of the face corners
   (`corner_verts`) and the face count, kept beside the loops, says whether the faces are still the
   same. If not, each point is found again by `reanchor`: the nearest place to its stored position,
   facing its old normal, so that it does not jump across a thin lip; its face and barycentric
   coordinates are then worked out again there, and the pins imposed again (section 3 bis).
3. **An anchor id per face**, an integer attribute set once on every face of the source, narrows the
   search: a point looks first among the faces that carry its face's old id. Checked in Blender 5.3
   (headless, a 4×4 grid whose faces carry ids 100 to 115): Subdivide, Triangulate, Bisect, Poke and
   Extrude give every new face the id of the face it came from; Dissolve keeps one of the merged ids;
   but Fill gives the new face the id of a neighbour, so an id alone is not proof. A point whose id
   survives but whose nearest face with that id is further than a few quads from its old position is
   treated as having lost it.

**Orphans are deleted (Marc, 3 December 2026).** A control point whose face was deleted, with no
descendant carrying its id near where it was, is deleted with it. Since 6 December 2026 (Marc), the curve
is cut there, as Delete cuts it, rather than run through the points left; a segment whose line ran
over faces deleted is cut too; since 10 December 2026 (Marc), each piece ends on the rim of the hole,
where its line leaves the surface, a control point put there; since 11 December 2026 (Marc), a point
knows its face by a hidden face attribute, `.openclare_face`, copied to the faces cut from it, and
goes when that number is gone, as a drawing goes with a piece cut out of a sheet (docs/MESH_OVERLAY.md 1.4).
Its counts and, for a label, its filler go with it. The edge
cases:

- a curve left with **one point** is deleted, as a curve under two points
  says nothing; a curve left with **no point** is deleted;
- a point that carried a pinned `count` hands it to nobody: the span becomes free, and the engine
  chooses it again;
- **undo** restores everything: the drawing is data of the mesh, so undoing the edit brings back the
  faces and the points together, and redoing it deletes the points again when the change is seen
  (G5 checks both);
- a tool or the remesh says how many points and curves went, once, so that the loss is not silent.

**The graph after re-anchoring** is compared with the one before: same nodes, same order round each
node, same sides per patch. If it differs, the patches concerned are marked, never silently rebuilt
into another layout.

**Cost on a large sculpt.** Nothing runs while the topology is the same, which is every sculpt stroke
without Dyntopo: anchors are read, not searched. After a topology change the work is, for a mesh of
`F` faces and a drawing of `P` points:

| Step | Cost | When |
|---|---|---|
| hash of the corners | O(F), one pass over the corner array | once, when the depsgraph says the geometry changed |
| BVH of the surface | O(F log F) | already rebuilt then by the tools (PR #398 reuses it while the shape is the same), so not an extra cost |
| map anchor id → faces | O(F) | once per topology change |
| re-anchoring | O(P · k), `k` the faces with a point's old id; O(P log F) by the BVH where the id is gone | lazily: only points whose face changed, only when a tool or the remesh reads the drawing |

`P` is hundreds to a few thousand points, against millions of faces, so the cost is the passes over
`F`, the same order as the BVH the tools already build. These are estimates: G5 measures them with
`bench/tools_profile.py` on a sculpt of a million faces (i7-7700K, idle, through lab).

## 6 bis. Face Sets: not now

Blender's sculpt mode already partitions the mesh into Face Sets (an integer per face,
`.sculpt_face_set`), bounded by mesh edges, so a staircase at the resolution of the sculpt, where
strokes are smooth curves across the triangles. A patch could become a Face Set to sculpt it, and
Face Set borders could seed strokes. Marc, 3 December 2026: no link to Face Sets for now (decision M8).

## 6 ter. What it changes for the Curve Mode

Little, since the data stays curves. The tools of the add-on keep drawing and editing curves; what is
added is a view and three attributes:

- **A view**: crossings drawn as dots, closed regions tinted by kind (fillable, an annulus that needs
  one more stroke, counts that cannot be filled), the counts written along the edges. Derived, like
  the quads drawn along a loop today.
- **Three attributes to set**: the `count` of a span (on the panel of the loop, or by a wheel over the
  span as Loop Cut sets its cuts), the `filler` of a patch (a label dropped in it), and the default
  filler of the layer.
- **Remesh is unchanged.**

With no patch closed, it is the Curve Mode of today. No new mode and no new group of tools are needed
for G1 to G3; a tool of its own for counts or labels only if setting them from the panel proves slow.

## 7. Why it is a good case for Blender

Retopology in Blender today makes a second mesh beside the source and keeps it there by snapping:
each vertex to its nearest point, edges straight through the volume, and the link lost as soon as the
source changes. Add-ons rebuild the missing link each in their own way. Blender already has three half
answers: Face Sets (patches, but bounded by mesh edges, a staircase at each resolution, section 6 bis), hair
Curves attached to a surface by a UV coordinate (needs UVs, lost when they change), and
Surface Deform (bound to face indices, lost when they change).

The proposal to Howard Trickey (owner of the Modeling module, author of the exact Boolean) would be a
**surface anchor** for Curves (and so Grease Pencil): Curves already have a `surface` object; it
would add, per point, a face index and two barycentric coordinates in place of the UV coordinate,
with the position evaluated from them, and segments laid on the surface between their anchored
points. Nothing else: the drawing on a mesh is then curves with attributes, and its graph and patches
are for add-ons and Geometry Nodes to derive. One data type serves retopology, decals and patches, hair roots without UVs, and
cages that follow the sculpt. Three arguments to bring:

- **It is the arrangement problem he solved.** Crossings of curves inside triangles, decided with exact
  predicates and glued along edges, is the same per-triangle arrangement as the exact Boolean's mesh
  intersection, on a 2D domain instead of 3D.
- **A reference implementation exists**: `openclare::surface` in Rust, with a C interface, tests with
  exact answers (the unfolded cube), and the Draw on Mesh tools as a working use.
- **It fills a gap of Grease Pencil v3**: curves anchored on a surface and pinned on each other
  (GP3.1, section 3 bis), which no curve data of Blender can hold today.
- **It is general and small**: two point attributes on a data type that exists, readable by Geometry
  Nodes, with the hair precedent showing the need.

The proposal itself is drafted as a design proposal: [MESH_OVERLAY.md](MESH_OVERLAY.md); what is specific to openclare and Blade is in [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md). Contacting him is a step outside the project, for Marc to decide (decision M6), after milestone G3
gives something to show.

## 8. What stays out

UVs (openclare PRO); geodesic De Casteljau segments (behind the same function if ever); learnt
patterns (Marcias 2015) until hand patterns show their limits; dual-strip drawing (Campen 2014) as a
second tool, later, if invalid patches prove a nuisance.

## 9. Decisions to take

| # | Question | Recommended |
|---|---|---|
| M1 | Name | **settled by Marc: Draw on Mesh** (what is stored is a drawing, not a mesh); *patch layout* in the code and the papers |
| M2 | What is stored | **settled by Marc: curves only, on the Grease Pencil v3 model**, with anchors and pins: **GP3.1** (points and curves with attributes, layers); crossings and patches derived on the fly; counts on points, fillers on label points, a layer per retopology |
| M3 | Filling | **settled by the principle**: a filler per patch behind one trait; the engine's quantization (M6) chooses every count, drawn and undrawn; Grid or Pattern for closed patches, Engine for the rest |
| M4 | Handles under the sculpt | **settled by Marc:** read in the face's edge frame, kept as 3D vectors in the interface (S2 unchanged) |
| M5 | Anchors on the Multires base cage | **settled by Marc:** not now; only if PRO Multires asks |
| M6 | Proposal to Blender | **settled by Marc:** after G3, as a design task on projects.blender.org; Marc sends it |
| M7 | Patches of more than six sides | **settled by Marc:** Takayama 2014's N-sided method, not a hand table beyond four |
| M8 | Face Sets | **settled by Marc: not now** |
| M9 | Curves held on curves | **settled by Marc: pins** (T and X), on point ids, holding no position (section 3 bis) |
| M10 | Anchoring after a topology change | **settled by Marc: one way**, the nearest place to the stored 3D position, then face and barycentric coordinates again; no projected mode |

## 10. Milestones

| | What | Done when |
|---|---|---|
| G0 | Loops store their anchors as point attributes (`surface_face`, `surface_bary`; end of S2/S3). **Done** in the add-on (`anchor.py`): a point keeps its triangle as its three vertices, so that the anchor does not depend on how Blender splits a face into triangles, and its weights on them; handles in the frame of that triangle; a topology key per loop; anchored and followed by a timer, never while a tool writes; in Sculpt Mode, where a stroke tells Blender no change of geometry and the evaluated mesh keeps the shape from before, the loops follow the vertices of the mesh itself after each stroke; in Edit Mode, once a move is confirmed, they follow the edit mesh; on other faces (a cut, faces deleted) they are anchored again from where they are, back in Object Mode: each point on the nearest place, a point hanging over a hole (its nearest place on an open edge, further than two steps of the object) gone with its faces, never one moved by a new topology, a loop under two points gone (the first part of G5, without the anchor ids nor the old normal) | a loop reloaded after a sculpt without Dyntopo is where the sculpt took it, without nearest points |
| G1 | The graph: crossings, junctions, faces, kinds (section 4), Rust, exact predicates. **Started** (`openclare::patches`, December 2026), for the patches shown while drawing: the laid polylines cut where they cross, where an end stops on a curve and where they turn on the surface by more than 40 degrees; faces by the order of the edges round each node; a face is a patch when its border turns by more than half a turn the way it goes, so it holds less than a quarter of a sphere's curvature. Crossings decided in 3D between segments, not yet with exact predicates in barycentric coordinates; a hole of the surface or a closed curve inside a patch not yet seen. | the four probe cases of section 4 give their known answer; a random network of 50 strokes on an icosphere gives V − E + F = 1 + C (C its connected pieces) every time |
| G1 bis | Pins (section 3 bis): point ids, T and X, kept by the tools. **Done** in the add-on (`pins.py`), simplified by Marc on 5 December 2026: only points are pinned, two or more, never two of one curve, never a point on a curve; a point taken with a curve puts a control point on the curve there, two ends taken alone are merged, not pinned; Draw Loop pins a stroke at its crossings and its ends on the loops they start or stop on (section 4 step 3); F joins two points (closes a loop, or completes one to the other and pins). Those are hard pins, kept in the file; a crossing no hard pin holds is a soft pin, found again as the loops move and gone when they no longer cross, made hard by a lasso (section 4: the crossings not pinned are still nodes) (`Surface::along` and `at`, through the C interface), and the two are pinned. In the Pin mode of the Loops tool a point dragged and dropped on a point or a loop, and a lasso (there, or P in the keyboard mode); ids and pins kept through points put in or taken out, deleted loops, the file, a sculpt and the anchoring again | an end drawn onto a ring follows the ring when it is moved; two pinned rings dragged by their crossing stay crossed there; a pin outlives points added before it |
| G2 | The Curve Mode shows the graph (section 6 ter) | nodes drawn, patches tinted by kind, unfillable ones named, under a frame per move on a sculpt of a million faces (i7-7700K, idle) |
| G3 | The `Filler` trait, Grid and Pattern fillers, local counts (A); `count` and `filler` set from the panel. **Started** with the patches shown while drawing (`openclare::patches`): counts near the length over the size, even round each patch and equal on opposite sides of four-sided ones, by strips across the layout; four sides by a Coons grid, three, five and six round a central pole, two or fewer by a grid on corners put along the border, then smoothed on the surface; no trait yet, and more than six sides left empty. Probes: three rings on a cube give eight three-sided patches and one closed mesh of 96 quads; three great circles on a sphere, eight three-sided patches. | sides 2 to 6 filled with the parity met; a cube's 24 patches give the 24·n² grid exactly; two neighbours filled by Grid and Pattern share their border vertices |
| G4 | The Engine filler: the network in M5/M6 (C) | pinned arcs and closed patches held by the quantization; the drawn part identical to G3, the rest the engine's, one conforming mesh |
| G5 | Survival (section 6) | the anchor id and the topology hash; after Subdivide, Bisect, Dissolve, Delete and Dyntopo every point either back on its place or deleted with its face (curves under two points gone, undo restoring all), never moved elsewhere; a changed patch shown, never rebuilt silently; the costs of section 6 measured on a million faces |
| G6 | The case for Blender | a short design note and a demo, for M6 |

G1 to G3 alone give Takayama's tool inside Blender, the manual end of the continuum with counts
solved locally; G4 joins it to the automatic end, and is what no published tool has: a drawn layout
and a global quad engine solving one set of counts. Under the principle, G4 is the goal, not an
option: G3's local counts are only the preview while drawing.
