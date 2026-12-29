use std::sync::Arc;

use crate::config::RemeshConfig;
use crate::crossfield;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::memo::Memo;
use crate::mesh::TriMesh;
use crate::pipeline::{Report, Target};
use crate::preprocess::{self, WorkMesh};
use crate::recorder::{self, Recorder, Shape};
use crate::singularity;
use crate::sizing;
use crate::spatial::Bvh;
use crate::stop::Stop;

use super::piece::Corners;
use super::pieces::MIN_PIECE_TRIANGLES;
use super::poles::imposed_on;
use super::quad_layout::QuadLayout;
use super::settle::{fitted_subdivided, found_among};
use super::{Guides, Stopwatch};

/// How large a work mesh a chain computes on, and what is set once it is no
/// longer wanted.
pub(super) struct WorkSize {
    pub(super) per_quad: f64,
    pub(super) least: usize,
    pub(super) most: usize,
    pub(super) stop: Stop,
}

/// Where a vertex lies on the work mesh of its piece: the piece, a triangle
/// of its work mesh and how much of each corner.
type Spot = (u32, [u32; 3], [f64; 3]);

/// What a shape calls for, measured once: how many quads any largest and
/// smallest quad make of it is then told at once, without meshing anything.
pub struct Analysis {
    /// One for each piece of the shape.
    pieces: Vec<sizing::Demand>,
    /// For each vertex of the shape, where it lies on the work mesh of its
    /// piece: the piece, a triangle of its work mesh and how much of each
    /// corner. None for a vertex of a piece that was not looked at.
    at_input: Vec<Option<Spot>>,
}

impl Analysis {
    /// Measures `input` under `config`, of which the adaptivity, the quads
    /// round a thin part and the contrast of the paint count, and not the
    /// target: no size is set yet. Curvature and thickness are read at the
    /// scale of the quads of a mesh of a few thousand.
    pub fn of(input: &TriMesh, guides: &Guides, config: &RemeshConfig) -> Result<Self> {
        config.validate()?;
        input.validate()?;
        // (As it is given: borders that the chain would stitch are borders
        // here, which makes a torn shell thinner than it is.)
        let chain = QuadLayout::default();
        let all = input.surface_area();
        let reference = (all / REFERENCE_QUADS).sqrt();
        if !(reference.is_finite() && reference > 0.0) {
            return Err(Error::InvalidMesh("a shape without a surface".into()));
        }
        let mut pieces = Vec::new();
        let mut at_input = vec![None; input.positions.len()];
        for (piece, origin) in input.pieces() {
            let area = piece.surface_area();
            let triangles = ((chain.triangles_per_quad * area / (reference * reference)) as usize)
                .clamp(MIN_PIECE_TRIANGLES, chain.max_triangles);
            let request = preprocess::Request {
                triangles,
                crease_angle: config.crease_angle,
                curvature_scale: Some(reference),
                edge_angle: config.edge_angle,
                ..Default::default()
            };
            // A piece no work mesh can be made of asks for nothing: it will
            // not be meshed either.
            let Ok(work) = preprocess::create(preprocess::Kind::Isotropic).preprocess(&piece, &request) else {
                continue;
            };
            let density: Option<Vec<f64>> = guides
                .density
                .filter(|density| density.len() == input.positions.len())
                .map(|density| origin.iter().map(|&v| density[v as usize]).collect());
            let painted = density.as_deref().map(|weights| sizing::Painted {
                source: &piece,
                weights,
                contrast: config.density_contrast,
            });
            let request = sizing::Request {
                edge_length: reference,
                bounds: None,
                adaptivity: config.adaptivity,
                painted,
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            // Diffused: a symmetric shape is measured symmetrically, which
            // Make Editable writes as weights.
            let tuning = sizing::Curvature { spread: sizing::Spread::Heat, ..Default::default() };
            let demand = sizing::Demand::measure(&tuning, &work, &request)?;
            // Each vertex of the piece reads the work mesh where it is nearest.
            let surface = Bvh::build(&work.mesh);
            let index = pieces.len() as u32;
            for (v, &at) in origin.iter().enumerate() {
                let Some(hit) = surface.closest_point(piece.positions[v]) else { continue };
                let corners = work.mesh.triangles[hit.triangle as usize];
                let shares = barycentric_of(corners.map(|c| work.mesh.positions[c as usize]), hit.point);
                at_input[at as usize] = Some((index, corners, shares));
            }
            pieces.push(demand);
        }
        if pieces.is_empty() {
            return Err(Error::InvalidMesh("no piece of the shape could be looked at".into()));
        }
        Ok(Self { pieces, at_input })
    }

    /// For each vertex of the shape, the edge its quads would have with
    /// quads between `smallest` and `largest`, and whether its shape calls
    /// for smaller ones than the smallest there. A vertex of a piece that
    /// was not looked at has no size (not a number).
    pub fn at_vertices(&self, largest: f64, smallest: f64) -> (Vec<f64>, Vec<bool>) {
        let reading = sizing::Reading::between(largest, smallest);
        let sizes: Vec<Vec<f64>> = self.pieces.iter().map(|piece| piece.sizes(&reading)).collect();
        let asked: Vec<Vec<f64>> = self.pieces.iter().map(|piece| piece.asks_at_vertices(&reading)).collect();
        self.at_input
            .iter()
            .map(|at| match at {
                Some(at) => (read_at(&sizes, at), read_at(&asked, at) < smallest),
                None => (f64::NAN, false),
            })
            .unzip()
    }

    /// For each vertex of the shape, the edge its quads would have with
    /// `quads` quads asked for, as a number and not as sizes: what the chain
    /// sizes them with then, each piece read for the edge of as many quads
    /// of one size (see [`sizing::Demand::for_as_many`]) as its share of the
    /// number, by its area and its paint. A vertex of a piece that was not
    /// looked at has no size (not a number).
    pub fn at_vertices_for(&self, quads: f64) -> Vec<f64> {
        let all: f64 = self.pieces.iter().map(sizing::Demand::painted_area).sum();
        let tuning = sizing::Curvature::default();
        let sizes: Vec<Vec<f64>> = self
            .pieces
            .iter()
            .map(|piece| {
                let share = quads * piece.painted_area() / all;
                piece.sizes(&piece.for_as_many(&tuning, (piece.area() / share).sqrt()))
            })
            .collect();
        self.at_input.iter().map(|at| at.as_ref().map_or(f64::NAN, |at| read_at(&sizes, at))).collect()
    }

    /// The area of the surface.
    pub fn area(&self) -> f64 {
        self.pieces.iter().map(sizing::Demand::area).sum()
    }

    /// How many quads there would be with quads between `smallest` and
    /// `largest`.
    pub fn quads(&self, largest: f64, smallest: f64) -> f64 {
        let reading = sizing::Reading::between(largest, smallest);
        self.pieces.iter().map(|piece| piece.quads(&reading)).sum()
    }

    /// The share of the surface that calls for quads smaller than
    /// `smallest`, with `largest` for the largest.
    pub fn below(&self, largest: f64, smallest: f64) -> f64 {
        let reading = sizing::Reading::between(largest, smallest);
        let under: f64 = self.pieces.iter().map(|piece| piece.below(&reading) * piece.area()).sum();
        under / self.area().max(f64::MIN_POSITIVE)
    }

    /// The smallest quad to go with `largest`, the largest quad the user
    /// asked for: how coarse the whole is to be is a matter of taste, and
    /// of what the mesh is for. The smallest comes down by steps of
    /// [`PROPOSED_STEP`] as long as each is worth it: as long as it gives
    /// what it calls for to more than [`PROPOSED_YIELD`] of a point of the
    /// surface for each per cent of quads it adds. A step that gains
    /// nothing is not taken, even when it costs nothing. A surface bumpy
    /// all over stops early, a smooth one with a few tight bends goes down
    /// to them. Then the thin parts (see [`Analysis::thin`]): the smallest
    /// is no larger than what nineteen twentieths of their surface calls
    /// for, whatever it costs, since quads round them were asked for. It is
    /// never less than [`PROPOSED_RANGE`] times less than the largest.
    pub fn smallest_for(&self, largest: f64) -> f64 {
        let floor = largest / PROPOSED_RANGE;
        let mut smallest = largest;
        let (mut quads, mut below) = (self.quads(largest, smallest), self.below(largest, smallest));
        while smallest / PROPOSED_STEP >= floor {
            let finer = smallest / PROPOSED_STEP;
            let (more, less) = (self.quads(largest, finer), self.below(largest, finer));
            let (gained, cost) = (100.0 * (below - less), 100.0 * (more / quads - 1.0));
            if gained <= PROPOSED_YIELD * cost {
                break;
            }
            (smallest, quads, below) = (finer, more, less);
        }
        let thin = self.thin_parts(largest);
        let all: f64 = thin.iter().map(|&(_, area)| area).sum();
        let mut under = 0.0;
        for (size, area) in thin {
            under += area;
            if under > 0.05 * all {
                smallest = smallest.min(size);
                break;
            }
        }
        smallest.clamp(floor, largest)
    }

    /// A largest and a smallest quad that make about `quads` quads, the
    /// smallest being [`Analysis::smallest_for`] the largest: the number
    /// the user asked for, told as sizes. None when `quads` is not a
    /// number of quads.
    ///
    /// Every quad being no larger than the largest, the largest is at least
    /// the edge of as many quads of one size. It is then raised for the
    /// smaller quads to fit in the number: the count goes about as the
    /// inverse square of the largest, which is followed until it is within
    /// [`PROPOSED_COUNT`] of the number, or [`PROPOSED_TRIES`] times.
    pub fn proposal_for(&self, quads: f64) -> Option<(f64, f64)> {
        if !(quads.is_finite() && quads >= 1.0) {
            return None;
        }
        let mut largest = (self.area() / quads).sqrt();
        let mut best = (f64::INFINITY, largest, largest);
        for _ in 0..PROPOSED_TRIES {
            let smallest = self.smallest_for(largest);
            let made = self.quads(largest, smallest);
            let off = (made / quads - 1.0).abs();
            if off < best.0 {
                best = (off, largest, smallest);
            }
            if off <= PROPOSED_COUNT || !(made.is_finite() && made > 0.0) {
                break;
            }
            largest *= (made / quads).sqrt();
        }
        Some((best.1, best.2))
    }

    /// The share of the surface on thin parts at the scale of `largest`,
    /// and the share of those that get the quads round them asked for with
    /// `smallest` for the smallest quad, both from 0 to 1.
    pub fn thin(&self, largest: f64, smallest: f64) -> (f64, f64) {
        let thin = self.thin_parts(largest);
        let all: f64 = thin.iter().map(|&(_, area)| area).sum();
        let served: f64 = thin.iter().filter(|&&(size, _)| size >= smallest).map(|&(_, area)| area).sum();
        // (An empty sum is -0.)
        ((all / self.area().max(f64::MIN_POSITIVE)).max(0.0), if all > 0.0 { (served / all).max(0.0) } else { 1.0 })
    }

    /// The thin parts at the scale of `largest`, smallest first: the edge
    /// each vertex of them calls for and the area it stands for. A part is
    /// thin there when it asks for quads smaller than the largest to go
    /// round it: fingers, a wire, a wrist under coarse quads. A part found
    /// thin but thick enough for the largest asks for nothing: a limb, a
    /// torso.
    fn thin_parts(&self, largest: f64) -> Vec<(f64, f64)> {
        let mut thin: Vec<(f64, f64)> =
            self.pieces.iter().flat_map(|piece| piece.thin_parts()).filter(|&(size, _)| size < largest).collect();
        thin.sort_by(|a, b| a.0.total_cmp(&b.0));
        thin
    }
}

/// The value at a vertex of the shape of `values`, one list per piece of
/// [`Analysis`] with one value per vertex of its work mesh: those of the
/// corners of the triangle the vertex lies on, each by its share.
fn read_at(values: &[Vec<f64>], (piece, corners, shares): &Spot) -> f64 {
    (0..3).map(|k| shares[k] * values[*piece as usize][corners[k] as usize]).sum()
}

/// How much of each corner of a triangle a point of it is made of.
pub(super) fn barycentric_of([a, b, c]: [Vec3; 3], p: Vec3) -> [f64; 3] {
    let (ab, ac, ap) = (b - a, c - a, p - a);
    let (d00, d01, d11, d20, d21) = (ab.dot(ab), ab.dot(ac), ac.dot(ac), ap.dot(ab), ap.dot(ac));
    let det = d00 * d11 - d01 * d01;
    if det.abs() < 1e-300 {
        return [1.0, 0.0, 0.0];
    }
    let v = (d11 * d20 - d01 * d21) / det;
    let w = (d00 * d21 - d01 * d20) / det;
    [1.0 - v - w, v, w]
}

/// Quads of the mesh at whose scale a shape is looked at before any size is
/// set.
const REFERENCE_QUADS: f64 = 4000.0;

/// How [`Analysis::smallest_for`] comes down, and how near the number
/// [`Analysis::proposal_for`] makes, in how many tries.
pub const PROPOSED_STEP: f64 = 1.5;

pub const PROPOSED_YIELD: f64 = 0.25;

pub const PROPOSED_RANGE: f64 = 16.0;

pub const PROPOSED_COUNT: f64 = 0.01;

pub const PROPOSED_TRIES: usize = 8;

/// The density painted on `input`, if any, as the sizer takes it.
pub(super) fn painted_of<'a>(input: &'a TriMesh, guides: &Guides<'a>, contrast: f64) -> Option<sizing::Painted<'a>> {
    guides.density.map(|weights| sizing::Painted { source: input, weights, contrast })
}

/// Whether `largest` and `smallest` are the sizes of quads they are given as.
pub(super) fn check_sizes(largest: f64, smallest: f64) -> Result<()> {
    if smallest.is_finite() && smallest > 0.0 && largest.is_finite() && largest >= smallest {
        return Ok(());
    }
    Err(Error::InvalidParams(format!("quads from {smallest} to {largest}: not a smallest and a largest size")))
}

/// What the stages common to the field-based chains produce.
pub(super) struct Fields {
    pub(super) work: WorkMesh,
    pub(super) field: crossfield::CrossField,
    /// Edge length of the quads to come, and how many that makes.
    pub(super) edge_length: f64,
    pub(super) quads: f64,
    /// Whether they are the same with the curves let go round acute corners
    /// ([`Corners::Released`]).
    pub(super) released_alike: bool,
}

/// Longest edge of the work mesh for the edge of a quad, where the quads are
/// smaller than its triangles.
const WORK_EDGE_PER_QUAD: f64 = 1.0;

/// How many times the triangles it is asked for a work mesh made finer may
/// have.
const REFINED_MOST: usize = 2;

/// Preprocessing, sizing, cross field and singularity simplification.
/// `guides` is given by the chains whose quads may vary in size.
#[allow(clippy::too_many_arguments)]
pub(super) fn fields(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    across_lines: bool,
    corners: Corners,
    locked_clearance: f64,
    report: &mut Report,
    clock: &mut Stopwatch,
    recorder: &mut dyn Recorder,
) -> Result<Fields> {
    config.validate()?;
    input.validate()?;
    let QuadSize { quads, edge_length, bounds, analysis } = quad_size(input, config, size, guides, recorder)?;
    if let Some((largest, smallest, wanted, below)) = analysis {
        (report.largest_edge, report.smallest_edge) = (largest, smallest);
        (report.quads_wanted, report.below_smallest) = (wanted, below);
        clock.lap(report, "analysis");
    }
    report.edge_length = edge_length;

    recorder.begin("preprocessing")?;
    let triangles = ((size.per_quad * quads) as usize).clamp(size.least, size.most);
    let work_request = preprocess::Request {
        triangles,
        curves: guides.map_or(&[], |guides| guides.curves),
        lines: guides.map_or(&[], |guides| guides.lines),
        refinement: None,
        release_tips: corners == Corners::Released,
        locked_clearance: locked_clearance * edge_length,
        stop: size.stop.clone(),
        ..sharp_request(config, edge_length)
    };
    let mut work = preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &work_request)?;
    report.working_vertices = work.mesh.positions.len();
    report.work_slivers = preprocess::slivers(&work.mesh);
    report.feature_edges = work.feature_edges.len();
    report.guide_gaps = work.guide_gaps;
    report.tip_edges_let_go = work.tip_edges_let_go;
    let mut acute_tips = work.acute_tips;
    clock.lap(report, "preprocess");
    recorder.count(recorder::TRIS, work.mesh.triangles.len());
    recorder::show_work(recorder, &work);

    if let Some(guides) = guides {
        recorder.begin("sizing")?;
        let request = sizing::Request {
            edge_length,
            bounds,
            adaptivity: config.adaptivity,
            painted: painted_of(input, guides, config.density_contrast),
            quads_around: config.quads_around,
            quads_a_turn: config.quads_a_turn,
        };
        let sizer = sizing::create(sizing::Kind::Curvature);
        work.sizing = sizer.size(&work, &request)?;
        clock.lap(report, "sizing");
        // Where the quads are to be smaller than the triangles of the work
        // mesh (a thin wall, whose quads are as small as it is thick), the
        // work mesh is made again, finer there, and the sizes read again on
        // it: the quads are read off its triangles, which would otherwise
        // cut through the wall.
        let lengths: Vec<f64> = work.sizing.iter().map(|factor| WORK_EDGE_PER_QUAD * factor * edge_length).collect();
        if let Some(refinement) = preprocess::Refinement::new(&work, &lengths, triangles, REFINED_MOST * triangles) {
            recorder.begin("refinement")?;
            let finer = preprocess::Request { refinement: Some(&refinement), ..work_request.clone() };
            work = preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &finer)?;
            acute_tips |= work.acute_tips;
            report.working_vertices = work.mesh.positions.len();
            report.work_slivers = preprocess::slivers(&work.mesh);
            report.feature_edges = work.feature_edges.len();
            report.guide_gaps = work.guide_gaps;
            report.tip_edges_let_go = work.tip_edges_let_go;
            recorder::show_work(recorder, &work);
            work.sizing = sizer.size(&work, &request)?;
            clock.lap(report, "refinement");
            recorder.count(recorder::TRIS, work.mesh.triangles.len());
        }
        recorder::show_sizing(recorder, &work);
    }

    if let Some(guides) = guides {
        work.imposed = imposed_on(&work, guides.poles, 2.0 * edge_length);
        report.poles_imposed += work.imposed.len();
        if fitted_subdivided(config.volume_fit, config.fitter) {
            work.found_edges = found_among(&work, guides.hard);
        }
    }

    recorder.begin("cross field")?;
    let field_request = crossfield::Request { alignment: config.alignment, seed: config.seed };
    let mut field = crossfield::create(crossfield::Kind::Power).solve(&work, &field_request)?;
    clock.lap(report, "cross field");
    recorder::show_field(recorder, "cross-field", &work, &field);

    if config.singularity_reach > 0.0 {
        recorder.begin("singularities")?;
        let request = singularity::Request {
            alignment: config.alignment,
            tolerance: config.singularity_tolerance,
            reach: Some(config.singularity_reach * edge_length),
            across_lines,
        };
        field = singularity::create(singularity::Kind::PairCancellation).optimize(&work, &field, &request)?.0;
    }
    let mut acute_corners = 0;
    if corners == Corners::Held {
        let (locked, locks) = singularity::lock_acute_corners(&work, &field, config.alignment)?;
        if locks.found > 0 {
            recorder.record(
                "notes/lines",
                Shape::Note(&format!(
                    "acute corners of curves drawn: {} with no quarter turn, {} given one",
                    locks.found, locks.locked
                )),
            );
        }
        report.corners_held += locks.locked;
        report.acute_corners += locks.found;
        acute_corners = locks.found;
        field = locked;
    }
    let (positive, negative, _) = field.singularities();
    report.singularities = (positive, negative);
    clock.lap(report, "singularities");
    recorder.count(recorder::POLES, positive + negative);
    recorder::show_field(recorder, "singularities", &work, &field);
    Ok(Fields { work, field, edge_length, quads, released_alike: !acute_tips && acute_corners == 0 })
}

/// The size of the quads a chain makes of `input` under `config`.
pub(super) struct QuadSize {
    /// How many quads, and the edge of a quad of the mean size.
    pub(super) quads: f64,
    pub(super) edge_length: f64,
    /// The largest and the smallest edge, where sizes are asked for.
    pub(super) bounds: Option<(f64, f64)>,
    /// Where sizes are asked for: the largest and the smallest edge the
    /// quads get, the quads the shape called for, and the share of the
    /// surface that called for smaller ones than the smallest.
    pub(super) analysis: Option<(f64, f64, f64, f64)>,
}

/// How large the quads of `input` are under `config`: from the number asked
/// for and the area, from the edge asked for, or, sizes asked for, from the
/// quads the shape calls for between them, looked at on a work mesh of its
/// own. What both the remesh and [`Remesher::hard_edges`] read the size of
/// the quads from. That work mesh is kept ([`LOOKED_AT`]).
pub(super) fn quad_size(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    recorder: &mut dyn Recorder,
) -> Result<QuadSize> {
    quad_size_with(input, config, size, guides, recorder, &mut |key, make| {
        let key = (preprocess::source_key(input), key);
        if let Some(kept) = LOOKED_AT.get(&key) {
            return Ok(kept);
        }
        LOOKED_AT.make_way();
        let made = Arc::new(make()?);
        LOOKED_AT.keep(key, Arc::clone(&made));
        Ok(made)
    })
}

/// The work mesh the shape was last looked at on, sizes asked for, with what
/// tells its source ([`preprocess::source_key`]): the tries of a run that
/// are done again and the next run on the same source (a live draft after
/// a change of its loops or poles) find it made, 5 s of a 26 s draft on a
/// head of 230 000 triangles. One only, as the source prepared is, or one for
/// each of the tries made side by side.
static LOOKED_AT: Memo<(u64, Vec<u64>), WorkMesh> = Memo::new();

/// Of the work meshes looked at, as many are kept as there is room for (see
/// [`crate::memo::Room`]).
pub(super) fn shrink_looked_at() {
    LOOKED_AT.shrink();
}

/// Gives the work mesh a shape is looked at on: the one kept under a key,
/// all that it depends on besides the shape, or the one made, then kept.
pub(super) type LookedAt<'a> = dyn FnMut(Vec<u64>, &dyn Fn() -> Result<WorkMesh>) -> Result<Arc<WorkMesh>> + 'a;

/// [`quad_size`], where the work mesh the shape is looked at on, sizes asked
/// for, comes from `looked_at`.
pub(super) fn quad_size_with(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    recorder: &mut dyn Recorder,
    looked_at: &mut LookedAt,
) -> Result<QuadSize> {
    let area = input.surface_area();
    let (quads, edge_length, bounds) = match config.target {
        Target::QuadCount(0) => return Err(Error::InvalidParams("target quad count is zero".into())),
        Target::QuadCount(count) => (count as f64, (area / count as f64).sqrt(), None),
        Target::EdgeLength(length) if length.is_finite() && length > 0.0 => (area / (length * length), length, None),
        Target::EdgeLength(length) => {
            return Err(Error::InvalidParams(format!("edge length {length} is not positive")));
        }
        // The size is asked for: the shape is looked at first, on a work
        // mesh of its own, for the number of quads that makes. The rest is
        // then done as for that number.
        Target::SizeRange { largest, smallest } => {
            check_sizes(largest, smallest)?;
            recorder.begin("analysis")?;
            let between = (largest * smallest).sqrt();
            let triangles = ((size.per_quad * area / (between * between)) as usize).clamp(size.least, size.most);
            let request = preprocess::Request { triangles, stop: size.stop.clone(), ..sharp_request(config, between) };
            let angle = |angle: Option<f64>| [angle.is_some() as u64, angle.map_or(0, f64::to_bits)];
            let mut key = vec![triangles as u64, between.to_bits()];
            key.extend(angle(request.crease_angle));
            key.extend(angle(request.edge_angle));
            let make = || preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &request);
            let looked_at = looked_at(key, &make)?;
            let asked = sizing::Request {
                edge_length: between,
                bounds: Some((largest, smallest)),
                adaptivity: config.adaptivity,
                painted: guides.and_then(|guides| painted_of(input, guides, config.density_contrast)),
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            let demand = sizing::Demand::measure(&sizing::Curvature::default(), &looked_at, &asked)?;
            let reading = sizing::Reading::between(largest, smallest);
            let wanted = demand.quads(&reading).max(1.0);
            // More than may be made: every quad larger, by as much as it takes.
            let most = (config.most_quads.max(1)) as f64;
            let larger = if wanted > most { (wanted / most).sqrt() } else { 1.0 };
            let quads = wanted.min(most);
            let analysis = (largest * larger, smallest * larger, wanted, demand.below(&reading));
            return Ok(QuadSize {
                quads,
                edge_length: (area / quads).sqrt(),
                bounds: Some((largest * larger, smallest * larger)),
                analysis: Some(analysis),
            });
        }
    };
    Ok(QuadSize { quads, edge_length, bounds, analysis: None })
}

/// What preprocessing is asked of the hard edges under `config`, for quads
/// `edge_length` long: the angles, and the size of the quads they are read
/// at. The same for the remesh and for [`Remesher::hard_edges`].
pub(super) fn sharp_request(config: &RemeshConfig, edge_length: f64) -> preprocess::Request<'static> {
    preprocess::Request {
        crease_angle: config.crease_angle,
        curvature_scale: Some(edge_length),
        edge_angle: config.edge_angle,
        ..Default::default()
    }
}
