# Mesh on Mesh: a retopology drawn on the model

**State: study, 3 December 2026. The principle below is settled (Marc); section 9 lists the other
decisions, section 10 the milestones.** UVs are out of scope (openclare PRO).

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
coarse partition it makes a *patch layout* (a *quad layout* when every patch has four sides). "Mesh on
Mesh" is the product name proposed here (decision M1). It is built in two layers (section 2 bis):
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

Three pieces exist, and Mesh on Mesh joins them.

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

Marc, 3 December 2026: the mesh on a mesh is the common base that opens the door to every use, and
each patch can have its own algorithm. So the proposal has two layers, and only the first is fixed:

1. **The layout**, shared data: strokes, nodes, edges with their counts, patches (section 3). It knows
   nothing of quads. Every tool reads and writes it: the drawing tools, the engine, Blade, a future
   Blender data type (section 7), uses that are not retopology at all (decals, cuts, regions for
   sculpt masks or materials).
2. **Fillers**, interchangeable per patch: each patch names the filler that meshes it (section 5). A
   filler gets the patch and the counts on its sides, and returns quads whose border vertices are the
   ones the counts fix. Because every filler honours the same counts on a shared edge, patches filled
   by different fillers still meet edge to edge: one conforming mesh.

A whole retopology is then a layout plus a filler per patch, with a default for the patches the
artist did not set.

## 3. The model

**Strokes are the source of truth; the graph is derived.** The artist edits a long loop as one thing
(Takayama does the same). Its crossings with other strokes are computed, never stored as edits. This
keeps the curve model of SURFACE_BEZIER.md as it is, and Blade's Curve Sets unchanged: a curve set is
a set of strokes; the graph is a layer above it that Blade may take or leave (decision M2).

```rust
// openclare::surface::network (proposed)
pub struct Stroke   { pub id: StrokeId, pub controls: Vec<Control>, pub closed: bool, pub marks: Marks }
pub struct Node     { pub id: NodeId, pub at: SurfacePoint, pub kind: NodeKind }
pub enum   NodeKind { Crossing(StrokeId, StrokeId), Junction { on: StrokeId, end_of: StrokeId },
                      End(StrokeId), Border }
pub struct Edge     { pub id: EdgeId, pub stroke: StrokeId, pub span: [f64; 2], // along the stroke
                      pub nodes: [NodeId; 2], pub count: Count }             // quads along it
pub enum   Count    { Free, Pinned(u32) }
pub struct Patch    { pub boundary: Vec<HalfEdge>, pub kind: PatchKind }    // a face of the graph
pub enum   PatchKind { Disk { sides: u8 }, Annulus, Other { genus: u32, holes: u32 }, Open }
```

- **Stable ids.** A node is named by what makes it: the two strokes and the rank of the crossing
  along the first. An edge is named by its stroke and its two ends. A patch by the smallest edge id on
  its border and the side. So a setting the artist made (a pinned count, a pattern, a moved
  singularity) survives redrawing the rest, and is dropped with a message when its owner is gone.
- **Sides.** A patch's sides are the runs of its border between *corners*: nodes where the border turns
  by more than a threshold, or that the artist marked. A T-junction on a straight run is not a corner.
  This is how Takayama counts sides, and how a crossing of three strokes stays a four-sided patch.
- **Counts** are per edge. A stroke's count is the sum along it, which is what the artist sets when
  they ask for "eight quads around the eye".
- **Storage in the add-on**: `mesh.openclare_loops` gains a stroke id, face and barycentric
  coordinates per control (S2 left them out), and a list of pinned counts and patch settings keyed by
  the stable ids. Nodes, edges and patches are computed at load.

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
3. **Snap what is meant, in screen space.** An end that stops within a few pixels of another stroke
   becomes a junction on it; within a few pixels of a node, it joins the node. Two strokes running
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

## 6. Surviving the sculpt

Three kinds of change to the source, from the easiest:

- **Vertices move, faces stay** (sculpting without Dyntopo, shape keys, an armature). An anchor is a
  face and barycentric coordinates, so its position follows the sculpt for free; strokes are laid
  again from their controls, nodes and patches recomputed with the same ids, counts kept. Handles are
  stored as 3D tangent vectors; to follow the face as it turns, a handle should be read in the face's
  own edge frame (two numbers) and turned back into 3D on the moved face (decision M4). This case
  also makes the retopo follow an animation, as Surface Deform does.
- **Faces change** (Dyntopo, Remesh, Decimate, applying Multires). The faces are gone; each anchor is
  found again from its stored position by `reanchor` (nearest place, facing the old normal so that it
  does not jump across a thin lip). Then the graph is compared with the one before: same nodes, same
  order round each node, same sides per patch. If it differs, the patches concerned are marked and
  shown, never silently rebuilt into another layout.
- **Multires levels.** Anchoring on the base cage, not on the level shown, would make the network
  survive changing the level. Worth it only if the PRO Multires work needs it (decision M5).

Strokes, not quads, are what survive: the quad mesh is recomputed from them, so nothing on the result
needs re-anchoring.

## 6 bis. Face Sets: the patches Blender's sculpt already has

Blender's sculpt mode partitions the mesh into **Face Sets**: an integer per face (the attribute
`.sculpt_face_set`), drawn as colours, used to hide, isolate, mask and auto-mask by set or by set
border, created from a mask, from normals, from materials, seams or sharp edges, or from the faces
selected in Edit Mode. They are patches in the artist's hands, and the two meet both ways:

- **Patch → Face Set.** A patch of the layout gives the set of source faces it covers, so the artist
  can hide, isolate or mask a patch to sculpt it. Since a stroke crosses triangles, a face it cuts is
  given to the patch that holds most of its area.
- **Face Sets → a first layout.** The borders between existing Face Sets are chains of mesh edges;
  smoothed and fitted as strokes (`fit`), they give a layout to start from, which the artist then
  edits. The same holds for seams and sharp edges.

The difference is what the border is. A Face Set border follows the edges of the mesh: a staircase on
a dense sculpt, only as fine as the triangles, and rebuilt as a new staircase when Dyntopo or a
remesh changes the faces (voxel remesh can carry the sets over, not their shape). A stroke is a smooth
curve that crosses the triangles, anchored by barycentric coordinates, independent of the mesh's
resolution, and found again after a remesh (section 6). So Face Sets are a view and an entry of the
layout, not its storage (decision M8).

## 6 ter. What it changes for the Curve Mode

The loop tools of the add-on (the toolbar groups Loops, Edit and Points, the Loops panel) become the
editor of the mesh on a mesh. Nothing is taken away: with no patch closed, it is the Curve Mode of
today, and the engine meshes as it does now (the 0 end of the principle).

- **Loops stay strokes.** Open or closed, locked or free, with their marks; a stroke that closes
  nothing guides the engine as a loop does today.
- **Crossings become nodes**, drawn as vertices and taken by the tools. A node is derived (decision
  M2), so dragging one edits the strokes: each gets a control point at the crossing if it has none,
  and both move together, so they still cross there. Drawing a stroke whose end stops on another
  makes a junction (section 4, snapping).
- **Closed regions show as patches**, tinted by kind (section 4): a fillable disk, an annulus that
  needs one more stroke, an unfillable count. Each shows its filler and, along its sides, the quad
  counts; a count is changed on the edge as Blender's Loop Cut changes its number of cuts, and pinned
  by doing so. The quads of a loop in the Loops panel become the sum of its edges.
- **The toolbar gains a group Patches** beside Loops, Edit and Points: *Patch* (pick a patch, set its
  filler, see its counts) and *Count* (set the count of an edge). A Patches panel lists them beside
  the Loops panel. *Strokes from Face Sets* (section 6 bis) goes in the Loops panel.
- **Remesh is unchanged**: one button, the engine choosing all counts and filling the rest.

So the mode does not split into a "curve" tool and a "retopo" tool: drawing more simply moves the
artist along the continuum.

## 7. Why it is a good case for Blender

Retopology in Blender today makes a second mesh beside the source and keeps it there by snapping:
each vertex to its nearest point, edges straight through the volume, and the link lost as soon as the
source changes. Add-ons rebuild the missing link each in their own way. Blender already has three half
answers: Face Sets (patches, but bounded by mesh edges, a staircase at each resolution, section 6 bis), hair
Curves attached to a surface by a UV coordinate (needs UVs, lost when they change), and
Surface Deform (bound to face indices, lost when they change).

The proposal to Howard Trickey (owner of the Modeling module, author of the exact Boolean) would be a
**surface anchor** for mesh and curve data: a `surface` object, and per vertex a face index and two
barycentric coordinates, with the position evaluated from them; edges laid on the surface between
their anchored ends. One data type serves retopology, decals and patches, hair roots without UVs, and
cages that follow the sculpt. Three arguments to bring:

- **It is the arrangement problem he solved.** Crossings of curves inside triangles, decided with exact
  predicates and glued along edges, is the same per-triangle arrangement as the exact Boolean's mesh
  intersection, on a 2D domain instead of 3D.
- **A reference implementation exists**: `openclare::surface` in Rust, with a C interface, tests with
  exact answers (the unfolded cube), and the Mesh on Mesh add-on as a working use.
- **It is general and small**: two attributes and a pointer, readable by Geometry Nodes, with the
  hair precedent showing the need.

Contacting him is a step outside the project, for Marc to decide (decision M6), after milestone G3
gives something to show.

## 8. What stays out

UVs (openclare PRO); geodesic De Casteljau segments (behind the same function if ever); learnt
patterns (Marcias 2015) until hand patterns show their limits; dual-strip drawing (Campen 2014) as a
second tool, later, if invalid patches prove a nuisance.

## 9. Decisions to take

| # | Question | Recommended |
|---|---|---|
| M1 | Name in the add-on and the docs | **Mesh on Mesh**; *patch layout* in the code and the papers |
| M2 | Source of truth | **strokes**; the graph derived, with stable ids for settings. A stroke that closes nothing still guides the engine, as a loop does today, so the continuum has no step |
| M3 | Filling | **settled by the principle**: a filler per patch behind one trait; the engine's quantization (M6) chooses every count, drawn and undrawn; Grid or Pattern for closed patches, Engine for the rest |
| M4 | Handles under the sculpt | read in the face's edge frame, kept as 3D vectors in the interface (S2 unchanged) |
| M5 | Anchors on the Multires base cage | not now; only if PRO Multires asks |
| M6 | Proposal to Blender | after G3, as a design task on projects.blender.org; Marc sends it |
| M7 | Patches of more than six sides | Takayama 2014's N-sided method, not a hand table beyond four |
| M8 | Face Sets | a view (patch → Face Set) and an entry (Face Set borders → strokes), never the storage |

## 10. Milestones

| | What | Done when |
|---|---|---|
| G0 | Loops store their anchors (end of S2/S3) | a loop reloaded after a sculpt without Dyntopo is where the sculpt took it, without nearest points |
| G1 | The graph: crossings, junctions, faces, kinds (section 4), Rust, exact predicates | the four probe cases of section 4 give their known answer; a random network of 50 strokes on an icosphere gives V − E + F = 1 + C (C its connected pieces) every time |
| G2 | The Curve Mode shows the graph (section 6 ter) | nodes drawn, patches tinted by kind, unfillable ones named, under a frame per move on a sculpt of a million faces (i7-7700K, idle) |
| G3 | The `Filler` trait, Grid and Pattern fillers, local counts (A); the Patches group and panel | sides 2 to 6 filled with the parity met; a cube's 24 patches give the 24·n² grid exactly; two neighbours filled by Grid and Pattern share their border vertices |
| G4 | The Engine filler: the network in M5/M6 (C) | pinned arcs and closed patches held by the quantization; the drawn part identical to G3, the rest the engine's, one conforming mesh |
| G2 bis | Face Sets both ways | a patch hidden as a Face Set; the Face Sets of a sculpt turned into strokes that close the same patches |
| G5 | Survival | the graph compared before and after Dyntopo; a changed patch shown, never rebuilt silently |
| G6 | The case for Blender | a short design note and a demo, for M6 |

G1 to G3 alone give Takayama's tool inside Blender, the manual end of the continuum with counts
solved locally; G4 joins it to the automatic end, and is what no published tool has: a drawn layout
and a global quad engine solving one set of counts. Under the principle, G4 is the goal, not an
option: G3's local counts are only the preview while drawing.
