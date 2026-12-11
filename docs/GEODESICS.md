# Geodesics

*[Version française](GEODESICS.fr.md)*

<p class="subtitle">What a geodesic is, how it is found on a mesh by unfolding triangles, how it differs from a shortest path, what curvature does to it, and where openclare uses it. The code is read at commit <code>f684acc</code>.</p>

## The short answer

| The question | The answer |
|---|---|
| What is a geodesic? | The straightest line you can draw **on** a surface without leaving it and without turning left or right. On a plane, a straight line. On a sphere, a great circle. |
| Is it the shortest path? | **Locally** yes: a small piece of it is the shortest way between its ends. Over a long way, no, not always (below). |
| How is it found on a mesh? | By **unfolding**: each triangle crossed is turned about the edge it shares with the last one, until the two lie in one plane. In that plane the geodesic is a straight line. |
| What does curvature change? | Straight lines no longer behave as on paper: on a sphere two geodesics that start parallel meet, on a saddle they part. On a mesh the curvature sits at the **vertices**. |
| Where does openclare use it? | In the **steps** of a rolled Bezier segment ([Curves on the mesh](CURVES_ROLLED.md)). Each step is a geodesic; the curve made of the steps is not. |

## Straight on a surface

Take a pencil and a compass. On a flat sheet, the compass draws a circle, and the shortest way from the centre to the circle is along a radius, a straight line. Draw the same circle on the skin of a ball: it is still a circle, its radius is still the shortest way from the centre, and that radius is a **geodesic**. A walker who goes forward without ever turning the steering wheel follows a geodesic. So does a thread pulled tight over a smooth surface, so long as it is not pulled over a ridge.

The definition that a computer can use is the one in the walker's words: a curve whose **acceleration along the surface is zero**. The curve may still bend in space, because the surface bends; it does not bend *on* the surface. The size of that sideways bend, measured in the surface, is the **geodesic curvature**. A geodesic is a curve where it is zero everywhere. A circle of latitude on a globe is not a geodesic (except the equator): a walker who follows it must keep turning towards the pole.

## Unfolding the triangles

A step is a **length** `L` to walk, in a **direction** `d` lying in the plane of the current triangle. Inside a triangle the walk is a straight line. At an edge it goes on in the next triangle, and nothing is added or lost: the length already walked is subtracted from `L`, and what is left is walked on. The code is [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240). For one triangle with normal `n`, current point `p`, and `left` the length still to walk:

1. **Which edge is hit.** For each edge from `a` to `b`, take its outward unit vector `o = (b − a) × n`, normalised. The walk goes out through it if `d · o > 0`, and it reaches the edge after `t = ((a − p) · o) / (d · o)`. The edge with the smallest `t` is the one hit.
2. **Stop or cross.** If `t ≥ left`, the step ends inside the triangle: `p ← p + left · d`. Otherwise `p ← p + t · d`, `left ← left − t`, and the walk crosses.
3. **Cross the edge.** Let `n'` be the normal of the next triangle and `e` the unit vector of the shared edge. The angle between the two triangles is `α = atan2((n × n') · e, n · n')`. Turn `d` (and the frame carried with it) by `α` about `e`. The position does not move: it is on the edge. Then flatten `d` into the plane of the next triangle, and go back to 1 with the new triangle.

So the step length is never recomputed: the point only moves along `d` by `t`, and at the edge only the **direction** turns, by the angle between the faces. Turning the next triangle by `α` is what lays it in the plane of the first, so `d` keeps the same angle to the edge on both sides: it is straight in the sheet. On a flat part `α = 0` and nothing turns.

<figure class="plate">
<svg viewBox="0 0 580 240" role="img" aria-label="Two triangles hinged along an edge, folded and then unfolded; the walk is bent in the folded view and straight in the unfolded one">
<text x="20" y="26" style="font-weight:700">on the mesh: two triangles at an angle</text>
<polygon points="40,190 190,190 150,110" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<polygon points="190,190 150,110 290,140" style="fill:var(--b)" opacity=".32" stroke="currentColor"/>
<path d="M190,190L150,110" stroke="currentColor" stroke-width="2.5"/>
<polyline points="85,172 172,150 250,140" fill="none" style="stroke:var(--a)" stroke-width="4" stroke-linejoin="round"/>
<circle cx="172" cy="150" r="5" fill="none" style="stroke:var(--a)" stroke-width="2"/>
<text x="46" y="214">triangle 1</text><text x="206" y="214">triangle 2</text><text x="162" y="100">shared edge</text>
<text x="320" y="26" style="font-weight:700">unfolded about the shared edge</text>
<polygon points="330,190 480,190 440,110" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<polygon points="480,190 440,110 560,100" style="fill:var(--b)" opacity=".32" stroke="currentColor"/>
<path d="M480,190L440,110" stroke="currentColor" stroke-width="2.5"/>
<path d="M372,176L555,118" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="459" cy="149" r="5" fill="none" style="stroke:var(--a)" stroke-width="2"/>
<text x="336" y="214">triangle 1</text><text x="494" y="214">triangle 2</text>
</svg>
<figcaption>The same walk, in orange. Left: seen on the mesh it bends where it crosses the edge, because the two triangles are not in one plane. Right: the second triangle turned about the shared edge. The walk is one straight line, and the ring marks the crossing. The line is straight in the sheet, so it is straight on the surface.</figcaption>
</figure>

## Shortest path or straight line

The two ideas are close and are not the same.

- The **shortest path** between two points is the least long of all the curves on the surface that join them. It is a question of *length*.
- A **geodesic** is a curve that goes straight at every point. It is a question of *direction*.

Every shortest path is a geodesic, except where it passes a vertex that it has to wrap round. Not every geodesic is a shortest path. Go round the Earth along the equator: a geodesic all the way, but the way back is shorter once you are past half a turn. Two points of a sphere have two geodesics between them, the short arc and the long arc of the great circle, and only one is the shortest.

On a mesh there is one more case. Around a vertex, the faces unfold into a wedge. If the wedge is **less than a half turn** between the two points, the straight line fits inside it: that is a geodesic, and the shortest path. If it is **more than a half turn**, the straight line would leave the wedge, so there is no straight line on that side: the shortest path bends and goes **through the vertex**. That bent path is the shortest, and it is not a geodesic.

<figure id="geo" class="plate" data-words='{"side":"way","side1":"way 1, one side of the vertex","side2":"way 2, the other side","angle":"wedge","straight":"a geodesic","bent":"no straight line: bends at the vertex","length":"length","geodesics":"geodesics between A and B","longer":"two straight ones, different lengths: the longer is a geodesic and not the shortest","none":"the shortest path goes through the vertex","total":"total angle round the vertex","sphere":"less than a turn: like a vertex of a sphere","saddle":"more than a turn: like a saddle","flat":"one turn: flat"}'>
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
<figcaption>A vertex of a mesh with two points A and B on either side, cut open along a seam and laid flat. The angles of all the faces round the vertex add up to the total of the first slider; the second slider says how much of it lies between A and B on the first way, and the rest lies on the second. Each way is a wedge of the plane. While a wedge is less than 180° the straight line from A to B (orange) stays inside it and is a geodesic. Past 180° the straight line (dotted) leaves the sheet, and the path (orange) bends at the vertex. Set the total to 300° (a vertex of a sphere) and move the second slider: for part of the range both ways are straight, and the shorter of the two is the shortest path. The wedge is drawn wrapped once past a full turn.</figcaption>
</figure>

## Curvature: the sphere and the saddle

On a plane the angles of a triangle add up to 180° and two parallel straight lines never meet. A curved surface breaks both rules, and a geodesic is what shows it.

| Surface | Angles of a geodesic triangle | Two geodesics that start parallel | Angles round a vertex of a mesh |
|---|---|---|---|
| Plane, cylinder, cone away from its tip | exactly 180° | stay apart by the same distance | exactly 360° |
| **Sphere** (positive curvature) | **more** than 180° | **meet** (two meridians meet at the pole) | **less** than 360° |
| **Saddle** (negative curvature) | **less** than 180° | **part** | **more** than 360° |

On a mesh all the curvature of a patch is concentrated at its vertices, as the **angle deficit** of each: 360° minus the sum of the angles of the faces round it. A cube has eight corners, each with three right angles, so a deficit of 90° at each corner, and eight times 90° is 720°, the total curvature of a sphere (Gauss and Bonnet). Inside a face and across an edge there is no curvature at all: that is why unfolding is exact there. The two sliders of the figure make a vertex with a deficit (total below 360°) or a surplus (above 360°) and show what happens to the two ways round it.

This is also why a pair of points can have several geodesics between them, and why a walk that passes **exactly** through a vertex is ambiguous: with more or less than 360° round it, "straight on" has no single meaning. Polthier and Schmies's rule is to split the total angle equally on each side. [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240) has no special case for it: read from the code, a walk that reaches a vertex leaves by whichever edge it meets first. The jump this makes is among the things the rolling then corrects ([Curves on the mesh](CURVES_ROLLED.md), shooting and what is left).

## Where openclare uses it

A Bezier segment drawn between two points of a mesh is not a geodesic. A cubic bends: it has a handle at each end, and the handles are there to make it bend. Its geodesic curvature is not zero. Only the segment between two points *without* handles, a straight line on the sheet, would be a geodesic.

What openclare does instead ([Curves on the mesh](CURVES_ROLLED.md)):

1. The cubic is drawn in the plane of the first triangle, on a sheet.
2. The cubic is cut into short steps, each nearly straight.
3. Each step is **walked on the mesh as a geodesic**, from where the last one ended, by `trace()`: unfolding each edge crossed as above, and carrying a frame along so that the next step knows which way is "left".

So the **steps** are geodesics and the **curve** is the sheet's Bezier rolled over the mesh. The more steps, the closer the two. On a part of the mesh that unfolds flat (two faces of a cube) the result is exactly the Bezier of the unfolded sheet, because rolling over a flat region does not change lengths or angles. On a curved part it is the nearest thing to it, since a sphere cannot be laid flat without tearing: this is why the walk has to be corrected by shooting (step 4 of the rolling) and why a vertex with an angle deficit leaves a small rest.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="A bent curve cut into short straight steps; each step is straight, the curve is not">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">a curve drawn on the sheet, cut into steps; each step, walked on the mesh, is a geodesic</text>
</svg>
<figcaption>The Bezier segment is not a geodesic, its steps are. The grey curve is the Bezier of the sheet, the orange line the steps. Each straight piece is laid on the mesh by unfolding the triangles it crosses.</figcaption>
</figure>

A control point dragged by the user goes by short steps, each in the plane of the surface where it is ([Editing](CURVES_ROLLED.md)): the same idea at the scale of one gesture.

## Not checked here

- The text on the straightest geodesics of Polthier and Schmies is the principle named in the code header; the equal split of the total angle at a vertex is the published rule, not something read in `trace()` (which has no such case).
- The figure shows a **single** vertex, with equal radii of 1 and 1.2. It shows the principle of the wedge and of the bent path, not the walk of a mesh, where triangles of different angles follow one another.
- The statements on the sphere and the saddle (the sum of the angles of a triangle, parallels that meet or part, Gauss and Bonnet) are the classical ones of differential geometry, not measurements of openclare.
- That each step is a geodesic is read from `trace()`: a straight walk in each triangle, unfolded at each edge. Nothing here measures how near to a true geodesic a walk is on a given sculpt.
