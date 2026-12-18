# Anchoring a point on a face

*[Version française](CURVES_IN_MESH.fr.md)*

<p class="subtitle">How openclare anchors a point of a curve on a face. Read from the code at commit <code>c552d2f</code>.</p>

## What a point stores

A point keeps the **three vertices of one triangle** and **two of its three weights**.

| Property | Type | Meaning |
|---|---|---|
| `co` | 3 floats | Position in object space |
| `anchor_vertices` | 3 ints | Vertex indices a, b, c of a triangle |
| `anchor_weights` | 2 floats | u (weight of b), v (weight of c); a gets 1 − u − v |
| `anchor_face` | int | The face's hidden number `.openclare_face`, used only to know whether the face was deleted. 0 if unknown |

Control points add `left_frame` and `right_frame` for their handles. The curve stores `anchored`, a key of the topology. Source: [curves.py, lines 79–107](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/loops.py#L79-L107).

## The three weights

There is **one weight per vertex**. The point is the weighted average of the three corners, and the weights add up to 1:

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mi>P</mi><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mi>A</mi><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mi>B</mi><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mi>C</mi></mtd></mtr><mtr><mtd><mn>1</mn><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub></mtd></mtr></mtable></math></div><pre class="notation-code">P = wA·A + wB·B + wC·C
1 = wA + wB + wC</pre></div>

To find them, join P to the three corners. This cuts the triangle into three small triangles. The weight of a vertex is the area of the small triangle facing it (the one that does not touch it), divided by the total area. Below, each vertex and its small triangle have the same colour.

<figure id="demo" class="plate" data-words='{"areas": "areas facing A, B, C:", "total": "total", "stored": "stored", "with": "with"}'>
<svg id="bary" viewBox="0 -30 520 450" role="img" aria-label="Interactive triangle: drag the corners A, B, C or the point P, or move the three weight sliders; the weights and the three areas update">
<defs><marker id="arB" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--b)"/></marker><marker id="arC" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--c)"/></marker></defs>
<polygon id="tA" opacity=".28" style="fill:var(--a)"/><polygon id="tB" opacity=".28" style="fill:var(--b)"/><polygon id="tC" opacity=".28" style="fill:var(--c)"/>
<polygon id="tri" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path id="spokes" stroke="currentColor" fill="none"/>
<g id="vec" style="display:none">
<marker id="arF" viewBox="0 0 10 10" refX="16" refY="5" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker><path id="fAB" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/><path id="fAC" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/>
<path id="dAQ" style="stroke:var(--b)" stroke-width="3.5" fill="none" marker-end="url(#arB)"/>
<path id="dQP" style="stroke:var(--c)" stroke-width="3.5" fill="none" marker-end="url(#arC)"/>
<text id="mB" text-anchor="middle" style="fill:var(--b)"></text><text id="mC" text-anchor="middle" style="fill:var(--c)"></text>
</g>
<text id="aA" text-anchor="middle"></text><text id="aB" text-anchor="middle"></text><text id="aC" text-anchor="middle"></text>
<g id="vA" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="vB" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--b)"/></g>
<g id="vC" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--c)"/></g>
<g id="pp" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="6" fill="currentColor"/></g>
<text id="lA" text-anchor="middle"></text><text id="lB" text-anchor="middle"></text><text id="lC" text-anchor="middle"></text>
<text id="wA" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--a)"></text>
<text id="wB" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--b)"></text>
<text id="wC" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--c)"></text>
</svg>
<div style="display:grid;grid-template-columns:auto 1fr 3.5em;gap:4px 10px;align-items:center;margin-top:10px">
<label for="sA" style="color:var(--a)"><b>wA</b></label><input id="sA" type="range" min="0" max="1" step="0.01"><span id="nA"></span>
<label for="sB" style="color:var(--b)"><b>wB</b></label><input id="sB" type="range" min="0" max="1" step="0.01"><span id="nB"></span>
<label for="sC" style="color:var(--c)"><b>wC</b></label><input id="sC" type="range" min="0" max="1" step="0.01"><span id="nC"></span>
</div>
<div style="margin-top:10px"><button id="mVec" type="button" aria-pressed="true" style="font-weight:700">Vectors</button> <button id="mAreas" type="button" aria-pressed="false">Areas</button></div>
<div class="notation" data-view="math" style="margin:10px 0 0"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math" id="calcMath"></div><pre class="notation-code" id="calc"></pre></div>
<button id="reset" type="button" style="margin-top:8px">Reset</button>
<figcaption>Two views of the same point: Areas (a weight is an area share) and Vectors (P = A + wB·AB + wC·AC: from A, go wB of the way along AB, then wC of the way along AC). Drag the corners, drag P, or move a slider (the other two weights follow, the sum stays 1). Move a corner: the weights stay and P follows. Move P: the weights change. The weights sit on the vertices; the numbers inside the triangle are areas, only a way to compute them. No weight belongs to an edge.</figcaption>
</figure>

openclare stores only two of them, u = wB and v = wC. The third is not needed: wA = 1 − u − v = 1 − .50 − .25 = .25. The code gets u and v with dot products rather than areas; for a point of the triangle the result is the same.

## Anchoring a point

1. A BVH tree gives the nearest place of the surface, and its **face**.
2. openclare lists that face's triangles from Blender's `loop_triangles`, grouped by `polygon_index`.
3. For each triangle it computes (u, v), with the point projected on the triangle's plane, and keeps the one with the largest `min(1−u−v, u, v)`: the triangle the point is most inside.
4. The point is moved onto that place: `co = a·(1−u−v) + b·u + c·v`. The weights are not clamped.

**No corner is chosen.** a, b, c are the vertices of the winning triangle in the order Blender gives them. Source: [places()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L174-L213), [barycentrics() and located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298), [cut_surface()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/draw.py#L171-L187).

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="A convex quad is split along vertices 0 and 2; a quad concave at vertex 3 is split along vertices 1 and 3">
<polygon points="40,220 200,220 200,60" style="fill:var(--b)" opacity=".2"/>
<polygon points="40,220 200,220 200,60 40,60" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M40,220L200,60" stroke="currentColor"/>
<circle cx="160" cy="180" r="5" style="fill:var(--a)"/>
<text x="168" y="178">P</text><text x="24" y="238">0</text><text x="204" y="238">1</text><text x="204" y="52">2</text><text x="24" y="52">3</text>
<text x="40" y="256">convex: diagonal 0–2</text>
<polygon points="300,220 460,220 460,60 420,180" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M460,220L420,180" stroke="currentColor"/>
<path d="M300,220L460,60" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<text x="284" y="238">0</text><text x="464" y="238">1</text><text x="464" y="52">2</text><text x="398" y="176">3</text>
<text x="310" y="256">concave at 3: diagonal 1–3</text>
</svg>
<figcaption>Blender's split of a quad, checked in Blender 5.3.1. On the left, with vertex 0 at (0,0) and vertex 2 at (4,4), P = (3,1) gives u = .50, v = .25 in triangle (0,1,2). In triangle (0,2,3) it gives v = −.50, so (0,1,2) wins. N-gons go through the same steps with more triangles.</figcaption>
</figure>

## The other way: from a click to the weights

Drawing starts from a position, not from weights. The position is **projected onto the surface**, then written in the weights of the triangle it lands in. Dragging P in the figure above is this second step.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Side view: a point X above the plane of a triangle is dropped perpendicularly onto the plane at P, which is then written in weights">
<path d="M60,200L460,120" style="stroke:var(--b)" stroke-width="3"/>
<text x="150" y="238" style="fill:var(--b)">the plane of triangle ABC, seen edge-on</text>
<path d="M260,50L281.1,155.8" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M269.3,158.2L267.1,146.4L278.8,144.2" fill="none" stroke="currentColor" opacity=".6"/>
<circle cx="260" cy="50" r="6" style="fill:var(--c)"/><circle cx="281.1" cy="155.8" r="6" style="fill:var(--a)"/>
<text x="274" y="46">X: the click</text>
<text x="296" y="182" style="fill:var(--a)">P: nearest place</text>
<text x="52" y="222">A</text><text x="460" y="108">B</text>
</svg>
<figcaption>X is dropped perpendicularly onto the plane. Only P, on the surface, is written in weights.</figcaption>
</figure>

1. A BVH tree gives the nearest place P of the surface to X, and its face. The triangles of that face are then tried one by one.
2. In one triangle, write d = P − A, e1 = AB, e2 = AC. Solving d = wB·e1 + wC·e2 in the least-squares sense (the projection on the plane comes with it) gives:

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd><mtd><msub><mi>e</mi><mn>2</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>w</mi><mi>B</mi></msub></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>C</mi></msub></mtd></mtr></mtable><mo>]</mo></mrow><mo>=</mo><mrow><mo>[</mo><mtable><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd></mtr><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mspace width="2em"/><msub><mi>w</mi><mi>A</mi></msub><mo>=</mo><mn>1</mn><mo>−</mo><msub><mi>w</mi><mi>B</mi></msub><mo>−</mo><msub><mi>w</mi><mi>C</mi></msub></math></div><pre class="notation-code">[ e1·e1  e1·e2 ] [wB]   [ d·e1 ]
[ e1·e2  e2·e2 ] [wC] = [ d·e2 ]       wA = 1 − wB − wC</pre></div>

The triangle where the smallest of wA, wB, wC is largest is kept. For a flat triangle (determinant 0) both weights are 0. The position is then recomputed from the weights, so the stored point lies exactly on its triangle. Source: [barycentrics()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L291).

## Following a deformation

While the faces stay the same (sculpt without Dyntopo, Grab, shape key, armature), nothing is searched: the new position is read from the stored vertices and weights.

<figure class="plate">
<svg viewBox="0 0 600 250" role="img" aria-label="The triangle deforms; the point keeps the same weights and its handle turns with the triangle">
<polygon points="40,200 240,200 170,60" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<polygon points="330,170 560,215 420,40" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<path d="M86.5,193L258.5,137" style="stroke:var(--c)" stroke-width="2"/>
<path d="M380.5,172.5L554.5,147.5" style="stroke:var(--c)" stroke-width="2"/>
<circle cx="172.5" cy="165" r="5" style="fill:var(--a)"/><circle cx="467.5" cy="160" r="5" style="fill:var(--a)"/>
<circle cx="258.5" cy="137" r="3.5" style="fill:var(--c)"/><circle cx="86.5" cy="193" r="3.5" style="fill:var(--c)"/>
<circle cx="554.5" cy="147.5" r="3.5" style="fill:var(--c)"/><circle cx="380.5" cy="172.5" r="3.5" style="fill:var(--c)"/>
<path d="M265,95H315" stroke="currentColor"/><polygon points="322,95 312,90 312,100" fill="currentColor"/>
<text x="26" y="216">a</text><text x="242" y="216">b</text><text x="166" y="50">c</text>
<text x="314" y="168">a</text><text x="564" y="230">b</text><text x="416" y="30">c</text>
<text x="60" y="240">same u, v</text><text x="360" y="240">same u, v; handle turned</text>
</svg>
<figcaption>Point (orange) and handles (violet). A handle is stored as three coefficients on the axes b−a, c−a and n/√|n|, where n = (b−a)×(c−a).</figcaption>
</figure>

Source: [frame()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L161-L171), [follow()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L646-L678).

Storing vertices rather than a triangle index means a change of diagonal does not move the anchor to another triangle.

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="After a deformation Blender splits the quad along 1-3, but the anchor still uses the triangle 0 1 2">
<polygon points="100,200 330,230 420,70" style="fill:var(--b)" opacity=".22"/>
<polygon points="100,200 330,230 420,70 250,150" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M330,230L250,150" stroke="currentColor"/>
<path d="M100,200L420,70" stroke="currentColor" stroke-dasharray="4 4"/>
<circle cx="295" cy="182.5" r="5" style="fill:var(--a)"/>
<text x="82" y="214">0</text><text x="334" y="248">1</text><text x="426" y="66">2</text><text x="240" y="140">3</text><text x="304" y="186">P</text>
</svg>
<figcaption>Blender now splits the quad along 1–3 (solid). P stays defined on vertices 0, 1, 2 (shaded). On a non-planar quad it can then sit slightly off the displayed surface. This is read from the code, not measured.</figcaption>
</figure>

## When the topology changes

The key is `vertices:faces:corners:crc(corner vertices):crc(face sizes)`. A different key means the stored vertex indices cannot be trusted, and the curve is anchored again from its positions. This happens at the end of an action in Edit Mode, or back in Object Mode after Sculpt Mode.

Each face carries a hidden integer, `.openclare_face`, which Blender copies to the faces cut from it. It tells a cut face from a deleted one. Below, one *step* is 1% of the object's bounding box diagonal.

| Case | Result for the point |
|---|---|
| Its face number still exists (Subdivide, Knife), or the surface is within 0.25 step | Kept |
| Number gone, and no surface facing the same way within 10 steps | Goes |
| Number gone, and the nearest such place is on the rim of a hole | Goes |
| Number gone, a face facing the same way lies under it (Dissolve) | Kept |
| No face numbers (older file, remeshed source): further than 2 steps and nearest place on a rim | Goes |

Where points go, the curve is cut and each piece ends on the rim. A piece with fewer than two points is removed. Kept points are laid on the nearest place, then anchored again as above.

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="Faces are deleted under a curve; the curve is cut and each piece ends on the rim of the hole">
<path d="M20,40H250V160H20ZM20,80H250M20,120H250M77,40V160M135,40V160M192,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<path d="M30,140C90,40 170,40 240,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<path d="M310,40H540V160H310ZM310,80H540M310,120H540M367,40V160M482,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<rect x="367" y="40" width="115" height="80" style="fill:var(--card)" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M320,140C334,117 350,97 367,84M482,89C498,99 514,113 530,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="367" cy="84" r="4.5" style="fill:var(--a)"/><circle cx="482" cy="89" r="4.5" style="fill:var(--a)"/>
<path d="M262,100H292" stroke="currentColor"/><polygon points="300,100 290,95 290,105" fill="currentColor"/>
<text x="20" y="188">one curve</text><text x="310" y="188">faces deleted: two curves</text>
</svg>
<figcaption>Deleting the faces takes the part of the curve drawn on them.</figcaption>
</figure>

Source: [topology_key()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L87-L99), [number_faces()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L250-L272), [reanchor()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L388-L573), [PR 469](https://github.com/marcgardent/openclare/pull/469).
