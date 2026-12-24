# Rolling a curve on the mesh

*[Version française](CURVES_ROLLED.fr.md)*

<p class="subtitle">How openclare lays a Bezier segment on the mesh between two control points: rolled onto it, not projected, not a geodesic. Read from the code at commit <code>4de02b2</code>.</p>

## The short answer

| The idea | What the code does |
|---|---|
| A [geodesic](GEODESICS.md)? | Only the **steps**. Each short step of the curve is the straightest line across the triangles. The curve itself is not a geodesic: only a straight segment would be. |
| The 3D Bezier, projected on the surface? | **No.** Nothing is dropped on a nearest place. This is the old way, kept as a fallback (below). |
| An interpolation in the space of the anchors (faces and weights)? | **No.** An anchor only says where a control point sits. Nothing is interpolated between two anchors. |
| Sampled, then projected again? | The planar curve is cut into steps, but each step is **walked** on the mesh, from where the last one ended. |

A segment is a Bezier curve drawn on a sheet of paper, and the sheet is **rolled** over the mesh without slipping, as a wheel rolls over a road. On a part of the mesh that unfolds flat, such as two faces of a cube, the result is exactly the Bezier drawn on the unfolded faces. On a curved mesh it is the closest thing to it. Source: [surface.rs, header](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L1-L18), [docs/SURFACE_BEZIER.md](SURFACE_BEZIER.md).

## What a segment is made of

Two control points, each with:

- a **place** on the mesh: a triangle, two barycentric weights and the position they give ([Anchoring a point on a face](CURVES_IN_MESH.md)). The add-on passes the engine positions only, and the engine anchors each on the nearest place at every call ([curve_at()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare-capi/src/lib.rs#L3075));
- two **handles**, stored by the add-on as points in space and given to the engine as vectors from the control point (`left − co`, `right − co`), then **flattened into the plane of the control point's triangle**: they are tangent vectors;
- a **corner** flag: off, the two handles stay opposite.

The four numbers of a cubic are then: the start, the start plus its right handle, the end plus its left handle, the end.

## Rolling a segment

[segment()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L343-L415) and [roll()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L313-L338):

1. **A sheet.** A frame (e1, e2) is taken in the plane of the start's triangle. The four controls of the cubic are written in it: the start at the origin, the first handle flattened, and a first guess of the end and of the far handle. The guess for the end is the chord laid in the plane. Where the chord leaves along the normal (the end is behind a fold, as on the other side of a box), it points instead toward the place under the middle of the segment drawn in space with its handles, which says which way round the artist meant.
2. **Steps.** The planar cubic is cut into steps about as long as the `step` asked, at least 8 and at most 4096. The count is fixed after the first round, so that a changing end cannot make it jump.
3. **Walking.** Each step is a straight walk of that length, in the direction the step has in the *carried* frame, from where the last one ended ([trace()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L177-L240)). At each edge crossed, the next triangle is turned about the shared edge by the angle between the two, and the direction and the frame turn with it. The edge crossings are kept in the line.
4. **Shooting.** The walk usually misses the next control point. The miss is read in the frame carried to the end and added to the planar end; the far handle is read in the frame carried on to the control point. The segment is rolled again, up to 40 rounds, until it ends within 1e-9 of the distance between its two control points from its point and arrives along its handle. The best round is kept; after three rounds without improvement it stops.
5. **What is left.** A vertex of the mesh whose angles do not sum to a turn (every vertex of a sphere) makes the walk jump a little as it passes one side or the other, so the miss stops falling short of 1e-4. What is left is spread along the segment, each place walked on the mesh by its share. The segment is **torn** if the miss stays above 1% of that distance, or if a border stopped the walk.

A flat mesh needs no shooting. On a hinge between two faces the rolled curve is the planar curve folded, which the figure draws.

<figure class="plate">
<svg viewBox="0 0 560 230" role="img" aria-label="Two triangles meet at an angle; seen edge-on, a walk bends at the edge; unfolded, it is straight">
<path d="M40,170L200,170L290,110" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M60,170L200,170L260,130" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="200" cy="170" r="5" style="fill:var(--b)"/>
<path d="M170,170A30,30 0 0 1 176,153" fill="none" stroke="currentColor"/>
<text x="150" y="150">α</text><text x="40" y="196">triangle 1</text><text x="236" y="112">triangle 2</text><text x="60" y="30" style="font-weight:700">seen edge-on: the walk bends</text>
<path d="M310,170L520,170" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M330,170L500,170" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="420" cy="170" r="5" style="fill:var(--b)"/>
<path d="M330,150L370,150M330,150L330,110" stroke="currentColor" marker-end="none"/>
<path d="M450,150L490,150M450,150L450,110" stroke="currentColor" opacity=".55"/>
<text x="334" y="106">frame</text><text x="454" y="106" opacity=".55">frame, carried</text><text x="326" y="196">triangle 1</text><text x="452" y="196">triangle 2</text><text x="310" y="30" style="font-weight:700">unfolded: it is straight</text>
</svg>
<figcaption>One step of the walk across an edge. The second triangle is turned about the shared edge by the angle α between the two, so the two lie in one plane; the direction of the walk and the frame carried with it turn with it. In the sheet the walk goes straight on.</figcaption>
</figure>

## The figure

<figure id="roll" class="plate" data-words='{"sheet":"the sheet, unfolded","folded":"the same, folded","hinge":"edge","face1":"face 1","face2":"face 2","rolled":"rolled curve","length":"length","chart":"as drawn on the sheet","shortest":"shortest path between the ends","gap":"projected curve, farthest from the rolled one","ofchord":"× the shortest path","hidden":"hidden"}'>
<div class="roll-views">
<svg id="rsvg" viewBox="0 0 380 370" role="img" aria-label="Interactive sheet: drag the two end points and the two handle ends of a Bezier segment drawn across the edge between two faces laid flat">
<polygon id="rsL" style="fill:var(--b)" opacity=".16" stroke="currentColor"/><polygon id="rsR" style="fill:var(--b)" opacity=".28" stroke="currentColor"/>
<text id="t_face1" x="30" y="362"></text><text id="t_face2" x="236" y="362"></text><text id="t_sheet" x="30" y="24" style="font-weight:700"></text>
<polyline id="rGeo" fill="none" style="stroke:var(--b)" stroke-width="2" stroke-dasharray="6 4"/>
<path id="rHandles" stroke="currentColor" opacity=".5" fill="none"/>
<polyline id="rLine" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g id="rDots" style="fill:var(--a)"></g><g id="rCross" fill="none" style="stroke:var(--a)" stroke-width="2"></g>
<g id="gc0" style="cursor:grab"><circle r="18" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="gc3" style="cursor:grab"><circle r="18" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="gh1" style="cursor:grab"><circle r="18" fill="transparent"/><rect x="-5.5" y="-5.5" width="11" height="11" style="fill:var(--c)"/></g>
<g id="gh2" style="cursor:grab"><circle r="18" fill="transparent"/><rect x="-5.5" y="-5.5" width="11" height="11" style="fill:var(--c)"/></g>
</svg>
<svg id="fsvg" viewBox="0 0 400 370" role="img" aria-label="The two faces folded along their edge, with the rolled curve, the projected 3D curve and the shortest path">
<polygon id="fL" style="fill:var(--b)" opacity=".16" stroke="currentColor"/><polygon id="fR" style="fill:var(--b)" opacity=".28" stroke="currentColor"/>
<path id="fHinge" stroke="currentColor" stroke-width="2.5" fill="none"/>
<text x="30" y="24" id="t_folded" style="font-weight:700"></text>
<polyline id="fCtrl" fill="none" style="stroke:var(--c)" opacity=".55" stroke-dasharray="3 4"/>
<g id="fCtrlDots" style="fill:var(--c)"></g>
<polyline id="fProj" fill="none" style="stroke:var(--c)" stroke-width="2" opacity=".85"/>
<g id="fProjDots" style="fill:var(--c)"></g>
<polyline id="fGeo" fill="none" style="stroke:var(--b)" stroke-width="2" stroke-dasharray="6 4"/>
<polyline id="fLine" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g id="fE0"><circle r="6" style="fill:var(--a)"/></g><g id="fE3"><circle r="6" style="fill:var(--a)"/></g>
</svg>
</div>
<div class="roll-legend"><span><i style="background:var(--a)"></i> <b>rolled</b>: what openclare draws</span> <span id="rLegendP"><i style="background:var(--c)"></i> <b>projected</b>: the 3D Bezier of the same four points, each sample dropped on the nearest face</span> <span id="rLegendG"><i style="background:var(--b)"></i> <b>shortest path</b> between the two ends</span></div>
<div class="roll-controls">
<label for="inTheta">fold angle</label><input id="inTheta" type="range" min="0" max="110" step="1"><span id="rTheta"></span>
<label for="inSteps">steps</label><input id="inSteps" type="range" min="2" max="40" step="1"><span id="rSteps"></span>
</div>
<div style="margin-top:10px"><label><input id="inProj" type="checkbox" checked> projected curve</label> &nbsp; <label><input id="inGeo" type="checkbox" checked> shortest path</label></div>
<div id="rOut" class="roll-out"></div>
<button id="rReset" type="button" style="margin-top:8px">Reset</button>
<figcaption>Two faces of a box hinged along an edge. Left: the sheet laid flat, where the four controls of a segment are drawn (round: points, square: handle ends); drag them. Right: the same faces folded by the angle of the slider. The orange line is the planar Bezier of the sheet, folded: at 90° it is the segment across the edge of a cube. The violet line is what you get by drawing the Bezier of the same four points in space and dropping each sample on the nearest face (the add-on's old way, here without its gap closing): it leaves the surface between its ends and lands on both faces. At 0° the faces are flat and the orange and violet lines are the same. The number of steps changes only how the orange line is cut: the rings are the places where a step crosses the edge.</figcaption>
</figure>

## What the old way did, and where it stays

Before 0.38.0 a segment was the Bezier of its four points **in space**, handles free in space, and each sample was put on the nearest place of the mesh. Across the edge of a box that curve goes through the air, and its neighbouring samples can land on two faces far apart. The old code closed such gaps by halving, and where halving failed by cutting the mesh with a plane (at most four cuts per line). In the probe of [SURFACE_BEZIER.md](https://github.com/marcgardent/openclare/blob/89efdcf2bf600d8506e90e7c1860073ce30ca5aa/docs/SURFACE_BEZIER.md), over the edge of a cube, the old curve was 0.31 off the Bezier of the unfolded faces and the rolled one 0.017. That probe is a Python prototype on analytic surfaces, not the Rust code.

The old way is still the **fallback**: where the rolled curve is torn (a hole of the mesh, two separate pieces, no walk crosses), [laying()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/mesh_surface.py#L120) lays the segment as before, so no curve is lost.

## From a stroke to controls

A drawn stroke is a list of points on the surface. [fitted()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/mesh_overlay/loops.py#L319-L332) and [fit_on()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/bezier.py#L195-L213):

1. The stroke is smoothed lightly, cut at its corners, and fitted by Schneider's method (least squares along the end tangents, Newton steps on the parameters), cut again where a point is farther than the tolerance. This is done **in 3D**, on the points of the stroke.
2. Each control point is put on the nearest place of the surface, its handles turned as the surface turns.
3. The curve is **rolled** as above and its line compared with the stroke. If the stroke is farther than the tolerance, the fit is asked again with half the tolerance, up to five tries.
4. If the best curve is still farther than twice the tolerance, or torn, the stroke is kept **as drawn**, as points, so that no stroke is lost.

So the stroke is fitted in space and the result is checked on the surface: the rolled line is what is judged, not the fit.

## Editing

A control point dragged goes by short steps, each in the plane of the surface where it is (`walk()`), and its handles turn as the surface turns. These gestures are still in Python ([bezier.py](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/bezier.py#L216-L255)); only the laying is in the library. The add-on lays the whole curve again at each move: laying only the two segments of the point moved is planned in SURFACE_BEZIER.md, not done.

## Not checked here

- The curve is rolled from the start of its segment, so on a curved surface the segment read from its other end may differ a little. Read from the code, not measured.
- The figure draws a flat hinge, where rolling is exact. On a sculpt the shooting and the vertices with an angle deficit matter, which a figure of two faces cannot show. The figures of the tests are in [SURFACE_BEZIER.md](SURFACE_BEZIER.md): on an icosphere of 20480 triangles, every point on the mesh and every segment arriving along its handles within 3°.
- The violet line of the figure is the old way **without** its gap closing and its plane cuts: it shows the idea, not what the fallback returns.
