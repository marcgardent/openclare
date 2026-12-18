# Mesh Overlay and Grease Pencil

*[Version française](CURVES_GP3.fr.md)*

<p class="subtitle">How the curves of Mesh Overlay compare with those of Grease Pencil v3: what they share, what would pass from one to the other as it is, and where they part. The code is read at commit <code>f684acc</code>; Grease Pencil is checked in Blender 5.3.1.</p>

## The short answer

| The question | The answer |
|---|---|
| Are they the same kind of curve? | **Yes, in their data.** Both are lists of curves, each an ordered run of control points from a start to an end, or closed. A Bezier control point has a position and two handles, stored as points in space in both. |
| Is the line between two points the same? | **No.** Grease Pencil draws the cubic in space. Mesh Overlay rolls it on the mesh: the same four numbers, another line ([Rolling a curve on the mesh](CURVES_ROLLED.md)). |
| Do they follow the mesh? | Grease Pencil keeps positions. Mesh Overlay also keeps where each point sits on the mesh, a triangle and two weights ([Anchoring a point on a face](CURVES_IN_MESH.md)), and follows a sculpt. |
| Can a curve start from another? | Not in Grease Pencil: a stroke that ends on another only touches it. In Mesh Overlay an end can be **pinned** on another curve: the two form a T and move together, and so close patches. |
| What happens when faces are deleted? | The question has no meaning for Grease Pencil: a stroke is tied to no mesh. A Mesh Overlay curve is cut on the rim of the hole. |

In one line: Mesh Overlay's curves are Grease Pencil v3 curves in their shape, plus three things Grease Pencil does not have (the anchor, the pin, the line laid on the surface). No converter exists today in either direction; the tables below say what one would carry.

## What they share

A Grease Pencil v3 drawing is a `CurvesGeometry`, the same structure as Blender's hair curves: points and curves, each with attributes. A curve is a range of points, given by offsets; it has a type (Catmull-Rom, Poly, Bezier or NURBS, the four types `set_types` accepts) and a `cyclic` flag. A Bezier point has a `position` and two handles, `handle_left` and `handle_right`, each a point in space with a type.

A Mesh Overlay curve has the same skeleton. Its control points, from the first to the last, each keep `co`, `left` and `right`, three points in the space of the object; the curve keeps `closed`. Handles are positions in both, not vectors from the point. Source: [curves.py, lines 56–156](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L56-L156).

| | Grease Pencil v3 | Mesh Overlay curve |
|---|---|---|
| A curve | a range of points of a drawing | a curve of an overlay of `mesh.mesh_overlays` |
| Its start and end | first and last point | first and last control point |
| Closed | `cyclic` | `closed` |
| Kind of curve | Bezier, Poly, NURBS, Catmull-Rom | Bezier; Poly for a curve with no control points (below) |
| Control point | `position` | `co` |
| Handles | `handle_left`, `handle_right` (positions) | `left`, `right` (positions) |
| Grouping | layers, each with frames in time | one list per mesh |

## What would pass as it is

From Mesh Overlay to Grease Pencil, a curve becomes one Bezier stroke with nothing lost of its shape *as data*: positions to `position`, handles to `handle_left` and `handle_right`, `closed` to `cyclic`. A curve drawn before Bezier controls existed, or reshaped by a brush, has only its laid line (`points`); it becomes a Poly stroke. The rest is Mesh Overlay's own and has no field in Grease Pencil: the anchor, the id and pin, the mirror flag, and the curve's marks `sharp`, `seam`, `locked`, `use`. Grease Pencil accepts custom attributes (integers, pairs of floats, booleans and strings on points, integers and booleans on curves; checked in Blender 5.3.1), so each could be written beside the stroke, where Grease Pencil would keep it and ignore it.

From Grease Pencil to Mesh Overlay, a Bezier stroke gives control points and handles as they are; a Poly stroke is fitted with Bezier controls, as a stroke drawn by hand already is ([fitted()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L319)). Each point must then be laid on the mesh and anchored, since Grease Pencil does not say where on the mesh it is. What Mesh Overlay has no place for is dropped: per-point radius, opacity and colour, materials, layers and frames, NURBS and Catmull-Rom types.

Two fields map with a loss. **Handle types**: Grease Pencil keeps a type for each handle (Free, Auto, Vector, Align) and moves automatic handles when the point moves. Mesh Overlay applies a type when the artist presses V, then keeps only the handle positions and a `corner` flag: off, the two handles stay in line, as Align; on, they are free ([typed()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/base/bezier.py#L260-L263)). **Space**: a Grease Pencil point is in the space of its object, under a layer transform; a Mesh Overlay point is in the space of the mesh it is drawn on.

## The segment: in space, or on the surface

Give both the same two control points and the same handles. Grease Pencil draws the cubic Bezier through space between them. Mesh Overlay draws that cubic on a flat sheet and rolls the sheet over the mesh, step by step across the triangles, until it ends on the second point ([segment()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L343-L415)). The two lines agree where the mesh is flat. Over a bump, the cubic in space goes through the volume; the rolled line goes over it.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Side view of a bump. The same control points and handles give a straight line through the bump in Grease Pencil and a line over the bump in Mesh Overlay">
<polygon points="30,190.0 40,190.0 50,190.0 60,189.9 70,189.9 80,189.8 90,189.6 100,189.3 110,188.7 120,187.9 130,186.5 140,184.6 150,181.9 160,178.2 170,173.4 180,167.6 190,160.7 200,153.1 210,145.1 220,137.3 230,130.3 240,124.8 250,121.2 260,120.0 270,121.2 280,124.8 290,130.3 300,137.3 310,145.1 320,153.1 330,160.7 340,167.6 350,173.4 360,178.2 370,181.9 380,184.6 390,186.5 400,187.9 410,188.7 420,189.3 430,189.6 440,189.8 450,189.9 460,189.9 470,190.0 480,190.0 490,190.0 490,225 30,225" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<path d="M80,190H440" style="stroke:var(--c)" stroke-width="3" stroke-dasharray="7 5"/>
<polyline points="80,186.8 90,186.6 100,186.3 110,185.7 120,184.9 130,183.5 140,181.6 150,178.9 160,175.2 170,170.4 180,164.6 190,157.7 200,150.1 210,142.1 220,134.3 230,127.3 240,121.8 250,118.2 260,117.0 270,118.2 280,121.8 290,127.3 300,134.3 310,142.1 320,150.1 330,157.7 340,164.6 350,170.4 360,175.2 370,178.9 380,181.6 390,183.5 400,184.9 410,185.7 420,186.3 430,186.6 440,186.8" fill="none" style="stroke:var(--a)" stroke-width="3.5"/>
<path d="M80,190L160,190M440,190L360,190" stroke="currentColor" stroke-width="1.5"/>
<circle cx="160" cy="190" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="360" cy="190" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="80" cy="190" r="6" fill="currentColor"/><circle cx="440" cy="190" r="6" fill="currentColor"/>
<text x="48" y="214">start</text><text x="430" y="214">end</text>
<text x="166" y="208">handle</text><text x="306" y="208">handle</text>
<text x="196" y="100" style="fill:var(--a)">Mesh Overlay: rolled on the mesh</text>
<text x="130" y="244" style="fill:var(--c)">Grease Pencil: the cubic in space</text>
</svg>
<figcaption>A side view, drawn by hand from the definitions, not computed. The same start, end and handles. In violet, the cubic Bezier in space, as Grease Pencil evaluates it: with handles in line, a straight segment under the top of the bump. In orange, the line Mesh Overlay lays: the planar cubic rolled over the mesh.</figcaption>
</figure>

Mesh Overlay keeps that line in the file, beside the controls: each curve stores the laid points (`points`) as well as the Bezier controls (`controls`). Grease Pencil stores the controls only and evaluates the line when it draws. Its handles are points in space; Mesh Overlay reads its handles as vectors flattened into the plane of the control point's triangle, so a handle that leaves the surface is laid back on it.

## Following the mesh

A Grease Pencil point is a position. When the mesh under it is sculpted, the point stays where it was, in the air or inside. Grease Pencil can be kept on a surface by its Shrinkwrap modifier (listed among its modifiers in Blender 5.3.1), which takes each point to the surface at evaluation, by nearest place or projection: a point slides as the surface slides under it, and is not carried by it.

A Mesh Overlay point also keeps its anchor: the three vertices of a triangle, two weights, and the number of the face (`anchor_vertices`, `anchor_weights`, `anchor_face`). While the faces stay the same, its position is read from them, so it rides its triangle wherever the sculpt takes it, and its handles turn with the triangle. When the faces change, it is anchored again from its position ([Anchoring a point on a face](CURVES_IN_MESH.md)).

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="The surface is sculpted up. The Grease Pencil point stays at its old height, under the new surface; the Mesh Overlay point rides its triangle to the top">
<path d="M20,150H250" stroke="currentColor" stroke-width="1.6"/>
<circle cx="135" cy="150" r="6" style="fill:var(--a)"/>
<text x="20" y="186">before</text>
<path d="M262,110H292" stroke="currentColor"/><polygon points="300,110 290,105 290,115" fill="currentColor"/>
<path d="M310,150H360C390,150 400,70 425,70C450,70 460,150 490,150H540" stroke="currentColor" stroke-width="1.6" fill="none"/>
<circle cx="425" cy="150" r="6" style="fill:var(--c)"/><circle cx="425" cy="70" r="6" style="fill:var(--a)"/>
<path d="M425,140V80" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<text x="436" y="64" style="fill:var(--a)">Mesh Overlay</text>
<text x="436" y="168" style="fill:var(--c)">Grease Pencil</text>
<text x="310" y="186">after a sculpt stroke</text>
</svg>
<figcaption>A point on a face that a sculpt stroke lifts. Grease Pencil keeps the position (violet, now inside). Mesh Overlay keeps the triangle and the weights (orange) and reads the new position from them.</figcaption>
</figure>

Where faces are deleted, a Grease Pencil stroke is untouched. A Mesh Overlay curve loses what was drawn on them: it is cut where its line leaves the surface, each piece ending on the rim of the hole, and a piece under two points is removed ([reanchor()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/anchor.py#L368), [Anchoring a point on a face](TOPOLOGY_CHANGES.md#when-the-topology-changes)).

## Pins: curves held on curves

In Grease Pencil, two strokes that cross, or a stroke whose end rests on another, are so only by their positions. Move one and the crossing slides away, the end is left behind.

Mesh Overlay adds **pins**. A pin holds two or more control points of different curves at one place; dragging one drags the others. Each control point has an `id`, a number never given twice in the mesh, and a pin is kept on the points by ids: `pin_kind` (0 none, 2 pinned) and `pin_target`, the id of the next point of the pin, round a cycle (A → B → A for two points). Where two curves cross and no pin holds them, the crossing is a *soft pin*, found again after each change and not saved. A point can also be held on the plane of the mirror (`mirror_axis`). Sources: [pin_cycles.py](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/pin_cycles.py#L1-L10), [soft_pins()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/pins.py#L59), the rules in [MESH_OVERLAY.md](MESH_OVERLAY.md).

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="Curve B ends on curve A. A is moved up. In Grease Pencil B's end stays behind; in Mesh Overlay the pinned end goes with A">
<path d="M30,120H250" style="stroke:var(--b)" stroke-width="3" opacity=".3" stroke-dasharray="6 5"/>
<path d="M30,70H250" style="stroke:var(--b)" stroke-width="3"/>
<path d="M140,180V120" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="140" cy="120" r="5" style="fill:var(--a)"/>
<text x="256" y="74">A moved</text><text x="148" y="174">B</text>
<text x="30" y="40" style="fill:var(--c)">Grease Pencil: B left behind</text>
<path d="M310,120H530" style="stroke:var(--b)" stroke-width="3" opacity=".3" stroke-dasharray="6 5"/>
<path d="M310,70H530" style="stroke:var(--b)" stroke-width="3"/>
<path d="M420,180V70" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="420" cy="70" r="7" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="428" y="174">B</text>
<text x="310" y="40" style="fill:var(--a)">Mesh Overlay: B pinned on A</text>
</svg>
<figcaption>B's end was put on A, then A was moved up (its old place dashed). Without a pin the end stays where it was; with a pin (the ring) it goes with A, and B is laid again.</figcaption>
</figure>

The ids and pins are integers on control points, so they would fit in Grease Pencil as custom point attributes. Grease Pencil would store them and impose nothing.

## Where they are stored

A Grease Pencil drawing keeps each attribute as one array, in a data-block of its own, under an object. Mesh Overlay keeps the curves as property groups of the mesh, a list of curves each holding its lists of points. A tool writes them as plain ID properties ([put()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L210)): set the usual way, each write would tag the mesh and make Blender evaluate it again. Saved with the mesh, the curves come back with it on undo in Object Mode.

## What Grease Pencil has and Mesh Overlay does not

Layers and layer groups, frames in time, onion skins; per point a radius, an opacity, a colour and a rotation; per stroke a material, caps and a fill; NURBS and Catmull-Rom curves; modifiers, and nodes that read and write the drawing. Mesh Overlay's curves have one purpose, to tell the remesher where edges go and which patches they close, and keep only what it reads.

## Checked here, and not

Checked in Blender 5.3.1, headless: the curve types `set_types` accepts; that a Bezier drawing has `position` and gets `handle_left` and `handle_right` when a handle is written, each handle with a position and a type; the custom attributes named above, and an integer one kept through a save and reload; the Shrinkwrap and Mirror modifiers among Grease Pencil's. Read from the code: everything said of Mesh Overlay. Not checked: how far apart the two lines of a segment are on a real sculpt (the first figure is drawn by hand), and what Grease Pencil's own tools would do to custom attributes such as pins.
