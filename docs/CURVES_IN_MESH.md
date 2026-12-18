# Anchoring a point on a face

*[Version française](CURVES_IN_MESH.fr.md)*

<p class="subtitle">How openclare anchors a point of a curve on a face. Read from the code at commit <code>c552d2f</code>.</p>

## The short answer

| The question | The answer |
|---|---|
| What does an anchored point keep? | The **three vertices** of a triangle and **two weights**, u and v. The third weight is 1 − u − v. |
| How does a 3D point become an anchored point? | The point is projected onto the surface, which gives the face it touches. In that face, the triangle that contains it is taken, then its weights in that triangle are computed. |
| And the other way? | Nothing is searched: P = wA·A + wB·B + wC·C, with the current positions of the three vertices. |
| Why vertices rather than a triangle index? | So that a change of diagonal in a quad does not move the anchor. |

## What a point stores

A point keeps the **three vertices of one triangle** and **two of its three weights**.

| Property | Type | Meaning |
|---|---|---|
| `co` | 3 floats | Position in object space |
| `anchor_vertices` | 3 ints | Vertex indices a, b, c of a triangle |
| `anchor_weights` | 2 floats | u (weight of b), v (weight of c); a gets 1 − u − v |
| `anchor_face` | int | The face's hidden number `.openclare_face`, used only to know whether the face was deleted. 0 if unknown |

Control points add `left_frame` and `right_frame` for their handles. The curve stores `anchored`, a key of the topology. Source: [curves.py, lines 79–107](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/loops.py#L79-L107).

## Barycentric coordinates

We take three vertices A, B and C, taken in the order of Blender's vertex array, and give each a weight: wA, wB and wC. The point G is the centre of gravity of the three vertices so weighted. At school it is defined this way: the vectors from G to the vertices, each multiplied by its weight, add up to zero. This is line 1 below. Line 2 goes through A: going from G to B is going from G to A, then from A to B, and the same for C. Line 3 gathers the three terms in GA. Line 4 moves them to the other side, where GA becomes AG. Line 5 divides by the sum of the weights.

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><msub><mi>w</mi><mi>A</mi></msub><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>GB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>GC</mi></mrow><mo>→</mo></mover><mo>=</mo><mn>0</mn></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>A</mi></msub><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>(</mo><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mo>(</mo><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>=</mo><mn>0</mn></mtd></mtr><mtr><mtd><mo>(</mo><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mo>)</mo><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>=</mo><mn>0</mn></mtd></mtr><mtr><mtd><mo>(</mo><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mo>)</mo><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mtd></mtr><mtr><mtd><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><mstyle displaystyle="true"><mfrac><mrow><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mrow><mrow><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub></mrow></mfrac></mstyle></mtd></mtr></mtable></math></div><pre class="notation-code">wA*GA + wB*GB + wC*GC = 0
wA*GA + wB*(GA + AB) + wC*(GA + AC) = 0
(wA + wB + wC)*GA + wB*AB + wC*AC = 0
(wA + wB + wC)*AG = wB*AB + wC*AC
AG = (wB*AB + wC*AC) / (wA + wB + wC)</pre></div>

openclare picks weights that add up to 1: they are then the **barycentric coordinates** of G. The division by 1 goes away:

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mo>=</mo><mn>1</mn></mtd></mtr><mtr><mtd><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><mstyle displaystyle="true"><mfrac><mrow><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mrow><mn>1</mn></mfrac></mstyle><mo>=</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mtd></mtr></mtable></math></div><pre class="notation-code">wA + wB + wC = 1
AG = (wB*AB + wC*AC) / 1 = wB*AB + wC*AC</pre></div>

In other words, from A, go wB of the way along the edge AB, then wC of the way along the edge AC. This is what the code computes, and what the figure shows.

<figure id="demo" class="plate" data-words='{"stored": "stored", "with": "with", "same": "the same point from the three weights"}'>
<svg id="bary" viewBox="0 -30 520 450" role="img" aria-label="Interactive triangle: drag the corners A, B, C or the point G, or move the three weight sliders; the weights update">
<defs><marker id="arB" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--b)"/></marker><marker id="arC" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--c)"/></marker></defs>
<polygon id="tri" fill="none" stroke="currentColor" stroke-width="1.6"/>
<g id="vec">
<marker id="arF" viewBox="0 0 10 10" refX="16" refY="5" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker><path id="fAB" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/><path id="fAC" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/>
<path id="dAQ" style="stroke:var(--b)" stroke-width="3.5" fill="none" marker-end="url(#arB)"/>
<path id="dAG" stroke="currentColor" stroke-width="1.6" stroke-dasharray="6 5" fill="none"/>
<path id="dQP" style="stroke:var(--c)" stroke-width="3.5" fill="none" marker-end="url(#arC)"/>
<text id="mB" text-anchor="middle" style="fill:var(--b)"></text><text id="mC" text-anchor="middle" style="fill:var(--c)"></text><path id="hB" fill="none" stroke-width="1.3" style="stroke:var(--b)"/><path id="hC" fill="none" stroke-width="1.3" style="stroke:var(--c)"/>
</g>
<g id="vA" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="vB" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--b)"/></g>
<g id="vC" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--c)"/></g>
<text id="lG" style="font-weight:700">G</text>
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
<div class="notation" data-view="math" style="margin:10px 0 0"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math" id="calcMath"></div><pre class="notation-code" id="calc"></pre></div>
<button id="reset" type="button" style="margin-top:8px">Reset</button>
<figcaption>From A, go wB of the way along AB, then wC of the way along AC. Drag the corners, drag G, or move a slider: the other two weights follow and the sum stays 1. Move a corner: the weights stay and G follows. Move G: the weights change. The weights sit on the vertices, none belongs to an edge.</figcaption>
</figure>

openclare stores only two of them, u = wB and v = wC. The third is not needed: wA = 1 − u − v = 1 − .50 − .25 = .25. The code gets u and v with dot products, shown below.

## From a 3D point to an anchored point

We start from a point X in space. The task is to find the triangle and the two weights that carry it.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Side view: a point X above the plane of a triangle is dropped perpendicularly onto the plane at P, which is then written in weights">
<path d="M60,200L460,120" style="stroke:var(--b)" stroke-width="3"/>
<text x="150" y="238" style="fill:var(--b)">the plane of triangle ABC, seen edge-on</text>
<path d="M260,50L281.1,155.8" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M269.3,158.2L267.1,146.4L278.8,144.2" fill="none" stroke="currentColor" opacity=".6"/>
<circle cx="260" cy="50" r="6" style="fill:var(--c)"/><circle cx="281.1" cy="155.8" r="6" style="fill:var(--a)"/>
<text x="274" y="46">X: the 3D point</text>
<text x="296" y="182" style="fill:var(--a)">P: nearest place</text>
<text x="52" y="222">A</text><text x="460" y="108">B</text>
</svg>
<figcaption>X is dropped perpendicularly onto the plane.</figcaption>
</figure>

1. A BVH tree gives the nearest place P of the surface to X, and its **face**.
2. openclare lists that face's triangles from Blender's `loop_triangles`, grouped by `polygon_index`.
3. In each triangle, write d = P − A, e1 = AB, e2 = AC. Solving d = wB·e1 + wC·e2 in the least-squares sense (the projection on the plane comes with it) gives:

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd><mtd><msub><mi>e</mi><mn>2</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>w</mi><mi>B</mi></msub></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>C</mi></msub></mtd></mtr></mtable><mo>]</mo></mrow><mo>=</mo><mrow><mo>[</mo><mtable><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd></mtr><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mspace width="2em"/><msub><mi>w</mi><mi>A</mi></msub><mo>=</mo><mn>1</mn><mo>−</mo><msub><mi>w</mi><mi>B</mi></msub><mo>−</mo><msub><mi>w</mi><mi>C</mi></msub></math></div><pre class="notation-code">[ dot(e1, e1)  dot(e1, e2) ] [wB]   [ dot(d, e1) ]
[ dot(e1, e2)  dot(e2, e2) ] [wC] = [ dot(d, e2) ]
wA = 1 - wB - wC</pre></div>

4. The triangle where the smallest of wA, wB, wC is largest is kept: the one the point is most inside. For a flat triangle (determinant 0) both weights are 0.
5. The position is recomputed from the weights, so the stored point lies exactly on its triangle. The weights are not clamped.

**No corner is chosen.** A, B, C are the vertices of the winning triangle in the order Blender gives them. Source: [places()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L174-L213), [barycentrics() and located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298), [cut_surface()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/draw.py#L171-L187).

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

## From an anchored point to a 3D point

This way, nothing is searched: the position is read from the three stored vertices, at their current positions, and the two stored weights.

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Mathematical notation" aria-label="Mathematical notation">∫</button><button type="button" data-view="code" aria-pressed="false" title="Code notation" aria-label="Code notation">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mi>P</mi><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mi>A</mi><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mi>B</mi><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mi>C</mi></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>B</mi></msub><mo>=</mo><mi>u</mi><mo>,</mo><mspace width="1em"/><msub><mi>w</mi><mi>C</mi></msub><mo>=</mo><mi>v</mi><mo>,</mo><mspace width="1em"/><msub><mi>w</mi><mi>A</mi></msub><mo>=</mo><mn>1</mn><mo>−</mo><mi>u</mi><mo>−</mo><mi>v</mi></mtd></mtr></mtable></math></div><pre class="notation-code">def located(vertices, weights, positions):
    a, b, c = (positions[vertices[:, k]] for k in range(3))
    u, v = weights[:, :1], weights[:, 1:]
    return a * (1.0 - u - v) + b * u + c * v</pre></div>

Source: [located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298).
