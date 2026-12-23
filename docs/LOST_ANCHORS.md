# When anchors are lost

*[Version française](LOST_ANCHORS.fr.md)*

<p class="subtitle">A curve drawn on the mesh is anchored to its faces. When an edit changes these faces, the anchors are lost. openclare observes the change, decides for each point whether the surface was deleted or remade, then cuts the curve or projects it again. The rule, without any software, is in the <a href="MESH_OVERLAY.md">Mesh Overlay</a> (FAC-01 to FAC-08). Read in the code at commit <code>21057d7</code>.</p>

## The short answer

| The question | The answer |
|---|---|
| When are anchors lost? | When an edit changes the faces under a curve. |
| The surface is deleted (Delete)? | The curve is **cut**: each piece ends on the rim of the hole. |
| The surface is rebuilt (Dissolve, Subdivide, Knife…)? | The curve is **reprojected** onto the nearby surface. |
| Both at once? | It can happen on one curve: each point is judged on its own. |

> **Anchor**, a term of openclare's own: a point given in barycentric coordinates on a designated triangle of a polygon of the mesh. It holds **3 vertex indices** (the corners of the triangle), **2 weights** (the third follows from them) and the **number of the polygon**: topology only. Beside it, each point keeps its **3D position**, computed again from the anchor as long as the faces do not change. When they change, the indices no longer name the same vertices and the anchor is lost; only the 3D position is left, and everything starts again from it. Details: [Anchoring a point on a face](CURVES_IN_MESH.md).

An edit that changes the faces leaves two cases: the surface under the curve is **deleted** (Delete), and the curve is cut; or it is **remade** with new faces (Dissolve, Subdivide, Knife…), and the curve is projected again. Both may happen on one curve.

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="An open curve over two holes, before and after: three pieces are left">
<text x="20" y="18" style="font-weight:700">case 1, surface deleted: the faces to delete, shaded</text>
<clipPath id="clip137986610752528"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610752528)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,182.0C66.7,170.0 144.0,111.3 180.0,110.0C216.0,108.7 224.0,170.0 260.0,174.0C296.0,178.0 373.3,140.7 396.0,134.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="44.0" cy="182.0" r="5" fill="currentColor"/>
<text x="36.0" y="170.0" font-size="13" text-anchor="end">P0</text>
<circle cx="180.0" cy="110.0" r="5" fill="currentColor"/>
<text x="172.0" y="98.0" font-size="13" text-anchor="end">P1</text>
<circle cx="260.0" cy="174.0" r="5" fill="currentColor"/>
<text x="252.0" y="162.0" font-size="13" text-anchor="end">P2</text>
<circle cx="396.0" cy="134.0" r="5" fill="currentColor"/>
<text x="388.0" y="122.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 246)">
<text x="20" y="18" style="font-weight:700">after: the faces deleted, dashed</text>
<clipPath id="clip137986610752528"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610752528)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="150.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,182.0C60.1,173.5 103.8,141.4 140.7,123.0C155.7,115.6 169.6,110.4 180.0,110.0C197.6,109.3 208.5,123.6 219.2,138.9C230.5,154.9 241.6,172.0 260.0,174.0C270.8,175.2 285.2,172.7 300.8,168.4C313.4,165.0 326.6,160.4 339.2,155.7C363.5,146.7 385.6,137.1 396.0,134.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M44.0,182.0C60.1,173.5 103.8,141.4 140.7,123.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M219.2,138.9C230.5,154.9 241.6,172.0 260.0,174.0C270.8,175.2 285.2,172.7 300.8,168.4" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M339.2,155.7C363.5,146.7 385.6,137.1 396.0,134.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<circle cx="44.0" cy="182.0" r="5" fill="currentColor"/>
<text x="36.0" y="170.0" font-size="13" text-anchor="end">P0</text>
<rect x="135.2" y="117.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 140.7 123.0)"/>
<path d="M175.0,105.0L185.0,115.0M175.0,115.0L185.0,105.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="172.0" y="98.0" font-size="13" text-anchor="end">P1</text>
<rect x="213.7" y="133.4" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 219.2 138.9)"/>
<circle cx="260.0" cy="174.0" r="5" fill="currentColor"/>
<text x="252.0" y="162.0" font-size="13" text-anchor="end">P2</text>
<rect x="295.3" y="162.9" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 300.8 168.4)"/>
<rect x="333.7" y="150.2" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 339.2 155.7)"/>
<circle cx="396.0" cy="134.0" r="5" fill="currentColor"/>
<text x="388.0" y="122.0" font-size="13" text-anchor="end">P3</text>
</g>
<circle cx="26.0" cy="494.0" r="5" fill="currentColor"/>
<text x="38.0" y="498.5" font-size="13">point kept</text>
<rect x="138.5" y="488.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 144.0 494.0)"/>
<text x="156.0" y="498.5" font-size="13">point put on the rim</text>
<path d="M21.0,513.0L31.0,523.0M21.0,523.0L31.0,513.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="38.0" y="522.5" font-size="13">point gone</text>
<path d="M138.0,518h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="170.0" y="522.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:open -->
<figcaption>Case 1: the surface is deleted, the curve is cut. P1 lay on a face deleted: it goes. The curve crosses a rim four times, and a control point is put at each crossing. The segment between the last two passes over the second hole: it goes. Three curves are left, projected again on the surface.</figcaption>
</figure>

<figure class="plate">
<!-- figure:dissolve -->
<svg viewBox="0 0 587 244" font-size="13" role="img" aria-label="A strip of faces in section: faces 4 to 7 dissolved into one flat face; the points that were on them are projected onto it">
<text x="20" y="18" style="font-weight:700">case 2, surface remade (here a Dissolve), in section</text>
<clipPath id="dissolve"><rect x="20" y="30" width="547.2" height="176.4"/></clipPath>
<g clip-path="url(#dissolve)">
<polyline points="-66.4,300.0 5.6,233.3 77.6,173.0 149.6,125.3 221.6,94.6 293.6,84.0 365.6,94.6 437.6,125.3 509.6,173.0 581.6,233.3 653.6,300.0" fill="none" stroke="currentColor" stroke-opacity=".4" stroke-dasharray="4 3"/>
<polyline points="-66.4,300.0 5.6,233.3 77.6,173.0 149.6,125.3 437.6,125.3 509.6,173.0 581.6,233.3 653.6,300.0" fill="none" style="stroke:var(--b)" stroke-width="3"/>
<circle cx="-66.4" cy="300.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="5.6" cy="233.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="77.6" cy="173.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="149.6" cy="125.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="221.6" cy="94.6" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="293.6" cy="84.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="365.6" cy="94.6" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="437.6" cy="125.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="509.6" cy="173.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="581.6" cy="233.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="653.6" cy="300.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="185.6" y="99.9" font-size="11" text-anchor="middle">4</text>
<text x="257.6" y="79.3" font-size="11" text-anchor="middle">5</text>
<text x="329.6" y="79.3" font-size="11" text-anchor="middle">6</text>
<text x="401.6" y="99.9" font-size="11" text-anchor="middle">7</text>
<text x="293.6" y="147.3" font-size="12" text-anchor="middle">one face, number 4</text>
<circle cx="-48.4" cy="283.3" r="3.5" style="fill:var(--b)"/>
<circle cx="-12.4" cy="249.9" r="3.5" style="fill:var(--b)"/>
<circle cx="23.6" cy="218.2" r="3.5" style="fill:var(--b)"/>
<circle cx="59.6" cy="188.1" r="3.5" style="fill:var(--b)"/>
<circle cx="95.6" cy="161.1" r="3.5" style="fill:var(--b)"/>
<circle cx="131.6" cy="137.2" r="3.5" style="fill:var(--b)"/>
<path d="M167.6,117.6L167.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="163.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 167.6 125.3)"/>
<circle cx="167.6" cy="117.6" r="3.5" style="fill:var(--b)"/>
<path d="M203.6,102.2L203.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="199.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 203.6 125.3)"/>
<circle cx="203.6" cy="102.2" r="3.5" style="fill:var(--b)"/>
<path d="M239.6,91.9L239.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="235.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 239.6 125.3)"/>
<circle cx="239.6" cy="91.9" r="3.5" style="fill:var(--a)"/>
<path d="M275.6,86.6L275.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="271.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 275.6 125.3)"/>
<circle cx="275.6" cy="86.6" r="3.5" style="fill:var(--a)"/>
<path d="M311.6,86.6L311.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="307.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 311.6 125.3)"/>
<circle cx="311.6" cy="86.6" r="3.5" style="fill:var(--a)"/>
<path d="M347.6,91.9L347.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="343.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 347.6 125.3)"/>
<circle cx="347.6" cy="91.9" r="3.5" style="fill:var(--a)"/>
<path d="M383.6,102.2L383.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="379.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 383.6 125.3)"/>
<circle cx="383.6" cy="102.2" r="3.5" style="fill:var(--a)"/>
<path d="M419.6,117.6L419.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="415.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 419.6 125.3)"/>
<circle cx="419.6" cy="117.6" r="3.5" style="fill:var(--a)"/>
<circle cx="455.6" cy="137.2" r="3.5" style="fill:var(--b)"/>
<circle cx="491.6" cy="161.1" r="3.5" style="fill:var(--b)"/>
<circle cx="527.6" cy="188.1" r="3.5" style="fill:var(--b)"/>
<circle cx="563.6" cy="218.2" r="3.5" style="fill:var(--b)"/>
<circle cx="599.6" cy="249.9" r="3.5" style="fill:var(--b)"/>
<circle cx="635.6" cy="283.3" r="3.5" style="fill:var(--b)"/>
</g>
<circle cx="26.0" cy="220.4" r="5" style="fill:var(--b)"/>
<text x="38.0" y="224.9" font-size="13">its face number left</text>
<circle cx="226.0" cy="220.4" r="5" style="fill:var(--a)"/>
<text x="238.0" y="224.9" font-size="13">its face number gone</text>
<rect x="420.5" y="214.9" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 426.0 220.4)"/>
<text x="438.0" y="224.9" font-size="13">projected again</text>
</svg>
<!-- /figure:dissolve -->
<figcaption>Case 2: the surface is remade, the curve is projected again. The example is a Dissolve, the hardest: Subdivide, Knife and the others cut faces, which keep their number, whereas a Dissolve makes numbers vanish. Faces 4 to 7 are merged into one flat face, which keeps number 4; numbers 5, 6 and 7 are gone. The 6 points anchored on these faces lost their number, but a face facing the same way lies under them (0.536 face away at most, normals within 23°), away from any rim: they are projected again, as are the 2 points of face 4. Nothing is cut.</figcaption>
</figure>

## 1. Observing the change

A curve is a chain of cubic Bezier segments, laid on the mesh in small steps: its **line** ([Rolling a curve on the mesh](CURVES_ROLLED.md)). Each control point and each point of the line has its anchor.

- The number follows the face ([number_faces()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L240)): the faces cut from a face receive it, a face deleted takes it away, a merge keeps only one.
- Before each edit, the **normal** of each face is kept, by number ([faces_facing()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L229-L237)).
- After the edit, a **topology key** ([topology_key()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L90): number of vertices, of faces, checksum of the corner vertices) is compared with the anchor's. If it is the same, the faces did not change: each point follows its triangle. Otherwise the anchors are lost, and each point is judged.

Distances are counted in **steps** *h*: a hundredth of the diagonal of the object.

## 2. Deciding: surface deleted or remade?

Each point of the line and each control point, at position *p* with face number *f*, gets a verdict ([gone()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L403-L431)). The plain search for the numbers gone does most of it; what is left is to recognise a merge.

1. **Its number still exists**: the surface was remade.
2. Otherwise, **the surface passes within 0.25 *h*** of it: remade.
3. Otherwise, the nearest place **facing as its face did** (normals within 101.5°) is looked for within 10 *h*. If there is none, the surface was **deleted**. If it lies on the rim of a hole, too: the point hangs over nothing. Otherwise, a merge (Dissolve, Merge…) laid the region flat and kept one number: remade.

The facing filter keeps the top of a thin plate from falling on its bottom. A mesh without numbers (a remesh) falls back on the rim: a point is on a surface deleted if it lies further than 2 *h* from the surface and its nearest place is on a rim.

**No point on a surface deleted**: action 2 alone. **Otherwise**: action 1, then action 2 on what is left.

<figure class="plate">
<!-- figure:detect -->
<svg viewBox="0 0 440 254" font-size="13" role="img" aria-label="The points of the line of the curve, kept or gone, and the four pairs where the status changes">
<text x="20" y="18" style="font-weight:700">the line of the curve, point by point</text>
<clipPath id="clip137986611919712"><rect x="20" y="30" width="400.0" height="160.0"/></clipPath>
<g clip-path="url(#clip137986611919712)">
<rect x="20.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="50.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="50.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="130.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,162.0C66.7,150.0 144.0,91.3 180.0,90.0C216.0,88.7 224.0,150.0 260.0,154.0C296.0,158.0 373.3,120.7 396.0,114.0" fill="none" stroke="currentColor" stroke-width="1.2" opacity=".6"/>
<path d="M127.1,110.2L146.8,100.1" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M220.0,120.0L211.6,108.6" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M293.2,150.4L312.9,144.9" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M352.5,130.6L333.0,138.0" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<circle cx="44.0" cy="162.0" r="3.5" style="fill:var(--b)"/>
<circle cx="54.9" cy="155.5" r="3.5" style="fill:var(--b)"/>
<circle cx="69.8" cy="145.9" r="3.5" style="fill:var(--b)"/>
<circle cx="87.5" cy="134.3" r="3.5" style="fill:var(--b)"/>
<circle cx="107.0" cy="122.0" r="3.5" style="fill:var(--b)"/>
<circle cx="127.1" cy="110.2" r="3.5" style="fill:var(--b)"/>
<circle cx="146.8" cy="100.1" r="3.5" style="fill:var(--a)"/>
<circle cx="164.8" cy="93.0" r="3.5" style="fill:var(--a)"/>
<circle cx="180.0" cy="90.0" r="3.5" style="fill:var(--a)"/>
<circle cx="192.3" cy="92.2" r="3.5" style="fill:var(--a)"/>
<circle cx="202.6" cy="98.9" r="3.5" style="fill:var(--a)"/>
<circle cx="211.6" cy="108.6" r="3.5" style="fill:var(--a)"/>
<circle cx="220.0" cy="120.0" r="3.5" style="fill:var(--b)"/>
<circle cx="228.4" cy="131.6" r="3.5" style="fill:var(--b)"/>
<circle cx="237.4" cy="142.1" r="3.5" style="fill:var(--b)"/>
<circle cx="247.7" cy="150.0" r="3.5" style="fill:var(--b)"/>
<circle cx="260.0" cy="154.0" r="3.5" style="fill:var(--b)"/>
<circle cx="275.2" cy="153.7" r="3.5" style="fill:var(--b)"/>
<circle cx="293.2" cy="150.4" r="3.5" style="fill:var(--b)"/>
<circle cx="312.9" cy="144.9" r="3.5" style="fill:var(--a)"/>
<circle cx="333.0" cy="138.0" r="3.5" style="fill:var(--a)"/>
<circle cx="352.5" cy="130.6" r="3.5" style="fill:var(--b)"/>
<circle cx="370.3" cy="123.6" r="3.5" style="fill:var(--b)"/>
<circle cx="385.1" cy="117.8" r="3.5" style="fill:var(--b)"/>
<circle cx="396.0" cy="114.0" r="3.5" style="fill:var(--b)"/>
<circle cx="26.0" cy="206.0" r="5" style="fill:var(--b)"/>
<text x="38.0" y="210.5" font-size="13">on a face left</text>
<circle cx="176.8" cy="206.0" r="5" style="fill:var(--a)"/>
<text x="188.8" y="210.5" font-size="13">on a face removed</text>
<path d="M20.0,230.0h20" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<text x="52.0" y="234.5" font-size="13">a rim between these two points</text>
</svg>
<!-- /figure:detect -->
<figcaption>The 25 points of the line: 8 lie on a face deleted. The verdict changes four times, so there are four rims to find. Segment P2–P3 crosses a hole though no control point goes: only the line sees it.</figcaption>
</figure>

## 3. Action 1: cutting the curve

### Finding the point of the rim

Between a point kept *k* and its neighbour gone *g*, the rim is looked for **by bisection on the chord** *k*→*g* ([clipped_at()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L355-L365)). If the middle lies further than 0.25 *h* from the surface, it becomes *g*; otherwise it becomes *k*. After 24 rounds the gap left is 2⁻²⁴ of the chord, about 6·10⁻⁸, and the point found, *R*, is on the rim.

<figure class="plate">
<!-- figure:rim -->
<svg viewBox="0 0 443 294" font-size="13" role="img" aria-label="A close view of one crossing: the chord from the point kept to the point gone, five halvings, the rim R and the nearest place of the curve">
<text x="20" y="18" style="font-weight:700">between the two points: the chord, halved</text>
<clipPath id="clip137986608286864"><rect x="20" y="30" width="403.2" height="224.0"/></clipPath>
<g clip-path="url(#clip137986608286864)">
<rect x="-295.5" y="-70.3" width="560" height="560" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="264.5" y="-70.3" width="560" height="560" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
</g>
<g clip-path="url(#clip137986608286864)"><path d="M-1079.5,937.7C-762.2,769.7 320.5,-51.6 824.5,-70.3C1328.5,-89.0 1440.5,769.7 1944.5,825.7C2448.5,881.7 3531.1,359.0 3848.5,265.7" fill="none" stroke="currentColor" stroke-width="7" opacity=".18"/></g>
<path d="M84.2,212.5L359.0,71.5" style="stroke:var(--c)" stroke-width="2"/>
<circle cx="84.2" cy="212.5" r="6" style="fill:var(--b)"/>
<text x="84.2" y="236.5" font-size="13" text-anchor="middle">k</text>
<circle cx="359.0" cy="71.5" r="6" style="fill:var(--a)"/>
<text x="359.0" y="95.5" font-size="13" text-anchor="middle">g</text>
<circle cx="221.6" cy="142.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="221.6" y="164.0" font-size="12" text-anchor="middle">1</text>
<circle cx="290.3" cy="106.7" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="290.3" y="128.7" font-size="12" text-anchor="middle">2</text>
<circle cx="255.9" cy="124.4" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="255.9" y="146.4" font-size="12" text-anchor="middle">3</text>
<rect x="269.2" y="107.7" width="13.0" height="13.0" style="fill:var(--c)" transform="rotate(45 275.7 114.2)"/>
<text x="271.7" y="100.2" font-size="13" text-anchor="end">R</text>
<path d="M20.0,270.0000000000002h20" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<text x="52.0" y="274.5" font-size="13">the chord k→g</text>
<path d="M176.6,270.0000000000002h20" style="stroke:currentColor" stroke-width="7" opacity=".18"/>
<text x="208.6" y="274.5" font-size="13">the curve</text>
</svg>
<!-- /figure:rim -->
<figcaption>The first crossing of the top figure, seen close. The chord is 0.552 face long; the first three middles are numbered. The rim R lies 0.004 face off the curve, because the chord cuts across the curve.</figcaption>
</figure>

*R* is on the chord, not on the curve: it is brought back to the parameter *t* of the nearest place of the curve ([parameter_on()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L552-L580)). The search first takes the best of 32 samples per segment, then reduces the interval by thirds 24 times around it. It is limited to the segment of *k* and its two neighbours: on a curved surface, the curve may pass again at the same place in space. A cut within 0.001 of an end of its segment is ignored, and the verdict of the control point alone decides.

### Splitting the segment

The segment is split at *t* by **de Casteljau** ([bezier.added()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/base/bezier.py#L389-L406)): three interpolations at *t* on the sides of the control polygon, two on the segments they give, a last one that falls on the curve.

```text
a = lerp(P0, P1, t)   b = lerp(P1, P2, t)   c = lerp(P2, P3, t)
d = lerp(a, b, t)     e = lerp(b, c, t)     M = lerp(d, e, t)
left = (P0, a, d, M)          right = (M, e, c, P3)
```

<figure class="plate">
<!-- figure:casteljau -->
<svg viewBox="0 0 562 360" font-size="13" role="img" aria-label="De Casteljau's construction: a, b, c on the control polygon, d, e between them, M on the curve">
<text x="20" y="18" style="font-weight:700">segment P0–P1 split at t = 0.711</text>
<clipPath id="clip137986607935760"><rect x="20" y="30" width="522.0" height="312.0"/></clipPath>
<g clip-path="url(#clip137986607935760)">
<rect x="-10.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="350.0" y="-36.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="350.0" y="84.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="350.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="350.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="470.0" y="-36.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="470.0" y="84.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="470.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="470.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<polyline points="62.0,300.0 130.0,264.0 362.0,88.0 470.0,84.0" fill="none" stroke="currentColor" stroke-opacity=".45" stroke-dasharray="4 3"/>
<polyline points="110.3,274.4 294.9,138.9 438.8,85.2" fill="none" stroke="currentColor" stroke-opacity=".6"/>
<polyline points="241.5,178.1 397.2,100.7" fill="none" style="stroke:var(--c)" stroke-width="1.5"/>
<path d="M62.0,300.0C110.3,274.4 241.5,178.1 352.2,123.1" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M352.2,123.1C397.2,100.7 438.8,85.2 470.0,84.0" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-dasharray="6 4"/>
<circle cx="62.0" cy="300.0" r="5" fill="currentColor"/>
<text x="54.0" y="292.0" font-size="13" text-anchor="end">P0</text>
<circle cx="130.0" cy="264.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="362.0" cy="88.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="470.0" cy="84.0" r="5" fill="currentColor"/>
<text x="462.0" y="76.0" font-size="13" text-anchor="end">P1</text>
<circle cx="110.3" cy="274.4" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="102.3" y="266.4" font-size="13" text-anchor="end">a</text>
<circle cx="294.9" cy="138.9" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="286.9" y="130.9" font-size="13" text-anchor="end">b</text>
<circle cx="438.8" cy="85.2" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="430.8" y="77.2" font-size="13" text-anchor="end">c</text>
<circle cx="241.5" cy="178.1" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="233.5" y="170.1" font-size="13" text-anchor="end">d</text>
<circle cx="397.2" cy="100.7" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="389.2" y="92.7" font-size="13" text-anchor="end">e</text>
<rect x="345.7" y="116.6" width="13.0" height="13.0" style="fill:var(--c)" transform="rotate(45 352.2 123.1)"/>
<text x="364.2" y="141.1" font-size="13" text-anchor="start">M</text>
</svg>
<!-- /figure:casteljau -->
<figcaption>Segment P0–P1 split at the first crossing. The two halves draw the old segment again: the left one is off it by 2·10⁻¹⁵ at most, the precision of the computation. M becomes a control point, with d and e for handles. The right half, over the hole, will go.</figcaption>
</figure>

If a segment is cut several times, it is cut from the largest *t* to the smallest, each *t* divided by the one before; the segments are processed from the last to the first. What is still to cut thus does not move.

### Removing, making the pieces

What lies over the holes is removed ([reanchor(), lines 515–534](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L515-L534)): the control points gone, with their two segments, and any segment whose curve, at *t* = ¼, ½ or ¾, is nearer a point of the line gone than a point kept. That is the segment stretched between two rims of one hole.

What is left makes pieces ([bezier.cut_runs()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/base/bezier.py#L430-L456)). A removed point ends a piece without itself; a point followed by a removed segment ends it with itself. A piece under two points is removed. The first piece keeps the curve, and each other becomes an open curve of its own. A closed curve opens at its first point removed. A pin goes round a point gone, and goes if only one point is left to it ([pin_cycles.mend()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/pin_cycles.py#L52)).

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="An open curve over two holes, before and after: three pieces are left">
<text x="20" y="18" style="font-weight:700">case 1, surface deleted: the faces to delete, shaded</text>
<clipPath id="clip137986608089040"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986608089040)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M300.0,130.0C300.0,85.8 264.2,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C264.2,210.0 300.0,174.2 300.0,130.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="300.0" cy="130.0" r="5" fill="currentColor"/>
<text x="292.0" y="118.0" font-size="13" text-anchor="end">P0</text>
<circle cx="220.0" cy="50.0" r="5" fill="currentColor"/>
<text x="212.0" y="38.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="130.0" r="5" fill="currentColor"/>
<text x="132.0" y="118.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="210.0" r="5" fill="currentColor"/>
<text x="212.0" y="198.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 246)">
<text x="20" y="18" style="font-weight:700">after: the faces deleted, dashed</text>
<clipPath id="clip137986608089040"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986608089040)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M300.0,130.0C300.0,123.4 299.2,116.9 297.7,110.7C289.0,75.9 257.5,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C257.5,210.0 289.0,184.1 297.7,149.3C299.2,143.1 300.0,136.6 300.0,130.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M297.7,110.7C289.0,75.9 257.5,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C257.5,210.0 289.0,184.1 297.7,149.3" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M295.0,125.0L305.0,135.0M295.0,135.0L305.0,125.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="292.0" y="118.0" font-size="13" text-anchor="end">P0</text>
<rect x="292.2" y="105.2" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 297.7 110.7)"/>
<circle cx="220.0" cy="50.0" r="5" fill="currentColor"/>
<text x="212.0" y="38.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="130.0" r="5" fill="currentColor"/>
<text x="132.0" y="118.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="210.0" r="5" fill="currentColor"/>
<text x="212.0" y="198.0" font-size="13" text-anchor="end">P3</text>
<rect x="292.2" y="143.8" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 297.7 149.3)"/>
</g>
<circle cx="26.0" cy="494.0" r="5" fill="currentColor"/>
<text x="38.0" y="498.5" font-size="13">point kept</text>
<rect x="138.5" y="488.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 144.0 494.0)"/>
<text x="156.0" y="498.5" font-size="13">point put on the rim</text>
<path d="M21.0,513.0L31.0,523.0M21.0,523.0L31.0,513.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="38.0" y="522.5" font-size="13">point gone</text>
<path d="M138.0,518h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="170.0" y="522.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:closed -->
<figcaption>A closed curve over one hole. P0 goes; the curve is cut at t = 0.15 on P0–P1 and at t = 0.85 on P3–P0. It opens there: one curve is left, open, of five points.</figcaption>
</figure>

## 4. Action 2: projecting again on the surface near

Each point kept starts from its **3D position**, the last place it had on the surface. It is carried to the nearest place of the new surface, and a control point takes its handles along by the same vector. The points put on a rim by action 1 look instead for the nearest place facing as the face of *k* did. The line is then laid again between the control points, and each point is **anchored again**: face, triangle and weights are computed anew ([anchor()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L293-L319)). The points keep their identity and their pins, and the pins are imposed again. A curve whose line laid again has fewer than two points is removed.

## Difficulties

| Pitfall | Solution |
|---|---|
| A merge erases a number without deleting anything | The point is projected again if a face facing the same way lies under it, elsewhere than on the rim. |
| The top of a thin plate falls on its bottom | Only places facing as the face of before are looked for. |
| A segment crosses a hole without losing a control point | The line sees it; the test at ¼, ½, ¾ removes it. |
| The chord is not the curve | *R* is brought back to the *t* of the nearest place on the curve. |
| On a curved surface, the curve passes near *R* elsewhere | The search for *t* is limited to three segments. |
| A cut falls on a control point | It is ignored, and the verdict of the point decides. |
| Several cuts in one segment | Cut from the largest *t* to the smallest, *t* renormalised. |
| A mesh without numbers (a remesh) | Fallback on the rim: further than 2 *h* from the surface and a nearest place on a rim. |
| A projection on a thin part may jump to the other side | Known limit: only the points put on a rim filter by facing; the others take the nearest place. |

The figures and their numbers are computed by `scripts/lost_anchors_figures.py`.
