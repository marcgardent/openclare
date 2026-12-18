# When the topology changes

*[Version française](TOPOLOGY_CHANGES.fr.md)*

<p class="subtitle">A curve is anchored to the faces of its mesh (<a href="CURVES_IN_MESH.md">Anchoring a point on a face</a>). What happens to its points when the faces of the mesh change. Read from the code at commit <code>c552d2f</code>.</p>

## The short answer

| The question | The answer |
|---|---|
| How does openclare see the change? | By a **key** of the topology. If it changes, the stored vertices are no longer reliable and the curve is anchored again. |
| How to tell a cut face from a deleted one? | Each face carries a hidden number, `.openclare_face`, which Blender copies onto the faces cut from it. |
| Which points stay? | Those whose face still exists, or that a face facing the same way covers. The others are lost. |
| And the curve? | It is cut where points are lost. The kept points are anchored again. |

## The details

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
