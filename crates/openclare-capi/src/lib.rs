//! C interface of openclare.
//!
//! One call remeshes; what it returns is a handle to read the result from,
//! or the reason there is none, and to free when done:
//!
//! ```c
//! OpenclareResult *result = openclare_remesh(
//!     positions, vertex_count, triangles, triangle_count,
//!     NULL, 0,                    /* triangles hold vertex indices */
//!     NULL,                       /* no painted density */
//!     NULL, NULL, NULL, 0,        /* no guide curve */
//!     "organic",                  /* preset */
//!     "quads = 3000\n",           /* settings on top of it */
//!     NULL, NULL);                /* nobody follows the run */
//! if (openclare_result_ok(result)) {
//!     size_t vertices = openclare_result_vertex_count(result);
//!     ...
//!     openclare_result_copy_positions(result, out_positions);
//!     openclare_result_copy_faces(result, out_sizes, out_corners);
//! } else {
//!     puts(openclare_result_error(result));
//! }
//! openclare_result_free(result);
//! ```
//!
//! The mesh goes in as flat arrays the caller owns, read where they are: no
//! file, no serialisation and no copy on the caller's side. They are laid out
//! the way Blender keeps a mesh in memory (positions as three floats per
//! vertex, triangles as three corners each, and the vertex of each corner),
//! so that an add-on hands over the addresses of Blender's own arrays. The
//! library then builds its working mesh from them, in double precision. Settings are the text a saved
//! configuration is made of (`key = value` lines, see
//! `RemeshConfig::to_text`), so that a setting added to the library needs
//! no change to this interface. One line is read here and not by the
//! library: `chain = slices` hands it the chain by slices (a cage for a
//! subdivision surface, creased on the corners of its rings) in place of
//! its own.
//!
//! Nothing here unwinds into the caller: a panic inside the library comes
//! back as an error of the result.
//!
//! The C header, `include/openclare.h`, is written by hand and changes with
//! this file: a function, a type or a constant added, removed or changed here
//! is changed there too. The release workflow compares the two through
//! cbindgen, and compiles `tests/c/smoke.c` against the header on each
//! system (`make capi-test` here).

use std::any::Any;
use std::collections::{HashMap, HashSet};
use std::ffi::{CStr, CString, c_char, c_void};
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::{Mutex, MutexGuard, OnceLock};
use std::time::Instant;

use openclare::bake::{Green, Shading};
use openclare::math::Vec3;
use openclare::recorder::{Recorder, Shape};
use openclare::tangents::Tangent;
use openclare::uv;
use openclare::{GuideCurve, Guides, HardEdgeFinder, ImposedPole, Pole, PolyMesh, RemeshConfig, Target, TriMesh};

/// Called when a stage of the run begins, with its name ("cross field", or
/// "piece 3 of 12: cross field") and the `user` pointer given to
/// [`openclare_remesh`]; and, in a run watched ([`openclare_remesh_watched`]
/// with an `on_shape` and stages), with a name, " = " and a number ("tris =
/// 30164", "piece 3 of 12: poles = 148"), when a stage has counted what it
/// made: the triangles of the work mesh (`tris`), the poles of the field
/// (`poles`), the rectangles of the T-mesh (`rects`), its arcs given a
/// length (`lengths`), the quads (`quads`), the searches of the
/// quantization ended so far (`searches`) and how many go side by side
/// (`searches at once`). A count is no stage. Return 0 to go on, anything
/// else to stop the run: the result then holds the error "stopped on
/// request".
pub type OpenclareOnStage = Option<unsafe extern "C" fn(stage: *const c_char, user: *mut c_void) -> i32>;

/// Called with what a stage shows of its work, as it comes, and the `user`
/// pointer given to [`openclare_remesh_watched`], from the thread that
/// called it: `path` is `stage/layer`, then `/piece-NNN` on a model in
/// several pieces. The surface each stage draws on (`stage/surface`) is not
/// sent: it is the host's mesh, nearly. `kind` says what it is, among the `OPENCLARE_SHAPE_*`
/// kinds: `positions` holds `position_count` points (x y z each); `indices`
/// (`index_count`) and `counts` (`count_count`) say how they are joined, as
/// each kind says; `values` is NULL or one number per point; `colour` is
/// 0xRRGGBB. Every array, NULL where the kind has none, is valid during the
/// call only.
pub type OpenclareOnShape = Option<
    unsafe extern "C" fn(
        path: *const c_char,
        kind: u32,
        positions: *const f32,
        position_count: usize,
        indices: *const u32,
        index_count: usize,
        counts: *const u32,
        count_count: usize,
        values: *const f32,
        colour: u32,
        user: *mut c_void,
    ),
>;

/// Polylines: `counts` gives how many of the points each has, in order.
pub const OPENCLARE_SHAPE_LINES: u32 = 0;
/// Points alone.
pub const OPENCLARE_SHAPE_POINTS: u32 = 1;
/// Triangles: `indices` gives three points each.
pub const OPENCLARE_SHAPE_TRIANGLES: u32 = 2;
/// Polygons (quads, mostly): `counts` gives how many corners each has,
/// `indices` their points, one polygon after the other.
pub const OPENCLARE_SHAPE_POLYGONS: u32 = 3;

/// A host's wish that a run end soon with the best it has found so far: the
/// search that closes the loops stops, the best grid found is kept and
/// meshed, and nothing is tried again. Made with [`openclare_hurry_new`],
/// set with [`openclare_hurry_set`] from any thread, freed with
/// [`openclare_hurry_free`] once no run uses it.
pub struct OpenclareHurry(openclare::hurry::Hurry);

/// A host's wish that a computation be dropped: it ends soon, and makes
/// nothing. Made with [`openclare_stop_new`], set with
/// [`openclare_stop_set`] from any thread, freed with
/// [`openclare_stop_free`] once nothing uses it.
pub struct OpenclareStop(openclare::stop::Stop);

/// Passes the stages on to the host, and its wish to stop back to the chain;
/// and, if the host listens, what the stages it wants show.
struct Watcher {
    on_stage: OpenclareOnStage,
    on_shape: OpenclareOnShape,
    /// The stages whose shapes the host wants.
    wanted: Vec<String>,
    user: *mut c_void,
    /// The host said to stop: it need not say it again.
    stopped: bool,
}

impl Watcher {
    fn wanted_path(&self, path: &str) -> bool {
        let stage = path.split('/').next().unwrap_or_default();
        self.wanted.iter().any(|wanted| wanted == stage)
    }
}

impl Recorder for Watcher {
    fn is_listening(&self) -> bool {
        self.on_shape.is_some() && !self.wanted.is_empty()
    }

    fn wants(&self, stage: &str) -> bool {
        self.on_shape.is_some() && self.wanted.iter().any(|wanted| wanted == stage)
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        let Some(on_shape) = self.on_shape else { return };
        // The surface a stage draws on is the host's own mesh, nearly: not
        // sent.
        if !self.wanted_path(path) || path.split('/').nth(1) == Some("surface") {
            return;
        }
        let flat = |points: &mut dyn Iterator<Item = &Vec3>| -> Vec<f32> {
            points.flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect()
        };
        let colour_of = |[r, g, b]: [u8; 3]| (u32::from(r) << 16) | (u32::from(g) << 8) | u32::from(b);
        let (kind, positions, indices, counts, values, colour): (u32, Vec<f32>, Vec<u32>, Vec<u32>, Vec<f32>, u32) =
            match shape {
                Shape::Lines { strips, colour } => (
                    OPENCLARE_SHAPE_LINES,
                    flat(&mut strips.iter().flatten()),
                    Vec::new(),
                    strips.iter().map(|strip| strip.len() as u32).collect(),
                    Vec::new(),
                    colour_of(colour),
                ),
                Shape::Points { positions, colour, .. } => (
                    OPENCLARE_SHAPE_POINTS,
                    flat(&mut positions.iter()),
                    Vec::new(),
                    Vec::new(),
                    Vec::new(),
                    colour_of(colour),
                ),
                Shape::Surface { mesh, values } => (
                    OPENCLARE_SHAPE_TRIANGLES,
                    flat(&mut mesh.positions.iter()),
                    mesh.triangles.iter().flatten().copied().collect(),
                    Vec::new(),
                    values.map_or_else(Vec::new, |values| values.iter().map(|&v| v as f32).collect()),
                    0,
                ),
                Shape::Polygons(mesh) => (
                    OPENCLARE_SHAPE_POLYGONS,
                    flat(&mut mesh.positions.iter()),
                    mesh.faces.iter().flatten().copied().collect(),
                    mesh.faces.iter().map(|face| face.len() as u32).collect(),
                    Vec::new(),
                    0,
                ),
                Shape::Note(_) => return,
            };
        let pointer = |values: &[f32]| if values.is_empty() { std::ptr::null() } else { values.as_ptr() };
        let list = |values: &[u32]| if values.is_empty() { std::ptr::null() } else { values.as_ptr() };
        let name = text(path.to_string());
        // SAFETY: the host gave this function and this pointer to be called
        // together; every array outlives the call and holds what it says.
        unsafe {
            on_shape(
                name.as_ptr(),
                kind,
                pointer(&positions),
                positions.len() / 3,
                list(&indices),
                indices.len(),
                list(&counts),
                counts.len(),
                pointer(&values),
                colour,
                self.user,
            )
        }
    }

    fn begin(&mut self, stage: &str) -> openclare::Result<()> {
        let Some(on_stage) = self.on_stage else { return Ok(()) };
        let name = text(stage.to_string());
        // SAFETY: the host gave this function and this pointer to be called
        // together; the name is a NUL-terminated string that outlives the call.
        self.stopped |= unsafe { on_stage(name.as_ptr(), self.user) } != 0;
        if self.stopped { Err(openclare::Error::Cancelled) } else { Ok(()) }
    }

    fn count(&mut self, what: &str, value: usize) {
        // Told as a stage line the host tells apart by its " = ", to a host
        // that watches the run alone; a stop it says back is heard at the
        // next stage.
        if self.is_listening() {
            let _ = self.begin(&format!("{what} = {value}"));
        }
    }
}

/// A new hurry, not set, for [`openclare_remesh_watched`]. Never null;
/// free it with [`openclare_hurry_free`].
#[unsafe(no_mangle)]
pub extern "C" fn openclare_hurry_new() -> *mut OpenclareHurry {
    Box::into_raw(Box::new(OpenclareHurry(openclare::hurry::Hurry::new())))
}

/// Sets `hurry`, from any thread: the run that was given it ends as soon as
/// it has a mesh to give. Does nothing with null.
///
/// # Safety
///
/// `hurry` must be null or not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hurry_set(hurry: *const OpenclareHurry) {
    // SAFETY: as the caller vouches.
    if let Some(hurry) = unsafe { hurry.as_ref() } {
        hurry.0.set();
    }
}

/// Frees a hurry; null is allowed.
///
/// # Safety
///
/// `hurry` must be null or not yet freed, and no run may still be using it.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hurry_free(hurry: *mut OpenclareHurry) {
    if !hurry.is_null() {
        // SAFETY: made by `openclare_hurry_new` and not yet freed, as the
        // caller vouches.
        drop(unsafe { Box::from_raw(hurry) });
    }
}

/// A new stop, not set, for [`openclare_forms_until`]. Never null; free it
/// with [`openclare_stop_free`].
#[unsafe(no_mangle)]
pub extern "C" fn openclare_stop_new() -> *mut OpenclareStop {
    Box::into_raw(Box::new(OpenclareStop(openclare::stop::Stop::new())))
}

/// Sets `stop`, from any thread: the computation that was given it ends
/// soon, and its handle says it was stopped. Does nothing with null.
///
/// # Safety
///
/// `stop` must be null or not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_stop_set(stop: *const OpenclareStop) {
    // SAFETY: as the caller vouches.
    if let Some(stop) = unsafe { stop.as_ref() } {
        stop.0.set();
    }
}

/// Frees a stop; null is allowed.
///
/// # Safety
///
/// `stop` must be null or not yet freed, and no computation may still be
/// using it.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_stop_free(stop: *mut OpenclareStop) {
    if !stop.is_null() {
        // SAFETY: made by `openclare_stop_new` and not yet freed, as the
        // caller vouches.
        drop(unsafe { Box::from_raw(stop) });
    }
}

/// What a call to [`openclare_remesh`] gives back.
pub struct OpenclareResult {
    mesh: PolyMesh,
    /// Edges of the mesh along a hard edge of the input.
    hard_edges: Vec<[u32; 2]>,
    /// Edges to keep sharp under subdivision, and how sharp.
    creases: Vec<([u32; 2], f64)>,
    /// Edges of the mesh along a guide curve, each with the index of the
    /// curve among those given.
    curve_edges: Vec<([u32; 2], u32)>,
    /// The irregular vertices of the mesh away from its borders.
    poles: Vec<Pole>,
    /// The group of the input each face lies in; empty if it had none.
    face_groups: Vec<u32>,
    /// Texture coordinates, worked out the first time they are asked for;
    /// None if working them out failed.
    layers: OnceLock<Option<uv::Layers>>,
    /// Empty when all went well.
    error: CString,
    /// What happened, as `key = value` lines.
    report: CString,
}

impl OpenclareResult {
    fn failed(message: String) -> Self {
        Self {
            mesh: PolyMesh::default(),
            hard_edges: Vec::new(),
            creases: Vec::new(),
            curve_edges: Vec::new(),
            poles: Vec::new(),
            face_groups: Vec::new(),
            layers: OnceLock::new(),
            error: text(message),
            report: CString::default(),
        }
    }

    fn layers(&self) -> Option<&uv::Layers> {
        self.layers.get_or_init(|| catch_unwind(AssertUnwindSafe(|| uv::unfold(&self.mesh))).ok()).as_ref()
    }
}

/// What a panic said.
fn unexpected(panic: Box<dyn Any + Send>) -> String {
    let what = panic
        .downcast_ref::<&str>()
        .map(|what| what.to_string())
        .or_else(|| panic.downcast_ref::<String>().cloned())
        .unwrap_or_else(|| "unknown cause".into());
    format!("openclare failed unexpectedly: {what}")
}

/// A C string from Rust text; a NUL inside it, which nothing here writes,
/// would end it early rather than fail.
fn text(message: String) -> CString {
    let bytes: Vec<u8> = message.into_bytes().into_iter().take_while(|&byte| byte != 0).collect();
    CString::new(bytes).unwrap_or_default()
}

/// Version of the library, as `major.minor.patch`.
#[unsafe(no_mangle)]
pub extern "C" fn openclare_version() -> *const c_char {
    concat!(env!("CARGO_PKG_VERSION"), "\0").as_ptr().cast()
}

/// Bounds the threads of every computation begun from now on, by any thread,
/// to `threads` (and no more than the machine has); 0, the default, takes the
/// bound away, and the engine then takes what the environment variable
/// `OPENCLARE_THREADS` says for the work it shares out itself, or all the
/// threads of the machine. While set, it wins over that variable. With a
/// bound, the parallel work runs on a pool of that many threads while the
/// thread that asked for it waits; no result changes.
#[unsafe(no_mangle)]
pub extern "C" fn openclare_set_threads(threads: usize) {
    openclare::threads::set_limit(threads);
}

/// A triangle mesh as a host keeps it in memory, read where it is: the
/// arguments of [`openclare_remesh`] that make it.
struct MeshArrays {
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
}

impl MeshArrays {
    /// The weight painted on each vertex, from `density`: null, or one per
    /// vertex.
    ///
    /// # Safety
    ///
    /// `density` must be null or hold `vertex_count` weights.
    unsafe fn painted(&self, density: *const f32) -> Option<Vec<f64>> {
        // SAFETY: one weight per vertex, as documented.
        (!density.is_null()).then(|| {
            unsafe { std::slice::from_raw_parts(density, self.vertex_count) }.iter().map(|&w| w as f64).collect()
        })
    }
}

/// What the user drew or painted on a mesh to steer its remesh, read where
/// it is: the arguments of [`openclare_remesh`] that say it.
struct GuideArrays {
    density: *const f32,
    triangle_groups: *const u32,
    edges: *const u32,
    edge_count: usize,
    curve_points: *const f32,
    curve_sizes: *const u32,
    curve_flags: *const u8,
    curve_count: usize,
    pole_points: *const f32,
    pole_valences: *const u8,
    pole_count: usize,
}

impl GuideArrays {
    /// The guide curves drawn, and the edges given as sharp, two vertices
    /// each.
    ///
    /// # Safety
    ///
    /// As for [`openclare_remesh`].
    unsafe fn curves_and_edges(&self) -> (Vec<GuideCurve>, &[u32]) {
        // SAFETY: as the caller vouches.
        unsafe {
            (
                curves_of(self.curve_points, self.curve_sizes, self.curve_flags, self.curve_count),
                if self.edges.is_null() { &[] } else { std::slice::from_raw_parts(self.edges, 2 * self.edge_count) },
            )
        }
    }

    /// The hard edges found on the shape, each by its two ends: the stretches
    /// of the lines given as [`OPENCLARE_CURVE_HARD`].
    ///
    /// # Safety
    ///
    /// As for [`openclare_remesh`].
    unsafe fn hard_edges(&self) -> Vec<[Vec3; 2]> {
        // SAFETY: as the caller vouches.
        let lines = unsafe { lines_of(self.curve_points, self.curve_sizes, self.curve_flags, self.curve_count) };
        lines
            .into_iter()
            .filter(|(flags, _)| flags & OPENCLARE_CURVE_HARD != 0)
            .flat_map(|(flags, line)| {
                let ends = if flags & OPENCLARE_CURVE_CLOSED != 0 { line.len() } else { line.len().saturating_sub(1) };
                (0..ends).map(|k| [line[k], line[(k + 1) % line.len()]]).collect::<Vec<_>>()
            })
            .collect()
    }

    /// The group of each of `triangle_count` triangles, if groups were
    /// given.
    ///
    /// # Safety
    ///
    /// As for [`openclare_remesh`].
    unsafe fn groups(&self, triangle_count: usize) -> Option<&[u32]> {
        // SAFETY: null, or one group per triangle as the caller says.
        (!self.triangle_groups.is_null())
            .then(|| unsafe { std::slice::from_raw_parts(self.triangle_groups, triangle_count) })
    }
}

/// Remeshes a triangle mesh into quads.
///
/// - `positions`: `3 * vertex_count` coordinates, x y z per vertex.
/// - `triangles`: `3 * triangle_count` indices: of vertices if
///   `corner_vertices` is null, of corners otherwise.
/// - `corner_vertices`: null, or the vertex of each of `corner_count`
///   corners, which is how Blender stores faces.
/// - `density`: null, or one weight per vertex from 0 (least dense) to 1
///   (most dense).
/// - `triangle_groups`: null, or a group for each of the `triangle_count`
///   triangles: its material, say. [`openclare_result_copy_face_groups`]
///   gives the group of each face of the quad mesh, which has a line of
///   edges where two groups meet, unless the settings say
///   `group_lines = false`.
/// - `edges`, `edge_count`: null and 0, or `edge_count` edges of the mesh,
///   two vertices each, for the quad mesh to have lines of edges along and
///   keep as hard edges, whatever their angle: the edges a modeller marked
///   sharp, say. They go in as sharp guide curves through their vertices,
///   joined into chains: hard edges of the result, marked sharp and creased.
/// - `curve_points`, `curve_sizes`, `curve_flags`, `curve_count`: guide
///   curves, lines drawn on the surface for the quad mesh to have edges
///   along. `curve_count` curves, one after the other in `curve_points`
///   (x y z per point), with as many points each as `curve_sizes` says, and
///   in `curve_flags` what each is: [`OPENCLARE_CURVE_CLOSED`] if its last
///   point joins the first, plus [`OPENCLARE_CURVE_SHARP`] if the edges
///   along it are to be hard edges of the result, plus
///   [`OPENCLARE_CURVE_FREE`] if the quads may let go of it. All null and 0
///   for none. Last may come the hard edges found on the shape, lines that
///   are not curves to follow: see [`OPENCLARE_CURVE_HARD`].
/// - `pole_points`, `pole_valences`, `pole_count`: poles placed by the user,
///   x y z each, and the valence the vertex of the quad mesh there is to
///   have, 3 or 5. The others are placed freely, and
///   [`openclare_result_copy_poles`] tells which of the result answers
///   which. Both null and 0 for none.
/// - `preset`: null for the default one, or the name of a shipped preset
///   (`organic`, `animation`, `hard-surface`).
/// - `settings`: null, or `key = value` lines that adjust the preset.
/// - `on_stage`: null, or a function to call as each stage begins, with
///   `user`; it is called from the thread that called this one.
///
/// Always returns a result to free with [`openclare_result_free`]; ask it
/// whether it holds a mesh with [`openclare_result_ok`].
///
/// # Safety
///
/// The arrays must hold what their counts say (for the curves, three numbers
/// for each point `curve_sizes` adds up to; for the poles, three numbers
/// each in `pole_points`), and the two texts, when not
/// null, must end with a NUL. `on_stage`, when not null, must be safe to call
/// with `user`.
#[allow(clippy::too_many_arguments)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_remesh(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    density: *const f32,
    triangle_groups: *const u32,
    edges: *const u32,
    edge_count: usize,
    curve_points: *const f32,
    curve_sizes: *const u32,
    curve_flags: *const u8,
    curve_count: usize,
    pole_points: *const f32,
    pole_valences: *const u8,
    pole_count: usize,
    preset: *const c_char,
    settings: *const c_char,
    on_stage: OpenclareOnStage,
    user: *mut c_void,
) -> *mut OpenclareResult {
    // SAFETY: as the caller vouches; no shape is asked for, nor any hurry.
    unsafe {
        openclare_remesh_watched(
            positions,
            vertex_count,
            triangles,
            triangle_count,
            corner_vertices,
            corner_count,
            density,
            triangle_groups,
            edges,
            edge_count,
            curve_points,
            curve_sizes,
            curve_flags,
            curve_count,
            pole_points,
            pole_valences,
            pole_count,
            preset,
            settings,
            on_stage,
            None,
            std::ptr::null(),
            std::ptr::null(),
            std::ptr::null(),
            0,
            std::ptr::null(),
            0,
            user,
        )
    }
}

/// [`openclare_remesh`], showing the host what the stages do as they go and
/// letting it hurry the run.
///
/// - `on_shape`: null, or a function to call with what each stage it wants
///   shows (see [`OpenclareOnShape`]), with `user`, from the thread that
///   called this one.
/// - `stages`: null, or the stages whose shapes are wanted, by name,
///   separated by commas: `cross-field`, `singularities` (the cross field and
///   its poles), `tracing` (the traces of the T-mesh as they grew, in
///   `tracing/grown-01` to `-12`), `layout` (the T-mesh: its cuts, nodes and
///   rectangles filled, `layout/patches`, one value per point: its colour,
///   from 0 to 5), `quantization` (each better grid the closing of the loops
///   finds, `quantization/best-grid`, meshed and not yet settled on the
///   surface; and, a few times a second while it searches, the grid of the
///   lengths a search under way stands at, `quantization/trying`, often not
///   sound, never kept), `meshing`, `relaxation`, `result`.
/// - `hurry`: null, or a hurry the host may set while the run goes on (see
///   [`OpenclareHurry`]); the report then says `hurried = 1`.
/// - `forms_positions`, `forms_vertex_count`, `forms_triangles`,
///   `forms_triangle_count`: null and 0, or the forms of the mesh (see
///   [`openclare_forms`]), three floats per vertex and three vertices per
///   triangle. The remesh is then decided on them, with no angle for hard
///   edges: the sizes from the shape and the directions of the rows are read
///   there, the density, the groups, the curves and the poles carried over
///   from the mesh; the quads are laid on the mesh.
///
/// # Safety
///
/// As for [`openclare_remesh`]; `stages`, when not null, must end with a
/// NUL; `on_shape`, when not null, must be safe to call with `user`; `hurry`
/// must be null or not yet freed, and stay so until this returns.
#[allow(clippy::too_many_arguments)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_remesh_watched(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    density: *const f32,
    triangle_groups: *const u32,
    edges: *const u32,
    edge_count: usize,
    curve_points: *const f32,
    curve_sizes: *const u32,
    curve_flags: *const u8,
    curve_count: usize,
    pole_points: *const f32,
    pole_valences: *const u8,
    pole_count: usize,
    preset: *const c_char,
    settings: *const c_char,
    on_stage: OpenclareOnStage,
    on_shape: OpenclareOnShape,
    stages: *const c_char,
    hurry: *const OpenclareHurry,
    forms_positions: *const f32,
    forms_vertex_count: usize,
    forms_triangles: *const u32,
    forms_triangle_count: usize,
    user: *mut c_void,
) -> *mut OpenclareResult {
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    let forms = (!forms_positions.is_null()).then_some(MeshArrays {
        positions: forms_positions,
        vertex_count: forms_vertex_count,
        triangles: forms_triangles,
        triangle_count: forms_triangle_count,
        corner_vertices: std::ptr::null(),
        corner_count: 0,
    });
    let drawn = GuideArrays {
        density,
        triangle_groups,
        edges,
        edge_count,
        curve_points,
        curve_sizes,
        curve_flags,
        curve_count,
        pole_points,
        pole_valences,
        pole_count,
    };
    // A name that is not UTF-8 names no stage.
    let wanted: Vec<String> = if stages.is_null() {
        Vec::new()
    } else {
        // SAFETY: NUL-terminated, as documented.
        let stages = unsafe { CStr::from_ptr(stages) }.to_str().unwrap_or_default();
        stages.split(',').map(str::trim).filter(|stage| !stage.is_empty()).map(String::from).collect()
    };
    // SAFETY: null or not yet freed, as documented.
    let hurry = unsafe { hurry.as_ref() }.map(|hurry| hurry.0.clone()).unwrap_or_default();
    let outcome = catch_unwind(AssertUnwindSafe(|| {
        let mut watcher = Watcher { on_stage, on_shape, wanted, user, stopped: false };
        // SAFETY: the caller vouches for the pointers and their lengths.
        unsafe { remesh(&mesh, forms.as_ref(), &drawn, preset, settings, hurry, &mut watcher) }
    }));
    let result = match outcome {
        Ok(Ok(result)) => result,
        Ok(Err(message)) => OpenclareResult::failed(message),
        Err(panic) => OpenclareResult::failed(unexpected(panic)),
    };
    Box::into_raw(Box::new(result))
}

/// [`openclare_remesh`] on a mesh and its guides read in place.
///
/// # Safety
///
/// As for [`openclare_remesh`].
unsafe fn remesh(
    mesh: &MeshArrays,
    forms: Option<&MeshArrays>,
    drawn: &GuideArrays,
    preset: *const c_char,
    settings: *const c_char,
    hurry: openclare::hurry::Hurry,
    watcher: &mut Watcher,
) -> Result<OpenclareResult, String> {
    // SAFETY: as the caller vouches.
    let (mut curves, edges) = unsafe { drawn.curves_and_edges() };
    // SAFETY: as the caller vouches.
    let hard = unsafe { drawn.hard_edges() };
    // SAFETY: as the caller vouches.
    let poles = unsafe { poles_of(drawn.pole_points, drawn.pole_valences, drawn.pole_count)? };
    // SAFETY: as the caller vouches.
    let input = unsafe { mesh.read()? };
    // SAFETY: as the caller vouches.
    let painted = unsafe { mesh.painted(drawn.density) };
    // SAFETY: null or NUL-terminated, as documented.
    let config = RemeshConfig { hurry, ..unsafe { config_of(preset, settings)? } };

    let clock = Instant::now();
    // SAFETY: as the caller vouches.
    let groups = unsafe { drawn.groups(mesh.triangle_count) };
    // The edges given go in as sharp curves through their vertices: lines of
    // edges kept as hard edges, whatever their angle.
    for (chain, closed) in chains_of(edges, mesh.vertex_count)? {
        let points = chain.iter().map(|&v| input.positions[v as usize]).collect();
        // Free, as before curves could be locked: edges marked by hand are many,
        // and one that cannot be kept should not cost the whole mesh.
        curves.push(GuideCurve { points, closed, sharp: true, free: true });
    }
    let guides = Guides {
        density: painted.as_deref(),
        curves: &curves,
        groups,
        lines: &[],
        held: &[],
        poles: &poles,
        hard: &hard,
    };
    let (mesh, done) = match forms {
        // SAFETY: as the caller vouches.
        Some(forms) => {
            let forms = unsafe { forms.read()? };
            config.remesh_on_forms(&input, &forms, &guides, watcher)
        }
        None => config.remesh_recorded(&input, &guides, watcher),
    }
    .map_err(|error| error.to_string())?;
    let report = report_of(&config, &done, clock.elapsed().as_secs_f64());
    Ok(OpenclareResult {
        mesh,
        hard_edges: done.hard_edges,
        face_groups: done.face_groups,
        creases: done.creases,
        curve_edges: done.curve_edges,
        poles: done.poles,
        layers: OnceLock::new(),
        error: CString::default(),
        report: text(report),
    })
}

/// What a run under `config` that took `seconds` did, as `key = value`
/// lines.
fn report_of(config: &RemeshConfig, done: &openclare::Report, seconds: f64) -> String {
    let asked = match config.target {
        Target::QuadCount(count) => format!("quads_asked = {count}"),
        Target::EdgeLength(length) => format!("edge_length_asked = {length}"),
        Target::SizeRange { largest, smallest } => format!("largest_asked = {largest}\nsmallest_asked = {smallest}"),
    };
    let stats = &done.stats;
    let report = format!(
        "{asked}\nvertices = {}\nfaces = {}\nquads = {}\nirregular_vertices = {}\npieces = {}\n\
         pieces_through_fallback = {}\npieces_failed = {}\npieces_skipped = {}\npieces_boxed = {}\nthin_pieces = {}\nquads_for_thin_pieces = {}\nguide_edges = {}\nsharp_curve_edges = {}\nfaces_across_groups = {}\nwelded_vertices = {}\nedges_taken_apart = {}\nguide_gaps = {}\n\
         guides_let_go = {}\ntip_edges_let_go = {}\nturned_over = {}\nquads_wanted = {}\nbelow_smallest = {}\nlargest_edge = {}\nsmallest_edge = {}\noff_the_plane = {}\n\
         crossing_faces = {}\npoles = {}\npoles_imposed = {}\nhurried = {}\nseconds = {seconds:.3}\n",
        stats.vertices,
        stats.faces,
        stats.quads,
        stats.irregular_vertices,
        done.pieces,
        done.pieces_fell_back,
        done.pieces_failed,
        done.pieces_skipped,
        done.pieces_boxed,
        done.thin_pieces,
        done.quads_for_thin_pieces,
        done.guide_edges.len(),
        done.sharp_curve_edges.len(),
        done.faces_across_groups,
        done.welded_vertices,
        done.edges_taken_apart,
        done.guide_gaps,
        done.guides_let_go,
        done.tip_edges_let_go,
        done.turned_over,
        done.quads_wanted,
        done.below_smallest,
        done.largest_edge,
        done.smallest_edge,
        done.off_the_plane,
        done.crossing_faces,
        done.poles.len(),
        done.poles_imposed,
        u8::from(config.hurry.is_set()),
    );
    // Said only of a result whose flat parts were asked for as n-gons.
    match config.faces {
        openclare::config::Faces::Ngons => format!("{report}merged_faces = {}\n", done.merged_faces),
        openclare::config::Faces::Quads => report,
    }
}

impl MeshArrays {
    /// The triangle mesh a host gave as flat arrays: positions, and triangles of
    /// vertices, or of corners when `corner_vertices` gives the vertex of each.
    ///
    /// # Safety
    ///
    /// The arrays must hold what their counts say, or be null with a count of 0.
    unsafe fn read(&self) -> Result<TriMesh, String> {
        let MeshArrays { positions, vertex_count, triangles, triangle_count, .. } = *self;
        if (positions.is_null() && vertex_count > 0) || (triangles.is_null() && triangle_count > 0) {
            return Err("the mesh arrays are missing".into());
        }
        // SAFETY: not null, and as long as the caller says.
        let (coordinates, indices, corner_vertices) = unsafe {
            (
                if vertex_count == 0 { &[][..] } else { std::slice::from_raw_parts(positions, 3 * vertex_count) },
                if triangle_count == 0 { &[][..] } else { std::slice::from_raw_parts(triangles, 3 * triangle_count) },
                (!self.corner_vertices.is_null())
                    .then(|| std::slice::from_raw_parts(self.corner_vertices, self.corner_count)),
            )
        };
        // Through the corners, if the triangles are given by their corners.
        let vertex_of = |index: u32| -> Result<u32, String> {
            match corner_vertices {
                None => Ok(index),
                Some(corners) => corners
                    .get(index as usize)
                    .copied()
                    .ok_or_else(|| format!("a triangle names corner {index}, of {} corners", corners.len())),
            }
        };
        let mut faces = Vec::with_capacity(triangle_count);
        for t in indices.chunks_exact(3) {
            let face = [vertex_of(t[0])?, vertex_of(t[1])?, vertex_of(t[2])?];
            if let Some(&beyond) = face.iter().find(|&&v| v as usize >= vertex_count) {
                return Err(format!("a triangle names vertex {beyond}, of {vertex_count} vertices"));
            }
            faces.push(face);
        }
        Ok(TriMesh { positions: vectors(coordinates), triangles: faces })
    }
}

/// The configuration a host asked for: the preset of that name (the default
/// one for null or ""), adjusted by the `key = value` lines of `settings`.
///
/// # Safety
///
/// Both texts must be null or end with a NUL.
unsafe fn config_of(preset: *const c_char, settings: *const c_char) -> Result<RemeshConfig, String> {
    let read = |pointer: *const c_char, what: &str| -> Result<Option<String>, String> {
        if pointer.is_null() {
            return Ok(None);
        }
        // SAFETY: NUL-terminated, as documented.
        let text = unsafe { CStr::from_ptr(pointer) };
        text.to_str().map(|text| Some(text.to_string())).map_err(|_| format!("the {what} is not valid UTF-8"))
    };
    let mut config = match read(preset, "preset name")? {
        Some(name) if !name.is_empty() => {
            RemeshConfig::preset(&name, RemeshConfig::default().target).map_err(|error| error.to_string())?
        }
        _ => RemeshConfig::default(),
    };
    if let Some(lines) = read(settings, "settings")? {
        let (chain, lines) = chain_of(&lines)?;
        config.apply_text(&lines).map_err(|error| error.to_string())?;
        config.chain = chain;
    }
    Ok(config)
}

/// The chain the line `chain = <name>` of `settings` asks for, built here
/// and handed to the engine, which has none but its own (`default`, or no
/// such line), and the other lines.
fn chain_of(settings: &str) -> Result<(Option<openclare::remesher::Chain>, String), String> {
    let mut chain = None;
    let mut rest = String::new();
    for line in settings.lines() {
        let Some(("chain", name)) = line.split_once('=').map(|(key, value)| (key.trim(), value.trim())) else {
            rest.push_str(line);
            rest.push('\n');
            continue;
        };
        chain = match name {
            "" | "default" => None,
            openclare_slices::NAME => Some(openclare::remesher::Chain::new(openclare_slices::Slices::default())),
            other => return Err(format!("chain: no chain named '{other}' (default, slices)")),
        };
    }
    Ok((chain, rest))
}

/// In the flags of a guide curve: its last point joins the first.
pub const OPENCLARE_CURVE_CLOSED: u8 = 1;
/// In the flags of a guide curve: the edges along it are hard edges of the
/// result, marked sharp and creased, and not only a line of edges.
pub const OPENCLARE_CURVE_SHARP: u8 = 2;
/// In the flags of a guide curve: the quads may let go of it where they
/// cannot follow it. Without it a curve is locked: hard edges give way to
/// it, and if it still cannot be followed the remesh fails, naming it.
pub const OPENCLARE_CURVE_FREE: u8 = 4;

/// The poles a host gave as flat arrays: valences other than 3 and 5 are
/// refused.
///
/// # Safety
///
/// `points` must hold three numbers per pole and `valences` one, or both
/// be null.
unsafe fn poles_of(points: *const f32, valences: *const u8, count: usize) -> Result<Vec<ImposedPole>, String> {
    if points.is_null() || valences.is_null() || count == 0 {
        return Ok(Vec::new());
    }
    // SAFETY: as the caller vouches.
    let (points, valences) =
        unsafe { (std::slice::from_raw_parts(points, 3 * count), std::slice::from_raw_parts(valences, count)) };
    points
        .chunks_exact(3)
        .zip(valences)
        .map(|(p, &valence)| match valence {
            3 | 5 => Ok(ImposedPole { position: Vec3::new(p[0] as f64, p[1] as f64, p[2] as f64), valence }),
            _ => Err(format!("a pole of valence {valence}: only 3 and 5 can be placed")),
        })
        .collect()
}

/// In the flags of a line given with the guide curves, after them all: it is
/// none of them, but runs along hard edges found on the shape. Where the
/// result has edges along it, the fitter `limit-surface` creases them in
/// full, whatever their angle; nothing else changes.
pub const OPENCLARE_CURVE_HARD: u8 = 8;

/// The guide curves a host gave as flat arrays, without the hard edges among
/// them.
///
/// # Safety
///
/// The arrays must hold what `count` and the sizes say, or be null.
unsafe fn curves_of(points: *const f32, sizes: *const u32, flags: *const u8, count: usize) -> Vec<GuideCurve> {
    // SAFETY: as the caller vouches.
    unsafe { lines_of(points, sizes, flags, count) }
        .into_iter()
        .filter(|(flags, _)| flags & OPENCLARE_CURVE_HARD == 0)
        .map(|(flags, points)| GuideCurve {
            points,
            closed: flags & OPENCLARE_CURVE_CLOSED != 0,
            sharp: flags & OPENCLARE_CURVE_SHARP != 0,
            free: flags & OPENCLARE_CURVE_FREE != 0,
        })
        .collect()
}

/// The lines a host gave as flat arrays, each with its flags.
///
/// # Safety
///
/// As for [`curves_of`].
unsafe fn lines_of(points: *const f32, sizes: *const u32, flags: *const u8, count: usize) -> Vec<(u8, Vec<Vec3>)> {
    if points.is_null() || sizes.is_null() || count == 0 {
        return Vec::new();
    }
    // SAFETY: `count` sizes, and three numbers for each point they add up to.
    let sizes = unsafe { std::slice::from_raw_parts(sizes, count) };
    let total: usize = sizes.iter().map(|&size| size as usize).sum();
    let coordinates = unsafe { std::slice::from_raw_parts(points, 3 * total) };
    let flags = (!flags.is_null()).then(|| unsafe { std::slice::from_raw_parts(flags, count) });
    let mut next = 0;
    sizes
        .iter()
        .enumerate()
        .map(|(index, &size)| {
            let slice = &coordinates[3 * next..3 * (next + size as usize)];
            next += size as usize;
            (flags.map_or(0, |flags| flags[index]), vectors(slice))
        })
        .collect()
}

/// The edges given as pairs of vertices, joined into chains: each runs from
/// an end, or a vertex where more than two meet, to the next such vertex;
/// what is left are closed loops. With whether each closes on itself.
fn chains_of(edges: &[u32], vertex_count: usize) -> Result<Vec<(Vec<u32>, bool)>, String> {
    let mut next: HashMap<u32, Vec<u32>> = HashMap::new();
    for pair in edges.chunks_exact(2) {
        let [a, b] = [pair[0], pair[1]];
        if a as usize >= vertex_count || b as usize >= vertex_count || a == b {
            return Err(format!("edge ({a}, {b}) is not an edge of a mesh of {vertex_count} vertices"));
        }
        next.entry(a).or_default().push(b);
        next.entry(b).or_default().push(a);
    }
    let mut used: HashSet<(u32, u32)> = HashSet::new();
    let walk = |start: u32, first: u32, used: &mut HashSet<(u32, u32)>| {
        let mut chain = vec![start];
        let (mut previous, mut at) = (start, first);
        used.insert((start.min(first), start.max(first)));
        loop {
            chain.push(at);
            let onward = next[&at].iter().copied().find(|&v| v != previous && !used.contains(&(at.min(v), at.max(v))));
            match onward {
                Some(v) if next[&at].len() == 2 && at != start => {
                    used.insert((at.min(v), at.max(v)));
                    (previous, at) = (at, v);
                }
                _ => break,
            }
        }
        let closed = chain.len() > 2 && chain.last() == Some(&start);
        if closed {
            chain.pop();
        }
        (chain, closed)
    };
    // In a fixed order, so that the curves do not depend on hashing.
    let mut vertices: Vec<u32> = next.keys().copied().collect();
    vertices.sort_unstable();
    let mut chains = Vec::new();
    // From the ends and the forks first, then round what is left: loops.
    for pass in [false, true] {
        for &v in &vertices {
            if (next[&v].len() == 2) != pass {
                continue;
            }
            let mut around = next[&v].clone();
            around.sort_unstable();
            for w in around {
                if !used.contains(&(v.min(w), v.max(w))) {
                    chains.push(walk(v, w, &mut used));
                }
            }
        }
    }
    Ok(chains)
}

/// The result behind a handle; `None` for a null one.
unsafe fn held<'a>(result: *const OpenclareResult) -> Option<&'a OpenclareResult> {
    // SAFETY: null, or a handle from `openclare_remesh` not yet freed.
    unsafe { result.as_ref() }
}

/// 1 if the result holds a mesh, 0 if it holds an error (or is null).
///
/// # Safety
///
/// `result` must be null or a handle from [`openclare_remesh`] not yet freed;
/// the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_ok(result: *const OpenclareResult) -> i32 {
    unsafe { held(result) }.is_some_and(|result| result.error.as_bytes().is_empty()) as i32
}

/// Why there is no mesh; empty if there is one. Valid until the result is freed.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_error(result: *const OpenclareResult) -> *const c_char {
    match unsafe { held(result) } {
        Some(result) => result.error.as_ptr(),
        None => c"no result".as_ptr(),
    }
}

/// What happened, as `key = value` lines: quads made, pieces, seconds.
/// Valid until the result is freed.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_report(result: *const OpenclareResult) -> *const c_char {
    match unsafe { held(result) } {
        Some(result) => result.report.as_ptr(),
        None => c"".as_ptr(),
    }
}

/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_vertex_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.mesh.positions.len())
}

/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_face_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.mesh.faces.len())
}

/// Corners of all the faces together: four per quad.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_corner_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.mesh.faces.iter().map(Vec::len).sum())
}

/// Writes the coordinates of the vertices, x y z each, into `positions`.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `positions` must have room for three times
/// [`openclare_result_vertex_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_positions(result: *const OpenclareResult, positions: *mut f32) {
    let Some(result) = (unsafe { held(result) }) else { return };
    if positions.is_null() {
        return;
    }
    // SAFETY: room for three numbers per vertex, as documented.
    let out = unsafe { std::slice::from_raw_parts_mut(positions, 3 * result.mesh.positions.len()) };
    for (slot, point) in out.chunks_exact_mut(3).zip(&result.mesh.positions) {
        slot.copy_from_slice(&[point.x as f32, point.y as f32, point.z as f32]);
    }
}

/// Writes the faces: into `sizes`, how many corners each has; into
/// `corners`, the vertex of each corner, face after face.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `sizes` must have room for
/// [`openclare_result_face_count`] numbers and `corners` for
/// [`openclare_result_corner_count`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_faces(
    result: *const OpenclareResult,
    sizes: *mut u32,
    corners: *mut u32,
) {
    let Some(result) = (unsafe { held(result) }) else { return };
    if sizes.is_null() || corners.is_null() {
        return;
    }
    let total: usize = result.mesh.faces.iter().map(Vec::len).sum();
    // SAFETY: room as documented.
    let (sizes, corners) = unsafe {
        (std::slice::from_raw_parts_mut(sizes, result.mesh.faces.len()), std::slice::from_raw_parts_mut(corners, total))
    };
    let mut next = 0;
    for (size, face) in sizes.iter_mut().zip(&result.mesh.faces) {
        *size = face.len() as u32;
        corners[next..next + face.len()].copy_from_slice(face);
        next += face.len();
    }
}

/// Which layer of texture coordinates [`openclare_result_copy_uv`] writes.
/// The grid: every quad a unit square, coordinates in whole numbers of
/// quads, parts of the surface on top of each other. For patterns that
/// repeat along the edge flow.
pub const OPENCLARE_UV_GRID: u32 = 0;
/// The atlas: islands that cover nothing twice, packed into the unit square.
/// For painting; its cuts are given by [`openclare_result_copy_seams`].
pub const OPENCLARE_UV_ATLAS: u32 = 1;

/// Writes a layer of texture coordinates, u v for each corner of each face,
/// in the order of [`openclare_result_copy_faces`], into `coordinates`.
/// Returns 1 if it did, 0 if `layer` is not one of the two or the layers
/// could not be worked out.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `coordinates` must have room for twice
/// [`openclare_result_corner_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_uv(
    result: *const OpenclareResult,
    layer: u32,
    coordinates: *mut f32,
) -> i32 {
    let Some(result) = (unsafe { held(result) }) else { return 0 };
    if coordinates.is_null() {
        return 0;
    }
    let Some(layers) = result.layers() else { return 0 };
    let layer = match layer {
        OPENCLARE_UV_GRID => &layers.grid,
        OPENCLARE_UV_ATLAS => &layers.atlas,
        _ => return 0,
    };
    // SAFETY: room for two numbers per corner, as documented.
    let out = unsafe { std::slice::from_raw_parts_mut(coordinates, 2 * layer.len()) };
    for (slot, uv) in out.chunks_exact_mut(2).zip(layer) {
        slot.copy_from_slice(&[uv[0] as f32, uv[1] as f32]);
    }
    1
}

/// How many edges the atlas is cut along; 0 if the layers could not be worked
/// out, which [`openclare_result_copy_uv`] tells.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_seam_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.layers().map_or(0, |layers| layers.seams.len()))
}

/// Writes the seams of the atlas, two vertices per edge, into `vertices`.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `vertices` must have room for twice
/// [`openclare_result_seam_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_seams(result: *const OpenclareResult, vertices: *mut u32) {
    let Some(layers) = (unsafe { held(result) }).and_then(OpenclareResult::layers) else { return };
    // SAFETY: room as documented.
    unsafe { copy_edges(&layers.seams, vertices) }
}

/// How many edges of the mesh run along a hard edge of the input.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_hard_edge_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.hard_edges.len())
}

/// Writes the edges along a hard edge of the input, two vertices per edge,
/// into `vertices`.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `vertices` must have room for twice
/// [`openclare_result_hard_edge_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_hard_edges(result: *const OpenclareResult, vertices: *mut u32) {
    let Some(result) = (unsafe { held(result) }) else { return };
    // SAFETY: room as documented.
    unsafe { copy_edges(&result.hard_edges, vertices) }
}

/// How many edges of the mesh run along a guide curve.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_curve_edge_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.curve_edges.len())
}

/// Writes the edges along a guide curve, two vertices per edge, into
/// `vertices`, and the index of the curve each runs along, among the curves
/// given to [`openclare_remesh`], into `curves`: what a host marks each edge
/// with, as its curve says. Either may be null.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `vertices` must have room for twice
/// [`openclare_result_curve_edge_count`] numbers, `curves` for as many.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_curve_edges(
    result: *const OpenclareResult,
    vertices: *mut u32,
    curves: *mut u32,
) {
    let Some(result) = (unsafe { held(result) }) else { return };
    let edges: Vec<[u32; 2]> = result.curve_edges.iter().map(|&(edge, _)| edge).collect();
    // SAFETY: room as documented.
    unsafe { copy_edges(&edges, vertices) }
    if !curves.is_null() {
        // SAFETY: room for one number per edge, as documented.
        let out = unsafe { std::slice::from_raw_parts_mut(curves, result.curve_edges.len()) };
        for (slot, &(_, curve)) in out.iter_mut().zip(&result.curve_edges) {
            *slot = curve;
        }
    }
}

/// How many irregular vertices the mesh has away from its borders.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_pole_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.poles.len())
}

/// Writes the irregular vertices of the mesh away from its borders: where
/// each lies on the input, as a triangle of it into `triangles`, three
/// barycentric coordinates into `barycentric` and the point, x y z, into
/// `points`; its valence into `valences`; and into `imposed` the index of
/// the pole given to [`openclare_remesh`] it answers, or -1 for one placed
/// freely. Any may be null.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `barycentric` and `points` must have room
/// for three times [`openclare_result_pole_count`] numbers, the others for
/// as many.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_poles(
    result: *const OpenclareResult,
    triangles: *mut u32,
    barycentric: *mut f32,
    points: *mut f32,
    valences: *mut u8,
    imposed: *mut i32,
) {
    let Some(result) = (unsafe { held(result) }) else { return };
    let count = result.poles.len();
    // SAFETY: each, when not null, has the room documented.
    unsafe {
        if !triangles.is_null() {
            let out = std::slice::from_raw_parts_mut(triangles, count);
            for (slot, pole) in out.iter_mut().zip(&result.poles) {
                *slot = pole.triangle;
            }
        }
        if !barycentric.is_null() {
            let out = std::slice::from_raw_parts_mut(barycentric, 3 * count);
            for (slot, pole) in out.chunks_exact_mut(3).zip(&result.poles) {
                for (value, &weight) in slot.iter_mut().zip(&pole.barycentric) {
                    *value = weight as f32;
                }
            }
        }
        if !points.is_null() {
            let out = std::slice::from_raw_parts_mut(points, 3 * count);
            for (slot, pole) in out.chunks_exact_mut(3).zip(&result.poles) {
                slot.copy_from_slice(&[pole.position.x as f32, pole.position.y as f32, pole.position.z as f32]);
            }
        }
        if !valences.is_null() {
            let out = std::slice::from_raw_parts_mut(valences, count);
            for (slot, pole) in out.iter_mut().zip(&result.poles) {
                *slot = pole.valence;
            }
        }
        if !imposed.is_null() {
            let out = std::slice::from_raw_parts_mut(imposed, count);
            for (slot, pole) in out.iter_mut().zip(&result.poles) {
                *slot = pole.imposed.map_or(-1, |k| k as i32);
            }
        }
    }
}

/// Writes the group of the input each face of the mesh lies in, one number
/// per face, into `groups`. Returns 0, and writes nothing, if the input came
/// without groups.
///
/// # Safety
///
/// See [`openclare_result_ok`]; `groups` must have room for
/// [`openclare_result_face_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_face_groups(result: *const OpenclareResult, groups: *mut u32) -> i32 {
    let Some(result) = (unsafe { held(result) }) else { return 0 };
    if result.face_groups.is_empty() || groups.is_null() {
        return 0;
    }
    // SAFETY: room as documented.
    unsafe { std::slice::from_raw_parts_mut(groups, result.face_groups.len()) }.copy_from_slice(&result.face_groups);
    1
}

/// How many edges of the mesh carry a crease: those to keep sharp, wholly or
/// in part, when the mesh is subdivided.
///
/// # Safety
///
/// See [`openclare_result_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_crease_count(result: *const OpenclareResult) -> usize {
    unsafe { held(result) }.map_or(0, |result| result.creases.len())
}

/// Writes the creased edges, two vertices per edge, into `vertices`, and
/// their weights, from 0 (smooth) to 1 (sharp), into `weights`.
///
/// # Safety
///
/// See [`openclare_result_ok`]; with [`openclare_result_crease_count`] as
/// the number of edges, `vertices` must have room for twice that many
/// numbers and `weights` for that many.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_copy_creases(
    result: *const OpenclareResult,
    vertices: *mut u32,
    weights: *mut f32,
) {
    let Some(result) = (unsafe { held(result) }) else { return };
    if vertices.is_null() || weights.is_null() {
        return;
    }
    let edges: Vec<[u32; 2]> = result.creases.iter().map(|&(edge, _)| edge).collect();
    // SAFETY: room as documented.
    unsafe {
        copy_edges(&edges, vertices);
        let out = std::slice::from_raw_parts_mut(weights, result.creases.len());
        for (slot, &(_, weight)) in out.iter_mut().zip(&result.creases) {
            *slot = weight as f32;
        }
    }
}

/// Writes edges as pairs of vertices; nothing if `vertices` is null.
unsafe fn copy_edges(edges: &[[u32; 2]], vertices: *mut u32) {
    if vertices.is_null() {
        return;
    }
    // SAFETY: the caller has room for two numbers per edge.
    let out = unsafe { std::slice::from_raw_parts_mut(vertices, 2 * edges.len()) };
    for (slot, edge) in out.chunks_exact_mut(2).zip(edges) {
        slot.copy_from_slice(edge);
    }
}

/// Frees a result. Null is fine.
///
/// # Safety
///
/// `result` must be null or a handle from [`openclare_remesh`] not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_result_free(result: *mut OpenclareResult) {
    if !result.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_remesh`.
        drop(unsafe { Box::from_raw(result) });
    }
}

/// What a call to [`openclare_bake_height`] or [`openclare_bake_normal`]
/// gives back.
pub struct OpenclareBaked {
    /// One number per texel for heights, three for normals.
    values: Vec<f32>,
    /// Empty when all went well.
    error: CString,
    /// What happened, as `key = value` lines.
    report: CString,
}

/// Bakes the height of a detailed surface above a plainer one into a
/// texture: for each texel, how far the source is from the target along the
/// normal of the target, signed, in the unit of the meshes.
///
/// - `positions`, `normals`: `3 * vertex_count` numbers each, the target.
/// - `triangles`: `3 * triangle_count` indices of its vertices.
/// - `uvs`: `6 * triangle_count` numbers, u and v for each corner of each
///   triangle, (0, 0) at the bottom left of the texture.
/// - `source_positions`, `source_triangles`: the detailed surface.
/// - `width`, `height`: the size of the texture in texels.
/// - `reach`: how far from the target the source is looked for.
/// - `padding`: texels filled round the faces from their neighbours.
///
/// Returns a handle to free with [`openclare_baked_free`], never null.
///
/// # Safety
///
/// Each pointer must be valid for the number of elements said of it, for
/// the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_bake_height(
    positions: *const f32,
    normals: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    uvs: *const f32,
    triangle_count: usize,
    source_positions: *const f32,
    source_vertex_count: usize,
    source_triangles: *const u32,
    source_triangle_count: usize,
    width: u32,
    height: u32,
    reach: f32,
    padding: u32,
) -> *mut OpenclareBaked {
    baking(width, height, || {
        // SAFETY: null, or as long as the caller says.
        let (target, source) = unsafe {
            (
                BakeTarget::read(positions, normals, vertex_count, triangles, uvs, triangle_count)?,
                surface_of(source_positions, source_vertex_count, source_triangles, source_triangle_count)?,
            )
        };
        let baked = openclare::bake::height_map(
            &target.view(),
            &source,
            width as usize,
            height as usize,
            reach as f64,
            padding as usize,
        )
        .map_err(|error| error.to_string())?;
        let found = [("low", baked.low), ("high", baked.high)].map(|(name, value)| format!("{name} = {value}\n"));
        Ok((baked.heights, baked.covered, baked.astray, found.concat()))
    })
}

/// Bakes the normals of a detailed surface into a texture for a plainer one:
/// a normal map in tangent space, in the frame of MikkTSpace, which Blender,
/// Unreal and Unity read it in.
///
/// - `positions`, `normals`: `3 * vertex_count` numbers each, the target;
///   the source is looked for along these normals, which have no jump at a
///   hard edge.
/// - `triangles`: `3 * triangle_count` indices of its vertices.
/// - `uvs`: `6 * triangle_count` numbers, u and v for each corner of each
///   triangle, (0, 0) at the bottom left of the texture.
/// - `corner_normals`: `9 * triangle_count` numbers, the normal each corner
///   of each triangle is shaded with, hard edges and flat faces included.
/// - `corner_tangents`: `12 * triangle_count` numbers, for each corner its
///   tangent and the sign of its bitangent, as Blender's
///   `Mesh.calc_tangents` gives them; null for those of MikkTSpace on the
///   triangles given.
/// - `source_positions`, `source_triangles`: the detailed surface.
/// - `source_normals`: `9 * source_triangle_count` numbers, the normal of
///   each corner of each of its triangles: that of the face where it is
///   shaded flat.
/// - `width`, `height`: the size of the texture in texels.
/// - `reach`: how far from the target the source is looked for.
/// - `padding`: texels filled round the faces from their neighbours.
/// - `green_down`: 0 for a green that looks up the texture (OpenGL: Blender,
///   Unity), anything else for one that looks down (DirectX: Unreal).
/// - `samples`: readings a side of each texel, of which it holds the mean, 1
///   to 8; 1 reads it once, at its centre.
///
/// Returns a handle to free with [`openclare_baked_free`], never null.
///
/// # Safety
///
/// Each pointer must be valid for the number of elements said of it, for
/// the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_bake_normal(
    positions: *const f32,
    normals: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    uvs: *const f32,
    corner_normals: *const f32,
    corner_tangents: *const f32,
    triangle_count: usize,
    source_positions: *const f32,
    source_vertex_count: usize,
    source_triangles: *const u32,
    source_normals: *const f32,
    source_triangle_count: usize,
    width: u32,
    height: u32,
    reach: f32,
    padding: u32,
    green_down: i32,
    samples: u32,
) -> *mut OpenclareBaked {
    baking(width, height, || {
        if corner_normals.is_null() || source_normals.is_null() {
            return Err("the normals of the corners are missing".into());
        }
        // SAFETY: null, or as long as the caller says.
        let (target, source) = unsafe {
            (
                BakeTarget::read(positions, normals, vertex_count, triangles, uvs, triangle_count)?,
                surface_of(source_positions, source_vertex_count, source_triangles, source_triangle_count)?,
            )
        };
        let (corners, of_source) =
            // SAFETY: not null, and as long as the caller says.
            unsafe { (corner_vectors(corner_normals, triangle_count), corner_vectors(source_normals, source_triangle_count)) };
        let tangents: Option<Vec<[Tangent; 3]>> = (!corner_tangents.is_null()).then(|| {
            // SAFETY: not null, and as long as the caller says.
            unsafe { std::slice::from_raw_parts(corner_tangents, 12 * triangle_count) }
                .chunks_exact(12)
                .map(|c| {
                    [0, 4, 8].map(|k| Tangent {
                        along: Vec3::new(c[k] as f64, c[k + 1] as f64, c[k + 2] as f64),
                        sign: c[k + 3] as f64,
                    })
                })
                .collect()
        });
        let baked = openclare::bake::normal_map(
            &target.view(),
            &Shading { normals: &corners, tangents: tangents.as_deref() },
            &source,
            &of_source,
            width as usize,
            height as usize,
            reach as f64,
            padding as usize,
            if green_down == 0 { Green::Up } else { Green::Down },
            samples as usize,
        )
        .map_err(|error| error.to_string())?;
        Ok((baked.colours.into_flattened(), baked.covered, baked.astray, String::new()))
    })
}

/// The target of a bake, out of the flat arrays of the caller.
struct BakeTarget {
    positions: Vec<Vec3>,
    normals: Vec<Vec3>,
    triangles: Vec<[u32; 3]>,
    uvs: Vec<[[f64; 2]; 3]>,
}

impl BakeTarget {
    /// # Safety
    ///
    /// Each pointer is null or valid for the number of elements
    /// [`openclare_bake_height`] says of it.
    unsafe fn read(
        positions: *const f32,
        normals: *const f32,
        vertex_count: usize,
        triangles: *const u32,
        uvs: *const f32,
        triangle_count: usize,
    ) -> Result<Self, String> {
        if normals.is_null() || uvs.is_null() {
            return Err("the mesh arrays are missing".into());
        }
        // SAFETY: null, or as long as the caller says.
        let surface = unsafe { surface_of(positions, vertex_count, triangles, triangle_count) }?;
        // SAFETY: not null, and as long as the caller says.
        let (normals, uvs) = unsafe {
            (std::slice::from_raw_parts(normals, 3 * vertex_count), std::slice::from_raw_parts(uvs, 6 * triangle_count))
        };
        let uvs = uvs.chunks_exact(6).map(|c| [0, 2, 4].map(|k| [c[k] as f64, c[k + 1] as f64])).collect();
        Ok(Self { positions: surface.positions, normals: vectors(normals), triangles: surface.triangles, uvs })
    }

    fn view(&self) -> openclare::bake::Target<'_> {
        openclare::bake::Target {
            positions: &self.positions,
            normals: &self.normals,
            triangles: &self.triangles,
            uvs: &self.uvs,
        }
    }
}

/// The surface of the flat arrays of the caller.
///
/// # Safety
///
/// Each pointer is null or valid for three numbers per vertex or triangle.
unsafe fn surface_of(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
) -> Result<TriMesh, String> {
    if positions.is_null() || triangles.is_null() {
        return Err("the mesh arrays are missing".into());
    }
    // SAFETY: not null, and as long as the caller says.
    let (positions, triangles) = unsafe {
        (
            std::slice::from_raw_parts(positions, 3 * vertex_count),
            std::slice::from_raw_parts(triangles, 3 * triangle_count),
        )
    };
    let triangles = triangles_within(triangles, vertex_count)
        .map_err(|beyond| format!("a triangle names vertex {beyond}, of {vertex_count} vertices"))?;
    Ok(TriMesh { positions: vectors(positions), triangles })
}

/// Three vectors per triangle.
///
/// # Safety
///
/// `at` must be valid for nine numbers per triangle.
unsafe fn corner_vectors(at: *const f32, triangle_count: usize) -> Vec<[Vec3; 3]> {
    // SAFETY: as long as the caller says.
    unsafe { std::slice::from_raw_parts(at, 9 * triangle_count) }
        .chunks_exact(9)
        .map(|c| [0, 3, 6].map(|k| Vec3::new(c[k] as f64, c[k + 1] as f64, c[k + 2] as f64)))
        .collect()
}

/// A handle on what `bake` makes for a texture of `width` by `height`: its
/// numbers, the texels covered, those gone astray, and more lines for the
/// report; or on why it made nothing.
fn baking(
    width: u32,
    height: u32,
    bake: impl FnOnce() -> Result<(Vec<f32>, usize, usize, String), String>,
) -> *mut OpenclareBaked {
    let clock = Instant::now();
    let failed =
        |message: String| OpenclareBaked { values: Vec::new(), error: text(message), report: CString::default() };
    let baked = match catch_unwind(AssertUnwindSafe(bake)) {
        Ok(Ok((values, covered, astray, more))) => {
            let seconds = clock.elapsed().as_secs_f64();
            let report = format!(
                "width = {width}\nheight = {height}\ncovered = {covered}\nastray = {astray}\n{more}seconds = {seconds:.3}\n"
            );
            OpenclareBaked { values, error: CString::default(), report: text(report) }
        }
        Ok(Err(message)) => failed(message),
        Err(_) => failed("openclare failed unexpectedly while baking".into()),
    };
    Box::into_raw(Box::new(baked))
}

/// 1 if there is a texture, 0 if not or if `baked` is null.
///
/// # Safety
///
/// `baked` must be null or a handle from [`openclare_bake_height`] or
/// [`openclare_bake_normal`] not yet freed; the same goes for every function
/// below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_baked_ok(baked: *const OpenclareBaked) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { baked.as_ref() }.is_some_and(|baked| baked.error.as_bytes().is_empty()) as i32
}

/// Why there is no texture; empty if there is one. Valid until freed.
///
/// # Safety
///
/// See [`openclare_baked_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_baked_error(baked: *const OpenclareBaked) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { baked.as_ref() } {
        Some(baked) => baked.error.as_ptr(),
        None => c"no result".as_ptr(),
    }
}

/// What happened, as `key = value` lines: texels covered, texels where the
/// source was not found along the normal, least and greatest height (of a
/// bake of heights), seconds. Valid until freed.
///
/// # Safety
///
/// See [`openclare_baked_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_baked_report(baked: *const OpenclareBaked) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { baked.as_ref() } {
        Some(baked) => baked.report.as_ptr(),
        None => c"".as_ptr(),
    }
}

/// Copies the texture, row after row from the bottom: `width * height`
/// heights; or, of a bake of normals, `3 * width * height` numbers, the red,
/// green and blue of each texel from 0 to 1, where (0.5, 0.5, 1) is the
/// normal of the target. Not numbers where no face of the target lies.
///
/// # Safety
///
/// See [`openclare_baked_ok`]; `values` must have room for them.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_baked_copy(baked: *const OpenclareBaked, values: *mut f32) {
    // SAFETY: null or a live handle, by contract.
    let Some(baked) = (unsafe { baked.as_ref() }) else { return };
    if values.is_null() {
        return;
    }
    // SAFETY: room for as many as the texture has, by contract.
    unsafe { std::slice::from_raw_parts_mut(values, baked.values.len()) }.copy_from_slice(&baked.values);
}

/// # Safety
///
/// `baked` must be null or a handle from [`openclare_bake_height`] or
/// [`openclare_bake_normal`] not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_baked_free(baked: *mut OpenclareBaked) {
    if !baked.is_null() {
        // SAFETY: made by `Box::into_raw` in `baking`.
        drop(unsafe { Box::from_raw(baked) });
    }
}

/// What a call to [`openclare_project_level`] gives back.
pub struct OpenclareLevel {
    positions: Vec<f32>,
    status: Vec<u8>,
    /// Per cage face, when the cage faces were given and the level measured.
    missing: Vec<f32>,
    verdict: Vec<u8>,
    /// Empty when all went well.
    error: CString,
    /// What happened, as `key = value` lines.
    report: CString,
}

impl OpenclareLevel {
    /// The handle of a level placed.
    fn placed(placed: &openclare::level::Placed) -> Self {
        let faces = placed.faces.as_ref();
        Self {
            positions: placed.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect(),
            status: placed.status.iter().map(|&s| s as u8).collect(),
            missing: faces.map_or_else(Vec::new, |f| f.missing.iter().map(|&m| m as f32).collect()),
            verdict: faces.map_or_else(Vec::new, |f| f.verdict.iter().map(|&v| v as u8).collect()),
            error: CString::default(),
            report: text(placed.report()),
        }
    }
}

/// Places a subdivision level on its source: each vertex onto the side of
/// the source that faces its way, no farther than its reach, a vertex
/// inside a creased line onto the source's hard edges, faces that fold
/// taken back (the guarded projection of the Multires, PRO #6).
///
/// - `positions`: `3 * vertex_count` numbers, the level as the subdivision
///   left it.
/// - `quads`: `4 * quad_count` indices of its vertices.
/// - `crease_edges`: `2 * crease_count` indices, the creased edges of the
///   level, and `crease_weights` their `crease_count` weights; both may be
///   null when `crease_count` is 0.
/// - `cage_face`: `quad_count` indices, for each face of the level the face
///   of the cage it was subdivided from, of `cage_face_count`; or null.
///   Given, the missing detail is also measured over each cage face, and
///   each told what it calls for ([`openclare_level_copy_missing`],
///   [`openclare_level_copy_verdict`]).
/// - `previous_missing`: `cage_face_count` numbers, what
///   [`openclare_level_copy_missing`] gave for the level below; or null, for
///   the first level.
/// - `source_positions`, `source_triangles`: the source.
/// - `settings`: `key = value` lines (reach, far, stretch, hug, tilt,
///   crease_angle, samples, seed, target, stall, stuck), or null for the
///   defaults.
///
/// Returns a handle to free with [`openclare_level_free`], never null.
///
/// # Safety
///
/// Each pointer must be valid for the number of elements said of it, and
/// `settings` null or a text ending in a nul, for the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_project_level(
    positions: *const f32,
    vertex_count: usize,
    quads: *const u32,
    quad_count: usize,
    crease_edges: *const u32,
    crease_weights: *const f32,
    crease_count: usize,
    cage_face: *const u32,
    cage_face_count: usize,
    previous_missing: *const f32,
    source_positions: *const f32,
    source_vertex_count: usize,
    source_triangles: *const u32,
    source_triangle_count: usize,
    settings: *const c_char,
) -> *mut OpenclareLevel {
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<OpenclareLevel, String> {
        if positions.is_null() || quads.is_null() || source_positions.is_null() || source_triangles.is_null() {
            return Err("the mesh arrays are missing".into());
        }
        if crease_count > 0 && (crease_edges.is_null() || crease_weights.is_null()) {
            return Err("the crease arrays are missing".into());
        }
        // SAFETY: not null, and as long as the caller says.
        let level = unsafe { level_of(positions, vertex_count, quads, quad_count) };
        // SAFETY: not null when there are any, and as long as the caller says.
        let creases = unsafe { creases_of(crease_edges, crease_weights, crease_count) };
        // SAFETY: not null, and as long as the caller says.
        let source = unsafe {
            TriMesh {
                positions: vectors(read(source_positions, 3 * source_vertex_count)),
                triangles: triangles_within(read(source_triangles, 3 * source_triangle_count), source_vertex_count)
                    .map_err(|beyond| {
                        format!("a triangle of the source names vertex {beyond}, of {source_vertex_count} vertices")
                    })?,
            }
        };
        // SAFETY: null or a text ending in a nul, by contract.
        let settings = unsafe { level_settings(settings)? };
        // SAFETY: null, or as long as the caller says.
        let face_of = if cage_face.is_null() { None } else { Some(unsafe { read(cage_face, quad_count) }) };
        let previous: Option<Vec<f64>> = (!previous_missing.is_null())
            // SAFETY: not null, and as long as the caller says.
            .then(|| unsafe { read(previous_missing, cage_face_count) }.iter().map(|&m| m as f64).collect());
        if previous.is_some() && face_of.is_none() {
            return Err("the level below is measured over cage faces, but none are named".into());
        }
        let cage = face_of.as_ref().map(|face_of| openclare::level::Cage {
            face_of,
            faces: cage_face_count,
            previous: previous.as_deref(),
        });
        let placed = openclare::level::place_on_cage(&level, &creases, &source, &settings, cage.as_ref())
            .map_err(|e| e.to_string())?;
        Ok(OpenclareLevel::placed(&placed))
    }));
    let failed = |message: String| OpenclareLevel {
        positions: Vec::new(),
        status: Vec::new(),
        missing: Vec::new(),
        verdict: Vec::new(),
        error: text(message),
        report: CString::default(),
    };
    let level = match outcome {
        Ok(Ok(level)) => level,
        Ok(Err(message)) => failed(message),
        Err(_) => failed("openclare failed unexpectedly while placing the level".into()),
    };
    Box::into_raw(Box::new(level))
}

/// A level of `quad_count` quads of `vertex_count` vertices.
///
/// # Safety
///
/// Not null, and as long as the counts say.
unsafe fn level_of(positions: *const f32, vertex_count: usize, quads: *const u32, quad_count: usize) -> PolyMesh {
    // SAFETY: as the caller vouches.
    let (coordinates, corners) = unsafe { (read(positions, 3 * vertex_count), read(quads, 4 * quad_count)) };
    PolyMesh { positions: vectors(coordinates), faces: corners.chunks_exact(4).map(<[u32]>::to_vec).collect() }
}

/// The creased edges of a level, two vertices each, with their weights.
///
/// # Safety
///
/// Not null when `count` is not 0, and as long as it says.
unsafe fn creases_of(edges: *const u32, weights: *const f32, count: usize) -> Vec<([u32; 2], f64)> {
    // SAFETY: as the caller vouches.
    let (ends, weights) = unsafe { (read(edges, 2 * count), read(weights, count)) };
    ends.chunks_exact(2).zip(weights).map(|(e, &w)| ([e[0], e[1]], w as f64)).collect()
}

/// The settings of a level from their `key = value` lines; the defaults for
/// null.
///
/// # Safety
///
/// `settings` must be null or a text ending in a nul.
unsafe fn level_settings(settings: *const c_char) -> Result<openclare::level::Settings, String> {
    if settings.is_null() {
        return Ok(Default::default());
    }
    // SAFETY: a text ending in a nul, as the caller vouches.
    let text = unsafe { CStr::from_ptr(settings) }.to_str().map_err(|_| "the settings are not UTF-8")?;
    text.parse().map_err(|e: openclare::Error| e.to_string())
}

/// 1 if the level was placed, 0 if not or if `level` is null.
///
/// # Safety
///
/// `level` must be null or a handle from [`openclare_project_level`] not
/// yet freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_ok(level: *const OpenclareLevel) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { level.as_ref() }.is_some_and(|level| level.error.as_bytes().is_empty()) as i32
}

/// Why the level was not placed; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_level_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_error(level: *const OpenclareLevel) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { level.as_ref() } {
        Some(level) => level.error.as_ptr(),
        None => c"no result".as_ptr(),
    }
}

/// What happened, as `key = value` lines: the count of vertices in each
/// status, the missing detail and stretched edges of the level once placed
/// (unless `samples = 0`), seconds. Valid until freed.
///
/// # Safety
///
/// See [`openclare_level_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_report(level: *const OpenclareLevel) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { level.as_ref() } {
        Some(level) => level.report.as_ptr(),
        None => c"".as_ptr(),
    }
}

/// Copies where the vertices now are, 3 numbers each, in the order given.
///
/// # Safety
///
/// See [`openclare_level_ok`]; `positions` must have room for them.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_copy_positions(level: *const OpenclareLevel, positions: *mut f32) {
    // SAFETY: null or a live handle, by contract.
    let Some(level) = (unsafe { level.as_ref() }) else { return };
    if !positions.is_null() {
        // SAFETY: room for them, by contract.
        unsafe { std::slice::from_raw_parts_mut(positions, level.positions.len()) }.copy_from_slice(&level.positions);
    }
}

/// Copies what became of each vertex, one number each: 0 moved, 1 onto a
/// hard edge, 2 stopped by the reach, 3 nothing found, 4 taken back, 5 held.
///
/// # Safety
///
/// See [`openclare_level_ok`]; `status` must have room for them.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_copy_status(level: *const OpenclareLevel, status: *mut u8) {
    // SAFETY: null or a live handle, by contract.
    let Some(level) = (unsafe { level.as_ref() }) else { return };
    if !status.is_null() {
        // SAFETY: room for them, by contract.
        unsafe { std::slice::from_raw_parts_mut(status, level.status.len()) }.copy_from_slice(&level.status);
    }
}

/// Copies what the level misses of the source over each cage face, one
/// number each, in percent of the diagonal of the source's bounding box:
/// the 99th percentile of the distances from the points spread on the
/// source closest to that face's part of the level, 0 where no point is.
/// Copies nothing when no cage faces were given or nothing was measured
/// (`samples = 0`).
///
/// # Safety
///
/// See [`openclare_level_ok`]; `missing` must have room for
/// `cage_face_count` numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_copy_missing(level: *const OpenclareLevel, missing: *mut f32) {
    // SAFETY: null or a live handle, by contract.
    let Some(level) = (unsafe { level.as_ref() }) else { return };
    if !missing.is_null() && !level.missing.is_empty() {
        // SAFETY: room for them, by contract.
        unsafe { std::slice::from_raw_parts_mut(missing, level.missing.len()) }.copy_from_slice(&level.missing);
    }
}

/// Copies what each cage face calls for, a byte each: 0 its part of the
/// level misses less than the target; 1 above it and still gaining, another
/// level helps; 2 above it and no longer gaining, or its vertices found
/// little of the source: more quads round it in the cage. Copies nothing
/// when [`openclare_level_copy_missing`] does not.
///
/// # Safety
///
/// See [`openclare_level_ok`]; `verdict` must have room for
/// `cage_face_count` bytes.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_copy_verdict(level: *const OpenclareLevel, verdict: *mut u8) {
    // SAFETY: null or a live handle, by contract.
    let Some(level) = (unsafe { level.as_ref() }) else { return };
    if !verdict.is_null() && !level.verdict.is_empty() {
        // SAFETY: room for them, by contract.
        unsafe { std::slice::from_raw_parts_mut(verdict, level.verdict.len()) }.copy_from_slice(&level.verdict);
    }
}

/// Frees a handle from [`openclare_project_level`].
///
/// # Safety
///
/// `level` must be null or a handle from [`openclare_project_level`] not
/// yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_level_free(level: *mut OpenclareLevel) {
    if !level.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_project_level`.
        drop(unsafe { Box::from_raw(level) });
    }
}

/// What a call to [`openclare_analyse`] gives back: a shape measured once,
/// to be asked as often as wanted how many quads a largest and a smallest
/// quad make of it.
pub struct OpenclareAnalysis {
    analysis: Option<openclare::Analysis>,
    vertices: usize,
    /// Empty when all went well.
    error: CString,
}

/// Measures what a shape calls for, without meshing it.
///
/// - `positions`: `3 * vertex_count` numbers; `triangles`: `3 *
///   triangle_count` indices of vertices.
/// - `preset`, `settings`: as for [`openclare_remesh`], null for none. The
///   adaptivity, the quads round a thin part and the contrast of the paint
///   count; the target does not.
/// - `density`: null, or one weight per vertex, from 0 to 1.
///
/// Returns a handle to free with [`openclare_analysis_free`], never null.
///
/// # Safety
///
/// Each pointer must be null where allowed, or valid for the number of
/// elements said of it, for the time of the call; text NUL-terminated.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analyse(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    preset: *const c_char,
    settings: *const c_char,
    density: *const f32,
) -> *mut OpenclareAnalysis {
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::Analysis, String> {
        if positions.is_null() || triangles.is_null() {
            return Err("the mesh arrays are missing".into());
        }
        // SAFETY: not null, and as long as the caller says.
        let coordinates = unsafe { std::slice::from_raw_parts(positions, 3 * vertex_count) };
        // SAFETY: likewise.
        let indices = unsafe { std::slice::from_raw_parts(triangles, 3 * triangle_count) };
        if let Some(&beyond) = indices.iter().find(|&&v| v as usize >= vertex_count) {
            return Err(format!("a triangle names vertex {beyond}, of {vertex_count} vertices"));
        }
        let input = TriMesh {
            positions: vectors(coordinates),
            triangles: indices.chunks_exact(3).map(|t| [t[0], t[1], t[2]]).collect(),
        };
        let painted: Option<Vec<f64>> = (!density.is_null()).then(|| {
            // SAFETY: one weight per vertex, as documented.
            unsafe { std::slice::from_raw_parts(density, vertex_count) }.iter().map(|&weight| weight as f64).collect()
        });
        let read = |pointer: *const c_char, what: &str| -> Result<Option<String>, String> {
            if pointer.is_null() {
                return Ok(None);
            }
            // SAFETY: NUL-terminated, as documented.
            let text = unsafe { CStr::from_ptr(pointer) };
            text.to_str().map(|text| Some(text.to_string())).map_err(|_| format!("the {what} is not valid UTF-8"))
        };
        let mut config = match read(preset, "preset name")? {
            Some(name) if !name.is_empty() => {
                RemeshConfig::preset(&name, RemeshConfig::default().target).map_err(|error| error.to_string())?
            }
            _ => RemeshConfig::default(),
        };
        if let Some(lines) = read(settings, "settings")? {
            let (chain, lines) = chain_of(&lines)?;
            config.apply_text(&lines).map_err(|error| error.to_string())?;
            config.chain = chain;
        }
        let guides = Guides { density: painted.as_deref(), ..Default::default() };
        openclare::Analysis::of(&input, &guides, &config).map_err(|error| error.to_string())
    }));
    let (analysis, error) = match outcome {
        Ok(Ok(analysis)) => (Some(analysis), CString::default()),
        Ok(Err(message)) => (None, text(message)),
        Err(_) => (None, text("openclare failed unexpectedly while analysing".to_string())),
    };
    Box::into_raw(Box::new(OpenclareAnalysis { analysis, vertices: vertex_count, error }))
}

/// 1 if the shape was analysed, 0 if not or if `analysis` is null.
///
/// # Safety
///
/// `analysis` must be null or a handle from [`openclare_analyse`] not yet
/// freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_ok(analysis: *const OpenclareAnalysis) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { analysis.as_ref() }.is_some_and(|analysis| analysis.analysis.is_some()) as i32
}

/// Why the shape could not be analysed; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_analysis_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_error(analysis: *const OpenclareAnalysis) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { analysis.as_ref() } {
        Some(analysis) => analysis.error.as_ptr(),
        None => c"no analysis".as_ptr(),
    }
}

/// The smallest quad to go with `largest`, written to `smallest`. Returns
/// 1, or 0 when there is no analysis or `largest` is not a size.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `smallest` must be valid.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_smallest(
    analysis: *const OpenclareAnalysis,
    largest: f64,
    smallest: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(analysis) = (unsafe { analysis.as_ref() }).and_then(|analysis| analysis.analysis.as_ref()) else {
        return 0;
    };
    if smallest.is_null() || !(largest > 0.0 && largest.is_finite()) {
        return 0;
    }
    let Ok(least) = catch_unwind(AssertUnwindSafe(|| analysis.smallest_for(largest))) else { return 0 };
    // SAFETY: valid, by contract.
    unsafe { *smallest = least };
    1
}

/// A largest and a smallest quad that make about `quads` quads, written to
/// `largest` and `smallest`. Returns 1, or 0 when there is no analysis or
/// `quads` is not a number of quads.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `largest` and `smallest` must be valid.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_proposal_for(
    analysis: *const OpenclareAnalysis,
    quads: f64,
    largest: *mut f64,
    smallest: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(analysis) = (unsafe { analysis.as_ref() }).and_then(|analysis| analysis.analysis.as_ref()) else {
        return 0;
    };
    if largest.is_null() || smallest.is_null() {
        return 0;
    }
    let Ok(Some((proposed, least))) = catch_unwind(AssertUnwindSafe(|| analysis.proposal_for(quads))) else {
        return 0;
    };
    // SAFETY: valid, by contract.
    unsafe { (*largest, *smallest) = (proposed, least) };
    1
}

/// The share of the surface on thin parts at the scale of `largest`, to
/// `share`, and the share of those that get the quads round them asked for
/// with `smallest` for the smallest quad, to `served`, both from 0 to 1.
/// Returns 1, or 0 when there is no analysis or the sizes are not
/// 0 < `smallest` <= `largest`.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `share` and `served` must be valid.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_thin(
    analysis: *const OpenclareAnalysis,
    largest: f64,
    smallest: f64,
    share: *mut f64,
    served: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(analysis) = (unsafe { analysis.as_ref() }).and_then(|analysis| analysis.analysis.as_ref()) else {
        return 0;
    };
    if share.is_null() || served.is_null() || !(smallest > 0.0 && largest >= smallest && largest.is_finite()) {
        return 0;
    }
    let Ok((on, kept)) = catch_unwind(AssertUnwindSafe(|| analysis.thin(largest, smallest))) else { return 0 };
    // SAFETY: valid, by contract.
    unsafe { (*share, *served) = (on, kept) };
    1
}

/// How many quads quads between `smallest` and `largest` make, written to
/// `quads`, and the share of the surface that calls for smaller ones, from
/// 0 to 1, to `below`. Returns 1, or 0 when there is no analysis.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `quads` and `below` must be valid.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_count(
    analysis: *const OpenclareAnalysis,
    largest: f64,
    smallest: f64,
    quads: *mut f64,
    below: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(analysis) = (unsafe { analysis.as_ref() }).and_then(|analysis| analysis.analysis.as_ref()) else {
        return 0;
    };
    if quads.is_null() || below.is_null() || !(smallest > 0.0 && largest >= smallest && largest.is_finite()) {
        return 0;
    }
    let made =
        catch_unwind(AssertUnwindSafe(|| (analysis.quads(largest, smallest), analysis.below(largest, smallest))));
    let Ok((made, under)) = made else { return 0 };
    // SAFETY: valid, by contract.
    unsafe { (*quads, *below) = (made, under) };
    1
}

/// For each vertex of the shape, the edge its quads would have with quads
/// between `smallest` and `largest`, to `sizes` (not a number for a piece
/// that could not be looked at), and 1 in `coarser` where its shape calls
/// for smaller quads than the smallest, 0 elsewhere. Returns 1, or 0 when
/// there is no analysis.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `sizes` and `coarser` must have room for
/// one number per vertex given to [`openclare_analyse`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_vertices(
    analysis: *const OpenclareAnalysis,
    largest: f64,
    smallest: f64,
    sizes: *mut f32,
    coarser: *mut u8,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(handle) = (unsafe { analysis.as_ref() }) else { return 0 };
    let Some(analysis) = handle.analysis.as_ref() else { return 0 };
    if sizes.is_null() || coarser.is_null() || !(smallest > 0.0 && largest >= smallest && largest.is_finite()) {
        return 0;
    }
    let Ok((at, under)) = catch_unwind(AssertUnwindSafe(|| analysis.at_vertices(largest, smallest))) else { return 0 };
    // SAFETY: room for one per vertex, by contract.
    let (sizes, coarser) = unsafe {
        (
            std::slice::from_raw_parts_mut(sizes, handle.vertices),
            std::slice::from_raw_parts_mut(coarser, handle.vertices),
        )
    };
    for (v, (size, below)) in at.into_iter().zip(under).enumerate().take(handle.vertices) {
        (sizes[v], coarser[v]) = (size as f32, below as u8);
    }
    1
}

/// For each vertex of the shape, the edge its quads would have with `quads`
/// quads asked for, as a number and not as sizes, to `sizes` (not a number
/// for a piece that could not be looked at). Returns 1, or 0 when there is
/// no analysis or `quads` is not a number of quads.
///
/// # Safety
///
/// See [`openclare_analysis_ok`]; `sizes` must have room for one number per
/// vertex given to [`openclare_analyse`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_vertices_for(
    analysis: *const OpenclareAnalysis,
    quads: f64,
    sizes: *mut f32,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    let Some(handle) = (unsafe { analysis.as_ref() }) else { return 0 };
    let Some(analysis) = handle.analysis.as_ref() else { return 0 };
    if sizes.is_null() || !(quads.is_finite() && quads > 0.0) {
        return 0;
    }
    let Ok(at) = catch_unwind(AssertUnwindSafe(|| analysis.at_vertices_for(quads))) else { return 0 };
    // SAFETY: room for one per vertex, by contract.
    let sizes = unsafe { std::slice::from_raw_parts_mut(sizes, handle.vertices) };
    for (v, size) in at.into_iter().enumerate().take(handle.vertices) {
        sizes[v] = size as f32;
    }
    1
}

/// # Safety
///
/// `analysis` must be null or a handle from [`openclare_analyse`] not yet
/// freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_analysis_free(analysis: *mut OpenclareAnalysis) {
    if !analysis.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_analyse`.
        drop(unsafe { Box::from_raw(analysis) });
    }
}

/// What a call to [`openclare_hard_edges`] gives back: the hard edges a
/// remesh would follow, and those it would leave out, found without
/// remeshing.
pub struct OpenclareHardEdges {
    kept: Vec<[u32; 2]>,
    left_out: Vec<[u32; 2]>,
    /// Empty when all went well.
    error: CString,
}

/// Finds the hard edges [`openclare_remesh`] would follow on a mesh with the
/// same arguments, by the same code and at the size of the quads it would
/// make, without remeshing: what a host shows of the angle of the hard edges
/// before a run.
///
/// - `positions`, `vertex_count`, `triangles`, `triangle_count`,
///   `corner_vertices`, `corner_count`, `density`, `preset`, `settings`: as
///   for [`openclare_remesh`]. The target, the angles, the adaptivity, the
///   quads round a thin part and the paint count, as they set the size of
///   the quads of each piece of the mesh.
///
/// The edges are given as two vertices of the mesh each. Kept: those sharper
/// than the angle of the hard edges (`edge_angle`) that still are at the
/// size of the quads, and those sharper than `crease_angle`; open borders,
/// which are always followed, are not among them. Left out: those sharper
/// than `edge_angle` between their two triangles that are not at the size
/// of the quads, the grain of a sculpt. Where the mesh had vertices at the
/// same place along a torn border, which the remesh welds, an edge names
/// one of them at each end.
///
/// Returns a handle to free with [`openclare_hard_edges_free`], never null.
///
/// # Safety
///
/// As for [`openclare_remesh`].
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_hard_edges(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    density: *const f32,
    preset: *const c_char,
    settings: *const c_char,
) -> *mut OpenclareHardEdges {
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::HardEdges, String> {
        // SAFETY: the caller vouches for the pointers and their lengths.
        unsafe {
            let input = mesh.read()?;
            let painted = mesh.painted(density);
            let config = config_of(preset, settings)?;
            let guides = Guides { density: painted.as_deref(), ..Default::default() };
            config.hard_edges(&input, &guides).map_err(|error| error.to_string())
        }
    }));
    Box::into_raw(Box::new(hard_edges_of(outcome)))
}

/// The handle of hard edges for what finding them came to.
fn hard_edges_of(outcome: std::thread::Result<Result<openclare::HardEdges, String>>) -> OpenclareHardEdges {
    match outcome {
        Ok(Ok(found)) => OpenclareHardEdges { kept: found.kept, left_out: found.left_out, error: CString::default() },
        Ok(Err(message)) => OpenclareHardEdges { kept: Vec::new(), left_out: Vec::new(), error: text(message) },
        Err(_) => OpenclareHardEdges {
            kept: Vec::new(),
            left_out: Vec::new(),
            error: text("openclare failed unexpectedly while finding the hard edges".to_string()),
        },
    }
}

/// One mesh whose hard edges are found again and again under other
/// settings, by [`openclare_hard_edge_finder_find`]: what depends on the
/// mesh alone is done once, and the size of the quads is not looked for
/// again for settings already met.
pub struct OpenclareHardEdgeFinder {
    /// None when the mesh could not be read.
    finder: Option<HardEdgeFinder>,
    vertex_count: usize,
    /// Empty when all went well.
    error: CString,
}

/// Takes in a mesh to find the hard edges of with
/// [`openclare_hard_edge_finder_find`], as [`openclare_hard_edges`] finds
/// them, and quicker when called more than once.
///
/// - `positions`, `vertex_count`, `triangles`, `triangle_count`,
///   `corner_vertices`, `corner_count`: as for [`openclare_remesh`]. They
///   are copied: the caller may free them on return.
///
/// Returns a handle to free with [`openclare_hard_edge_finder_free`], never
/// null. A handle is used by one thread at a time.
///
/// # Safety
///
/// As for [`openclare_remesh`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edge_finder(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
) -> *mut OpenclareHardEdgeFinder {
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    // SAFETY: the caller vouches for the pointers and their lengths.
    let outcome = catch_unwind(AssertUnwindSafe(|| unsafe { mesh.read() }));
    let (finder, error) = match outcome {
        Ok(Ok(input)) => (Some(HardEdgeFinder::new(input)), CString::default()),
        Ok(Err(message)) => (None, text(message)),
        Err(_) => (None, text("openclare failed unexpectedly while reading the mesh".to_string())),
    };
    Box::into_raw(Box::new(OpenclareHardEdgeFinder { finder, vertex_count, error }))
}

/// 1 if the mesh was read, 0 if not or if `finder` is null.
///
/// # Safety
///
/// `finder` must be null or a handle from [`openclare_hard_edge_finder`] not
/// yet freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edge_finder_ok(finder: *const OpenclareHardEdgeFinder) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { finder.as_ref() }.is_some_and(|finder| finder.finder.is_some()) as i32
}

/// Why the mesh could not be read; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_hard_edge_finder_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edge_finder_error(finder: *const OpenclareHardEdgeFinder) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { finder.as_ref() } {
        Some(finder) => finder.error.as_ptr(),
        None => c"no mesh".as_ptr(),
    }
}

/// Finds the hard edges of the mesh of `finder` under `preset` and
/// `settings`, with `density` (null, or one weight per vertex): what
/// [`openclare_hard_edges`] gives with the same mesh and arguments.
///
/// Returns a handle to free with [`openclare_hard_edges_free`], never null.
///
/// # Safety
///
/// See [`openclare_hard_edge_finder_ok`]; `density` and the texts as for
/// [`openclare_hard_edges`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edge_finder_find(
    finder: *mut OpenclareHardEdgeFinder,
    density: *const f32,
    preset: *const c_char,
    settings: *const c_char,
) -> *mut OpenclareHardEdges {
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::HardEdges, String> {
        // SAFETY: null or a live handle, by contract.
        let Some(finder) = (unsafe { finder.as_mut() }) else { return Err("no mesh".into()) };
        let vertex_count = finder.vertex_count;
        let Some(found) = finder.finder.as_mut() else {
            return Err(finder.error.to_string_lossy().into_owned());
        };
        // SAFETY: one weight per vertex, and texts null or NUL-terminated,
        // as the caller vouches.
        unsafe {
            let painted: Option<Vec<f64>> = (!density.is_null()).then(|| {
                std::slice::from_raw_parts(density, vertex_count).iter().map(|&weight| weight as f64).collect()
            });
            let config = config_of(preset, settings)?;
            let guides = Guides { density: painted.as_deref(), ..Default::default() };
            found.find(&guides, &config).map_err(|error| error.to_string())
        }
    }));
    Box::into_raw(Box::new(hard_edges_of(outcome)))
}

/// # Safety
///
/// `finder` must be null or a handle from [`openclare_hard_edge_finder`] not
/// yet freed, and no other thread may be using it.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edge_finder_free(finder: *mut OpenclareHardEdgeFinder) {
    if !finder.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_hard_edge_finder`.
        drop(unsafe { Box::from_raw(finder) });
    }
}

/// 1 if the hard edges were found, 0 if not or if `found` is null.
///
/// # Safety
///
/// `found` must be null or a handle from [`openclare_hard_edges`] not yet
/// freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_ok(found: *const OpenclareHardEdges) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { found.as_ref() }.is_some_and(|found| found.error.as_bytes().is_empty()) as i32
}

/// Why the hard edges could not be found; empty if they were. Valid until
/// freed.
///
/// # Safety
///
/// See [`openclare_hard_edges_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_error(found: *const OpenclareHardEdges) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { found.as_ref() } {
        Some(found) => found.error.as_ptr(),
        None => c"no hard edges".as_ptr(),
    }
}

/// How many edges a remesh would follow.
///
/// # Safety
///
/// See [`openclare_hard_edges_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_kept_count(found: *const OpenclareHardEdges) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { found.as_ref() }.map_or(0, |found| found.kept.len())
}

/// Writes the edges a remesh would follow, two vertices per edge, into
/// `vertices`.
///
/// # Safety
///
/// See [`openclare_hard_edges_ok`]; `vertices` must have room for twice
/// [`openclare_hard_edges_kept_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_copy_kept(found: *const OpenclareHardEdges, vertices: *mut u32) {
    // SAFETY: null or a live handle, by contract.
    let Some(found) = (unsafe { found.as_ref() }) else { return };
    // SAFETY: room as documented.
    unsafe { copy_edges(&found.kept, vertices) }
}

/// How many edges sharper than the angle a remesh would leave out.
///
/// # Safety
///
/// See [`openclare_hard_edges_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_left_out_count(found: *const OpenclareHardEdges) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { found.as_ref() }.map_or(0, |found| found.left_out.len())
}

/// Writes the edges sharper than the angle a remesh would leave out, two
/// vertices per edge, into `vertices`.
///
/// # Safety
///
/// See [`openclare_hard_edges_ok`]; `vertices` must have room for twice
/// [`openclare_hard_edges_left_out_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_copy_left_out(found: *const OpenclareHardEdges, vertices: *mut u32) {
    // SAFETY: null or a live handle, by contract.
    let Some(found) = (unsafe { found.as_ref() }) else { return };
    // SAFETY: room as documented.
    unsafe { copy_edges(&found.left_out, vertices) }
}

/// # Safety
///
/// `found` must be null or a handle from [`openclare_hard_edges`] not yet
/// freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_hard_edges_free(found: *mut OpenclareHardEdges) {
    if !found.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_hard_edges`.
        drop(unsafe { Box::from_raw(found) });
    }
}

/// What a call to [`openclare_reflection_check`] gives back: the faults of a
/// cage under Catmull-Clark, worst first, or why there are none.
pub struct OpenclareReflection {
    check: openclare::reflection::Check,
    /// Empty when all went well.
    error: CString,
}

/// The kinds of fault [`openclare_reflection_copy_faults`] writes, in the
/// order of `openclare::reflection::Kind`.
pub const OPENCLARE_FAULT_DEGENERATE: u8 = 0;
pub const OPENCLARE_FAULT_FOLDED: u8 = 1;
pub const OPENCLARE_FAULT_NOT_FLAT: u8 = 2;
pub const OPENCLARE_FAULT_PINCH: u8 = 3;
pub const OPENCLARE_FAULT_CURVED_POLE: u8 = 4;
pub const OPENCLARE_FAULT_THIN: u8 = 5;

/// The reflection check of a cage: what of it will make a reflection pinch
/// or wobble once Catmull-Clark subdivides it, fault by fault, worst first
/// (see `openclare::reflection`). Angles are measured on the cage, not on
/// the subdivided surface.
///
/// - `positions`: `3 * vertex_count` numbers.
/// - `face_sizes`: the number of corners of each of `face_count` faces;
///   `corner_vertices`: the vertex of each corner, `corner_count` of them,
///   face after face, as Blender keeps its polygons.
/// - `crease_edges`: `2 * crease_count` vertices, two per edge, and
///   `crease_weights` one weight from 0 to 1 per edge; both null, and
///   `crease_count` 0, for none: only the borders are then sharp.
/// - `flat_tolerance` (a share of the radius of a face), `angle_tolerance`
///   (degrees) and `thin_ratio`: the thresholds of what counts as a fault;
///   a negative or non-finite one takes its default (0.002, 1, 0.15).
///
/// Returns a handle to free with [`openclare_reflection_free`], never null.
///
/// # Safety
///
/// Each pointer must be null where allowed, or valid for the number of
/// elements said of it, for the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_reflection_check(
    positions: *const f32,
    vertex_count: usize,
    face_sizes: *const u32,
    face_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    crease_edges: *const u32,
    crease_weights: *const f32,
    crease_count: usize,
    flat_tolerance: f64,
    angle_tolerance: f64,
    thin_ratio: f64,
) -> *mut OpenclareReflection {
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::reflection::Check, String> {
        // SAFETY: as the caller says.
        let (mesh, creases) = unsafe {
            read_cage(
                positions,
                vertex_count,
                face_sizes,
                face_count,
                corner_vertices,
                corner_count,
                crease_edges,
                crease_weights,
                crease_count,
            )?
        };
        let settings = check_settings(flat_tolerance, angle_tolerance, thin_ratio);
        Ok(openclare::reflection::check(&mesh, &creases, &settings))
    }));
    let (check, error) = match outcome {
        Ok(Ok(check)) => (check, CString::default()),
        Ok(Err(message)) => (Default::default(), text(message)),
        Err(_) => (Default::default(), text("openclare failed unexpectedly while checking".to_string())),
    };
    Box::into_raw(Box::new(OpenclareReflection { check, error }))
}

/// 1 if the cage was checked, 0 if not or if `reflection` is null.
///
/// # Safety
///
/// `reflection` must be null or a handle from [`openclare_reflection_check`]
/// not yet freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_ok(reflection: *const OpenclareReflection) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { reflection.as_ref() }.is_some_and(|reflection| reflection.error.as_bytes().is_empty()) as i32
}

/// Why the cage could not be checked; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_reflection_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_error(reflection: *const OpenclareReflection) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { reflection.as_ref() } {
        Some(reflection) => reflection.error.as_ptr(),
        None => c"no reflection check".as_ptr(),
    }
}

/// How many faults were found.
///
/// # Safety
///
/// See [`openclare_reflection_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_fault_count(reflection: *const OpenclareReflection) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { reflection.as_ref() }.map_or(0, |reflection| reflection.check.faults.len())
}

/// How many poles were looked at, on a curved zone or not.
///
/// # Safety
///
/// See [`openclare_reflection_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_pole_count(reflection: *const OpenclareReflection) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { reflection.as_ref() }.map_or(0, |reflection| reflection.check.poles)
}

/// How many parts (corners and edges of faces) the faults name in all.
///
/// # Safety
///
/// See [`openclare_reflection_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_part_count(reflection: *const OpenclareReflection) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { reflection.as_ref() }.map_or(0, |reflection| reflection.check.faults.iter().map(|f| f.parts.len()).sum())
}

/// Writes the faults, worst first, one number per fault into each array
/// that is not null:
///
/// - `kinds`: [`OPENCLARE_FAULT_DEGENERATE`] (0) for a face of no area,
///   [`OPENCLARE_FAULT_FOLDED`] (1) for corner quads that fold,
///   [`OPENCLARE_FAULT_NOT_FLAT`] (2), [`OPENCLARE_FAULT_PINCH`] (3),
///   [`OPENCLARE_FAULT_CURVED_POLE`] (4) for a pole on a curved zone,
///   [`OPENCLARE_FAULT_THIN`] (5) for thin corner quads;
/// - `elements`: 0 for a face, 1 for a vertex; `indices`: which one;
/// - `sides`: the sides of the face, or the valence of the vertex;
///   `counts`: how many of its parts the fault concerns;
/// - `values`: the number that ranks it, an angle in degrees for kinds 2, 3
///   and 4, the smallest triangle (centre, edge) over the mean one for 1
///   and 5, 0 for 0.
///
/// # Safety
///
/// See [`openclare_reflection_ok`]; each array not null must have room for
/// [`openclare_reflection_fault_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_copy_faults(
    reflection: *const OpenclareReflection,
    kinds: *mut u8,
    elements: *mut u8,
    indices: *mut u32,
    sides: *mut u32,
    counts: *mut u32,
    values: *mut f64,
) {
    use openclare::reflection::Element;
    // SAFETY: null or a live handle, by contract.
    let Some(reflection) = (unsafe { reflection.as_ref() }) else { return };
    for (i, fault) in reflection.check.faults.iter().enumerate() {
        let (element, index) = match fault.at {
            Element::Face(f) => (0, f),
            Element::Vertex(v) => (1, v),
        };
        // SAFETY: room for one number per fault in each array not null.
        unsafe {
            write(kinds, i, fault.kind as u8);
            write(elements, i, element);
            write(indices, i, index);
            write(sides, i, fault.sides as u32);
            write(counts, i, fault.count as u32);
            write(values, i, fault.value);
        }
    }
}

/// Writes where each fault is to be drawn, into each array that is not
/// null: `centres` and `normals`, three numbers per fault (the centre of the
/// face or the vertex; the unit normal of the face or the mean one round the
/// vertex, zero for a degenerate face); `inner` and `radius`, one per fault
/// (for a face, the distance from its centre to its nearest edge and to its
/// furthest vertex; for a vertex, the mean length of its edges, twice).
///
/// # Safety
///
/// See [`openclare_reflection_ok`]; `centres` and `normals`, if not null,
/// must have room for three times [`openclare_reflection_fault_count`]
/// numbers, `inner` and `radius` for that count.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_copy_frames(
    reflection: *const OpenclareReflection,
    centres: *mut f32,
    normals: *mut f32,
    inner: *mut f32,
    radius: *mut f32,
) {
    // SAFETY: null or a live handle, by contract.
    let Some(reflection) = (unsafe { reflection.as_ref() }) else { return };
    for (i, fault) in reflection.check.faults.iter().enumerate() {
        let frame = &fault.frame;
        let (centre, normal) = (frame.centre.to_array(), frame.normal.to_array());
        // SAFETY: room as documented in each array not null.
        unsafe {
            for axis in 0..3 {
                write(centres, 3 * i + axis, centre[axis] as f32);
                write(normals, 3 * i + axis, normal[axis] as f32);
            }
            write(inner, i, frame.inner as f32);
            write(radius, i, frame.radius as f32);
        }
    }
}

/// Writes the parts of the faces at fault: `offsets`, fault count + 1
/// numbers, the parts of fault `i` being those from `offsets[i]` to
/// `offsets[i + 1]`; then for each part, its kind in `part_kinds` (0 a
/// corner, 1 an edge) and its place in the face in `part_indices` (corner
/// `k` is the face's vertex `k`; edge `k` runs from its vertex `k` to its
/// vertex `k + 1`). Any array may be null.
///
/// # Safety
///
/// See [`openclare_reflection_ok`]; `offsets` must have room for
/// [`openclare_reflection_fault_count`] + 1 numbers, `part_kinds` and
/// `part_indices` for [`openclare_reflection_part_count`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_copy_parts(
    reflection: *const OpenclareReflection,
    offsets: *mut u32,
    part_kinds: *mut u8,
    part_indices: *mut u32,
) {
    use openclare::reflection::Part;
    // SAFETY: null or a live handle, by contract.
    let Some(reflection) = (unsafe { reflection.as_ref() }) else { return };
    let mut at = 0;
    for (i, fault) in reflection.check.faults.iter().enumerate() {
        // SAFETY: room as documented in each array not null.
        unsafe { write(offsets, i, at as u32) };
        for part in &fault.parts {
            let (kind, index) = match *part {
                Part::Corner(k) => (0, k),
                Part::Edge(k) => (1, k),
            };
            // SAFETY: likewise.
            unsafe {
                write(part_kinds, at, kind);
                write(part_indices, at, index);
            }
            at += 1;
        }
    }
    // SAFETY: likewise.
    unsafe { write(offsets, reflection.check.faults.len(), at as u32) };
}

/// # Safety
///
/// `reflection` must be null or a handle from [`openclare_reflection_check`]
/// not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_reflection_free(reflection: *mut OpenclareReflection) {
    if !reflection.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_reflection_check`.
        drop(unsafe { Box::from_raw(reflection) });
    }
}

/// A cage from the flat arrays of [`openclare_reflection_check`] and
/// [`openclare_reflection_repair`], checked.
///
/// # Safety
///
/// Each pointer null where its count is 0, or valid for the number of
/// elements said of it.
#[allow(clippy::too_many_arguments)]
unsafe fn read_cage(
    positions: *const f32,
    vertex_count: usize,
    face_sizes: *const u32,
    face_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    crease_edges: *const u32,
    crease_weights: *const f32,
    crease_count: usize,
) -> Result<(PolyMesh, Vec<([u32; 2], f64)>), String> {
    if (positions.is_null() && vertex_count > 0)
        || (face_sizes.is_null() && face_count > 0)
        || (corner_vertices.is_null() && corner_count > 0)
    {
        return Err("the mesh arrays are missing".into());
    }
    if crease_count > 0 && (crease_edges.is_null() || crease_weights.is_null()) {
        return Err("the crease arrays are missing".into());
    }
    // SAFETY (all five): not null where the count is not 0, and as long as
    // the caller says.
    let coordinates = unsafe { read(positions, 3 * vertex_count) };
    let sizes = unsafe { read(face_sizes, face_count) };
    let corners = unsafe { read(corner_vertices, corner_count) };
    let crease_pairs = unsafe { read(crease_edges, 2 * crease_count) };
    let weights = unsafe { read(crease_weights, crease_count) };
    let total: usize = sizes.iter().map(|&size| size as usize).sum();
    if total != corner_count {
        return Err(format!("the faces have {total} corners in all, and {corner_count} are given"));
    }
    if let Some(&beyond) = corners.iter().chain(crease_pairs).find(|&&v| v as usize >= vertex_count) {
        return Err(format!("vertex {beyond} is named, of {vertex_count} vertices"));
    }
    let mut faces = Vec::with_capacity(face_count);
    let mut start = 0;
    for &size in sizes {
        faces.push(corners[start..start + size as usize].to_vec());
        start += size as usize;
    }
    let mesh = PolyMesh { positions: vectors(coordinates), faces };
    let creases =
        crease_pairs.chunks_exact(2).zip(weights).map(|(pair, &weight)| ([pair[0], pair[1]], weight as f64)).collect();
    Ok((mesh, creases))
}

/// The edges of a quad mesh on its helices: the loops that lie beside
/// themselves, the same way round, along a whole turn, however many quads
/// apart (see `openclare::metrics::helix_edges`). Only the connectivity is
/// read.
///
/// - `positions`, `face_sizes` and `corner_vertices`: the mesh, as
///   [`openclare_reflection_check`] takes it.
/// - `edges`: room for `2 * capacity` vertices, two per edge; null when
///   `capacity` is 0.
///
/// Returns how many edges are on helices, of which the first `capacity` are
/// written; -1 if the arrays are missing or wrong, or the mesh is not a
/// consistently oriented manifold (nothing is written then).
///
/// # Safety
///
/// Each pointer must be null where allowed, or valid for the number of
/// elements said of it, for the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_helix_edges(
    positions: *const f32,
    vertex_count: usize,
    face_sizes: *const u32,
    face_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    edges: *mut u32,
    capacity: usize,
) -> i64 {
    if edges.is_null() && capacity > 0 {
        return -1;
    }
    let found = catch_unwind(AssertUnwindSafe(|| {
        // SAFETY: as the caller says.
        let (mesh, _) = unsafe {
            read_cage(
                positions,
                vertex_count,
                face_sizes,
                face_count,
                corner_vertices,
                corner_count,
                std::ptr::null(),
                std::ptr::null(),
                0,
            )
        }
        .ok()?;
        openclare::metrics::helix_edges(&mesh)
    }));
    let Ok(Some(found)) = found else { return -1 };
    let written = found.len().min(capacity);
    if written > 0 {
        // SAFETY: room for `2 * capacity` vertices, as the caller says.
        let out = unsafe { std::slice::from_raw_parts_mut(edges, 2 * written) };
        for (pair, edge) in out.chunks_exact_mut(2).zip(&found) {
            pair.copy_from_slice(edge);
        }
    }
    found.len() as i64
}

/// A setting given, or its default where it is negative or not finite.
fn or_default(given: f64, default: f64) -> f64 {
    if given.is_finite() && given >= 0.0 { given } else { default }
}

/// The thresholds of the check, each its default where it is negative or
/// not finite.
fn check_settings(flat_tolerance: f64, angle_tolerance: f64, thin_ratio: f64) -> openclare::reflection::Settings {
    let defaults = openclare::reflection::Settings::default();
    openclare::reflection::Settings {
        flat_tolerance: or_default(flat_tolerance, defaults.flat_tolerance),
        angle_tolerance: or_default(angle_tolerance, defaults.angle_tolerance),
        thin_ratio: or_default(thin_ratio, defaults.thin_ratio),
        ..defaults
    }
}

/// What a call to [`openclare_reflection_repair`] gives back: the cage
/// repaired in place, the creases proposed, the scores before and after,
/// the faults left and why; or why there is none of that.
pub struct OpenclareRepair {
    repaired: Option<openclare::reflection::repair::Repaired>,
    /// Empty when all went well.
    error: CString,
}

/// The scores [`openclare_repair_copy_score`] writes: of the cage given;
/// after the moves, with the creases given; after the moves with the
/// proposed creases set too.
pub const OPENCLARE_REPAIR_BEFORE: u32 = 0;
pub const OPENCLARE_REPAIR_AFTER: u32 = 1;
pub const OPENCLARE_REPAIR_WITH_CREASES: u32 = 2;

/// Why a fault is left, as [`openclare_repair_copy_left`] writes it, in the
/// order of `openclare::reflection::repair::Reason`.
pub const OPENCLARE_REASON_CHANGE_TOPOLOGY: u8 = 0;
pub const OPENCLARE_REASON_TOO_FAR: u8 = 1;
pub const OPENCLARE_REASON_WOULD_WORSEN: u8 = 2;
pub const OPENCLARE_REASON_PROPOSED_CREASE: u8 = 3;
pub const OPENCLARE_REASON_OUTSIDE_SELECTION: u8 = 4;
pub const OPENCLARE_REASON_OUT_OF_PASSES: u8 = 5;

/// The reflection repair of a cage, in place (see
/// `openclare::reflection::repair`): every vertex, edge and face kept;
/// vertices moved to flatten the n-gons off their plane and to make the
/// faces whose corner quads fold or are thin star-shaped again; creases
/// proposed on the edges already sharp where they cure a pinch or a pole on
/// a curved zone, never set. Each repair is kept only if the score of the
/// reflection check gets better. Angles are measured on the cage, not on
/// the subdivided surface.
///
/// - The cage and its creases as for [`openclare_reflection_check`].
/// - `within`: `within_count` faces, the only ones repaired (only their
///   vertices move, only their edges get a crease); null and 0 for the
///   whole cage.
/// - `flat_tolerance`, `angle_tolerance` and `thin_ratio` as for the check;
///   `bound`, the largest displacement of a vertex as a share of the
///   shortest of its edges (default 0.1); `crease_fold`, the fold in
///   degrees between two faces from which an edge may get a crease
///   (default 30). A negative or non-finite one takes its default.
///
/// Returns a handle to free with [`openclare_repair_free`], never null.
///
/// # Safety
///
/// Each pointer must be null where allowed, or valid for the number of
/// elements said of it, for the time of the call.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_reflection_repair(
    positions: *const f32,
    vertex_count: usize,
    face_sizes: *const u32,
    face_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    crease_edges: *const u32,
    crease_weights: *const f32,
    crease_count: usize,
    within: *const u32,
    within_count: usize,
    flat_tolerance: f64,
    angle_tolerance: f64,
    thin_ratio: f64,
    bound: f64,
    crease_fold: f64,
) -> *mut OpenclareRepair {
    use openclare::reflection::repair::{RepairSettings, repair};
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::reflection::repair::Repaired, String> {
        // SAFETY: as the caller says.
        let (mesh, creases) = unsafe {
            read_cage(
                positions,
                vertex_count,
                face_sizes,
                face_count,
                corner_vertices,
                corner_count,
                crease_edges,
                crease_weights,
                crease_count,
            )?
        };
        if within.is_null() && within_count > 0 {
            return Err("the faces to repair are missing".into());
        }
        // SAFETY: not null where the count is not 0, and as long as said.
        let chosen = unsafe { read(within, within_count) };
        if let Some(&beyond) = chosen.iter().find(|&&f| f as usize >= face_count) {
            return Err(format!("face {beyond} is named, of {face_count} faces"));
        }
        let defaults = RepairSettings::default();
        let settings = RepairSettings {
            check: check_settings(flat_tolerance, angle_tolerance, thin_ratio),
            bound: or_default(bound, defaults.bound),
            crease_fold: or_default(crease_fold, defaults.crease_fold),
            ..defaults
        };
        Ok(repair(&mesh, &creases, (!within.is_null()).then_some(chosen), &settings))
    }));
    let (repaired, error) = match outcome {
        Ok(Ok(repaired)) => (Some(repaired), CString::default()),
        Ok(Err(message)) => (None, text(message)),
        Err(_) => (None, text("openclare failed unexpectedly while repairing".to_string())),
    };
    Box::into_raw(Box::new(OpenclareRepair { repaired, error }))
}

/// The repair behind a handle, if there is one.
///
/// # Safety
///
/// `repair` must be null or a live handle.
unsafe fn repaired<'a>(repair: *const OpenclareRepair) -> Option<&'a openclare::reflection::repair::Repaired> {
    // SAFETY: null or a live handle, by contract.
    unsafe { repair.as_ref() }.and_then(|repair| repair.repaired.as_ref())
}

/// 1 if the cage was repaired (even with nothing to change), 0 if not or if
/// `repair` is null.
///
/// # Safety
///
/// `repair` must be null or a handle from [`openclare_reflection_repair`]
/// not yet freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_ok(repair: *const OpenclareRepair) -> i32 {
    // SAFETY: by contract.
    unsafe { repaired(repair) }.is_some() as i32
}

/// Why the cage could not be repaired; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_repair_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_error(repair: *const OpenclareRepair) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { repair.as_ref() } {
        Some(repair) => repair.error.as_ptr(),
        None => c"no reflection repair".as_ptr(),
    }
}

/// How many vertices the cage has: those
/// [`openclare_repair_copy_positions`] writes.
///
/// # Safety
///
/// See [`openclare_repair_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_vertex_count(repair: *const OpenclareRepair) -> usize {
    // SAFETY: by contract.
    unsafe { repaired(repair) }.map_or(0, |r| r.positions.len())
}

/// How many of them moved.
///
/// # Safety
///
/// See [`openclare_repair_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_moved_count(repair: *const OpenclareRepair) -> usize {
    // SAFETY: by contract.
    unsafe { repaired(repair) }.map_or(0, |r| r.moved)
}

/// How far the furthest vertex moved; with `share` not null, the largest
/// displacement over the shortest edge of its vertex is written there.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; `share` null or room for one number.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_largest_displacement(repair: *const OpenclareRepair, share: *mut f64) -> f64 {
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return 0.0 };
    // SAFETY: room for one number if not null.
    unsafe { write(share, 0, r.largest_share) };
    r.largest_displacement
}

/// How many repairs were kept; with `passes` not null, how many passes ran
/// is written there.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; `passes` null or room for one number.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_repair_count(repair: *const OpenclareRepair, passes: *mut usize) -> usize {
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return 0 };
    // SAFETY: room for one number if not null.
    unsafe { write(passes, 0, r.passes) };
    r.repairs
}

/// Writes the positions of the repaired cage, three numbers per vertex,
/// numbered as given; a vertex not moved is written as it was given.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; `positions` must have room for three times
/// [`openclare_repair_vertex_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_copy_positions(repair: *const OpenclareRepair, positions: *mut f32) {
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return };
    for (i, p) in r.positions.iter().enumerate() {
        // SAFETY: room as documented.
        unsafe {
            write(positions, 3 * i, p.x as f32);
            write(positions, 3 * i + 1, p.y as f32);
            write(positions, 3 * i + 2, p.z as f32);
        }
    }
}

/// Writes one score, `stage` [`OPENCLARE_REPAIR_BEFORE`],
/// [`OPENCLARE_REPAIR_AFTER`] or [`OPENCLARE_REPAIR_WITH_CREASES`]: for each
/// of the six kinds of fault, in the order of the `OPENCLARE_FAULT_*`, how
/// many, the worst value and the median one (NaN where there is none), into
/// each array not null. Returns how many poles were looked at; 0 for a stage
/// unknown.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; each array not null must have room for six
/// numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_copy_score(
    repair: *const OpenclareRepair,
    stage: u32,
    counts: *mut u32,
    worst: *mut f64,
    median: *mut f64,
) -> usize {
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return 0 };
    let score = match stage {
        OPENCLARE_REPAIR_BEFORE => &r.before,
        OPENCLARE_REPAIR_AFTER => &r.after,
        OPENCLARE_REPAIR_WITH_CREASES => &r.with_creases,
        _ => return 0,
    };
    for (i, kind) in score.kinds.iter().enumerate() {
        // SAFETY: room for six numbers in each array not null.
        unsafe {
            write(counts, i, kind.count as u32);
            write(worst, i, kind.worst.unwrap_or(f64::NAN));
            write(median, i, kind.median.unwrap_or(f64::NAN));
        }
    }
    score.poles
}

/// How many creases are proposed.
///
/// # Safety
///
/// See [`openclare_repair_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_crease_count(repair: *const OpenclareRepair) -> usize {
    // SAFETY: by contract.
    unsafe { repaired(repair) }.map_or(0, |r| r.creases.len())
}

/// Writes the creases proposed, into each array not null: `edges`, two
/// vertices per crease; `folds`, the fold between its two faces in degrees;
/// and the fault each is proposed for: its kind (`OPENCLARE_FAULT_*`), its
/// element (0 a face, 1 a vertex) and index, its angle in degrees, and in
/// `cured` 1 if it is gone once every proposed crease is set.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; `edges` must have room for twice
/// [`openclare_repair_crease_count`] numbers, the others for that count.
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn openclare_repair_copy_creases(
    repair: *const OpenclareRepair,
    edges: *mut u32,
    folds: *mut f64,
    kinds: *mut u8,
    elements: *mut u8,
    indices: *mut u32,
    values: *mut f64,
    cured: *mut u8,
) {
    use openclare::reflection::Element;
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return };
    for (i, crease) in r.creases.iter().enumerate() {
        let (element, index) = match crease.at {
            Element::Face(f) => (0, f),
            Element::Vertex(v) => (1, v),
        };
        // SAFETY: room as documented in each array not null.
        unsafe {
            write(edges, 2 * i, crease.edge[0]);
            write(edges, 2 * i + 1, crease.edge[1]);
            write(folds, i, crease.fold);
            write(kinds, i, crease.kind as u8);
            write(elements, i, element);
            write(indices, i, index);
            write(values, i, crease.value);
            write(cured, i, crease.cured as u8);
        }
    }
}

/// How many faults are left after the moves, with the creases given.
///
/// # Safety
///
/// See [`openclare_repair_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_left_count(repair: *const OpenclareRepair) -> usize {
    // SAFETY: by contract.
    unsafe { repaired(repair) }.map_or(0, |r| r.left.len())
}

/// Writes the faults left, worst first, as
/// [`openclare_reflection_copy_faults`] does, and in `reasons` why each is
/// left (`OPENCLARE_REASON_*`); any array may be null.
///
/// # Safety
///
/// See [`openclare_repair_ok`]; each array not null must have room for
/// [`openclare_repair_left_count`] numbers.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_copy_left(
    repair: *const OpenclareRepair,
    kinds: *mut u8,
    elements: *mut u8,
    indices: *mut u32,
    sides: *mut u32,
    values: *mut f64,
    reasons: *mut u8,
) {
    use openclare::reflection::Element;
    // SAFETY: by contract.
    let Some(r) = (unsafe { repaired(repair) }) else { return };
    for (i, left) in r.left.iter().enumerate() {
        let fault = &left.fault;
        let (element, index) = match fault.at {
            Element::Face(f) => (0, f),
            Element::Vertex(v) => (1, v),
        };
        // SAFETY: room for one number per fault in each array not null.
        unsafe {
            write(kinds, i, fault.kind as u8);
            write(elements, i, element);
            write(indices, i, index);
            write(sides, i, fault.sides as u32);
            write(values, i, fault.value);
            write(reasons, i, left.reason as u8);
        }
    }
}

/// # Safety
///
/// `repair` must be null or a handle from [`openclare_reflection_repair`]
/// not yet freed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_repair_free(repair: *mut OpenclareRepair) {
    if !repair.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_reflection_repair`.
        drop(unsafe { Box::from_raw(repair) });
    }
}

/// Points from `numbers`, x y z each, in double precision.
fn vectors(numbers: &[f32]) -> Vec<Vec3> {
    numbers.chunks_exact(3).map(|p| Vec3::new(p[0] as f64, p[1] as f64, p[2] as f64)).collect()
}

/// Triangles from `indices`, three each, of vertices below `vertices`; or
/// the first vertex beyond them.
fn triangles_within(indices: &[u32], vertices: usize) -> Result<Vec<[u32; 3]>, u32> {
    match indices.iter().find(|&&v| v as usize >= vertices) {
        Some(&beyond) => Err(beyond),
        None => Ok(indices.chunks_exact(3).map(|t| [t[0], t[1], t[2]]).collect()),
    }
}

/// The `count` elements at `array`, none when `count` is 0.
///
/// # Safety
///
/// `array` must be valid for `count` elements when `count` is not 0.
unsafe fn read<'a, T>(array: *const T, count: usize) -> &'a [T] {
    if count == 0 {
        &[]
    } else {
        // SAFETY: as the caller says.
        unsafe { std::slice::from_raw_parts(array, count) }
    }
}

/// Writes `value` at `array[index]`, unless `array` is null.
///
/// # Safety
///
/// `array` must be null or have room for `index + 1` elements.
unsafe fn write<T>(array: *mut T, index: usize, value: T) {
    if !array.is_null() {
        // SAFETY: room as the caller says.
        unsafe { array.add(index).write(value) };
    }
}

/// A mesh to draw curves on as on a sheet of paper (`openclare::surface`):
/// built once, asked at each move of the mouse.
pub struct OpenclareSurface {
    /// None when the mesh could not be read.
    surface: Option<openclare::surface::Surface>,
    /// Why there is none, or why the last call on it failed; empty when all
    /// went well.
    error: Mutex<CString>,
}

impl OpenclareSurface {
    fn error(&self) -> MutexGuard<'_, CString> {
        self.error.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }
}

/// Takes in a mesh to draw on. The arguments are as for
/// [`openclare_remesh`]; they are copied, and may be freed on return.
///
/// Returns a handle to free with [`openclare_surface_free`], never null. A
/// handle is used by one thread at a time.
///
/// # Safety
///
/// As for [`openclare_remesh`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
) -> *mut OpenclareSurface {
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::surface::Surface, String> {
        // SAFETY: the caller vouches for the pointers and their lengths.
        let input = unsafe { mesh.read() }?;
        if input.triangles.is_empty() {
            return Err("the mesh has no triangle".into());
        }
        Ok(openclare::surface::Surface::new(&input))
    }));
    let (surface, error) = match outcome {
        Ok(Ok(surface)) => (Some(surface), CString::default()),
        Ok(Err(message)) => (None, text(message)),
        Err(_) => (None, text("openclare failed unexpectedly while reading the mesh".to_string())),
    };
    Box::into_raw(Box::new(OpenclareSurface { surface, error: Mutex::new(error) }))
}

/// 1 if the mesh was read, 0 if not or if `surface` is null.
///
/// # Safety
///
/// `surface` must be null or a handle from [`openclare_surface`] not yet
/// freed; the same goes for every function below that takes one.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_ok(surface: *const OpenclareSurface) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { surface.as_ref() }.is_some_and(|surface| surface.surface.is_some()) as i32
}

/// Why the mesh could not be read, or why the last call on the surface failed
/// inside the library, which then returned 0 or an empty line; empty if all
/// went well. Valid until the next call on the surface.
///
/// # Safety
///
/// See [`openclare_surface_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_error(surface: *const OpenclareSurface) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { surface.as_ref() } {
        Some(surface) => surface.error().as_ptr(),
        None => c"no mesh".as_ptr(),
    }
}

/// Frees a surface. Null is fine; twice is not.
///
/// # Safety
///
/// See [`openclare_surface_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_free(surface: *mut OpenclareSurface) {
    if !surface.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_surface`.
        drop(unsafe { Box::from_raw(surface) });
    }
}

/// What `call`, made on the surface of `handle`, gives; None if it panicked,
/// and what the panic said is then the error of the handle.
fn asked<T>(handle: Option<&OpenclareSurface>, call: impl FnOnce() -> T) -> Option<T> {
    let (given, error) = match catch_unwind(AssertUnwindSafe(call)) {
        Ok(given) => (Some(given), CString::default()),
        Err(panic) => (None, text(unexpected(panic))),
    };
    // A mesh that could not be read keeps saying why.
    if let Some(handle) = handle.filter(|handle| handle.surface.is_some()) {
        *handle.error() = error;
    }
    given
}

/// The surface of a live handle; None for null or a mesh not read.
unsafe fn surface_and<'a>(surface: *const OpenclareSurface) -> Option<&'a openclare::surface::Surface> {
    // SAFETY: null or a live handle, by contract.
    unsafe { surface.as_ref() }.and_then(|surface| surface.surface.as_ref())
}

/// Whether the `count` vectors at `at` are all finite.
unsafe fn finite(at: *const f64, count: usize) -> bool {
    // SAFETY: the caller vouches for three doubles per vector.
    unsafe { std::slice::from_raw_parts(at, 3 * count) }.iter().all(|value| value.is_finite())
}

unsafe fn vector_at(at: *const f64, index: usize) -> Vec3 {
    // SAFETY: the caller vouches for three doubles per index.
    unsafe { Vec3::new(*at.add(3 * index), *at.add(3 * index + 1), *at.add(3 * index + 2)) }
}

unsafe fn write_vector(to: *mut f64, index: usize, vector: Vec3) {
    // SAFETY: the caller vouches for three doubles per index.
    unsafe {
        *to.add(3 * index) = vector.x;
        *to.add(3 * index + 1) = vector.y;
        *to.add(3 * index + 2) = vector.z;
    }
}

/// The end on the surface of a handle: the place reached by walking the
/// length of `tangent` in its direction from the place of the surface
/// nearest `point` (the exponential map). Writes it in `end` and returns 1;
/// 0, writing nothing, if there is no surface.
///
/// # Safety
///
/// `surface` as for [`openclare_surface_ok`]; `point`, `tangent` and `end`
/// three doubles each.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_exp(
    surface: *const OpenclareSurface,
    point: *const f64,
    tangent: *const f64,
    end: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    asked(unsafe { surface.as_ref() }, || {
        // SAFETY: by contract.
        unsafe {
            let Some(surface) = surface_and(surface) else { return 0 };
            if point.is_null() || tangent.is_null() || end.is_null() || !finite(point, 1) || !finite(tangent, 1) {
                return 0;
            }
            let Some(place) = surface.nearest(vector_at(point, 0), None) else { return 0 };
            // From the triangle the handle goes into, as the curve is rolled.
            let place = surface.lying_along(&place, vector_at(tangent, 0));
            write_vector(end, 0, surface.exp(&place, vector_at(tangent, 0)).position);
            1
        }
    })
    .unwrap_or(0)
}

/// The tangent at the place nearest `point` whose end on the surface is the
/// place nearest `target`: what a handle dragged there becomes. Writes it in
/// `tangent` and returns 1; 0, writing nothing, if there is no surface.
///
/// # Safety
///
/// As for [`openclare_surface_exp`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_log(
    surface: *const OpenclareSurface,
    point: *const f64,
    target: *const f64,
    tangent: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    asked(unsafe { surface.as_ref() }, || {
        // SAFETY: by contract.
        unsafe {
            let Some(surface) = surface_and(surface) else { return 0 };
            if point.is_null() || target.is_null() || tangent.is_null() || !finite(point, 1) || !finite(target, 1) {
                return 0;
            }
            let (Some(from), Some(to)) =
                (surface.nearest(vector_at(point, 0), None), surface.nearest(vector_at(target, 0), None))
            else {
                return 0;
            };
            // From the triangle the way to the target goes into: at a point
            // on a hard edge, the face the handle is dragged onto.
            let from = surface.lying_along(&from, to.position - from.position);
            write_vector(tangent, 0, surface.log(&from, &to));
            1
        }
    })
    .unwrap_or(0)
}

/// A curve laid on a surface: its points, and the segments that could not
/// be laid.
pub struct OpenclareLaid {
    points: Vec<Vec3>,
    torn: Vec<u32>,
}

/// The line of a surface Bezier of `count` control points: each control
/// point is laid on the place of the surface nearest `points[k]`, its
/// handles are the tangent vectors `lefts[k]` and `rights[k]` (flattened
/// into the surface there), `corners` (null: none) says which are corners.
/// Each segment is rolled on the surface (docs/SURFACE_BEZIER.md) by steps
/// about `step` long. A closed curve's points do not repeat the first.
///
/// Returns a handle to free with [`openclare_laid_free`], never null; empty
/// if there is no surface or fewer than two control points.
///
/// # Safety
///
/// `surface` as for [`openclare_surface_ok`]; `points`, `lefts` and
/// `rights` three doubles per control point, `corners` null or one byte per
/// control point.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_lay(
    surface: *const OpenclareSurface,
    points: *const f64,
    lefts: *const f64,
    rights: *const f64,
    corners: *const u8,
    count: usize,
    closed: i32,
    step: f64,
) -> *mut OpenclareLaid {
    // SAFETY: null or a live handle, by contract.
    let laid = asked(unsafe { surface.as_ref() }, || {
        // SAFETY: by contract.
        unsafe {
            let empty = OpenclareLaid { points: Vec::new(), torn: Vec::new() };
            let Some(surface) = surface_and(surface) else { return empty };
            if count < 2 || points.is_null() || lefts.is_null() || rights.is_null() || !(step > 0.0) {
                return empty;
            }
            let Some(curve) = curve_at(surface, points, lefts, rights, corners, count) else { return empty };
            let laid = surface.lay(&curve, closed != 0, step);
            OpenclareLaid {
                points: laid.points.iter().map(|point| point.position).collect(),
                torn: laid.torn.iter().map(|&segment| segment as u32).collect(),
            }
        }
    })
    .unwrap_or(OpenclareLaid { points: Vec::new(), torn: Vec::new() });
    Box::into_raw(Box::new(laid))
}

/// The curve of `count` control points as [`openclare_surface_lay`] takes
/// them, each laid on the surface; None if one has no place, or a number of
/// the curve is not finite.
///
/// # Safety
///
/// As for [`openclare_surface_lay`], the pointers not null.
unsafe fn curve_at(
    surface: &openclare::surface::Surface,
    points: *const f64,
    lefts: *const f64,
    rights: *const f64,
    corners: *const u8,
    count: usize,
) -> Option<Vec<openclare::surface::Control>> {
    // SAFETY: by contract.
    if !unsafe { finite(points, count) && finite(lefts, count) && finite(rights, count) } {
        return None;
    }
    let mut curve = Vec::with_capacity(count);
    for k in 0..count {
        // SAFETY: by contract.
        unsafe {
            let point = surface.nearest(vector_at(points, k), None)?;
            let corner = !corners.is_null() && *corners.add(k) != 0;
            curve.push(openclare::surface::Control {
                point,
                left: vector_at(lefts, k),
                right: vector_at(rights, k),
                corner,
            });
        }
    }
    Some(curve)
}

/// The place `s` of the way (0 to 1, by length along the line laid with
/// `step`) along segment `segment` of a surface Bezier given as to
/// [`openclare_surface_lay`]: where the end of a T pin rests (GP3.1). Writes
/// it in `place` and returns 1; 0, writing nothing, if the curve has no such
/// segment or there is no surface.
///
/// # Safety
///
/// As for [`openclare_surface_lay`]; `place` holds three doubles.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_at(
    surface: *const OpenclareSurface,
    points: *const f64,
    lefts: *const f64,
    rights: *const f64,
    corners: *const u8,
    count: usize,
    closed: i32,
    segment: usize,
    s: f64,
    step: f64,
    place: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    asked(unsafe { surface.as_ref() }, || {
        // SAFETY: by contract.
        unsafe {
            let Some(surface) = surface_and(surface) else { return 0 };
            if count < 2 || points.is_null() || lefts.is_null() || rights.is_null() || place.is_null() || !(step > 0.0)
            {
                return 0;
            }
            let Some(curve) = curve_at(surface, points, lefts, rights, corners, count) else { return 0 };
            let Some(found) = surface.at(&curve, closed != 0, segment, s, step) else { return 0 };
            write_vector(place, 0, found.position);
            1
        }
    })
    .unwrap_or(0)
}

/// The segment of a surface Bezier (given as to [`openclare_surface_lay`])
/// whose line passes nearest `position`, and how far along it (0 to 1, by
/// length) its nearest place is: what a T pin keeps of where its end rests,
/// [`openclare_surface_at`]'s other way. Writes them in `segment` and `s`
/// and returns 1; 0, writing nothing, for fewer than two control points or
/// no surface.
///
/// # Safety
///
/// As for [`openclare_surface_lay`]; `position` three doubles, `segment`
/// and `s` one each.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_surface_along(
    surface: *const OpenclareSurface,
    points: *const f64,
    lefts: *const f64,
    rights: *const f64,
    corners: *const u8,
    count: usize,
    closed: i32,
    position: *const f64,
    step: f64,
    segment: *mut usize,
    s: *mut f64,
) -> i32 {
    // SAFETY: null or a live handle, by contract.
    asked(unsafe { surface.as_ref() }, || {
        // SAFETY: by contract.
        unsafe {
            let Some(surface) = surface_and(surface) else { return 0 };
            if count < 2
                || points.is_null()
                || lefts.is_null()
                || rights.is_null()
                || position.is_null()
                || segment.is_null()
                || s.is_null()
                || !(step > 0.0)
                || !finite(position, 1)
            {
                return 0;
            }
            let Some(curve) = curve_at(surface, points, lefts, rights, corners, count) else { return 0 };
            let Some((found, along)) = surface.along(&curve, closed != 0, vector_at(position, 0), step) else {
                return 0;
            };
            *segment = found;
            *s = along;
            1
        }
    })
    .unwrap_or(0)
}

/// How many points the line has.
///
/// # Safety
///
/// `laid` must be null or a handle from [`openclare_surface_lay`] not yet
/// freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_laid_point_count(laid: *const OpenclareLaid) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { laid.as_ref() }.map_or(0, |laid| laid.points.len())
}

/// Writes the points of the line, three doubles each.
///
/// # Safety
///
/// See [`openclare_laid_point_count`]; `positions` holds three doubles per
/// point, or is null.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_laid_copy_points(laid: *const OpenclareLaid, positions: *mut f64) {
    // SAFETY: by contract.
    unsafe {
        if let Some(laid) = laid.as_ref()
            && !positions.is_null()
        {
            for (k, point) in laid.points.iter().enumerate() {
                write_vector(positions, k, *point);
            }
        }
    }
}

/// How many segments could not be laid (a border met, or the next control
/// point not reached).
///
/// # Safety
///
/// See [`openclare_laid_point_count`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_laid_torn_count(laid: *const OpenclareLaid) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { laid.as_ref() }.map_or(0, |laid| laid.torn.len())
}

/// Writes the indices of the segments that could not be laid (segment k
/// runs from control point k to the next).
///
/// # Safety
///
/// See [`openclare_laid_point_count`]; `segments` holds as many as
/// [`openclare_laid_torn_count`] says, or is null.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_laid_copy_torn(laid: *const OpenclareLaid, segments: *mut u32) {
    // SAFETY: by contract.
    unsafe {
        if let Some(laid) = laid.as_ref()
            && !segments.is_null()
        {
            std::ptr::copy_nonoverlapping(laid.torn.as_ptr(), segments, laid.torn.len());
        }
    }
}

/// Frees a laid line. Null is fine; twice is not.
///
/// # Safety
///
/// See [`openclare_laid_point_count`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_laid_free(laid: *mut OpenclareLaid) {
    if !laid.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_surface_lay`.
        drop(unsafe { Box::from_raw(laid) });
    }
}

/// A surface to fill the patches drawn on, again and again as the curves
/// change, by [`openclare_patcher_fill`] (docs/PATCHES.md).
pub struct OpenclarePatcher {
    /// None when the mesh could not be read.
    patcher: Option<openclare::patches::Patcher>,
    /// Empty when all went well.
    error: CString,
}

/// Takes in the surface the curves are drawn on, for
/// [`openclare_patcher_fill`].
///
/// - `positions`, `vertex_count`, `triangles`, `triangle_count`,
///   `corner_vertices`, `corner_count`: as for [`openclare_remesh`]. They
///   are read during the call only.
///
/// Returns a handle to free with [`openclare_patcher_free`], never null. A
/// handle is used by one thread at a time.
///
/// # Safety
///
/// As for [`openclare_remesh`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patcher(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
) -> *mut OpenclarePatcher {
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    let outcome = catch_unwind(AssertUnwindSafe(|| {
        // SAFETY: the caller vouches for the pointers and their lengths.
        unsafe { mesh.read() }.map(|input| openclare::patches::Patcher::new(&input))
    }));
    let (patcher, error) = match outcome {
        Ok(Ok(patcher)) => (Some(patcher), CString::default()),
        Ok(Err(message)) => (None, text(message)),
        Err(_) => (None, text("openclare failed unexpectedly while reading the mesh".to_string())),
    };
    Box::into_raw(Box::new(OpenclarePatcher { patcher, error }))
}

/// 1 if the mesh was read, 0 if not or if `patcher` is null.
///
/// # Safety
///
/// `patcher` must be null or a handle from [`openclare_patcher`] not yet
/// freed; the same goes for every function below that takes one.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patcher_ok(patcher: *const OpenclarePatcher) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { patcher.as_ref() }.is_some_and(|patcher| patcher.patcher.is_some()) as i32
}

/// Why the mesh could not be read; empty if it was. Valid until freed.
///
/// # Safety
///
/// See [`openclare_patcher_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patcher_error(patcher: *const OpenclarePatcher) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { patcher.as_ref() } {
        Some(patcher) => patcher.error.as_ptr(),
        None => c"no mesh".as_ptr(),
    }
}

/// # Safety
///
/// See [`openclare_patcher_ok`]; no other thread may be using it.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patcher_free(patcher: *mut OpenclarePatcher) {
    if !patcher.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_patcher`.
        drop(unsafe { Box::from_raw(patcher) });
    }
}

/// What [`openclare_patcher_fill`] gives back: the quads of the patches
/// filled, and every patch found.
pub struct OpenclarePatches {
    patches: openclare::patches::Patches,
    /// Empty when all went well.
    error: CString,
}

/// What a patch is, as [`openclare_patches_copy_patches`] writes it: filled,
/// or why not.
pub const OPENCLARE_PATCH_FILLED: u8 = 0;
/// More than six sides.
pub const OPENCLARE_PATCH_SIDES: u8 = 1;
/// Four sides whose opposite numbers of quads could not be made equal.
pub const OPENCLARE_PATCH_OPPOSITE: u8 = 2;
/// Three, five or six sides whose numbers no pole can join.
pub const OPENCLARE_PATCH_UNEVEN: u8 = 3;
/// An odd number of quads round it.
pub const OPENCLARE_PATCH_ODD: u8 = 4;
/// A border that passes a node twice.
pub const OPENCLARE_PATCH_TWICE: u8 = 5;
/// Three borders or more: they ask to be joined by a curve.
pub const OPENCLARE_PATCH_BORDERS: u8 = 6;

/// The patches the curves close on the surface of `patcher`, filled with
/// quads of about `size`.
///
/// - `curve_points`, `curve_sizes`, `curve_flags`, `curve_count`: the curves
///   as laid on the surface, as for [`openclare_remesh`]; only
///   [`OPENCLARE_CURVE_CLOSED`] is read of the flags.
///
/// Returns a handle to free with [`openclare_patches_free`], never null; one
/// that is not ok for curves with a point that is not finite or far from the
/// surface, or that would take millions of quads.
///
/// # Safety
///
/// See [`openclare_patcher_ok`]; the curves as for [`openclare_remesh`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patcher_fill(
    patcher: *const OpenclarePatcher,
    curve_points: *const f32,
    curve_sizes: *const u32,
    curve_flags: *const u8,
    curve_count: usize,
    size: f64,
) -> *mut OpenclarePatches {
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::patches::Patches, String> {
        // SAFETY: null or a live handle, by contract.
        let Some(held) = (unsafe { patcher.as_ref() }) else { return Err("no mesh".into()) };
        let Some(patcher) = held.patcher.as_ref() else { return Err(held.error.to_string_lossy().into_owned()) };
        // SAFETY: as the caller vouches.
        let curves = unsafe { curves_of(curve_points, curve_sizes, curve_flags, curve_count) };
        let curves: Vec<openclare::patches::Curve> = curves
            .into_iter()
            .map(|curve| openclare::patches::Curve { points: curve.points, closed: curve.closed })
            .collect();
        patcher.fill(&curves, size).map_err(|error| error.to_string())
    }));
    let (patches, error) = match outcome {
        Ok(Ok(patches)) => (patches, CString::default()),
        Ok(Err(message)) => (Default::default(), text(message)),
        Err(_) => (Default::default(), text("openclare failed unexpectedly while filling the patches".to_string())),
    };
    Box::into_raw(Box::new(OpenclarePatches { patches, error }))
}

/// 1 if the patches were found, 0 if not or if `patches` is null.
///
/// # Safety
///
/// `patches` must be null or a handle from [`openclare_patcher_fill`] not
/// yet freed; the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_ok(patches: *const OpenclarePatches) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }.is_some_and(|patches| patches.error.as_bytes().is_empty()) as i32
}

/// Why the patches could not be found; empty if they were. Valid until
/// freed.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_error(patches: *const OpenclarePatches) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { patches.as_ref() } {
        Some(patches) => patches.error.as_ptr(),
        None => c"no patches".as_ptr(),
    }
}

/// How many vertices the quads have.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_vertex_count(patches: *const OpenclarePatches) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }.map_or(0, |patches| patches.patches.positions.len())
}

/// How many quads.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_quad_count(patches: *const OpenclarePatches) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }.map_or(0, |patches| patches.patches.quads.len())
}

/// How many patches were found, filled or not.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_patch_count(patches: *const OpenclarePatches) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }.map_or(0, |patches| patches.patches.patches.len())
}

/// How many borders the patches have, all together: one for a disk, two
/// for a ring, as many as it has for a region left red.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_border_count(patches: *const OpenclarePatches) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }.map_or(0, |patches| patches.patches.patches.iter().map(|p| p.borders.len()).sum())
}

/// How many points the borders of the patches have, all together.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_border_point_count(patches: *const OpenclarePatches) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { patches.as_ref() }
        .map_or(0, |patches| patches.patches.patches.iter().flat_map(|p| &p.borders).map(Vec::len).sum())
}

/// Writes the vertices, three floats each, into `positions`, and the
/// quads, four vertices each, into `quads`, with the patch of each quad
/// into `quad_patches`; any may be null.
///
/// # Safety
///
/// See [`openclare_patches_ok`]; each array null or of the size the counts
/// say.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_copy_mesh(
    patches: *const OpenclarePatches,
    positions: *mut f32,
    quads: *mut u32,
    quad_patches: *mut u32,
) {
    // SAFETY: by contract.
    unsafe {
        let Some(patches) = patches.as_ref() else { return };
        let patches = &patches.patches;
        if !positions.is_null() {
            let numbers: Vec<f32> =
                patches.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
            std::ptr::copy_nonoverlapping(numbers.as_ptr(), positions, numbers.len());
        }
        if !quads.is_null() {
            let corners: Vec<u32> = patches.quads.iter().flatten().copied().collect();
            std::ptr::copy_nonoverlapping(corners.as_ptr(), quads, corners.len());
        }
        if !quad_patches.is_null() {
            std::ptr::copy_nonoverlapping(patches.quad_patch.as_ptr(), quad_patches, patches.quad_patch.len());
        }
    }
}

/// Writes, for each patch, what it is (`OPENCLARE_PATCH_*`) into `states`,
/// its number of sides into `sides` (none for a ring), its number of
/// borders into `border_counts`; for each border, patch after patch, its
/// number of points into `border_sizes`, and those points, three floats
/// each, into `border_points`; any may be null.
///
/// # Safety
///
/// See [`openclare_patches_ok`]; each array null or of the size the counts
/// say.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_copy_patches(
    patches: *const OpenclarePatches,
    states: *mut u8,
    sides: *mut u32,
    border_counts: *mut u32,
    border_sizes: *mut u32,
    border_points: *mut f32,
) {
    use openclare::patches::Unfilled;
    // SAFETY: by contract.
    unsafe {
        let Some(patches) = patches.as_ref() else { return };
        let (mut written, mut border) = (0, 0);
        for (k, patch) in patches.patches.patches.iter().enumerate() {
            if !states.is_null() {
                *states.add(k) = match patch.unfilled {
                    None => OPENCLARE_PATCH_FILLED,
                    Some(Unfilled::Sides(_)) => OPENCLARE_PATCH_SIDES,
                    Some(Unfilled::Opposite) => OPENCLARE_PATCH_OPPOSITE,
                    Some(Unfilled::Uneven) => OPENCLARE_PATCH_UNEVEN,
                    Some(Unfilled::Odd) => OPENCLARE_PATCH_ODD,
                    Some(Unfilled::Twice) => OPENCLARE_PATCH_TWICE,
                    Some(Unfilled::Borders(_)) => OPENCLARE_PATCH_BORDERS,
                };
            }
            if !sides.is_null() {
                *sides.add(k) = patch.sides as u32;
            }
            if !border_counts.is_null() {
                *border_counts.add(k) = patch.borders.len() as u32;
            }
            for points in &patch.borders {
                if !border_sizes.is_null() {
                    *border_sizes.add(border) = points.len() as u32;
                }
                border += 1;
                if !border_points.is_null() {
                    for point in points {
                        for (axis, value) in [point.x, point.y, point.z].into_iter().enumerate() {
                            *border_points.add(3 * written + axis) = value as f32;
                        }
                        written += 1;
                    }
                }
            }
        }
    }
}

/// Frees the patches. Null is fine; twice is not.
///
/// # Safety
///
/// See [`openclare_patches_ok`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_patches_free(patches: *mut OpenclarePatches) {
    if !patches.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_patcher_fill`.
        drop(unsafe { Box::from_raw(patches) });
    }
}

/// What [`openclare_forms`] gives back: the forms of a mesh at a size of
/// detail, a triangle mesh of its own.
pub struct OpenclareForms {
    positions: Vec<f32>,
    on_source: Vec<f32>,
    triangles: Vec<u32>,
    /// Empty when all went well.
    error: CString,
}

/// The forms of a mesh at `detail` (see [`openclare::forms`]): where its
/// faces are small, the mesh remeshed evenly on itself to edges of a third
/// of `detail`, then smoothed by a guided filter of its normals, which
/// keeps the edges larger than `detail`; its large faces as they are. Each
/// vertex comes with the point of the mesh nearest to it. A `detail` of 0
/// gives the mesh as it is, cleaned.
///
/// - `positions`, `vertex_count`, `triangles`, `triangle_count`,
///   `corner_vertices`, `corner_count`: as for [`openclare_remesh`]. They
///   are copied: the caller may free them on return.
/// - `held`: null, or one byte per vertex, not 0 for a vertex of a face
///   whose shortest edge is `detail` or longer: it stays where it is.
///
/// Returns a handle to free with [`openclare_forms_free`], never null.
///
/// # Safety
///
/// As for [`openclare_remesh`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    held: *const u8,
    detail: f64,
) -> *mut OpenclareForms {
    // SAFETY: as the caller vouches; nothing stops it.
    unsafe {
        openclare_forms_until(
            positions,
            vertex_count,
            triangles,
            triangle_count,
            corner_vertices,
            corner_count,
            held,
            detail,
            std::ptr::null(),
        )
    }
}

/// [`openclare_forms`], which the host may stop while it goes on: `stop` is
/// null, or a stop to set from another thread (see [`OpenclareStop`]). The
/// forms are then not made, and [`openclare_forms_error`] says "stopped on
/// request".
///
/// # Safety
///
/// As for [`openclare_forms`]; `stop` must be null or not freed until this
/// returns.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_until(
    positions: *const f32,
    vertex_count: usize,
    triangles: *const u32,
    triangle_count: usize,
    corner_vertices: *const u32,
    corner_count: usize,
    held: *const u8,
    detail: f64,
    stop: *const OpenclareStop,
) -> *mut OpenclareForms {
    // SAFETY: null or a live stop, by contract.
    let stop = unsafe { stop.as_ref() }.map(|stop| stop.0.clone()).unwrap_or_default();
    let mesh = MeshArrays { positions, vertex_count, triangles, triangle_count, corner_vertices, corner_count };
    // SAFETY: null or `vertex_count` bytes, by contract.
    let held: Vec<bool> = if held.is_null() {
        Vec::new()
    } else {
        unsafe { std::slice::from_raw_parts(held, vertex_count) }.iter().map(|&h| h != 0).collect()
    };
    // SAFETY: the caller vouches for the pointers and their lengths.
    let outcome = catch_unwind(AssertUnwindSafe(|| -> Result<openclare::Forms, String> {
        let input = unsafe { mesh.read() }?;
        openclare::forms_until(&input, detail, &held, &stop).map_err(|error| error.to_string())
    }));
    let made = match outcome {
        Ok(Ok(forms)) => OpenclareForms {
            positions: forms.mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect(),
            on_source: forms.on_source.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect(),
            triangles: forms.mesh.triangles.iter().flatten().copied().collect(),
            error: CString::default(),
        },
        Ok(Err(message)) => {
            OpenclareForms { positions: Vec::new(), on_source: Vec::new(), triangles: Vec::new(), error: text(message) }
        }
        Err(_) => OpenclareForms {
            positions: Vec::new(),
            on_source: Vec::new(),
            triangles: Vec::new(),
            error: text("openclare failed unexpectedly while making the forms".to_string()),
        },
    };
    Box::into_raw(Box::new(made))
}

/// 1 if the forms were made, 0 if not or if `forms` is null.
///
/// # Safety
///
/// See [`openclare_forms_error`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_ok(forms: *const OpenclareForms) -> i32 {
    // SAFETY: null or a live handle, by contract.
    unsafe { forms.as_ref() }.is_some_and(|forms| forms.error.is_empty()) as i32
}

/// Why the forms could not be made; empty if they were. Valid until freed.
///
/// # Safety
///
/// `forms` must be null or a handle from [`openclare_forms`] not yet freed;
/// the same goes for every function below.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_error(forms: *const OpenclareForms) -> *const c_char {
    // SAFETY: null or a live handle, by contract.
    match unsafe { forms.as_ref() } {
        Some(forms) => forms.error.as_ptr(),
        None => c"no forms".as_ptr(),
    }
}

/// How many vertices the forms have; 0 for null.
///
/// # Safety
///
/// See [`openclare_forms_error`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_vertex_count(forms: *const OpenclareForms) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { forms.as_ref() }.map_or(0, |forms| forms.positions.len() / 3)
}

/// How many triangles the forms have; 0 for null.
///
/// # Safety
///
/// See [`openclare_forms_error`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_triangle_count(forms: *const OpenclareForms) -> usize {
    // SAFETY: null or a live handle, by contract.
    unsafe { forms.as_ref() }.map_or(0, |forms| forms.triangles.len() / 3)
}

/// Copies the positions of the forms, three floats a vertex, into
/// `positions`, the point of the mesh they were made from nearest to each
/// into `on_source`, and their triangles, three vertices each, into
/// `triangles`; any may be null.
///
/// # Safety
///
/// See [`openclare_forms_error`]; the arrays must hold what the counts say.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_copy(
    forms: *const OpenclareForms,
    positions: *mut f32,
    on_source: *mut f32,
    triangles: *mut u32,
) {
    // SAFETY: null or a live handle, by contract.
    let Some(forms) = (unsafe { forms.as_ref() }) else { return };
    // SAFETY: the arrays hold what the counts say, by contract.
    unsafe {
        if !positions.is_null() {
            std::ptr::copy_nonoverlapping(forms.positions.as_ptr(), positions, forms.positions.len());
        }
        if !on_source.is_null() {
            std::ptr::copy_nonoverlapping(forms.on_source.as_ptr(), on_source, forms.on_source.len());
        }
        if !triangles.is_null() {
            std::ptr::copy_nonoverlapping(forms.triangles.as_ptr(), triangles, forms.triangles.len());
        }
    }
}

/// Frees the forms. Null is fine; twice is not.
///
/// # Safety
///
/// See [`openclare_forms_error`].
#[unsafe(no_mangle)]
pub unsafe extern "C" fn openclare_forms_free(forms: *mut OpenclareForms) {
    if !forms.is_null() {
        // SAFETY: made by `Box::into_raw` in `openclare_forms`.
        drop(unsafe { Box::from_raw(forms) });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_hard_edges_given_after_the_curves_are_none_of_them() {
        let points: Vec<f32> = (0..8).flat_map(|k| [k as f32, 0.0, 0.0]).collect();
        let (sizes, flags) = ([3u32, 2, 3], [OPENCLARE_CURVE_FREE, OPENCLARE_CURVE_HARD, 9]);
        let drawn = GuideArrays {
            density: std::ptr::null(),
            triangle_groups: std::ptr::null(),
            edges: std::ptr::null(),
            edge_count: 0,
            curve_points: points.as_ptr(),
            curve_sizes: sizes.as_ptr(),
            curve_flags: flags.as_ptr(),
            curve_count: 3,
            pole_points: std::ptr::null(),
            pole_valences: std::ptr::null(),
            pole_count: 0,
        };
        // SAFETY: arrays as long as they are said to be.
        let ((curves, _), hard) = unsafe { (drawn.curves_and_edges(), drawn.hard_edges()) };
        let at = |k: usize| Vec3::new(k as f64, 0.0, 0.0);
        assert_eq!(curves, [GuideCurve { points: vec![at(0), at(1), at(2)], free: true, ..Default::default() }]);
        // The last closes on itself.
        assert_eq!(hard, [[at(3), at(4)], [at(5), at(6)], [at(6), at(7)], [at(7), at(5)]]);
    }

    #[test]
    fn layers_that_cannot_be_worked_out_are_refused_not_thrown() {
        // What a panic in there leaves.
        let mut result = OpenclareResult::failed(String::new());
        result.error = CString::default();
        result.layers = OnceLock::from(None);
        let (mut coordinates, mut seams) = ([7.0f32; 8], [7u32; 2]);
        // SAFETY: a live result, and more room than it needs.
        unsafe {
            assert_eq!(openclare_result_copy_uv(&result, OPENCLARE_UV_ATLAS, coordinates.as_mut_ptr()), 0);
            assert_eq!(openclare_result_seam_count(&result), 0);
            openclare_result_copy_seams(&result, seams.as_mut_ptr());
        }
        assert_eq!((coordinates, seams), ([7.0; 8], [7; 2]));
    }

    #[test]
    fn a_stop_said_to_a_count_is_heard_at_the_next_stage() {
        /// Says to stop when told a count, and nothing to a stage.
        unsafe extern "C" fn at_counts(line: *const c_char, _: *mut c_void) -> i32 {
            // SAFETY: a text of the watcher's.
            unsafe { CStr::from_ptr(line) }.to_string_lossy().contains(" = ") as i32
        }
        unsafe extern "C" fn unseen(
            _: *const c_char,
            _: u32,
            _: *const f32,
            _: usize,
            _: *const u32,
            _: usize,
            _: *const u32,
            _: usize,
            _: *const f32,
            _: u32,
            _: *mut c_void,
        ) {
        }
        let mut watcher = Watcher {
            on_stage: Some(at_counts),
            on_shape: Some(unseen),
            wanted: vec!["work".to_string()],
            user: std::ptr::null_mut(),
            stopped: false,
        };
        assert!(watcher.begin("layout").is_ok());
        watcher.count("rects", 12);
        assert!(matches!(watcher.begin("quantization"), Err(openclare::Error::Cancelled)));
    }

    #[test]
    fn a_call_on_a_surface_that_panics_says_what_happened() {
        let cube = openclare::mesh::primitives::cube(1);
        let handle = OpenclareSurface {
            surface: Some(openclare::surface::Surface::new(&cube)),
            error: Mutex::new(CString::default()),
        };
        // SAFETY: a live handle.
        let error = || unsafe { CStr::from_ptr(openclare_surface_error(&handle)) }.to_str().unwrap().to_string();
        assert_eq!(asked(Some(&handle), || -> i32 { panic!("no way on") }), None);
        assert_eq!(error(), "openclare failed unexpectedly: no way on");
        // The next call that goes well empties it.
        assert_eq!(asked(Some(&handle), || 3), Some(3));
        assert_eq!(error(), "");
    }

    #[test]
    fn a_mesh_not_read_keeps_saying_why() {
        let handle = OpenclareSurface { surface: None, error: Mutex::new(text("no triangle".to_string())) };
        assert_eq!(asked(Some(&handle), || 0), Some(0));
        assert_eq!(handle.error().to_str(), Ok("no triangle"));
    }
}
