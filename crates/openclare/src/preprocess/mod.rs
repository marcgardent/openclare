//! Preprocessing (stage M1): from the raw input to the *work mesh*, the
//! well-shaped, moderately sized triangle mesh every later stage computes on,
//! together with its curvature.
//!
//! The stage is a [`Preprocessor`]; chains get one from [`create`] and never
//! name a concrete implementation.

mod decimate;
mod dynamic_mesh;
mod envelope;
mod forms;
mod imprint;
mod isotropic;

use std::collections::{HashMap, HashSet};
use std::fmt;
use std::hash::{Hash, Hasher};
use std::str::FromStr;
use std::sync::Arc;

use crate::curvature::{Curvature, TensorField};
use crate::error::{Error, Result};
use crate::geometry::{feature_edges, vertex_areas, vertex_normals};
use crate::math::{INVALID, Vec3};
use crate::memo::Memo;
use crate::mesh::{Topology, TriMesh};
use crate::spatial::Bvh;
use crate::stop::Stop;
use dynamic_mesh::DynamicMesh;
pub use forms::{Forms, forms, forms_until};
pub use imprint::GuideCurve;

/// What the solvers work on.
#[derive(Clone, Debug, PartialEq)]
pub struct WorkMesh {
    pub mesh: TriMesh,
    pub normals: Vec<Vec3>,
    pub areas: Vec<f64>,
    /// Edges the output must follow: creases, open boundaries and guide
    /// curves.
    pub feature_edges: Vec<[u32; 2]>,
    /// The guide curves as they were laid on the surface, stretch by
    /// stretch: what tells a line drawn by the user from a hard edge.
    pub guide_lines: Vec<[Vec3; 2]>,
    /// The curve each of [`Self::guide_lines`] is of.
    pub guide_line_curves: Vec<u32>,
    /// Places where a guide curve could not be laid as one unbroken line.
    pub guide_gaps: usize,
    /// Edges of lines to follow, drawn or of the shape, that were let go
    /// round the tips where two lines meet at an acute angle (see
    /// [`blunt_acute_tips`]): no longer followed, and to be told.
    pub tip_edges_let_go: usize,
    /// Whether two lines to follow met at an acute angle anywhere. If none
    /// did, [`Request::release_tips`] changes nothing.
    pub acute_tips: bool,
    /// Those of the feature edges that are along a guide curve: lines to
    /// follow if they can be, where a crease or a border must be.
    pub guide_edges: Vec<[u32; 2]>,
    /// Those of the guide edges that are along a curve drawn as a hard edge:
    /// the edges of the output along them are to come out as hard edges,
    /// not only as a line of edges.
    pub sharp_guide_edges: Vec<[u32; 2]>,
    /// Each guide edge along a curve, with the index of that curve among
    /// those given: what the edges of the output along it are told by.
    pub guide_edge_curves: Vec<([u32; 2], u32)>,
    /// Those of the feature edges along a hard edge the host found on the
    /// shape (see [`crate::Guides::hard`]).
    pub found_edges: Vec<[u32; 2]>,
    /// Those of the guide edges along a curve drawn locked, one the quads
    /// may not let go of (see [`GuideCurve::free`]): where the map folds,
    /// the other lines near the fold give way to them (#389).
    pub locked_guide_edges: Vec<[u32; 2]>,
    /// Those of the guide edges that are edges of the shape itself, sharper
    /// than [`Request::edge_angle`]: the edges of the output along them come
    /// out as hard edges too, as the creases they are where they are kept.
    pub shape_guide_edges: Vec<[u32; 2]>,
    /// Vertices the field is to have a singularity at, each with its index
    /// in quarter turns: +1 where a valence-3 vertex is wanted, -1 for a
    /// valence 5. Poles placed by the user, not found by the solvers.
    pub imposed: Vec<(u32, i8)>,
    /// Principal curvatures per vertex, read at [`Request::curvature_scale`].
    pub curvature: Curvature,
    /// How much the principal directions can be trusted, per vertex: 0 where
    /// the surface is flat or equally curved every way, towards 1 where one
    /// direction clearly dominates.
    pub confidence: Vec<f64>,
    /// Factor on the edge length asked for, per vertex: below 1 where quads
    /// should be smaller. All ones unless a chain sets it (see
    /// [`crate::sizing`]).
    pub sizing: Vec<f64>,
}

#[derive(Clone, Debug)]
pub struct Request<'a> {
    /// Size of the work mesh.
    pub triangles: usize,
    /// Dihedral angle in degrees above which an edge is a crease to keep.
    /// Open boundaries are always kept.
    pub crease_angle: Option<f64>,
    /// Length over which curvature is averaged; typically the edge length of
    /// the quads to come, since smaller detail cannot be followed anyway.
    /// `None` reads it at the scale of the work mesh itself.
    pub curvature_scale: Option<f64>,
    /// Curves drawn on the surface, to keep as lines of edges.
    pub curves: &'a [GuideCurve],
    /// Edges of the source to keep as lines of edges, each given by where
    /// its two ends are. Those that are no edge of the source are ignored.
    pub lines: &'a [[Vec3; 2]],
    /// Dihedral angle in degrees above which an edge is kept as a line of
    /// the work mesh, for its shape to stay crisp, without being a crease
    /// to keep at any cost: a line the chain follows if it can.
    pub edge_angle: Option<f64>,
    /// Where the work mesh is to be finer than `triangles` makes it: see
    /// [`Refinement`].
    pub refinement: Option<&'a Refinement>,
    /// Whether curves drawn are let go round the places where they meet a
    /// hard edge at an acute angle, as two hard edges are there, instead
    /// of held (see [`crate::singularity::lock_acute_corners`]).
    pub release_tips: bool,
    /// How far round a curve drawn locked the hard edges found by their
    /// angle ([`Self::edge_angle`]) give way to it: within that distance of
    /// it they are not kept as lines. 0 keeps them all.
    pub locked_clearance: f64,
    /// Set, the work mesh is no longer wanted: its long stages end soon with
    /// [`Error::Cancelled`].
    pub stop: Stop,
}

impl Default for Request<'_> {
    fn default() -> Self {
        Self {
            triangles: 100_000,
            crease_angle: None,
            curvature_scale: None,
            curves: &[],
            lines: &[],
            edge_angle: None,
            refinement: None,
            release_tips: false,
            locked_clearance: 0.0,
            stop: Stop::default(),
        }
    }
}

/// Where the work mesh is to be finer than the triangles asked for make it,
/// read off a work mesh made before: a factor, at most 1, on the edge length
/// of the uniform work mesh.
///
/// The quads cannot be smaller than the triangles they are read off: where
/// the sizing asks for quads as small as a thin wall is thick, triangles
/// as long as the wall is thick twice over cut through it, and what is
/// read off them lands inside it.
pub struct Refinement {
    mesh: TriMesh,
    surface: Bvh,
    factors: Vec<f64>,
}

impl fmt::Debug for Refinement {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let finer = self.factors.iter().filter(|&&factor| factor < NO_REFINEMENT).count();
        f.debug_struct("Refinement").field("vertices", &self.factors.len()).field("finer", &finer).finish()
    }
}

/// A factor above this changes nothing: an edge is split only once a third
/// longer than asked, and the uniform edges are about as long as asked.
const NO_REFINEMENT: f64 = 0.75;

impl Refinement {
    /// What makes the work mesh `work`, of `triangles` asked for, finer:
    /// edges no longer than `lengths` at its vertices where that is shorter
    /// than its own edges, and never more triangles than `most`, past which
    /// the finest edges are let grow, all alike. `None` where nothing would
    /// change.
    pub fn new(work: &WorkMesh, lengths: &[f64], triangles: usize, most: usize) -> Option<Self> {
        let edge = work.mesh.edge_length_stats().1;
        if !edge.is_finite() || edge <= 0.0 || lengths.len() != work.mesh.positions.len() {
            return None;
        }
        let factors: Vec<f64> = lengths.iter().map(|&length| (length / edge).clamp(f64::MIN_POSITIVE, 1.0)).collect();
        if factors.iter().all(|&factor| factor >= NO_REFINEMENT) {
            return None;
        }
        // Triangles go as the inverse square of the edge.
        let area: f64 = work.areas.iter().sum();
        let count = |floor: f64| {
            triangles as f64 * factors.iter().zip(&work.areas).map(|(f, a)| a / f.max(floor).powi(2)).sum::<f64>()
                / area
        };
        let finest = factors.iter().copied().fold(1.0, f64::min);
        let floor = if count(finest) <= most as f64 {
            finest
        } else {
            let (mut low, mut high) = (finest, 1.0);
            for _ in 0..40 {
                let middle = 0.5 * (low + high);
                if count(middle) > most as f64 { low = middle } else { high = middle }
            }
            high
        };
        if floor >= NO_REFINEMENT {
            return None;
        }
        let factors = factors.into_iter().map(|factor| factor.max(floor)).collect();
        Some(Self { mesh: work.mesh.clone(), surface: Bvh::build(&work.mesh), factors })
    }

    /// The factor at `p`, from the nearest point of the work mesh it was
    /// read off.
    pub(crate) fn factor(&self, p: Vec3) -> f64 {
        let Some(hit) = self.surface.closest_point(p) else { return 1.0 };
        let corners = self.mesh.triangles[hit.triangle as usize];
        let [a, b, c] = corners.map(|v| self.mesh.positions[v as usize]);
        let (ab, ac, ap) = (b - a, c - a, hit.point - a);
        let (d00, d01, d11, d20, d21) = (ab.dot(ab), ab.dot(ac), ac.dot(ac), ap.dot(ab), ap.dot(ac));
        let det = d00 * d11 - d01 * d01;
        let share = if det.abs() < 1e-300 {
            [1.0, 0.0, 0.0]
        } else {
            let v = (d11 * d20 - d01 * d21) / det;
            let w = (d00 * d21 - d01 * d20) / det;
            [1.0 - v - w, v, w]
        };
        (0..3).map(|k| share[k].clamp(0.0, 1.0) * self.factors[corners[k] as usize]).sum::<f64>()
            / share.iter().map(|s| s.clamp(0.0, 1.0)).sum::<f64>().max(f64::MIN_POSITIVE)
    }
}

pub trait Preprocessor {
    fn kind(&self) -> Kind;
    fn preprocess(&self, source: &TriMesh, request: &Request) -> Result<WorkMesh>;
}

/// The preprocessors [`create`] knows how to build.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// Clean, decimate if far too dense, remesh isotropically.
    Isotropic,
    /// Clean only: for inputs that are already good work meshes.
    Passthrough,
}

impl Kind {
    pub const ALL: &[Kind] = &[Kind::Isotropic, Kind::Passthrough];

    pub fn name(self) -> &'static str {
        match self {
            Kind::Isotropic => "isotropic",
            Kind::Passthrough => "passthrough",
        }
    }
}

impl fmt::Display for Kind {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.name())
    }
}

impl FromStr for Kind {
    type Err = Error;

    fn from_str(name: &str) -> Result<Self> {
        Kind::ALL.iter().copied().find(|k| k.name() == name).ok_or_else(|| {
            let known: Vec<&str> = Kind::ALL.iter().map(|k| k.name()).collect();
            Error::InvalidParams(format!("unknown preprocessor '{name}' (known: {})", known.join(", ")))
        })
    }
}

/// Builds the preprocessor of that kind with its default tuning.
pub fn create(kind: Kind) -> Box<dyn Preprocessor> {
    match kind {
        Kind::Isotropic => Box::new(Isotropic::default()),
        Kind::Passthrough => Box::new(Passthrough),
    }
}

/// Decimation by quadric error where the input is far denser than needed,
/// then isotropic remeshing to the requested size.
#[derive(Clone, Debug)]
pub struct Isotropic {
    pub iterations: usize,
    /// Inputs with more than this many times the requested triangles are
    /// first decimated down to that many times.
    pub decimate_above: f64,
}

impl Default for Isotropic {
    fn default() -> Self {
        Self { iterations: 6, decimate_above: 2.0 }
    }
}

/// The work mesh is never let grow beyond this many times the triangles
/// asked for, or those it starts from if there are more. Splitting comes
/// before collapsing, so a source of long thin triangles goes well above
/// the count asked for on its way to it: the bound has to leave room for
/// that, and only stop what would never come back down.
pub(super) const MOST_TRIANGLES: usize = 32;

/// Share of the curvature that must differ between the two principal
/// directions for them to be followed at all.
const CONFIDENCE_FLOOR: f64 = 0.1;

/// What the preprocessing makes of a source before anything drawn on it is
/// laid in: the source cleaned, its lines, the tree to project on it, the
/// normals of its triangles, and the mesh brought down to the ceiling. It
/// depends on the source, the angles and lines asked for and the ceiling
/// alone: the second pass of a run (the refinement) and the runs that only
/// change the curves, the poles or what comes after (a live draft) find it
/// made. The last one made is kept ([`PREPARED`]).
struct Prepared {
    source: Arc<TriMesh>,
    features: Arc<Vec<[u32; 2]>>,
    surface: Arc<Bvh>,
    face_normals: Arc<Vec<Vec3>>,
    mesh: DynamicMesh,
    /// Of a source denser than [`PARTWAY`]: what another ceiling goes on
    /// from, as long as the source and its lines are the same.
    partway: Option<Arc<Partway>>,
}

/// A source brought down to [`PARTWAY`] triangles, and how to go on.
struct Partway {
    mesh: DynamicMesh,
    descent: decimate::Descent,
}

/// Down to how many triangles a very dense source is brought once for all
/// ceilings: the highest that the default chain has for its first work mesh,
/// twice its 120,000 triangles.
const PARTWAY: usize = 240_000;

/// What tells a [`Prepared`] from another.
#[derive(Clone, Copy, PartialEq, Eq)]
struct PreparedKey {
    /// See [`source_key`].
    source: u64,
    /// The angles, the scale and the lines asked for.
    asked: u64,
    ceiling: usize,
}

/// The source last prepared, kept for the next run on it. One only: a source
/// of millions of triangles holds a few hundred megabytes.
/// Tries of a run made side by side keep one for each of their work meshes,
/// which share all but the mesh brought down.
static PREPARED: Memo<PreparedKey, Prepared> = Memo::new();

impl PreparedKey {
    fn of(source: &TriMesh, request: &Request, ceiling: usize) -> Self {
        let mut hasher = std::collections::hash_map::DefaultHasher::new();
        for angle in [request.crease_angle, request.edge_angle, request.curvature_scale] {
            angle.map(f64::to_bits).hash(&mut hasher);
        }
        for line in request.lines {
            line.map(|p| p.to_array().map(f64::to_bits)).hash(&mut hasher);
        }
        Self { source: source_key(source), asked: hasher.finish(), ceiling }
    }
}

/// What tells `source` from another: its positions and its triangles.
pub(crate) fn source_key(source: &TriMesh) -> u64 {
    let mut hasher = std::collections::hash_map::DefaultHasher::new();
    source.positions.len().hash(&mut hasher);
    for point in &source.positions {
        point.to_array().map(f64::to_bits).hash(&mut hasher);
    }
    source.triangles.hash(&mut hasher);
    hasher.finish()
}

/// The preparation of `source` for `request`, down to `ceiling` triangles:
/// the one kept if it is of the same, made and kept otherwise.
fn prepare(source: &TriMesh, request: &Request, ceiling: usize) -> Result<Arc<Prepared>> {
    let key = PreparedKey::of(source, request, ceiling);
    if let Some(prepared) = PREPARED.get(&key) {
        return Ok(prepared);
    }
    // One of the same source has most of it; its lines too, if as much was
    // asked for.
    let alike = PREPARED.find(|known| PreparedKey { ceiling, ..*known } == key);
    let same_lines = alike.is_some();
    let other = alike.or_else(|| PREPARED.find(|known| known.source == key.source));
    PREPARED.make_way();
    let made = Arc::new(Prepared::make(source, request, ceiling, other, same_lines)?);
    PREPARED.keep(key, Arc::clone(&made));
    Ok(made)
}

impl Prepared {
    /// Makes it, with what `other`, of the same source, has of it: its lines
    /// too with `same_lines`.
    fn make(
        source: &TriMesh,
        request: &Request,
        ceiling: usize,
        other: Option<Arc<Self>>,
        same_lines: bool,
    ) -> Result<Self> {
        let (source, surface, face_normals, before) = match other {
            Some(other) => (
                Arc::clone(&other.source),
                Arc::clone(&other.surface),
                Arc::clone(&other.face_normals),
                Some((Arc::clone(&other.features), other.partway.clone())),
            ),
            None => {
                let (source, _) = cleaned(source)?;
                let surface = Bvh::build(&source);
                let normals = (0..source.triangles.len()).map(|f| source.area_vector(f).normalize_or_zero()).collect();
                (Arc::new(source), Arc::new(surface), Arc::new(normals), None)
            }
        };
        // What was brought down holds the lines there were: with others, it
        // is of no use.
        let (features, partway) = match before {
            Some((features, partway)) if same_lines => (features, partway),
            before => {
                let features = source_features(&source, request);
                match before {
                    Some((known, partway)) if *known == features => (known, partway),
                    _ => (Arc::new(features), None),
                }
            }
        };
        let stop = &request.stop;
        let (mesh, partway) = if source.triangles.len() > PARTWAY && ceiling <= PARTWAY {
            let partway = match partway {
                Some(partway) => partway,
                None => Arc::new(Partway::of(&source, &features, stop)?),
            };
            let mut mesh = partway.mesh.clone();
            partway.descent.clone().go_on(&mut mesh, ceiling, stop);
            (mesh, Some(partway))
        } else {
            let mut mesh = DynamicMesh::new(&source, &features);
            if mesh.triangle_count() > ceiling {
                decimate::decimate(&mut mesh, ceiling, stop);
            }
            (mesh, partway)
        };
        stop.check()?;
        Ok(Self { source, features, surface, face_normals, mesh, partway })
    }
}

impl Partway {
    fn of(source: &TriMesh, features: &[[u32; 2]], stop: &Stop) -> Result<Self> {
        let mut mesh = DynamicMesh::new(source, features);
        let mut descent = decimate::Descent::new(&mesh, stop);
        descent.go_on(&mut mesh, PARTWAY, stop);
        stop.check()?;
        descent.lighten(&mesh);
        Ok(Self { mesh, descent })
    }
}

/// Of the sources prepared, as many are kept as there is room for (see
/// [`crate::memo::Room`]).
pub(crate) fn shrink_prepared() {
    PREPARED.shrink();
}

impl Preprocessor for Isotropic {
    fn kind(&self) -> Kind {
        Kind::Isotropic
    }

    fn preprocess(&self, source: &TriMesh, request: &Request) -> Result<WorkMesh> {
        if request.triangles == 0 {
            return Err(Error::InvalidParams("work mesh size is zero".into()));
        }
        let ceiling = (self.decimate_above * request.triangles as f64) as usize;
        let prepared = prepare(source, request, ceiling)?;
        let (source, features, surface, face_normals) =
            (&*prepared.source, &*prepared.features, &*prepared.surface, &*prepared.face_normals);
        let mut mesh = prepared.mesh.clone();
        // Edge of the equilateral triangle that tiles the surface `triangles`
        // times, stretched a little: remeshing settles on edges slightly
        // shorter than asked (measured: about 13 % too many triangles without).
        let edge_length = 1.06 * (4.0 * source.surface_area() / (3.0f64.sqrt() * request.triangles as f64)).sqrt();
        // Remeshing settles within a few per cent of the size asked for;
        // dozens of times that is a surface it cannot tile at that length.
        let most = MOST_TRIANGLES * request.triangles.max(mesh.triangle_count());
        // Guide curves go in once the mesh is light, and before it is evened
        // out, which then treats them as it does creases. A curve is laid
        // where it crosses edges: on a mesh coarser than the work mesh (a
        // cube of twelve triangles) it would cross too few to make a line,
        // so the long edges are split first.
        if request.curves.iter().any(|curve| curve.points.len() >= 2) {
            isotropic::split_to(&mut mesh, edge_length, most);
        }
        let laid = imprint::imprint(&mut mesh, surface, face_normals, request.curves, &request.stop);
        request.stop.check()?;

        // What the vertices of a line are held on: the creases of the source
        // and the curves as laid.
        let source_feature_count = features.len();
        let mut segments: Vec<[Vec3; 3]> = features
            .iter()
            .map(|&[a, b]| {
                let (a, b) = (source.positions[a as usize], source.positions[b as usize]);
                [a, b, b]
            })
            .collect();
        segments.extend(laid.segments.iter().map(|&[a, b]| [a, b, b]));
        let lines = (!segments.is_empty()).then(|| Bvh::from_triangles(segments));
        // An edge is of the line nearest to its middle; but where a curve
        // runs along a crease, the two are as near, and the edges there are
        // of the crease (#361).
        let on_a_crease = |bvh: &Bvh, point: Vec3, nearest: &crate::spatial::Hit| {
            let within = nearest.distance_squared.sqrt() + 1e-6 * edge_length;
            (nearest.triangle as usize) < source_feature_count
                || bvh.closest_point_where(point, within, |k| (k as usize) < source_feature_count).is_some()
        };

        let target = isotropic::Target { surface, face_normals, features: lines.as_ref() };
        isotropic::remesh(&mut mesh, &target, edge_length, self.iterations, most, request.refinement, &request.stop);
        request.stop.check()?;
        if !laid.segments.is_empty() || !request.lines.is_empty() || request.edge_angle.is_some() {
            imprint::unpinch(&mut mesh);
        }

        let (mesh, features) = mesh.finish();
        let mut work = work_mesh(mesh, features, request);
        if !laid.segments.is_empty() || !request.lines.is_empty() || request.edge_angle.is_some() {
            // What is kept as a line without being a border or a crease can
            // only come from a curve, or from a line asked for.
            let mut sides: HashMap<(u32, u32), Vec<Vec3>> = HashMap::new();
            for (f, tri) in work.mesh.triangles.iter().enumerate() {
                for k in 0..3 {
                    let (a, b) = (tri[k], tri[(k + 1) % 3]);
                    sides.entry((a.min(b), a.max(b))).or_default().push(work.mesh.area_vector(f).normalize_or_zero());
                }
            }
            let sharp = request.crease_angle.map(|degrees| degrees.to_radians().cos());
            work.guide_edges = work
                .feature_edges
                .iter()
                .copied()
                .filter(|&[a, b]| match sides.get(&(a.min(b), a.max(b))).map(Vec::as_slice) {
                    Some([one, other]) => sharp.is_none_or(|cos| one.dot(*other) > cos),
                    _ => false,
                })
                .collect();
            if let Some(cos) = request.edge_angle.map(|degrees| degrees.to_radians().cos()) {
                let middle =
                    |[a, b]: [u32; 2]| 0.5 * (work.mesh.positions[a as usize] + work.mesh.positions[b as usize]);
                work.shape_guide_edges = work
                    .guide_edges
                    .iter()
                    .copied()
                    .filter(|&[a, b]| match sides.get(&(a.min(b), a.max(b))).map(Vec::as_slice) {
                        Some([one, other]) => {
                            one.dot(*other) < cos
                                && lines.as_ref().is_some_and(|bvh| {
                                    bvh.closest_point(middle([a, b]))
                                        .is_some_and(|hit| on_a_crease(bvh, middle([a, b]), &hit))
                                })
                        }
                        _ => false,
                    })
                    .collect();
            }
        }
        if !laid.segments.is_empty()
            && let Some(lines) = &lines
        {
            // An edge is of the curve nearest to its middle, a crease of the
            // source taken in among them: the edges of a box are of no curve
            // drawn on it, however near one they are, or along them.
            let middle = |[a, b]: [u32; 2]| 0.5 * (work.mesh.positions[a as usize] + work.mesh.positions[b as usize]);
            work.guide_edge_curves = work
                .guide_edges
                .iter()
                .filter_map(|&edge| {
                    let hit = lines.closest_point(middle(edge))?;
                    if on_a_crease(lines, middle(edge), &hit) {
                        return None;
                    }
                    let k = (hit.triangle as usize).checked_sub(source_feature_count)?;
                    Some((edge, laid.curve[k]))
                })
                .collect();
            work.locked_guide_edges = work
                .guide_edge_curves
                .iter()
                .filter(|(_, curve)| request.curves.get(*curve as usize).is_some_and(|curve| !curve.free))
                .map(|&(edge, _)| edge)
                .collect();
            let sharp: HashSet<u32> = (0..laid.curve.len()).filter(|&k| laid.sharp[k]).map(|k| laid.curve[k]).collect();
            work.sharp_guide_edges = work
                .guide_edge_curves
                .iter()
                .filter(|(_, curve)| sharp.contains(curve))
                .map(|&(edge, _)| edge)
                .collect();
        }
        if request.locked_clearance > 0.0 && !work.locked_guide_edges.is_empty() {
            give_way_to_locked(&mut work, request.locked_clearance);
        }
        work.guide_lines = laid.segments;
        work.guide_line_curves = laid.curve;
        work.guide_gaps = laid.gaps;
        if let Some(reach) = request.curvature_scale {
            work.acute_tips = blunt_acute_tips(&mut work, ACUTE_REACH * reach, request.release_tips);
        }
        let split = split_acute_wedges(&work);
        work.acute_tips |= split.is_some();
        if let Some(mesh) = split.filter(|_| !request.release_tips) {
            let kept = work;
            work = work_mesh(mesh, kept.feature_edges, request);
            work.guide_lines = kept.guide_lines;
            work.guide_line_curves = kept.guide_line_curves;
            work.guide_gaps = kept.guide_gaps;
            work.tip_edges_let_go = kept.tip_edges_let_go;
            work.acute_tips = kept.acute_tips;
            work.guide_edges = kept.guide_edges;
            work.sharp_guide_edges = kept.sharp_guide_edges;
            work.guide_edge_curves = kept.guide_edge_curves;
            work.locked_guide_edges = kept.locked_guide_edges;
            work.shape_guide_edges = kept.shape_guide_edges;
        }
        Ok(work)
    }
}

/// The hard edges of the shape found by their angle within `reach` of a
/// curve drawn locked, let go of: where the two fold the map together, the
/// curve is kept (#389). Lines of the shape are let go of near it, not
/// everywhere.
fn give_way_to_locked(work: &mut WorkMesh, reach: f64) {
    let positions = &work.mesh.positions;
    let points: Vec<Vec3> =
        work.locked_guide_edges.iter().flat_map(|edge| edge.map(|v| positions[v as usize])).collect();
    let near = |v: u32| points.iter().any(|p| p.distance(positions[v as usize]) <= reach);
    let gone: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().filter(|&[a, b]| near(a) || near(b)).collect();
    if gone.is_empty() {
        return;
    }
    for edges in [&mut work.feature_edges, &mut work.guide_edges, &mut work.shape_guide_edges] {
        edges.retain(|edge| !gone.contains(edge));
    }
}

/// Two lines to follow that meet at less than this angle, in degrees, cannot
/// both be lines of a grid of quads there: the sides of a quad meet at a
/// quarter turn, give or take.
const ACUTE: f64 = 50.0;
/// Round such a meeting the lines are let go within this many quad edges.
const ACUTE_REACH: f64 = 1.5;

/// Lets go of the guide lines of `work` round the places where two of them
/// meet at an acute angle, within `reach`: the tip of an air intake, where
/// an edge fades into another. The work mesh keeps its shape there; the
/// lines are just no longer something the quads are asked to follow.
///
/// That is for two hard edges, and for two curves drawn, whose curves are
/// let go there. A curve drawn that meets a hard edge is a line to keep: it
/// is held there, the corner given a quarter turn (see
/// [`crate::singularity::lock_acute_corners`]), and is let go round the tip
/// only with `release`, when that could not be done. Then the curve alone
/// goes: a loop that runs onto the edge of a box, or leaves its face, takes
/// no stretch of that edge with it (#361).
///
/// Whether there is any such place: with none, `release` changes nothing.
fn blunt_acute_tips(work: &mut WorkMesh, reach: f64, release: bool) -> bool {
    if work.guide_edges.is_empty() {
        return false;
    }
    let positions = &work.mesh.positions;
    // Drawn: not a hard edge of the shape, when curves were drawn. Where a
    // curve leaves an edge, the bits of it there are nearer to that edge
    // than to the curve, and are not told to be of the curve.
    let shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
    let drawn: HashSet<[u32; 2]> = if work.guide_lines.is_empty() {
        HashSet::new()
    } else {
        work.guide_edges.iter().copied().filter(|edge| !shape.contains(edge)).collect()
    };
    let is_drawn = |a: u32, b: u32| drawn.contains(&[a, b]) || drawn.contains(&[b, a]);
    let mut along: HashMap<u32, Vec<u32>> = HashMap::new();
    for &[a, b] in &work.feature_edges {
        along.entry(a).or_default().push(b);
        along.entry(b).or_default().push(a);
    }
    let cos = ACUTE.to_radians().cos();
    // Each tip, and whether two lines of the shape meet there.
    let tips: Vec<(Vec3, bool, bool)> = along
        .iter()
        .filter_map(|(&v, ends)| {
            let here = positions[v as usize];
            let ways: Vec<Vec3> =
                ends.iter().map(|&end| (positions[end as usize] - here).normalize_or_zero()).collect();
            let acute: Vec<(usize, usize)> = (0..ways.len())
                .flat_map(|i| (i + 1..ways.len()).map(move |j| (i, j)))
                .filter(|&(i, j)| ways[i].dot(ways[j]) > cos)
                .collect();
            let of_the_shape = acute.iter().any(|&(i, j)| !is_drawn(v, ends[i]) && !is_drawn(v, ends[j]));
            let both_drawn = acute.iter().any(|&(i, j)| is_drawn(v, ends[i]) && is_drawn(v, ends[j]));
            (!acute.is_empty()).then_some((here, of_the_shape, both_drawn))
        })
        .collect();
    if tips.is_empty() {
        return false;
    }
    let near = |p: Vec3, drawn: bool| {
        tips.iter().any(|&(tip, of_the_shape, both_drawn)| {
            (if drawn { both_drawn || release } else { of_the_shape }) && tip.distance(p) <= reach
        })
    };
    let gone: HashSet<[u32; 2]> = work
        .guide_edges
        .iter()
        .copied()
        .filter(|&[a, b]| {
            let drawn = is_drawn(a, b);
            near(positions[a as usize], drawn) || near(positions[b as usize], drawn)
        })
        .collect();
    work.tip_edges_let_go += gone.len();
    let lists = [
        &mut work.feature_edges,
        &mut work.guide_edges,
        &mut work.sharp_guide_edges,
        &mut work.shape_guide_edges,
        &mut work.locked_guide_edges,
    ];
    for edges in lists {
        edges.retain(|edge| !gone.contains(edge));
    }
    work.guide_edge_curves.retain(|(edge, _)| !gone.contains(edge));
    true
}

/// Where a curve drawn meets a hard edge at an acute angle with a single
/// triangle between the two at the tip, that triangle is cut in three from
/// its middle: the field can only turn by a quarter turn between the two
/// lines across an edge out of the tip, to a vertex on no line (see
/// [`crate::singularity::lock_acute_corners`]). `None` where there is no
/// such triangle; the new vertices come after the others.
fn split_acute_wedges(work: &WorkMesh) -> Option<TriMesh> {
    if work.guide_lines.is_empty() || work.feature_edges.is_empty() {
        return None;
    }
    let key = |a: u32, b: u32| (a.min(b), a.max(b));
    let line: HashSet<(u32, u32)> = work.feature_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let shape: HashSet<(u32, u32)> = work.shape_guide_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let guide: HashSet<(u32, u32)> = work.guide_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let drawn = |e: (u32, u32)| guide.contains(&e) && !shape.contains(&e);
    let mesh = &work.mesh;
    let cos = ACUTE.to_radians().cos();
    let wedge = |tri: &[u32; 3]| {
        (0..3).any(|k| {
            let (v, a, b) = (tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]);
            let (va, vb) = (key(v, a), key(v, b));
            if !(line.contains(&va) && line.contains(&vb)) || drawn(va) == drawn(vb) {
                return false;
            }
            let here = mesh.positions[v as usize];
            let to_a = (mesh.positions[a as usize] - here).normalize_or_zero();
            let to_b = (mesh.positions[b as usize] - here).normalize_or_zero();
            to_a.dot(to_b) > cos
        })
    };
    if !mesh.triangles.iter().any(wedge) {
        return None;
    }
    let mut positions = mesh.positions.clone();
    let mut triangles = Vec::with_capacity(mesh.triangles.len());
    for tri in &mesh.triangles {
        if wedge(tri) {
            let middle = positions.len() as u32;
            positions.push(tri.iter().map(|&v| mesh.positions[v as usize]).sum::<Vec3>() / 3.0);
            for k in 0..3 {
                triangles.push([tri[k], tri[(k + 1) % 3], middle]);
            }
        } else {
            triangles.push(*tri);
        }
    }
    Some(TriMesh { positions, triangles })
}

/// Leaves the triangulation as it is. Guide curves are not laid.
#[derive(Clone, Copy, Debug)]
pub struct Passthrough;

impl Preprocessor for Passthrough {
    fn kind(&self) -> Kind {
        Kind::Passthrough
    }

    fn preprocess(&self, source: &TriMesh, request: &Request) -> Result<WorkMesh> {
        let (mesh, _) = cleaned(source)?;
        let features = source_features(&mesh, request);
        Ok(work_mesh(mesh, features, request))
    }
}

/// Welds coincident vertices and drops degenerate triangles: exported meshes
/// routinely split vertices along UV seams or hard edges, which would leave
/// the surface in disconnected pieces.
///
/// It is the mending of the input ([`TriMesh::stitched`]), and nothing else:
/// only vertices on an open border are welded, and never into an edge with
/// more than two faces. A weld of its own here would join again the faces
/// the mending took apart along such an edge, each of which has it as a
/// border, and hand on a work mesh nothing can be done with.
///
/// Triangles that lose a corner to welding go; flat ones with three distinct
/// corners stay, because removing them would open a slit in the surface
/// (remeshing collapses them properly later).
///
/// Also gives, for each vertex of the mesh cleaned, the vertex of `source`
/// it was (one of them where several were welded into it).
pub(super) fn cleaned(source: &TriMesh) -> Result<(TriMesh, Vec<u32>)> {
    source.validate()?;
    let mended = source.stitched();
    let (mesh, was) = match &mended {
        Some(mended) => (&mended.mesh, Some(&mended.vertex_was)),
        None => (source, None),
    };
    // Its vertices in the order its triangles come to them, whether it was
    // mended or not: what follows depends on how they are numbered.
    let mut compact = vec![u32::MAX; mesh.positions.len()];
    let mut cleaned = TriMesh::default();
    let mut origin = Vec::new();
    for tri in &mesh.triangles {
        cleaned.triangles.push(tri.map(|v| {
            if compact[v as usize] == u32::MAX {
                compact[v as usize] = cleaned.positions.len() as u32;
                cleaned.positions.push(mesh.positions[v as usize]);
                origin.push(was.map_or(v, |was| was[v as usize]));
            }
            compact[v as usize]
        }));
    }
    if cleaned.surface_area() == 0.0 {
        return Err(Error::InvalidMesh("mesh has no non-degenerate triangle".into()));
    }
    Ok((cleaned, origin))
}

/// The edges of a mesh sharper than the angles of a [`Request`], sorted as
/// preprocessing sorts them: those it keeps as lines of the work mesh, and
/// those it leaves out. Each edge is given by its two vertices.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct HardEdges {
    /// Creases sharper than [`Request::crease_angle`], and edges sharper
    /// than [`Request::edge_angle`] that still are at the size of the quads
    /// ([`Request::curvature_scale`], see [`crate::metrics::SharpEdges`]).
    /// Open borders, which are kept whatever the angles, are not among them.
    pub kept: Vec<[u32; 2]>,
    /// Edges sharper than [`Request::edge_angle`] between their two
    /// triangles that are not at the size of the quads: the grain of a
    /// sculpt, which the work mesh smooths over.
    pub left_out: Vec<[u32; 2]>,
}

/// The edges of `source` the angles of `request` make lines of the work
/// mesh, and those sharper than [`Request::edge_angle`] they leave out, in
/// vertices of `source`: what preprocessing finds on it, with the same code,
/// before anything is remeshed. Neither the curves nor the lines of
/// `request` count; only its angles and its scale do.
pub fn hard_edges(source: &TriMesh, request: &Request) -> Result<HardEdges> {
    Ok(Surface::new(source)?.hard_edges(request))
}

/// A mesh cleaned as preprocessing cleans it, with its topology and its
/// open borders: what its hard edges are found on, made once for a shape
/// whose hard edges are looked for at several angles and sizes.
pub struct Surface {
    mesh: TriMesh,
    /// The vertex of the source each vertex of `mesh` was.
    was: Vec<u32>,
    topology: Topology,
    border: HashSet<(u32, u32)>,
}

impl Surface {
    pub fn new(source: &TriMesh) -> Result<Self> {
        let (mesh, was) = cleaned(source)?;
        let topology = Topology::build(&mesh);
        let border = (0..topology.opposite.len())
            .filter(|&h| topology.opposite[h] == INVALID)
            .map(|h| {
                let tri = mesh.triangles[h / 3];
                let (a, b) = (tri[h % 3], tri[(h + 1) % 3]);
                (a.min(b), a.max(b))
            })
            .collect();
        Ok(Self { mesh, was, topology, border })
    }

    /// The edges of the source [`hard_edges`] finds under `request`.
    pub fn hard_edges(&self, request: &Request) -> HardEdges {
        let (kept, left_out) = by_angle(&self.mesh, &self.topology, request);
        let back = |[a, b]: [u32; 2]| [self.was[a as usize], self.was[b as usize]];
        HardEdges {
            kept: kept.into_iter().filter(|&[a, b]| !self.border.contains(&(a.min(b), a.max(b)))).map(back).collect(),
            left_out: left_out.into_iter().map(back).collect(),
        }
    }
}

/// The edges of `mesh` the angles of `request` make lines to keep, open
/// borders included, then those sharper than [`Request::edge_angle`] that
/// are left out for not being sharp at [`Request::curvature_scale`].
fn by_angle(mesh: &TriMesh, topology: &Topology, request: &Request) -> (Vec<[u32; 2]>, Vec<[u32; 2]>) {
    let scale = request.curvature_scale.filter(|&s| s.is_finite() && s > 0.0);
    // When the quad size is not given, the lesser of the two angles finds
    // the edges of both kinds; when it is, `edge_angle` only keeps the
    // creases that still show at that size.
    let angle = match (request.crease_angle, request.edge_angle, scale) {
        (Some(hard), Some(soft), None) => Some(hard.min(soft)),
        (hard, soft, None) => hard.or(soft),
        (hard, _, Some(_)) => hard,
    };
    let mut features = feature_edges(mesh, topology, angle.map(f64::to_radians), true);
    let mut left_out = Vec::new();
    if let (Some(soft), Some(quad_edge)) = (request.edge_angle, scale) {
        let mut known: HashSet<(u32, u32)> = features.iter().map(|&[a, b]| (a.min(b), a.max(b))).collect();
        let sharp = crate::metrics::SharpEdges { angle: soft, ..Default::default() };
        let (kept, grain) = sharp.edges_and_left_out(mesh, topology, quad_edge);
        for [a, b] in kept {
            if known.insert((a.min(b), a.max(b))) {
                features.push([a, b]);
            }
        }
        left_out = grain.into_iter().filter(|&[a, b]| !known.contains(&(a.min(b), a.max(b)))).collect();
    }
    (features, left_out)
}

/// The edges of `mesh` the work mesh keeps as lines: those [`by_angle`]
/// keeps, then the lines `request` asks for.
fn source_features(mesh: &TriMesh, request: &Request) -> Vec<[u32; 2]> {
    let topology = Topology::build(mesh);
    let (mut features, _) = by_angle(mesh, &topology, request);
    if !request.lines.is_empty() {
        // The edges asked for, found by where their ends are: the vertices
        // have other numbers here than where the lines were told.
        let at = |p: Vec3| p.to_array().map(f64::to_bits);
        let asked: HashSet<[[u64; 3]; 2]> =
            request.lines.iter().flat_map(|&[a, b]| [[at(a), at(b)], [at(b), at(a)]]).collect();
        let known: HashSet<(u32, u32)> = features.iter().map(|&[a, b]| (a.min(b), a.max(b))).collect();
        for (h, &opposite) in topology.opposite.iter().enumerate() {
            let tri = mesh.triangles[h / 3];
            let (a, b) = (tri[h % 3], tri[(h + 1) % 3]);
            // Each inner edge once, from the lower of its two half-edges.
            let inner_once = opposite != INVALID && (h as u32) < opposite;
            if inner_once
                && !known.contains(&(a.min(b), a.max(b)))
                && asked.contains(&[at(mesh.positions[a as usize]), at(mesh.positions[b as usize])])
            {
                features.push([a, b]);
            }
        }
    }
    features
}

fn work_mesh(mesh: TriMesh, feature_edges: Vec<[u32; 2]>, request: &Request) -> WorkMesh {
    let normals = vertex_normals(&mesh);
    let areas = vertex_areas(&mesh);
    let topology = Topology::build(&mesh);

    // n smoothing passes reach about sqrt(n) edges.
    let edge = mesh.edge_length_stats().1;
    let (min, max) =
        mesh.positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(lo, hi), &p| (lo.min(p), hi.max(p)));
    // A scale larger than a tenth of the piece (a ring asked for six quads)
    // would average the curvature of the whole of it into nothing.
    let widest = 0.1 * (max - min).length();
    let passes =
        request.curvature_scale.map_or(0, |scale| ((scale.min(widest) / edge).powi(2).round() as usize).min(400));
    let curvature = TensorField::estimate(&mesh, &normals, &areas)
        .smoothed(&topology.neighbors, &normals, &areas, passes)
        .principal(&normals);

    // A direction only counts where the surface bends more than the model as
    // a whole does (a sphere of its size): flatter regions have no direction
    // worth following, whatever the ratio of their two tiny curvatures.
    let negligible = 2.0 / (max - min).length().max(f64::MIN_POSITIVE);
    // Below CONFIDENCE_FLOOR the two curvatures are too near one another
    // for their directions to mean anything: a sphere bends the same way
    // everywhere, and a field pulled towards the facets of its tessellation
    // gets their pattern instead of the eight poles of a cube.
    let confidence = (0..mesh.positions.len())
        .map(|v| curvature.anisotropy(v) / (curvature.k1[v].abs() + curvature.k2[v].abs() + negligible))
        .map(|c| (c - CONFIDENCE_FLOOR).max(0.0) / (1.0 - CONFIDENCE_FLOOR))
        .collect();

    let sizing = vec![1.0; mesh.positions.len()];
    WorkMesh {
        mesh,
        normals,
        areas,
        feature_edges,
        guide_lines: Vec::new(),
        guide_line_curves: Vec::new(),
        guide_gaps: 0,
        tip_edges_let_go: 0,
        acute_tips: false,
        guide_edges: Vec::new(),
        sharp_guide_edges: Vec::new(),
        guide_edge_curves: Vec::new(),
        found_edges: Vec::new(),
        locked_guide_edges: Vec::new(),
        imposed: Vec::new(),
        shape_guide_edges: Vec::new(),
        curvature,
        confidence,
        sizing,
    }
}

/// Shape statistics of a triangle mesh.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Quality {
    /// Mean over the triangles of their smallest angle, in degrees (60 for
    /// equilateral triangles).
    pub min_angle_mean: f64,
    /// The smallest angle that 99 % of the triangles exceed.
    pub min_angle_p01: f64,
    /// Longest edge over shortest edge.
    pub edge_ratio: f64,
}

pub fn quality(mesh: &TriMesh) -> Quality {
    let mut min_angles: Vec<f64> = (0..mesh.triangles.len()).map(|f| min_angle(mesh.corners(f))).collect();
    min_angles.sort_unstable_by(f64::total_cmp);
    let (shortest, _, longest) = mesh.edge_length_stats();
    Quality {
        min_angle_mean: min_angles.iter().sum::<f64>() / min_angles.len().max(1) as f64,
        min_angle_p01: min_angles.get(min_angles.len() / 100).copied().unwrap_or(0.0),
        edge_ratio: if shortest > 0.0 { longest / shortest } else { f64::INFINITY },
    }
}

/// Triangles of a work mesh too thin for the solvers downstream (#31).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Slivers {
    /// Triangles whose smallest angle is below [`SLIVER_ANGLE`].
    pub thin: usize,
    /// Those of them of next to no area: below [`FLAT_AREA`] times the
    /// area of the equilateral triangle on the mean edge of the mesh.
    pub flat: usize,
}

/// Smallest angle, in degrees, of a triangle that is not a sliver.
pub const SLIVER_ANGLE: f64 = 5.0;
/// Share of the area of a triangle of the mean edge below which a triangle
/// has next to no area.
pub const FLAT_AREA: f64 = 1e-6;

impl std::ops::AddAssign for Slivers {
    fn add_assign(&mut self, other: Self) {
        self.thin += other.thin;
        self.flat += other.flat;
    }
}

pub fn slivers(mesh: &TriMesh) -> Slivers {
    let edge = mesh.edge_length_stats().1;
    let flat = FLAT_AREA * 3.0f64.sqrt() / 4.0 * edge * edge;
    let mut slivers = Slivers::default();
    for f in 0..mesh.triangles.len() {
        if mesh.area_vector(f).length() < flat {
            slivers.thin += 1;
            slivers.flat += 1;
        } else if min_angle(mesh.corners(f)) < SLIVER_ANGLE {
            slivers.thin += 1;
        }
    }
    slivers
}

/// The smallest angle of a triangle, in degrees.
fn min_angle(p: [Vec3; 3]) -> f64 {
    (0..3)
        .map(|k| {
            let (a, b) = (p[(k + 1) % 3] - p[k], p[(k + 2) % 3] - p[k]);
            a.normalize_or_zero().dot(b.normalize_or_zero()).clamp(-1.0, 1.0).acos().to_degrees()
        })
        .fold(f64::INFINITY, f64::min)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mesh::primitives;

    /// A ball of more triangles than [`PARTWAY`], squashed for its edges to
    /// be of many lengths.
    fn dense() -> TriMesh {
        let mut ball = primitives::icosphere(7);
        assert!(ball.triangles.len() > PARTWAY);
        for p in &mut ball.positions {
            *p = Vec3::new(p.x, 0.7 * p.y, 0.4 * p.z + 0.1 * (3.0 * p.x).sin());
        }
        ball
    }

    fn assert_same(one: &Prepared, other: &Prepared, what: &str) {
        assert_eq!(one.source, other.source, "{what}");
        assert_eq!(one.features, other.features, "{what}");
        assert_eq!(one.face_normals, other.face_normals, "{what}");
        assert_eq!(one.mesh.clone().finish(), other.mesh.clone().finish(), "{what}");
    }

    #[test]
    fn what_is_kept_partway_serves_the_same_source_and_lines_alone() {
        let source = dense();
        // Asked for by where its ends are, as a user does.
        let line = source.triangles[1000].map(|v| source.positions[v as usize]);
        let lines = [[line[0], line[1]]];
        let plain = Request { curvature_scale: Some(0.05), ..Default::default() };
        let anew = |source: &TriMesh, request: &Request, ceiling| {
            Prepared::make(source, request, ceiling, None, false).unwrap()
        };
        let first = Arc::new(anew(&source, &plain, 80_000));
        let kept = first.partway.as_ref().unwrap();
        let goes_on = |made: &Prepared| made.partway.as_ref().is_some_and(|partway| Arc::ptr_eq(partway, kept));

        // Another ceiling, another scale that finds the same lines.
        let coarser = Request { curvature_scale: Some(0.2), ..plain.clone() };
        for (request, same_lines) in [(&plain, true), (&coarser, false)] {
            let made = Prepared::make(&source, request, 40_000, Some(Arc::clone(&first)), same_lines).unwrap();
            assert!(goes_on(&made));
            assert_same(&made, &anew(&source, request, 40_000), "same lines");
        }
        // Above what is kept, it is not gone on from, but stays.
        let above = Prepared::make(&source, &plain, PARTWAY + 10_000, Some(Arc::clone(&first)), true).unwrap();
        assert!(goes_on(&above));
        assert_eq!(above.mesh.triangle_count(), PARTWAY + 10_000);
        // Another line: begun anew, and the line is held.
        let lined = Request { lines: &lines, ..plain.clone() };
        let made = Prepared::make(&source, &lined, 40_000, Some(Arc::clone(&first)), false).unwrap();
        assert!(!goes_on(&made));
        assert_eq!(made.features.len(), 1);
        assert_same(&made, &anew(&source, &lined, 40_000), "a line more");
    }

    #[test]
    fn a_change_of_the_source_or_of_a_setting_is_never_answered_with_what_was_kept() {
        let source = dense();
        let mut moved = source.clone();
        moved.positions[5] *= 1.001;
        let mut fewer = source.clone();
        fewer.triangles.pop();
        let line = source.triangles[1000].map(|v| source.positions[v as usize]);
        let lines = [[line[0], line[1]]];
        let plain = Request { curvature_scale: Some(0.05), ..Default::default() };
        let lined = Request { lines: &lines, ..plain.clone() };
        let creased = Request { crease_angle: Some(0.5), ..plain.clone() };
        // One after the other through what is kept, as clicks are.
        for (source, request, what) in [
            (&source, &plain, "the first"),
            (&moved, &plain, "a vertex moved"),
            (&source, &plain, "the first again"),
            (&fewer, &plain, "a triangle gone"),
            (&source, &lined, "a line"),
            (&source, &creased, "an angle"),
            (&source, &plain, "neither"),
        ] {
            for ceiling in [80_000, 40_000] {
                let anew = Prepared::make(source, request, ceiling, None, false).unwrap();
                assert_same(&prepare(source, request, ceiling).unwrap(), &anew, what);
            }
        }
    }

    #[test]
    fn a_run_stopped_keeps_nothing() {
        let mut source = dense();
        source.positions[7] *= 1.002;
        let stop = Stop::new();
        stop.set();
        let stopped = Request { stop, ..Default::default() };
        assert!(matches!(prepare(&source, &stopped, 40_000), Err(Error::Cancelled)));
        let of_it = source_key(&source);
        assert!(PREPARED.find(|key| key.source == of_it).is_none());
    }
}
