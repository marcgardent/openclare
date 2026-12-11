# Geodesics

*[Version française](GEODESICS.fr.md)*

<p class="subtitle">What a geodesic is on a mesh of flat triangles: a straight line in the Euclidean plane obtained by unfolding the triangles, with the discrete angles of the vertices as the only place where it is not flat. The code is read at commit <code>f684acc</code>.</p>

## The short answer

A **geodesic** is the straightest path you can follow on a surface without leaving it: you go forward without ever turning left or right *on the surface*. On a plane it is a straight line. On a mesh, this page says what it is.

| The question | The answer |
|---|---|
| What is our surface? | Flat **triangles** in 3D space, glued along edges. Nothing else: no perfect sphere, no torus. |
| What is a geodesic on it? | A line that is **straight in the Euclidean plane** once the triangles it crosses are unfolded into that plane. |
| What does unfolding cost? | Nothing across an **edge**: two triangles laid in one plane keep every length and angle. |
| Where is the surface not flat? | Only at the **vertices**, where the angles of the faces do not add up to 360°. The missing or extra angle is all the curvature there is. |
| Where does openclare use it? | In the **steps** of a rolled Bezier segment ([Curves on the mesh](CURVES_ROLLED.md)). Each step is a geodesic; the curve made of the steps is not. |

## From 3D polygons to the Euclidean plane

A triangle of the mesh is a piece of the plane, placed somewhere in 3D. In its own plane, the geometry is the simplest there is: ordinary Euclidean geometry, with its lengths, angles and straight lines. The whole method is to **bring the triangles into one plane** so that we can use it.

Two triangles that share an edge can be laid in one plane by turning one about the edge. This keeps every length and every angle inside each triangle, and the edge stays where it is. So the two triangles together are a piece of the Euclidean plane too. A strip of triangles, each turned onto the last, is a flat strip of paper: that is a **chart** of the mesh, and in a chart a straight line is just a straight line.

A **geodesic** of the mesh is then: a line that is straight in the chart of the triangles it crosses. Walking it is a plane problem.

### This is not a UV unwrap

If you are used to UV maps, drop the reflex "a 3D surface cannot be flattened without distortion". It is true of a UV map, which flattens a **whole** object at once. Here it is something else:

- We unfold **only the strip of triangles that the path crosses**, one triangle at a time, never the whole object.
- Each fold-down (a triangle turned about the edge it shares with the last) is a **rotation**: it deforms nothing, neither length nor angle. The chart is **exact**, not approximate, and there is no stretch or distortion to optimise.
- The one thing that stops a whole mesh from lying flat is curvature, and it sits in the **vertices** (see below). A strip of triangles that does not turn round a vertex lies flat with no trouble.
- The chart is not kept: it is recomputed as the path goes on, and only the result is stored, points on the mesh.

### The step across an edge

A step is a **length** `L` to walk, in a **direction** `d` lying in the plane of the current triangle. Inside a triangle the walk is straight. At an edge it goes on in the next triangle, and the length already walked is subtracted from `L`. The code is [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240). A word on notation. The **normal** `n` of a triangle is the unit vector (of length 1) perpendicular to its plane. The **cross product** `u × v` is the vector perpendicular to both `u` and `v`. For one triangle with normal `n`, current point `p`, and `left` the length still to walk:

1. **Which edge is hit.** For each edge from `a` to `b`, take its outward unit vector `o = (b − a) × n`, normalised. `o` points out of the triangle, perpendicular to the edge. The dot product `d · o` measures how fast we approach it: the walk goes out through it if `d · o > 0`, and it reaches the edge after `t = ((a − p) · o) / (d · o)`. The edge with the smallest `t` is the one hit.
2. **Stop or cross.** If `t ≥ left`, the step ends inside the triangle: `p ← p + left · d`. Otherwise `p ← p + t · d`, `left ← left − t`, and the walk crosses.
3. **Cross the edge.** Let `n'` be the normal of the next triangle and `e` the unit vector of the shared edge. The angle between the two triangles (the dihedral angle, the one of the fold) is `α = atan2((n × n') · e, n · n')`: `atan2` gives an angle from its sine and cosine, with the right sign. Turn `d` (and the frame carried with it) by `α` about `e`: this is turning the next triangle into the plane of the first. The position does not move, it is on the edge. Flatten `d` into the plane of the next triangle, and go back to 1.

The length of the step is never recomputed: the point moves along `d` by `t`, and at the edge only the **direction** turns, by the angle between the faces. On a flat part `α = 0` and nothing turns.

<figure class="plate">
<svg viewBox="0 0 640 220" role="img" aria-label="The same two faces seen edge-on: bent walk on the left, straight walk after turning face 2 flat on the right">
<text x="20" y="26" style="font-weight:700">edge-on: the walk bends</text>
<path d="M30,170L190,170" stroke="currentColor" stroke-width="3"/><path d="M190,170L282,93" stroke="currentColor" stroke-width="3" opacity=".6"/>
<polyline points="70,170 190,170 251,119" fill="none" style="stroke:var(--a)" stroke-width="4" stroke-linejoin="round"/>
<circle cx="190" cy="170" r="5" style="fill:var(--b)"/>
<path d="M222,170A32,32 0 0 0 215,150" fill="none" stroke="currentColor"/><text x="228" y="158">α</text>
<text x="80" y="196">face 1</text><text x="250" y="84">face 2</text><text x="170" y="196">edge</text>
<text x="340" y="26" style="font-weight:700">face 2 flat: it is straight</text>
<path d="M360,170L500,170" stroke="currentColor" stroke-width="3"/><path d="M500,170L620,170" stroke="currentColor" stroke-width="3" opacity=".6"/>
<path d="M500,170L592,93" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<path d="M552,170A52,52 0 0 0 541,138" fill="none" stroke="currentColor" marker-end="none"/><text x="558" y="152">α</text>
<polyline points="400,170 500,170 580,170" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="500" cy="170" r="5" style="fill:var(--b)"/>
<text x="400" y="196">face 1</text><text x="560" y="196">face 2</text><text x="480" y="196">edge</text>
</svg>
<figcaption>The same two faces and the same walk (orange), drawn twice and not four triangles. Left: seen edge-on, the faces meet at the edge with an angle α between them, so the walk bends there. Right: face 2 turned about the edge by α until it lies flat. The walk is now one straight line. Only its direction turned at the edge, by α.</figcaption>
</figure>

## Around a vertex: discrete angles

Here, and only here, a mesh does not lie flat: a vertex whose angles do not add up to 360°.

Edges are easy: two faces, one angle `α`, the chart is exact. A **vertex** is different. Around it, several faces meet, each with an angle at the vertex, and these **angles add up to a total `Θ`**. On a flat sheet `Θ = 360°`. Then the faces round the vertex unfold into a full disc and nothing is wrong.

On a mesh `Θ` is usually not 360°:

- `Θ < 360°`: a **convex** vertex (the corner of a cube: three right angles, `Θ = 270°`). The faces cannot be laid flat all round: there is a gap.
- `Θ > 360°`: a **saddle** vertex. The faces overlap if laid flat: there is too much.

The difference `360° − Θ` is the **angle deficit** of the vertex, and all the curvature of the mesh is there, in the vertices, in whole degrees that you can read off the faces. There is no curvature inside a face or across an edge. A cube has eight corners of 90° deficit: 720° in total, which is what the Gauss–Bonnet theorem says: on any closed surface shaped like a sphere, the angle deficits add up to 720°, whatever the shape. We do not need a perfect sphere: the count is made on the polygons.

To chart a vertex we **cut the faces open along one edge** (a seam) and lay them flat: they form a **wedge** of the plane of angle `Θ`. Between two points A and B there are two ways round the vertex, one on each side of the seam, each a wedge. The figure shows both.

<figure id="geo" class="plate" data-words='{"side":"way","side1":"way 1, one side of the vertex","side2":"way 2, the other side","angle":"wedge","straight":"a geodesic","bent":"no straight line: bends at the vertex","length":"length","geodesics":"geodesics between A and B","longer":"two straight ones, different lengths: the longer is a geodesic and not the shortest","none":"the shortest path goes through the vertex","total":"total angle round the vertex","sphere":"less than a turn: convex vertex","saddle":"more than a turn: saddle vertex","flat":"one turn: flat"}'>
<div class="roll-views">
<svg viewBox="0 0 300 260" role="img" aria-label="The first way round the vertex, unfolded as a wedge of the plane, with the straight line from A to B or the bent path through the vertex">
<path id="pW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side1" x="10" y="20" style="font-weight:700"></text>
<polyline id="pOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="pPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="pAng" font-size="13">0</text>
<g id="pA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="pB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="pShort" x="10" y="248">shortest way</text>
</svg>
<svg viewBox="0 0 300 260" role="img" aria-label="The second way round the vertex, unfolded as a wedge of the plane, with the straight line from A to B or the bent path through the vertex">
<path id="qW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side2" x="10" y="20" style="font-weight:700"></text>
<polyline id="qOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="qPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="qAng" font-size="13">0</text>
<g id="qA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="qB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="qShort" x="10" y="248">shortest way</text>
</svg>
</div>
<div class="roll-controls">
<label for="inTotal">total angle</label><input id="inTotal" type="range" min="200" max="420" step="1"><span id="gTotal"></span>
<label for="inPhi">A to B, way 1</label><input id="inPhi" type="range" min="20" max="280" step="1"><span id="gPhi"></span>
</div>
<div id="gOut" class="roll-out"></div>
<button id="gReset" type="button" style="margin-top:8px">Reset</button>
<figcaption>A vertex of a mesh with two points A and B on either side, cut open along a seam and laid flat. The angles of all the faces round the vertex add up to the total of the first slider; the second slider says how much of it lies between A and B on the first way, and the rest lies on the second. Each way is a wedge of the plane. While a wedge is less than 180° the straight line from A to B (orange) stays inside it and is a geodesic. Past 180° the straight line (dotted) leaves the sheet, and the path (orange) bends at the vertex. Set the total to 300° (a convex vertex) and move the second slider: for part of the range both ways are straight, and the shorter of the two is the shortest path. The wedge is drawn wrapped once past a full turn.</figcaption>
</figure>

On a wedge of less than 180° between A and B, the straight line stays inside the wedge: it is a geodesic and the shortest way on that side. On more than 180°, the straight line would leave the wedge. There is no straight line on that side: the shortest path bends and goes through the vertex, and that bent path is not a geodesic. Try the total at 300° and slide the second control, then at 420° and 210° for both sides bent.

A walk that arrives **exactly** on a vertex is ambiguous for the same reason: when `Θ ≠ 360°`, "straight on" has no single meaning. For this case, Polthier and Schmies (researchers in discrete geometry, named in the code header) propose to split `Θ` equally on both sides. `trace()` has no special case for it: read from the code, a walk that reaches a vertex leaves by whichever edge it meets first.

## Geodesic and shortest path

Close ideas, not the same. The **shortest path** between two points is a question of length. A **geodesic** is a question of direction: straight at every point of the chart. A shortest path is a geodesic except where it bends at a vertex with `Θ > 180°` on its side, as in the figure. A geodesic is not always a shortest path: between A and B the figure can show two straight lines of different length, and only the shorter is the shortest path.

## Where openclare uses it

A Bezier segment between two points of the mesh is not a geodesic: a cubic bends, its handles are there to make it bend. Only a segment without handles, straight in the chart, would be one.

What openclare does ([Curves on the mesh](CURVES_ROLLED.md)):

1. The cubic is drawn in the plane of the first triangle, on a sheet.
2. The cubic is cut into short steps, each nearly straight.
3. Each step is **walked on the mesh** by `trace()` as above, from where the last one ended, with a frame carried along so that the next step knows which way is "left".

The **steps** are geodesics and the **curve** is the Bezier of the sheet rolled over the mesh. The more steps, the closer the two. On a part that unfolds flat (two faces of a cube, `Θ = 360°` at every vertex inside) the result is exactly the Bezier of the unfolded sheet. Near a vertex with a deficit the sheet cannot be exact, which is why the walk is corrected by shooting and leaves a small rest ([Curves on the mesh](CURVES_ROLLED.md)). A control point dragged by the user goes by short steps in the plane of the surface where it is: the same idea at the scale of one gesture.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="A bent curve cut into short straight steps; each step is straight, the curve is not">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">a curve drawn on the sheet, cut into steps; each step, walked on the mesh, is a geodesic</text>
</svg>
<figcaption>The Bezier segment is not a geodesic, its steps are. The grey curve is the Bezier of the sheet, the orange line the steps. Each straight piece is laid on the mesh by unfolding the triangles it crosses.</figcaption>
</figure>

## Not checked here

- The equal split of `Θ` at a vertex is the published rule, not something in `trace()`, which has no such case.
- The figure shows **one** vertex, with radii 1 and 1.2. It shows the wedge and the bent path, not a walk over a mesh where many vertices follow one another.
- The Gauss–Bonnet count (720° for a cube) is a classical result of discrete geometry, not a measurement of openclare.
- That each step is a geodesic is read from `trace()`: a straight walk in each triangle, unfolded at each edge. Nothing here measures how near to a true geodesic a walk is on a given sculpt.
