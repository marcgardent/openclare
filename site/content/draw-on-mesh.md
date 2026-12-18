# Introduction to Draw on Mesh

*[Version française](draw-on-mesh.fr.md)*

<p class="subtitle">Drawing a curve on a 3D model: three ideas, in the order they fit together. This page links them; each idea has its own page.</p>

## Introduction

<aside class="author-note" style="display:flex;gap:16px;align-items:flex-start;border-left:3px solid var(--teal);padding:12px 16px;margin:1.5rem 0;background:var(--surface)"><img src="../assets/avatars/marc-gardent.webp" alt="Marc Gardent" width="64" height="64" style="border-radius:50%;flex:none"><div><strong>Marc Gardent</strong><p style="margin:.4em 0 0">I have always liked the vertex color painting tool. It has its faults, which a dense mesh can make up for. This idea of anchoring inside the face to bring solutions has always seemed to me a lead worth digging, to make non-destructive vector tools. I am particularly sensitive to a non-destructive pipeline: it is what makes a good UX.</p><p style="margin:.6em 0 0">Today, I present an implementation for the needs of retopology. It anchors curves on the faces to draw the structure of the retopology set by the artist.</p></div></aside>

## What exists

None of the solutions Blender offers takes the side of anchoring on a face in a natural and resilient way.

In Blender, three ways let one draw a curve on a model today. For a remeshing engine, what they give is enough: curves roughly on the surface. What falls short is the artist's experience, drawing them and above all editing them.

### [Grease Pencil v3](https://docs.blender.org/manual/en/latest/grease_pencil/index.html)

A Grease Pencil point is a position in space. It can be placed on the surface when it is drawn, but it is not attached to it: when the mesh is sculpted, the point stays where it was, in the air or inside. Between two points, the cubic goes through space, not along the surface. The details are on the page [Mesh Overlay and Grease Pencil](../../docs/CURVES_GP3.md).

<figure class="dom-hub"><svg viewBox="0 0 260 200" style="max-width:340px" role="img" aria-label="The same points: the Grease Pencil curve in space, the Mesh Overlay curve rolled on the faces"><g><g transform="translate(0,10)"><g transform="translate(20,52) scale(0.55)"><polygon points="0.0,40.0 100.0,40.0 164.3,-28.9 164.3,71.1 100.0,140.0 0.0,140.0" fill="none" stroke="currentColor" opacity=".5"/><path d="M100 40V140" stroke="currentColor" opacity=".5" stroke-dasharray="4 3"/><polyline points="10.0,110.0 13.8,105.1 17.6,100.7 21.4,97.0 25.3,93.8 29.2,91.0 33.2,88.8 37.2,87.0 41.2,85.6 45.3,84.6 49.4,84.0 53.5,83.6 57.7,83.6 61.9,83.8 66.2,84.2 70.5,84.8 74.8,85.5 79.2,86.4 83.6,87.3 88.0,88.3 92.5,89.4 97.0,90.4 101.0,90.3 104.0,88.0 106.9,85.6 109.9,83.1 113.0,80.3 116.0,77.3 119.1,74.1 122.2,70.5 125.3,66.7 128.5,62.5 131.6,57.8 134.8,52.8 138.0,47.3 141.3,41.3 144.5,34.8 147.8,27.8 151.1,20.1 154.5,11.9 157.9,3.0" fill="none" style="stroke:var(--teal)" stroke-width="3"/><path d="M10 110C60 80 120 50 157.9 3" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="6 4"/></g><path d="M150 40h14" stroke="currentColor" stroke-dasharray="4 3"/><text x="168" y="44" class="s">GP</text><path d="M150 60h14" style="stroke:var(--teal)" stroke-width="3"/><text x="168" y="64" class="s">MO</text><text x="12" y="150" class="s">Grease Pencil: in space</text><text x="12" y="165" class="s">Mesh Overlay: rolled on the faces</text><text x="12" y="178" class="s">same points, another line</text></g></g>
</svg></figure>

### [Annotations](https://docs.blender.org/manual/en/latest/interface/annotate_tool.html)

The Annotate tool draws free-hand, in lines or in polygons. With the *Surface* placement, the stroke is laid on the object under the mouse when it is drawn. After that, it does not move with the model. And it cannot be edited: the only way back is the eraser, then a new stroke.

### A curve held by [Shrinkwrap](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/shrinkwrap.html)

An ordinary Bezier curve, held on the model by the Shrinkwrap modifier, is brought back to the surface at each evaluation, to the nearest place or by projection. The projection is fragile: on a thin or hollow part, the nearest place jumps from one face to another. And the curve is hard to edit: one edits the curve before the projection, so its control points and handles are not where the stroke is seen. The point slides as the surface slides under it; it is not carried by it.

Mesh Overlay starts from there: each point is anchored to a face, and the curve is edited where it is seen, on the surface.

## The idea

A stroke drawn on a model must stay **on the surface** and follow the model when it moves. Here is how openclare does it, step by step. Each step rests on the one before and has its own article.

### 1. Anchoring a point on a face

A point of the curve does not only remember its position in space: it keeps **a triangle** of the mesh and **three weights** that place the point in that triangle. If the triangle moves, the point follows it. This is the base brick: everything else speaks of points placed this way.

CARD_anchor

### 2. Geodesics

To go straight ahead on the surface, openclare unfolds flat only the triangles crossed: the path becomes a straight line. This is a **geodesic**, the straightest possible line on the surface. Never the whole object: this is not a UV unwrap.

CARD_geodesics

### 3. Rolling a curve on the mesh

Between two anchored points, openclare draws a Bezier curve *on a flat sheet*, then rolls the sheet on the mesh, like a wheel on a road, in many small geodesic steps. Where the mesh is flat, the curve is exactly the sheet's. Elsewhere, it comes as close to it as it can. The curve obtained is not a geodesic; only its steps are.

CARD_rolled

### 4. When the mesh deforms

While the faces stay the same (sculpt without Dyntopo, Grab, shape key, armature), nothing is searched: each point is read again from its vertices and weights, and follows the mesh.

CARD_deform

### 5. When the topology changes

openclare sees the change through a key of the topology. A hidden number on each face tells a cut face from a deleted one: points whose face still exists stay, the others are lost.

CARD_topology

### 6. When anchors are lost

Where the surface is deleted, the curve is cut and each piece ends on the rim of the hole. Where it is rebuilt, the curve is reprojected onto the nearby surface.

CARD_lost

### 7. From curves to patches

The curves cut the surface into regions. A closed region, in one piece and small enough, is a patch, filled with a grid of quads.

CARD_patches
