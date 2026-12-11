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
| What needs a rule? | A path that lands exactly on a **vertex**: several triangles meet there, and we must say which one it goes on in (below). |
| Where does openclare use it? | In the **steps** of a rolled Bezier segment ([Curves on the mesh](CURVES_ROLLED.md)). Each step is a geodesic; the curve made of the steps is not. |

## From 3D polygons to the plane

A triangle of the mesh is a piece of plane, placed somewhere in space. In its plane, the geometry is the simplest there is: ordinary Euclidean geometry, with its lengths, angles and straight lines. The idea is to **lay end to end the triangles that the path crosses**, turning each about the edge it shares with the last until all lie in one plane. The path is a straight line there, and a **geodesic** is exactly a path that becomes a straight line once the triangles are unfolded this way.

This is not a UV unwrap. The reflex "a 3D surface cannot be flattened without distortion" is true of a UV map, which flattens a whole object at once. Here only the strip crossed is unfolded, and each turn is a rotation: no length and no angle changes, the chart is exact. What stops a whole mesh from lying flat is its vertices (next chapter). The chart is not kept: it is recomputed as the path goes on.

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

## Crossing a vertex

A path that arrives **exactly** on a vertex crosses no edge. Several faces meet there, and nothing says in advance which one the path leaves into, or in which direction. This chapter gives the rule we settled on, with the numbers of one worked case.

### What there is around a vertex

Go round the vertex over the faces that meet there, in order. Each face has a corner at the vertex, with an angle `θᵢ = acos(uᵢ · uᵢ₊₁)`, where `uᵢ` and `uᵢ₊₁` are the unit vectors of its two edges leaving the vertex. Their sum is the **total angle** `Θ = Σ θᵢ`.

- On a flat part, `Θ = 360°`.
- At the corner of a cube, three right angles: `Θ = 270°`.
- At a saddle, `Θ > 360°`.

Nothing else is needed. The faces are not drawn flat: only these angles are used.

### "Straight on" at a vertex

On a flat part, going straight means that the angle on the left of the path equals the angle on the right: 180° each. At a vertex we keep exactly that sentence: **the angle on the left equals the angle on the right**, and since the two add up to `Θ`, each is `Θ / 2`. This is the *straightest path* of Polthier and Schmies (researchers in discrete geometry, cited in the header of the code). On a flat vertex it gives the ordinary straight line.

### The calculation, step by step

1. **Where the path arrives.** It arrives in face `a`, and the ray going back to where it came from makes the angle `φ` with the edge `uₐ`. Its position round the vertex is `α_in = θ₀ + … + θₐ₋₁ + φ`.
2. **Where it leaves.** `α_out = α_in + Θ / 2`, modulo `Θ`. The exit face `m` is the one with `θ₀ + … + θₘ₋₁ ≤ α_out < θ₀ + … + θₘ`, and `ψ = α_out − (θ₀ + … + θₘ₋₁)` is the angle inside it.
3. **The direction.** In face `m`, turn the edge `uₘ` by `ψ` towards the next edge, inside the plane of the face: `d_out = cos ψ · uₘ + sin ψ · wₘ`, where `wₘ` is the unit vector of that plane perpendicular to `uₘ`, pointing into the face. The path goes on along `d_out` for the length it has left.

**Worked case.** Five faces of 60° meet at the top vertex of a closed solid, so `Θ = 300°`. The path arrives in face 0 at `φ = 20°`: `α_in = 20°`. It leaves at `α_out = 20° + 150° = 170°`. Face 2 covers 120° to 180°, so the exit is in face 2, at `ψ = 170° − 120° = 50°` from its edge.

<figure class="plate">
<svg viewBox="0 0 660 300" font-size="13" role="img" aria-label="A closed solid in 3D with a line arriving at a vertex and leaving into another triangle, and a ruler of the angles round the vertex: five faces of 60° add up to 300°, the line arrives at 20° and leaves at 20° plus half the total, 170°, which falls in the third face">
<text x="20" y="22" style="font-weight:700">on the mesh, in 3D</text><text x="350" y="22" style="font-weight:700">the angles round the vertex</text>
<polygon points="176.2,65.4 96.6,222.4 288.2,211.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 288.2,211.4 96.6,222.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 15.0,140.3 96.6,222.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 288.2,211.4 325.0,122.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 96.6,222.4 15.0,140.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 325.0,122.4 288.2,211.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 156.2,78.5 15.0,140.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 325.0,122.4 156.2,78.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 15.0,140.3 156.2,78.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 156.2,78.5 325.0,122.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polyline points="268.5,108.1 176.2,65.4 83.7,203.9" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="83.7,203.9 94.5,196.7 86.2,191.2" style="fill:var(--a)"/>
<circle cx="268.5" cy="108.1" r="5" style="fill:var(--a)"/><text x="274.5" y="100.1">A</text>
<circle cx="176.2" cy="65.4" r="5" fill="currentColor"/><text x="186.2" y="57.4">vertex</text>
<rect x="360.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="383.0" y="172">0</text>
<rect x="414.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="437.0" y="172">1</text>
<rect x="468.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<text x="491.0" y="172">2</text>
<rect x="522.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="545.0" y="172">3</text>
<rect x="576.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="599.0" y="172">4</text>
<text x="360" y="206">0°</text><text x="604" y="206">300°</text>
<polygon points="486.0,186 481.0,196 491.0,196" fill="currentColor" opacity=".55"/>
<polygon points="540.0,186 535.0,196 545.0,196" fill="currentColor" opacity=".55"/>
<text x="462.0" y="212" opacity=".85">140° / 200°: one side only</text>
<text x="360" y="232" opacity=".85">angles of faces 0 to 4, end to end</text>
<circle cx="378.0" cy="150" r="5" style="fill:var(--a)"/><text x="372.0" y="138">arrival 20°</text>
<path d="M378.0,116Q445.5,76 513.0,116" fill="none" stroke="currentColor" stroke-width="2"/><polygon points="513.0,116.0 504.9,105.9 500.1,114.6" fill="currentColor"/>
<text x="419.5" y="84">+ Θ/2 = 150°</text>
<circle cx="513.0" cy="150" r="5" style="fill:var(--a)"/><text x="493.0" y="138" style="font-weight:700;fill:var(--a)">exit 170°</text>
<text x="360" y="252" style="fill:var(--a);font-weight:700">exit: 50° into face 2</text></svg>
<figcaption>Five faces of 60° meet at the top vertex of a closed solid (Θ = 300°). The path arrives in face 0 at 20°, so α_in = 20°. It leaves at α_out = 20° + 150° = 170°, which falls in face 2 (it covers 120° to 180°), at ψ = 50° from the edge of that face. The right-hand bar is a ruler of the angles, not a drawing of the surface. The two grey marks under the ruler, at 140° and 200°, are where the code would leave today, on one side only (see the last section).</figcaption>
</figure>

The two sides give the same answer: going round the other way, `α_in − Θ / 2 = 20° − 150° = −130°`, which is `170°` modulo `300°`. So there is no left or right to choose, and nothing depends on how the mesh is numbered.

### Why not the normal of the vertex

An idea that comes at once: take the normal `n` of the vertex (the mean of the normals of its faces), flatten the direction onto the plane perpendicular to `n`, and leave by the face that this flat direction points into. It is a good mental picture, the tangent plane. As a calculation it is not exact. On the solid of the figure it exits in face 2 as well, but at 58.7° from its edge instead of 50°, 8.7° off. It agrees exactly only for symmetric directions, along an edge or along the bisector of a face. The equal split uses the angles themselves, so it has no such error.

### What `trace()` does today

`trace()` has no rule of its own for a vertex, but it does use the geometry. At a vertex the path reaches the two edges of the triangle at the same instant. The code keeps the first one in the order of the corners of the triangle, because its test `distance < best` does not separate two equal distances. The path passes into the neighbouring triangle, where it is still at the vertex, and starts again: step by step it unfolds the triangles round the vertex **on one side only**, until its direction falls inside a triangle (it stops after 64 crossings that do not advance). The side is therefore chosen by the numbering of the mesh, not by the shape. When `Θ ≠ 360°` the other side would give another exit: with `Θ = 300°` in the figure, 200° on one side and 140° on the other, instead of 170°. This is read from the code, not tested. The rule above is what it should do.

## Geodesic and shortest path

Close ideas, not the same. The **shortest path** between two points is a question of length. A **geodesic** is a question of direction: straight at every point of the sheet. A short enough piece of a geodesic is always a shortest path. Over a long way it is not always: on a cube, from a point of one face to a point of the opposite face, there are several straight paths, and only the shortest of them is the shortest path.

## Where openclare uses it

A Bezier segment between two points of the mesh is not a geodesic: a cubic bends, its handles are there to make it bend. Only a segment without handles, straight in the chart, would be one.

What openclare does ([Curves on the mesh](CURVES_ROLLED.md)):

1. The cubic is drawn in the plane of the first triangle, on a sheet.
2. The cubic is cut into short steps, each nearly straight.
3. Each step is **walked on the mesh** by `trace()` as above, from where the last one ended, with a frame carried along so that the next step knows which way is "left".

The **steps** are geodesics and the **curve** is the Bezier of the sheet rolled over the mesh. The more steps, the closer the two. On a part that unfolds flat (two faces of a cube, `Θ = 360°` at every vertex inside) the result is exactly the Bezier of the unfolded sheet. Near a vertex whose angles do not add up to 360° the sheet cannot be exact, which is why the walk is corrected by shooting and leaves a small rest ([Curves on the mesh](CURVES_ROLLED.md)). Not everything in the add-on is geodesic. The geodesic walk is in the Rust engine only (`trace()`), which the Python add-on calls through the C interface. When the user drags a control point, the Python code (`walk()` in [bezier.py](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/bezier.py#L216-L226)) goes by short steps in the plane of the surface where the point is, and puts the point back on the surface after each step. That is a projection, not a geodesic.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="A bent curve cut into short straight steps; each step is straight, the curve is not">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">a curve drawn on the sheet, cut into steps; each step, walked on the mesh, is a geodesic</text>
</svg>
<figcaption>The Bezier segment is not a geodesic, its steps are. The grey curve is the Bezier of the sheet, the orange line the steps. Each straight piece is laid on the mesh by unfolding the triangles it crosses.</figcaption>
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

What happens when a path lands exactly on a vertex is left to the last chapter, the hardest one.

## Not checked here

- The equal-split rule is the published one (Polthier and Schmies) and is not in `trace()`. The numbers of the figure (170°, 50°) are worked out by hand from the face angles of the solid (60° each), and no code applies the rule yet. That one can walk round a vertex with the neighbour table of the mesh is not checked. What `trace()` does at a vertex is read from its code, not run on a mesh.
- That each step is a geodesic is read from `trace()`: a straight walk in each triangle, unfolded at each edge. Nothing here measures how near to a true geodesic a walk is on a given sculpt.
