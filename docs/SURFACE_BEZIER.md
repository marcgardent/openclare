# Surface Bezier: one curve model for openclare and Blade

**State: proposal, 3 December 2026, not validated.** Nothing of it is coded beyond the probe of
section 3.

Marc, 3 December 2026: the Bezier curves of a loop are edited as if the surface were a sheet of
paper. Control points *and handles* stay on the model, and the curve between two control points is a
2D Bezier laid on the mesh, so it hugs the surface by construction. Blade defines the same model for
its Curve Sets (`docs/proposals/curve-sets.md` of `marcgardent/blade`, section 4 bis, decisions C12
and C13): a control point anchored by a face and barycentric coordinates beside its 3D position,
handles as tangent vectors, segments evaluated on the surface (b/Surf, Mancinelli et al. 2022).
**One implementation, in Rust, in openclare**: Blade calls the crate, the Blender add-on calls the
C interface. This document says what openclare adjusts for it.

## 1. What the add-on does today, and why it changes

A loop is a 3D Bezier (`bezier.py`): control points on the surface, handles as free points in space
(flattened into the tangent plane at their point), the segment evaluated in space and laid on the
surface by nearest points (`lay`). A segment that passes through the volume, as across the edge of a
box, lands on two faces far apart: `lay` closes those gaps by halving and, where halving fails, by a
plane cut of the mesh (`section`, bounded to four per line). Two consequences:

- the shape depends on the volume, not on the surface: across a cube's edge the line cuts the corner
  (0.31 from the curve the unfolded faces give, section 3);
- every move of the mouse lays the whole loop again, cuts of the mesh included.

## 2. The model

**Control point.** A place of the surface: `face` (a triangle of the mesh, `u32`), barycentric
coordinates in it, and its 3D position. The position is what readers take and what re-anchors the
point on the nearest place if the face is gone (the mesh was edited).

**Handles.** Two tangent vectors at the control point, in the plane of its face, stored as 3D
vectors (no tangent basis to agree on, which a 2D vector would need), and a *corner* flag: off, the
two stay opposite. The end of a handle, drawn and dragged on the model, is the exponential map of
the vector: the place reached by walking that far in that direction along the surface.

**Segment.** The planar cubic of the four controls, drawn in the tangent plane at its start, and
**rolled onto the surface** without slipping: the curve is walked by short steps, each the step of
the planar curve carried by parallel transport (on a triangle mesh: traced across the triangles, the
straightest geodesics of Polthier and Schmies). The end and the far handle are found in the start's
plane by shooting: where the walk misses the next control point, the planar end is corrected by the
miss brought back to the start, until the segment ends on it and leaves along its handle. Every point
is on the mesh, nothing is projected from the volume, nothing tears; on a piece that unfolds flat (two
faces of a cube) it is exactly the Bezier drawn on the unfolded sheet.

The other definition Blade names, De Casteljau with geodesics in place of straight lines (b/Surf),
gives a curve symmetric in its two ends but needs shortest paths between points at each level of
each evaluated point; rolling needs one trace per segment. Recommended: rolling (decision S1).

**Moves keep their drift.** A dragged control point follows the mouse by its offset walked on the
surface, not snapped to the cursor: it drifts slightly, as today, which Marc wants (concave and
convex edges). Edge Snap (0.37.0) still puts it on the edge exactly.

**What the engine gets is unchanged.** The laid polyline is a `GuideCurve` as now; a reader of a loop
or a curve set never needs the surface.

## 3. The probe

`docs/surface-bezier-probe/` (Python, analytic surfaces, nearest points; `python3 probe.py`) rolls
segments whose four points are on the surface:

| Case | Rolled | Today (`lay`) |
|---|---|---|
| Plane, 50 random segments | 8e-5 from the planar Bezier | not measured |
| Cube, top over an edge to a side, 50 segments: from the Bezier on the unfolded faces | 0.017 | 0.31 (cuts the corner) |
| Cube, side over the top to the opposite side | on the surface, stretches ≤ 0.027 | whole too |
| Sphere, 100 random segments | 5e-16 off the surface, stretches ≤ 0.033 for a step of 0.02 | not measured |

Two limits, for the Rust version to remove: the end is closed by a plain fixed point, which some
segments of the cube and the sphere do not bring under 1e-2 (an angle at a control point up to 22°
on the sphere where it did not converge); and nearest points lose a little at each edge crossed,
where a trace across the triangles loses nothing. 4 ms a segment in Python, on the i7-7700K, machine
not idle.

## 4. What openclare adjusts

1. **A module `openclare::surface`, in the core crate**, no new dependency: a `Surface` built once
   from a `TriMesh` (the `spatial::Bvh` there, the adjacency of triangles), queried at each move.
   - places: `nearest(point, facing)`, `ray(origin, direction)` → `SurfacePoint { face, barycentric,
     position }`; `reanchor` for a point whose face is gone;
   - tracing: `exp(point, tangent)` (the straightest geodesic across the triangles, the frame
     carried), `log(point, target)` by shooting;
   - curves: `lay(curve)` → the polyline and the `SurfacePoint`s along it, by segment, so that a
     move lays again only the two segments of the point moved; the gestures of `bezier.py`
     (`moved`, `slid`, `bent`, `handle_moved`, `added`, `removed`, `simplified`) and `fit.py`
     (Schneider) in Rust, on these types.
2. **The C interface**: a handle `OpenclareSurface` as the hard edge finder is (`_new` from the mesh,
   `_ok`, `_error`, `_free`, one thread at a time), a flat `OpenclareControl { face, barycentric[2],
   position[3], left[3], right[3], corner }`, and one function per gesture that writes the new
   controls and the laid line into arrays of the caller, with the `count` / `copy` pattern of the
   rest of `openclare.h`. `openclare-wasm` later, as Blade's lot 7.
3. **The add-on** keeps its tools and calls the library: `bezier.py` and `fit.py` go, `draw.py`
   builds the `OpenclareSurface` where it builds the BVH tree today (the mesh as seen, kept while its
   shape is the same). `openclare_loops` controls gain `face` and `barycentric`; `left` and `right`
   become tangent vectors (read from the old points: `left - co`, flattened), handles are drawn at
   their exponential map, on the model. The Python tests (`test_bezier.py`) become Rust tests of the
   module, plus the unfolded cube of section 3 as an exact answer.
4. **Nothing in `Guides` or the remesh.** Later, if it helps, a `GuideCurve` could carry its
   `SurfacePoint`s and spare the engine its nearest points.

What Blade adjusts in its proposal: C8 and C9 turn over (the surface and the curve geometry are
openclare's, not `bf-surface-draw`'s), handles are 3D tangent vectors rather than 2D in a frame, and
its tests are those of openclare.

## 5. Milestones

| | What | Done when |
|---|---|---|
| S1 | `openclare::surface`: places, trace, `lay` by rolling, Rust tests | the unfolded cube within 1e-6, the sphere and Suzanne whole, ends closed to 1e-6, G1 at every control point |
| S2 | C interface; Edit Loop and the loops drawn through it, handles on the model | the add-on's loops read, edited and laid by the library; ADD-ON OK |
| S3 | the other gestures and the fit in Rust; `bezier.py` and `fit.py` removed | `make test-trace` green on the Rust tests |
| S4 | Blade calls the crate (its lot 4) | the same curve, same model, in both |

## 6. Decisions for Marc

| # | Question | Recommended | Other |
|---|---|---|---|
| S1 | How a segment lies on the surface | **rolled from its start** (one trace a segment, exact on what unfolds flat) | geodesic De Casteljau (b/Surf): symmetric, shortest paths at every level |
| S2 | Handles stored as | **3D tangent vectors** in the plane of the face | 2D in a tangent basis (Blade's draft): a basis to agree on |
| S3 | Where the code lives | **a module of the core crate** (reuses its BVH and mesh) | a crate `openclare-surface` of its own |
| S4 | A Python prototype in Edit Loop first | **no**: straight to Rust (S1), the probe stands for it | roll in Python in the add-on, to feel it before Rust |
