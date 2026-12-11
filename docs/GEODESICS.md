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

## From 3D polygons to the plane

A triangle of the mesh is a piece of plane, placed somewhere in space. In its plane, the geometry is the simplest there is: ordinary Euclidean geometry, with its lengths, angles and straight lines. The idea is to **lay end to end the triangles that the path crosses**, turning each about the edge it shares with the last until all lie in one plane. The path is a straight line there, and a **geodesic** is exactly a path that becomes a straight line once the triangles are unfolded this way.

This is not a UV unwrap. The reflex "a 3D surface cannot be flattened without distortion" is true of a UV map, which flattens a whole object at once. Here only the strip crossed is unfolded, and each turn is a rotation: no length and no angle changes, the chart is exact. What stops a whole mesh from lying flat is curvature, and it sits in the vertices (below). The chart is not kept: it is recomputed as the path goes on.

### The step across an edge

A step has a **length** `L` to cover and a **direction** `d`, in the plane of the current triangle. We go straight on to an edge: the distance covered is `t`. Then we go into the next triangle and continue with what is left, `L − t`. The code is [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240).

<figure class="plate">
<svg viewBox="0 0 660 290" font-size="13" role="img" aria-label="A straight arrow across four triangles of a closed solid in 3D, and the same four triangles unfolded flat where the arrow is one straight line with the distance t to the first edge">
<text x="20" y="22" style="font-weight:700">on the mesh, in 3D</text><text x="350" y="22" style="font-weight:700">the crossed triangles, unfolded</text>
<polygon points="182.2,56.7 142.8,187.8 320.0,172.9" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 320.0,172.9 142.8,187.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 20.0,157.4 142.8,187.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 142.8,187.8 20.0,157.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 320.0,172.9 306.7,133.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 306.7,133.3 320.0,172.9" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 121.3,123.7 20.0,157.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 20.0,157.4 121.3,123.7" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 306.7,133.3 121.3,123.7" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 121.3,123.7 306.7,133.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polyline points="192.8,80.6 161.9,79.0 53.8,146.1 74.1,189.3 115.0,199.5" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="115.0,199.5 104.5,191.7 102.1,201.4" style="fill:var(--a)"/>
<circle cx="192.8" cy="80.6" r="5" style="fill:var(--a)"/><text x="178.8" y="96.6">p</text>
<circle cx="161.9" cy="79.0" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="53.8" cy="146.1" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="74.1" cy="189.3" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<polygon points="470.5,250.0 585.9,250.0 528.2,150.0" style="fill:var(--b)" opacity="0.2" stroke="currentColor"/>
<polygon points="470.5,250.0 528.2,150.0 412.7,150.0" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<polygon points="470.5,50.0 412.7,150.0 528.2,150.0" style="fill:var(--b)" opacity="0.2" stroke="currentColor"/>
<polygon points="470.5,50.0 355.0,50.0 412.7,150.0" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<polyline points="499.3,233.3 489.7,216.7" fill="none" style="stroke:var(--a)" stroke-width="6"/>
<polyline points="489.7,216.7 451.2,150.0 432.0,116.7 412.7,83.3" fill="none" style="stroke:var(--a)" stroke-width="3.5"/>
<polygon points="412.7,83.3 414.4,96.2 423.1,91.2" style="fill:var(--a)"/>
<circle cx="499.3" cy="233.3" r="5" style="fill:var(--a)"/><text x="485.3" y="249.3">p</text>
<circle cx="489.7" cy="216.7" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="451.2" cy="150.0" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="432.0" cy="116.7" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<text x="506.5" y="229.0" style="font-weight:700;fill:var(--a)">t</text>
<text x="465.2" y="154.0">left = L − t</text>
<text x="20" y="284" opacity=".8">○ : crossing of an edge</text></svg>
<figcaption>Left, the path (the arrow) on a closed solid in 3D, bending at the edges. Right, the same triangles unfolded flat: the path is one straight line. The rings are the edge crossings, <code>p</code> is the start, <code>t</code> the distance to the first edge.</figcaption>
</figure>

Two calculations are enough:

1. **The distance `t` to the edge.** For each edge from `a` to `b`, take `o`, the unit vector perpendicular to the edge and pointing out of the triangle (`o = (b − a) × n`, normalised, where the normal `n` is the unit vector perpendicular to the triangle). We go out through this edge if `d · o > 0`, and reach it after `t = ((a − p) · o) / (d · o)`. The edge with the smallest `t` is the one. If `t ≥ left`, the step ends in this triangle: `p ← p + left · d`. Otherwise we advance by `t`, `left − t` remains, and we cross.
2. **The angle of the fold.** Going flat into the next triangle means turning `d` about the edge by the angle `α` between the two triangles, that is between their normals `n` and `n'`: `α = atan2((n × n') · e, n · n')`, with `e` the unit vector of the edge (`atan2` gives an angle from its sine and cosine, with the right sign). The point does not move, it is on the edge. On a flat part `α = 0` and nothing turns.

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

### When the path lands on a vertex

A path that arrives **exactly** on a vertex crosses no edge, so we no longer know which triangle it goes on in. Unfolding the triangles round the vertex does not settle it: when the total angle `Θ` is not 360°, "straight on" depends on the side we unfold from. The algorithm below needs no unfolding. It uses the **vertex normal** `n`, computed once for the mesh: the sum of the normals of the triangles that meet at the vertex, each weighted by its angle at the vertex, then normalised.

1. **Straight on.** Take the heading `d` of the path on arrival and remove its part along `n`: `d' = d − (d · n) n`, then normalise. This is the direction straight on at the vertex.
2. **Which triangle.** For each edge `e` that leaves the vertex, remove its part along `n` too: `e' = e − (e · n) n`. The exit triangle is the one whose two edges `e'₁`, `e'₂` satisfy `d' = x e'₁ + y e'₂` with `x ≥ 0` and `y ≥ 0`: `d'` lies between them.
3. **Go on.** Flatten `d'` into the plane of that triangle, as at every edge, and walk the length that is left.

To picture it: the vertex normal points out of the vertex like a pole; the plane perpendicular to it is the tangent plane; steps 1 and 2 look at the vertex from above, along the pole, and go straight on in that view.

<figure class="plate">
<svg viewBox="0 0 660 300" font-size="13" role="img" aria-label="A closed solid in 3D with a line arriving at a vertex; the vertex normal and the tangent plane at the vertex are drawn, the direction straight on in that plane, and the line going on in the triangle that this direction points into">
<polygon points="346.0,95.0 269.2,223.5 454.0,218.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 454.0,218.0 269.2,223.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 190.5,182.7 269.2,223.5" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 269.2,223.5 190.5,182.7" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 454.0,218.0 489.5,173.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 489.5,173.8 454.0,218.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 326.7,152.0 190.5,182.7" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 489.5,173.8 326.7,152.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 190.5,182.7 326.7,152.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 326.7,152.0 489.5,173.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="302.7,72.5 287.2,74.7 273.5,77.5 262.1,80.8 253.1,84.5 247.0,88.6 243.9,92.8 243.9,97.2 247.0,101.4 253.1,105.5 262.1,109.2 273.5,112.5 287.2,115.3 302.7,117.5 319.5,118.9 337.0,119.7 354.9,119.7 372.5,118.9 389.3,117.5 404.7,115.3 418.4,112.5 429.9,109.2 438.8,105.5 444.9,101.4 448.0,97.2 448.0,92.8 444.9,88.6 438.8,84.5 429.9,80.8 418.4,77.5 404.7,74.7 389.3,72.5 372.5,71.1 354.9,70.3 337.0,70.3 319.5,71.1" fill="none" stroke="currentColor" stroke-dasharray="4 3" opacity=".7"/>
<line x1="346.0" y1="95.0" x2="346.0" y2="13.7" stroke="currentColor" stroke-width="2"/>
<polygon points="346.0,13.7 341.0,25.7 351.0,25.7" fill="currentColor"/>
<text x="354.0" y="17.7">vertex normal n</text>
<text x="306.7" y="68.5" opacity=".85">tangent plane</text>
<line x1="346.0" y1="95.0" x2="278.1" y2="113.6" stroke="currentColor" stroke-width="2.5"/><polygon points="278.1,113.6 291.0,115.2 288.3,105.6" fill="currentColor"/>
<text x="128.1" y="105.6">straight on in the plane</text>
<polyline points="435.0,167.9 346.0,95.0 274.0,211.2" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="274.0,211.2 284.6,203.6 276.1,198.4" style="fill:var(--a)"/>
<circle cx="435.0" cy="167.9" r="5" style="fill:var(--a)"/><text x="441.0" y="159.9">A</text>
<circle cx="346.0" cy="95.0" r="5" fill="currentColor"/><text x="286.0" y="111.0">vertex</text></svg>
<figcaption>A line arrives at the top vertex of a closed solid (five triangles meet there). To picture the algorithm: the vertex normal <code>n</code>, and the plane perpendicular to it (the tangent plane); <code>d'</code> is the direction straight on in that plane. The path goes on in the highlighted triangle, the one framed by <code>d'</code> once the edges are projected on the plane. Here the exit is at 58.7° from the edge of that triangle, where splitting the total angle (300°) equally on both sides gives 50°: same triangle, 8.7° apart.</figcaption>
</figure>

It is an approximation, because looking along `n` distorts the angles between the edges when the vertex is very pointed or very saddle-shaped. At a flat vertex (`Θ = 360°`) it is the ordinary straight line. Polthier and Schmies (researchers in discrete geometry, named in the code header) give the reference rule, which splits `Θ` equally on both sides.

**What `trace()` does today.** It has no rule of its own for a vertex, but it does use the geometry. At a vertex the walk reaches the two edges of the triangle that meet there at the same instant. The code keeps the first one in the triangle's order of corners, because its test `distance < best` does not choose between two equal distances. The walk crosses into the neighbouring triangle, where it is still at the vertex, and starts again: step by step it unfolds the triangles round the vertex **on one side only**, until its direction falls inside a triangle (it stops after 64 crossings that do not advance). So the side is chosen by the numbering of the mesh, not by the shape. When `Θ ≠ 360°` the other side would give another exit: with `Θ = 300°` in the figure, 200° on one side and 140° on the other, instead of 170°. This is read from the code, not tested. The vertex normal is a proposal to replace it.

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

- The vertex-normal rule is a proposal, not in `trace()`. On the vertex of the figure it picks the same triangle as the equal split of `Θ` but not the same direction (58.7° against 50° from the edge, computed); the two agree exactly only for symmetric directions, such as along an edge or along the bisector of a triangle. What `trace()` does at a vertex is read from its code, not run on a mesh.
- The figure shows **one** vertex, with radii 1 and 1.2. It shows the wedge and the bent path, not a walk over a mesh where many vertices follow one another.
- The Gauss–Bonnet count (720° for a cube) is a classical result of discrete geometry, not a measurement of openclare.
- That each step is a geodesic is read from `trace()`: a straight walk in each triangle, unfolded at each edge. Nothing here measures how near to a true geodesic a walk is on a given sculpt.
