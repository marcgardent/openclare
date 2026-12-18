# Surface Bezier: one curve model for openclare and Blade

*[Version française](SURFACE_BEZIER.fr.md)*

<p class="subtitle">One curve model for openclare and Blade: Bezier curves edited as if the surface were a sheet of paper, their segments rolled on the mesh, in one Rust implementation.</p>

**State: settled with Blade's `curve-sets.md` and Marc, 3 December 2026; S1 and S2 done** (`openclare::surface`, its C interface, the add-on 0.38.0), S3 and S4 not yet.

Marc, 3 December 2026: the Bezier curves of a curve are edited as if the surface were a sheet of
paper. Control points *and handles* stay on the model, and the curve between two control points is a
2D Bezier laid on the mesh, so it hugs the surface by construction. Blade defines the same model for
its Curve Sets (`docs/proposals/curve-sets.md` of `marcgardent/blade`, section 4 bis, decisions C12
and C13): a control point anchored by a face and barycentric coordinates beside its 3D position,
handles as tangent vectors, segments evaluated on the surface (b/Surf, Mancinelli et al. 2022).
**One implementation, in Rust, in openclare**: Blade calls the crate, the Blender add-on calls the
C interface. This document says what openclare adjusts for it.

## 1. What the add-on does today, and why it changes

A curve is a 3D Bezier (`bezier.py`): control points on the surface, handles as free points in space
(flattened into the tangent plane at their point), the segment evaluated in space and laid on the
surface by nearest points (`lay`). A segment that passes through the volume, as across the edge of a
box, lands on two faces far apart: `lay` closes those gaps by halving and, where halving fails, by a
plane cut of the mesh (`section`, bounded to four per line). Two consequences:

- the shape depends on the volume, not on the surface: across a cube's edge the line cuts the corner
  (0.31 from the curve the unfolded faces give, section 3);
- every move of the mouse lays the whole curve again, cuts of the mesh included.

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

**What the engine gets is unchanged.** The laid polyline is a `GuideCurve` as now; a reader of a curve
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

What Blade adjusts in its proposal is in section 6.

## 5. Milestones

On a mesh, a vertex whose angles do not sum to a turn (every vertex of a sphere) makes the walk
jump a little as it passes one side of it or the other: the shooting then stops falling short of
exact (1e-4 of a segment on an icosphere of 20480 triangles), and what is left of the miss is
spread along the segment, each place walked on the surface by its share. Where the miss stays
above a hundredth of the segment, or a border stops the walk, the segment is said torn.

| | What | Done when |
|---|---|---|
| S1 | `openclare::surface`: places, trace, `lay` by rolling, Rust tests | **done**: on a cube, over one edge and over the top, the laid points on the Bezier of the unfolded faces (within the chord of a step); on an icosphere, every point on the mesh, each segment ending on its point and leaving and arriving along its handles within the angle between two triangles (under 3°); a closed ring whole |
| S2 | C interface; Edit Curve and the curves drawn through it, handles on the model | **done** (0.38.0): `openclare_surface`, `_exp`, `_log`, `_lay`; every curve drawn or edited is laid by the library, and fitted against that line; the handles are drawn, taken and dragged at their ends on the model. Simplify and the gestures stay in Python (S3); the curves store their anchors since G0 of [DRAW_ON_MESH.md](DRAW_ON_MESH.md), but the library is still given their positions and anchors them again on the nearest place at each call |
| S3 | the other gestures and the fit in Rust; `bezier.py` and `fit.py` removed | `make test-trace` green on the Rust tests |
| S4 | Blade calls the crate (its lot 4) | the same curve, same model, in both |

## 6. Settled with Blade

Read against Blade's `curve-sets.md` (section 4 bis, C12, C13), 3 December 2026. No conflict is left
for Marc to arbitrate.

| # | Question | Settled | Why it agrees with Blade |
|---|---|---|---|
| S1 | How a segment lies on the surface | **rolled from its start**: the planar cubic in the tangent plane of its start, traced across the triangles, its end closed by shooting | Blade's 4 bis allows either "geodesic De Casteljau" or "the Bezier drawn in a local 2D chart (a log map from its start) and mapped back"; this is the second. One trace a segment instead of shortest paths at every level of every point; exact where the surface unfolds flat. Geodesic De Casteljau stays possible later behind the same function |
| S2 | Handles | **tangent vectors in the plane of the anchor face, exchanged as 3D vectors** | the same tangent vector as Blade's "2D vector in a local frame", without a tangent basis both sides must build alike |
| S3 | Where the code lives | **`openclare::surface`, a module of the core crate**; Blade calls it in Rust, the add-on through the C interface | C12 as Marc settled it (one implementation in openclare); C8 and C9 turn over |
| S4 | A Python prototype in Edit Curve first | **no**: straight to Rust, the probe of section 3 stands for it | one implementation, as C12 |
| S5 | Where the walk meets a border | **a handle that carries the curve past the border of the mesh is drawn in** (halved, up to 8 times) until the segment is laid; a border met by the curve itself, or a hole or a second piece in the way, tears it, and the curve stays as it was | there is no second way of laying a line: the curve in space laid on the nearest places (`bezier.lay`, with its cuts of the mesh) is gone, and it never joined two pieces or crossed a hole either |

C13 is taken as Blade wrote it: face + barycentric + 3D position, a UV coordinate optional later.

## 7. The contract

Rust (what Blade calls), in `openclare::surface`:

```rust
pub struct SurfacePoint { pub face: u32, pub barycentric: [f64; 2], pub position: Vec3 }
pub struct Control { pub point: SurfacePoint, pub left: Vec3, pub right: Vec3, pub corner: bool }
// left and right: tangent vectors in the plane of point.face; corner false = kept opposite.

pub struct Surface;                       // built once from the mesh as seen, one thread at a time
impl Surface {
    pub fn new(mesh: &TriMesh) -> Self;
    pub fn nearest(&self, point: Vec3, facing: Option<Vec3>) -> Option<SurfacePoint>;
    pub fn ray(&self, origin: Vec3, direction: Vec3) -> Option<SurfacePoint>;
    pub fn reanchor(&self, point: &SurfacePoint) -> Option<SurfacePoint>;   // face gone: nearest
    pub fn exp(&self, point: &SurfacePoint, tangent: Vec3) -> SurfacePoint; // a handle's end
    pub fn lay(&self, curve: &[Control], closed: bool, step: f64) -> Laid;  // per segment
    // GP3.1's T pins (DRAW_ON_MESH.md §3 bis): a place along a segment, by length, and back
    pub fn at(&self, curve: &[Control], closed: bool, segment: usize, s: f64, step: f64) -> Option<SurfacePoint>;
    pub fn along(&self, curve: &[Control], closed: bool, position: Vec3, step: f64) -> Option<(usize, f64)>;
    // gestures, each returning the new controls (None: refused, the curve stays):
    pub fn moved(..), slid(..), bent(..), handle_moved(..), added(..), removed(..),
    pub fn simplified(..), fit(&self, stroke: &[Vec3], closed: bool, tolerance: f64) -> Vec<Control>;
}
pub struct Laid { pub points: Vec<SurfacePoint>, pub segment_starts: Vec<usize> }
```

C (what the add-on calls), the same functions over flat data:

```c
typedef struct { uint32_t face; float barycentric[2]; float position[3];
                 float left[3]; float right[3]; uint8_t corner; } OpenclareControl;
OpenclareSurface *openclare_surface_new(positions, vertex_count, triangles, triangle_count,
                                        corner_vertices, corner_count);   /* never NULL */
int32_t openclare_surface_ok(const OpenclareSurface *);
const char *openclare_surface_error(const OpenclareSurface *);
void openclare_surface_free(OpenclareSurface *);
/* one function per gesture: controls in, new controls and the laid line out, into arrays of the
   caller sized by a count function, as the rest of openclare.h. */
```

What a reader of a curve set takes is still the polyline (`Laid.points` positions): it never needs
the surface.
