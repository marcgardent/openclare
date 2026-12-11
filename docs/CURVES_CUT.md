# Cutting a curve where faces are gone

*[Version française](CURVES_CUT.fr.md)*

<p class="subtitle">A curve drawn on a mesh is anchored to the faces that carry it. When an edit removes faces, what was drawn on them goes with them, as the drawing on a piece cut out of a sheet. This page describes the method, independently of any software.</p>

## What the method asks of the mesh

- **An identity per face** that survives edits: a face cut passes it to its pieces, a face removed takes it away, faces merged keep only one.
- **The identity of its face** in the anchor of each point of the curve.
- **Which way each face of before faced** (its normal), so that a point on the top of a thin plate does not fall on its bottom.

How the mesh keeps these identities is outside this page. Distances are counted in **steps**: a hundredth of the diagonal of the object.

## 1. Which points go

The question is asked of each control point and of each point of the line of the curve, sampled on the surface.

1. Its face still exists: **it stays**.
2. Otherwise, the surface left passes within a quarter of a step: **it stays**. Its face was remade or merged in its place.
3. Otherwise, the nearest place of the surface left **facing as its face did** (normals within 101.5° of each other) is looked for within 10 steps.
   - None: **it goes**.
   - It lies on the rim of a hole (an edge of a single face): **it goes**, hanging over nothing.
   - Otherwise: **it stays**. A merged face lies under it, a little off, since a merge lays a curved region flat.

Without face identities (a mesh that lost them), a point goes if it hangs over a hole: further than 2 steps from the surface, its nearest place on a rim.

## 2. Where the curve leaves the surface

Between two neighbouring points of the line, one kept and one gone, the curve crosses the rim of the hole. The crossing is found by halves, 24 times: the gap left is 1/16,777,216 of the interval. The point found gives the parameter *t* of the curve there.

The segment is split at *t* by **de Casteljau**: two segments that draw exactly the old one, and a new control point on the rim, put on the surface left on the side its face faced.

## 3. What goes

- **The control points gone**, with the two segments that touch them.
- **A segment between two points kept that passes over a hole**, at a quarter, a half or three quarters: the curve crossed the hole from rim to rim.

## 4. The pieces

- An **open** curve falls in pieces, each a curve of its own, with the settings of the curve it came from.
- A **closed** curve opens at its first point gone, or after its first segment removed. A single hole leaves it in one piece.
- A piece under two points is removed, as is a curve lying wholly on removed faces.
- The first piece keeps the identity of the curve. The points kept keep theirs and their pins; a pin that held a point gone goes with it.

Last, each point left is anchored again on the surface left. A curve that nothing cut is only anchored again.

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="An open curve over two holes: 1 / 3">
<text x="20" y="34" style="font-weight:700">before: the faces to remove, shaded</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C66.7,184.0 144.0,125.3 180.0,124.0C216.0,122.7 224.0,184.0 260.0,188.0C296.0,192.0 373.3,154.7 396.0,148.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<circle cx="180.0" cy="124.0" r="5" fill="currentColor"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">after: the faces removed, dashed</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4C155.3,129.7 169.4,124.4 180.0,124.0C198.0,123.3 209.0,138.3 220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6C313.0,179.1 326.8,174.3 340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<rect x="134.5" y="131.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 140.0 137.4)"/>
<path d="M175.0,119.0L185.0,129.0M175.0,129.0L185.0,119.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<rect x="214.5" y="148.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 220.0 154.0)"/>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<rect x="294.5" y="177.1" width="11" height="11" style="fill:var(--c)" transform="rotate(45 300.0 182.6)"/>
<rect x="334.5" y="163.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 340.0 169.4)"/>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point kept</text>
<rect x="124.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 130.0 488.0)"/>
<text x="142" y="492.5" font-size="13">point put on the rim</text>
<path d="M315.0,483.0L325.0,493.0M315.0,493.0L325.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="332" y="492.5" font-size="13">point gone</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:open -->
<figcaption>An open curve over two holes. P1 lies on a removed face: it goes. The curve crosses a rim four times: segment P0–P1 at t = 0.706; P1–P2 at t = 0.5; P2–P3 at t = 0.294, then 0.544. Between these last two cuts the segment passes over the second hole: it goes. Three curves are left.</figcaption>
</figure>

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="A closed curve over one hole: 1 / 1">
<text x="20" y="34" style="font-weight:700">before: the faces to remove, shaded</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,99.8 264.2,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C264.2,224.0 300.0,188.2 300.0,144.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="300.0" cy="144.0" r="5" fill="currentColor"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">after: the faces removed, dashed</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,137.1 299.1,130.4 297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0C299.1,157.6 300.0,150.9 300.0,144.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M295.0,139.0L305.0,149.0M295.0,149.0L305.0,139.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<rect x="292.0" y="118.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 124.0)"/>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<rect x="292.0" y="158.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 164.0)"/>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point kept</text>
<rect x="124.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 130.0 488.0)"/>
<text x="142" y="492.5" font-size="13">point put on the rim</text>
<path d="M315.0,483.0L325.0,493.0M315.0,493.0L325.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="332" y="492.5" font-size="13">point gone</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:closed -->
<figcaption>A closed curve over one hole. P0 lies on a removed face: it goes. The curve is cut at t = 0.156 on P0–P1 and at t = 0.844 on P3–P0. It opens there: one curve is left, open, of five points.</figcaption>
</figure>

The figures and their numbers are computed by `scripts/curves_cut_figures.py`.
