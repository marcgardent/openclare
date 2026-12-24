# Surface Bezier: the curves openclare and Blade share

Blade cites the numbers of these sections and the settlements S1 to S5.

## 1. Scope

- **SUR-01** The same control points on the same mesh give the same line in openclare and in Blade.
- **SUR-02** The geometry of the curves is written once, in Rust, in the module `openclare::surface` of the core crate, and adds no dependency to it.
- **SUR-03** Blade calls this module directly, and the add-on calls it through the C interface of section 7.
- **SUR-04** Anchors follow ARR-01 to ARR-13 of [MESH_OVERLAY.md](MESH_OVERLAY.md), and segments SEG-01 to SEG-17.

## 2. Control points

- **SUR-05** A control point is a triangle of the mesh given to the module, the barycentric coordinates of the second and third corners of that triangle, and the 3D position they give.
- **SUR-06** The index of the triangle is never saved: a file keeps its three vertices, by ARR-01.
- **SUR-07** The two handles of a control point are tangent vectors in the plane of its triangle, exchanged as 3D vectors, so that no tangent basis has to be agreed on.
- **SUR-08** A handle ends on the surface at the place `exp` gives, and a handle dragged to a place becomes the vector `log` gives.
- **SUR-09** `corner` says that the two handles are free of each other; when it is off, the program that writes the control point keeps them opposite.
- **SUR-10** A UV coordinate may be kept beside the anchor, never in its place.

## 3. Checks

- **SUR-11** Over one edge of a cube, and from one side to the other over its top, the line is the Bezier of the unfolded faces, to the square of the step.
- **SUR-12** On an icosphere of 20,480 triangles, every place of the line is on the mesh, and each segment ends on its point and arrives along its handle within 3 degrees.
- **SUR-13** A closed curve round a sphere is laid whole, with no segment torn.
- **SUR-14** `exp` and `log` undo each other.

## 4. The module

- **SUR-15** A `Surface` is built once from the mesh as seen, is kept by the program while its shape is the same, and is used by one thread at a time.
- **SUR-16** `reanchor` keeps a place whose triangle and coordinates still give its position, else takes the nearest place to that position.
- **SUR-17** `lay` gives the places of the line, where each segment starts, and which segments are torn by SEG-13.
- **SUR-18** `at` gives the place at a share of the length of a segment, and `along` gives back the segment and the share of a place.
- **SUR-19** What reads a curve, the remesh included, takes the positions of its line and never needs the surface.

## 5. Not done yet

- **SUR-20** The gestures and the fit of a stroke are functions of `openclare::surface`, each returning the new control points, or nothing when it refuses; `bezier.py` and `fit.py` leave the add-on.
- **SUR-21** Moving a control point lays again only the segments it changes.

## 6. Settled with Blade

| Settled | Requirements |
|---|---|
| **S1** A segment is rolled from its start; a geodesic De Casteljau may come later behind the same function | SEG-01, SEG-10 |
| **S2** Handles are tangent vectors, exchanged as 3D vectors | SUR-07 |
| **S3** The code lives in openclare; Blade's C12 | SUR-01 to SUR-03 |
| **S4** There is no second implementation, in Python or elsewhere | SUR-02, SUR-20 |
| **S5** A border met by a handle draws the handle in; a border met by the curve tears it | SEG-12, SEG-13 |
| The anchor is a triangle, barycentric coordinates and a position; Blade's C13 | SUR-05, SUR-10 |

## 7. The contract

In Rust, in `openclare::surface`:

```rust
pub struct SurfacePoint { pub face: u32, pub barycentric: [f64; 2], pub position: Vec3 }
pub struct Control { pub point: SurfacePoint, pub left: Vec3, pub right: Vec3, pub corner: bool }
pub struct Laid { pub points: Vec<SurfacePoint>, pub segment_starts: Vec<usize>, pub torn: Vec<usize> }

impl Surface {
    pub fn new(mesh: &TriMesh) -> Self;
    pub fn normal(&self, face: u32) -> Vec3;
    pub fn place(&self, face: u32, position: Vec3) -> SurfacePoint;
    pub fn position(&self, point: &SurfacePoint) -> Vec3;
    pub fn nearest(&self, position: Vec3, facing: Option<Vec3>) -> Option<SurfacePoint>;
    pub fn ray(&self, origin: Vec3, direction: Vec3) -> Option<SurfacePoint>;
    pub fn reanchor(&self, point: &SurfacePoint) -> Option<SurfacePoint>;
    pub fn exp(&self, point: &SurfacePoint, tangent: Vec3) -> SurfacePoint;
    pub fn log(&self, point: &SurfacePoint, target: &SurfacePoint) -> Vec3;
    pub fn lay(&self, curve: &[Control], closed: bool, step: f64) -> Laid;
    pub fn at(&self, curve: &[Control], closed: bool, segment: usize, s: f64, step: f64) -> Option<SurfacePoint>;
    pub fn along(&self, curve: &[Control], closed: bool, position: Vec3, step: f64) -> Option<(usize, f64)>;
}
```

In C, in `openclare.h`, a curve is given as arrays of points, left handles, right handles and
corners, and each point is anchored on the nearest place at each call:

| Function | Same as |
|---|---|
| `openclare_surface`, `_ok`, `_error`, `_free` | `Surface::new` |
| `openclare_surface_exp`, `_log` | `exp`, `log` |
| `openclare_surface_lay`, then `openclare_laid_point_count`, `_copy_points`, `_torn_count`, `_copy_torn`, `_free` | `lay` |
| `openclare_surface_at`, `_along` | `at`, `along` |
