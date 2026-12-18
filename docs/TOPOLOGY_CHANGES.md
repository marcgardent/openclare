# When the topology deforms or changes

*[Version française](TOPOLOGY_CHANGES.fr.md)*

<p class="subtitle">A curve is anchored to the faces of its mesh (<a href="CURVES_IN_MESH.md">Anchoring a point on a face</a>). What happens to its points when the mesh deforms, then when its faces change. Read from the code at commit <code>c552d2f</code>.</p>

## Following a deformation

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

Where points go, the curve is cut and each piece ends on the rim. A piece with fewer than two points is removed. Kept points are laid on the nearest place, then anchored again ([Anchoring a point on a face](CURVES_IN_MESH.md)).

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
