# When the mesh deforms

*[Version française](MESH_DEFORMS.fr.md)*

<p class="subtitle">A curve is anchored to the faces of its mesh (<a href="CURVES_IN_MESH.md">Anchoring a point on a face</a>). What happens to its points when the mesh deforms while its faces stay the same. Read from the code at commit <code>c552d2f</code>.</p>

## The short answer

| The question | The answer |
|---|---|
| What changes? | The positions of the vertices. The faces stay the same: sculpt without Dyntopo, Grab, shape key, armature. |
| What does openclare do? | Nothing is searched: each point is read again from its three vertices and its weights, and follows the mesh. |
| And the handles of the control points? | They are stored on the axes of the triangle (two edges and the normal) and turn with it. |

## The details

While the faces stay the same (sculpt without Dyntopo, Grab, shape key, armature), nothing is searched: the new position is read from the stored vertices and weights, P = wA·A + wB·B + wC·C.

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
