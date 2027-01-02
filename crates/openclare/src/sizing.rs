//! Sizing: how large the quads should be, place by place.
//!
//! The shape says it. At each point it calls for a size, by one rule: so
//! many quads to go round. Round a thin part, a finger say, that is its
//! girth over that number, without which it comes out flat and its volume
//! is lost. A part much wider than it is thick (a wall, a plate, a shell) is
//! a sheet and not a finger: its thickness asks for nothing, what it needs
//! being at its rim, where it bends tightly. Where the surface bends, so
//! many quads go round the circle it bends along: a cylinder is that many
//! quads round, be it a pipe or a tower. What the user painted multiplies it. The size is that, kept
//! between a smallest and a largest quad: the largest wherever the shape
//! asks for nothing smaller, the smallest where it would ask for less. It is
//! then smoothed and graded, since the map can only follow a size that
//! changes gently.
//!
//! The number of quads is what that makes, and no setting of its own. Asked
//! for a number, the sizer cannot give every bend its quads to a turn, the
//! number setting the scale: it measures the bends against the typical one,
//! follows them part of the way (the adaptivity) and looks for the size
//! that goes with the typical one, that gives the number.
//!
//! What a chain is given is one factor per vertex of the work mesh, by which
//! the edge length of as many quads of one size is multiplied there.
//!
//! The stage is a [`Sizer`]; chains get one from [`create`]. [`Demand`] is
//! what the shape calls for before any bound: measured once, it tells at
//! once how many quads any pair of bounds makes.

use std::cmp::Reverse;
use std::collections::BinaryHeap;
use std::fmt;
use std::str::FromStr;

use crate::curvature::TensorField;
use crate::diffusion::{self, Heat};
use crate::error::{Error, Result};
use crate::mesh::{Topology, TriMesh};
use crate::preprocess::WorkMesh;
use crate::spatial::Bvh;
use crate::thickness;

/// A density painted on the input, as weights: 0 where `source` should be
/// least dense, 1 where it should be most, anything in between in between.
#[derive(Clone, Copy)]
pub struct Painted<'a> {
    pub source: &'a TriMesh,
    /// One weight per vertex of `source`, in `0..=1`.
    pub weights: &'a [f64],
    /// How many times more quads per unit of area a weight of 1 gets than a
    /// weight of 0.
    pub contrast: f64,
}

#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Edge length of as many quads of one size as there are to be: what
    /// the factors are of, and what sets the number of quads.
    pub edge_length: f64,
    /// The largest and the smallest edge a quad may have, in that order.
    /// Without, the sizes are read for the number of quads `edge_length`
    /// stands for (see [`Demand::for_as_many`]).
    pub bounds: Option<(f64, f64)>,
    /// When a number of quads is asked for (no `bounds`), how much the size
    /// follows the way the surface bends: 0 not at all; at 1 the error to
    /// the surface is evened out. With `bounds` it is not read: every bend
    /// gets its quads to a turn.
    pub adaptivity: f64,
    /// Quads that go round the circle the surface bends along: with
    /// `bounds`, a cylinder is that many quads round, as far as the largest
    /// and the smallest quad allow, and 0 does not look at how the surface
    /// bends. Without `bounds` the number of quads sets the scale and this
    /// is not read.
    pub quads_a_turn: f64,
    pub painted: Option<Painted<'a>>,
    /// Fewest quads that should go round a thin part; 0 not to care.
    pub quads_around: f64,
}

pub trait Sizer {
    fn kind(&self) -> Kind;
    /// The factor on the edge length at each vertex of `work`.
    fn size(&self, work: &WorkMesh, request: &Request) -> Result<Vec<f64>>;
    /// What the shape calls for at each vertex of `work`, before any bound:
    /// see [`Demand`].
    fn demand(&self, work: &WorkMesh, request: &Request) -> Result<Demand>;
    /// The reading of `demand` that makes as many quads as quads of the
    /// edge `edge_length`, all alike, would (see [`Demand::for_as_many`]).
    fn for_as_many(&self, demand: &Demand, edge_length: f64) -> Reading;
    /// How many times wider than it is thick a part is when it is a sheet,
    /// whose thickness asks for nothing.
    fn sheet(&self) -> f64;
}

/// The sizers [`create`] knows how to build.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// From the curvature of the surface and the painted density.
    Curvature,
}

impl Kind {
    pub const ALL: &[Kind] = &[Kind::Curvature];

    pub fn name(self) -> &'static str {
        match self {
            Kind::Curvature => "curvature",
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
            Error::InvalidParams(format!("unknown sizer '{name}' (known: {})", known.join(", ")))
        })
    }
}

/// Builds the sizer of that kind with its default tuning.
pub fn create(kind: Kind) -> Box<dyn Sizer> {
    match kind {
        Kind::Curvature => Box::new(Curvature::default()),
    }
}

/// The same, smoothing over its lengths as `spread` says.
pub fn create_with(kind: Kind, spread: Spread) -> Box<dyn Sizer> {
    match kind {
        Kind::Curvature => Box::new(Curvature { spread, ..Curvature::default() }),
    }
}

#[derive(Clone, Debug)]
pub struct Curvature {
    /// When a number of quads is asked for and not their size: the largest
    /// factor the bends alone may put between the size of a quad and that
    /// of the surface that bends as it typically does, either way; and how
    /// many times smaller than the edge of as many quads of one size the
    /// smallest quad may be. Thinner than that last one allows, a part is
    /// beyond what the number can render.
    pub shape_range: f64,
    pub finest: f64,
    /// When a number of quads is asked for, curvature below this over the
    /// edge asked for is not felt at that size: it is added to the curvature
    /// read everywhere, and the flat is not flatter than that. When sizes
    /// are asked for the largest quad is what is flat, and nothing is added.
    pub felt: f64,
    /// Length, in edges asked for, over which curvature is read: details
    /// smaller than that do not call for smaller quads.
    pub reading_scale: f64,
    /// Length, in edges asked for, over which the size is smoothed.
    pub smoothing_scale: f64,
    /// How the curvature and the size are smoothed over those lengths.
    pub spread: Spread,
    /// How far across a part is looked for its other side, in edges asked
    /// for and for each quad wanted round it: thicker than that, a part is
    /// thick enough whatever the size there.
    pub thin_reach: f64,
    /// How many times wider than it is thick a part is when it is a sheet,
    /// whose thickness asks for nothing: a finger is as wide as it is
    /// thick, a wall or the shell of a building many times wider. Measured
    /// on the ogre, 4 leaves its thin parts as they were; on the shell of
    /// a generated building it takes the share of the surface found thin
    /// from 78 % to 33 %, the beams, the railings and the rims of slabs.
    pub sheet: f64,
    /// How fast the size may grow away from a smaller one: by this much of
    /// a length, per length travelled.
    pub gradation: f64,
}

impl Default for Curvature {
    fn default() -> Self {
        Self {
            shape_range: 3.0,
            finest: 4.0,
            felt: 0.05,
            reading_scale: 0.5,
            smoothing_scale: 1.5,
            spread: Spread::Passes,
            thin_reach: 3.0,
            sheet: 4.0,
            gradation: 0.5,
        }
    }
}

/// How the curvature and the size are smoothed over a length.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Spread {
    /// Each vertex averaged with its one-ring, as many times as reach the
    /// length on the work mesh: what a run sizes with. Diffusing measured
    /// no better on the twelve models of the bench, slightly worse (PR
    /// #525, batch three-budgets-525 of lab).
    Passes,
    /// Diffused as heat that far (see [`crate::diffusion`]): the same on any
    /// triangles of the surface, so that a symmetric shape is measured
    /// symmetrically on a work mesh that is not. What the analysis reads
    /// (see [`crate::Analysis`]), Make Editable writing it as weights.
    Heat,
}

/// How what the shape calls for is read into sizes.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Reading {
    /// The edge a bend is measured against: one that the quads of that
    /// edge go round in [`Request::quads_a_turn`] is given `level`.
    pub flat: f64,
    /// The edge of the quads where the surface bends as `flat` says.
    pub level: f64,
    /// How many times larger or smaller than `level` a bend may make a
    /// quad. Infinite for the bounds alone to tell.
    pub range: f64,
    /// The largest and the smallest edge a quad may have.
    pub largest: f64,
    pub smallest: f64,
}

impl Reading {
    /// Sizes asked for: what calls for the largest quad or more is flat and
    /// gets it, the rest what it calls for, down to the smallest.
    pub fn between(largest: f64, smallest: f64) -> Self {
        Self { flat: largest, level: largest, range: f64::INFINITY, largest, smallest }
    }
}

/// How a [`Demand`] smooths the size: so many passes over the one-ring, or
/// heat for so long.
enum Smoothing {
    Passes(usize),
    Heat(Heat, f64),
}

/// What the shape calls for at each vertex of a work mesh, before any bound
/// on the size of the quads. Measuring it is the long part; what a pair of
/// bounds makes of it is then told at once.
pub struct Demand {
    /// The vertices of the work mesh, the area each stands for, and which
    /// are joined by an edge.
    positions: Vec<crate::math::Vec3>,
    areas: Vec<f64>,
    topology: Topology,
    /// The circle the surface bends along, over the quads to a turn: the
    /// largest quad that goes round it in that many. Where nothing bends
    /// it is some ten edges of the size asked for.
    bend: Vec<f64>,
    /// The edge a thin part calls for: its girth over the quads wanted
    /// round it. Infinite where nothing is thin, and on a sheet.
    thin: Vec<f64>,
    /// What the paint multiplies the size by, the weight 0 being 1.
    paint: Vec<f64>,
    /// How far a bend takes the size from that of what is flat towards that
    /// of so many quads to a turn, as a logarithm: all the way (1) when
    /// sizes are asked for, half way at most for a number (the adaptivity),
    /// none (0) when the bends are not looked at.
    follow: f64,
    /// How the size is smoothed as far as the smoothing scale.
    smoothing: Smoothing,
    gradation: f64,
}

impl Demand {
    /// Measures what `work` calls for under `request`, whose `edge_length`
    /// says about how large the quads are to be: curvature is read, the
    /// size smoothed and thin parts looked for at that scale.
    pub fn measure(tuning: &Curvature, work: &WorkMesh, request: &Request) -> Result<Self> {
        if !(0.0..=1.0).contains(&request.adaptivity) {
            return Err(Error::InvalidParams(format!("adaptivity {} is not between 0 and 1", request.adaptivity)));
        }
        if !(request.quads_a_turn.is_finite() && request.quads_a_turn >= 0.0) {
            return Err(Error::InvalidParams(format!(
                "quads to a turn: {} is not a number of quads",
                request.quads_a_turn
            )));
        }
        if !(request.quads_around.is_finite() && request.quads_around >= 0.0) {
            return Err(Error::InvalidParams(format!(
                "quads around a thin part: {} is not a number of quads",
                request.quads_around
            )));
        }
        if !(request.edge_length.is_finite() && request.edge_length > 0.0) {
            return Err(Error::InvalidParams(format!("edge length {} is not positive", request.edge_length)));
        }
        let mesh = &work.mesh;
        let vertices = mesh.positions.len();
        let topology = Topology::build(mesh);
        let work_edge = mesh.edge_length_stats().1.max(f64::MIN_POSITIVE);
        // n smoothing passes reach about sqrt(n) edges.
        let passes_over = |length: f64| ((length / work_edge).powi(2).round() as usize).clamp(1, 400);

        // For a number the quads to a turn cancel out, the bends being
        // measured against the typical one: any number does.
        let (follow, quads_a_turn) = match request.bounds {
            Some(_) if request.quads_a_turn == 0.0 => (0.0, 1.0),
            Some(_) => (1.0, request.quads_a_turn),
            None => (0.5 * request.adaptivity, 12.0),
        };
        let mut bend = vec![f64::INFINITY; vertices];
        if follow > 0.0 {
            let reading = tuning.reading_scale * request.edge_length;
            let bending = match tuning.spread {
                Spread::Passes => TensorField::on_smooth_patches(
                    mesh,
                    &work.normals,
                    &work.areas,
                    &topology.neighbors,
                    &work.feature_edges,
                    passes_over(reading),
                ),
                Spread::Heat => TensorField::diffused_on_smooth_patches(
                    mesh,
                    &work.normals,
                    &work.areas,
                    &work.feature_edges,
                    reading,
                ),
            }
            .principal(&work.normals);
            // For a number, curvature below what the quads can feel does
            // not count. For sizes the largest quad says what is flat.
            let floor = if request.bounds.is_some() { 0.0 } else { tuning.felt / request.edge_length };
            for v in 0..vertices {
                let strongest = bending.k1[v].abs().max(bending.k2[v].abs()) + floor;
                // A circle of radius 1 / k, in so many quads.
                bend[v] = std::f64::consts::TAU / (strongest * quads_a_turn);
            }
        }

        let mut thin = vec![f64::INFINITY; vertices];
        if request.quads_around > 0.0 {
            let reach = request.quads_around * request.edge_length * tuning.thin_reach;
            let measured = thickness::measure(mesh, &work.normals, reach);
            for v in 0..vertices {
                if measured.width[v] <= tuning.sheet * measured.across[v] {
                    thin[v] = measured.girth[v] / request.quads_around;
                }
            }
        }

        let mut paint = vec![1.0; vertices];
        if let Some(painted) = request.painted {
            if painted.weights.len() != painted.source.positions.len() {
                return Err(Error::InvalidParams(format!(
                    "{} weights painted for {} vertices",
                    painted.weights.len(),
                    painted.source.positions.len()
                )));
            }
            if painted.weights.iter().any(|w| !(0.0..=1.0).contains(w)) {
                return Err(Error::InvalidParams("painted weights must lie between 0 and 1".into()));
            }
            if !(painted.contrast.is_finite() && painted.contrast >= 1.0) {
                return Err(Error::InvalidParams(format!("density contrast {} is not 1 or more", painted.contrast)));
            }
            // Each vertex of the work mesh reads the paint at the nearest
            // point of the input. A weight of 1 means `contrast` times the
            // quads per area of a weight of 0, and the edge length goes as
            // the inverse square root of that. With sizes, a weight of 0 is
            // the largest quad; for a number the level is looked for, and
            // only the difference between weights counts.
            let surface = Bvh::build(painted.source);
            let full = painted.contrast.ln();
            for v in 0..vertices {
                let Some(hit) = surface.closest_point(mesh.positions[v]) else { continue };
                let triangle = painted.source.triangles[hit.triangle as usize];
                let share = barycentric(painted.source.corners(hit.triangle as usize), hit.point);
                let weight: f64 = (0..3).map(|k| share[k] * painted.weights[triangle[k] as usize]).sum();
                paint[v] = (-0.5 * weight.max(0.0) * full).exp();
            }
        }

        Ok(Self {
            positions: mesh.positions.clone(),
            areas: work.areas.clone(),
            topology,
            bend,
            thin,
            paint,
            follow,
            smoothing: match tuning.spread {
                Spread::Passes => Smoothing::Passes(passes_over(tuning.smoothing_scale * request.edge_length)),
                Spread::Heat => Smoothing::Heat(
                    Heat::new(mesh, &work.areas),
                    diffusion::time_for(tuning.smoothing_scale * request.edge_length),
                ),
            },
            gradation: tuning.gradation,
        })
    }

    /// The edge length at each vertex under `reading`.
    pub fn sizes(&self, reading: &Reading) -> Vec<f64> {
        self.sizes_at(&self.asked(reading), reading)
    }

    /// What the bend and the paint ask at each vertex, as the logarithm of a
    /// part of the level of `reading`, smoothed: the map can only follow a
    /// size that changes gently. The level itself does not come into it,
    /// but for how far under it the largest quad is.
    fn asked(&self, reading: &Reading) -> Vec<f64> {
        let areas = &self.areas;
        let vertices = self.positions.len();
        let most = (reading.largest / reading.level).ln();
        let mut asked: Vec<f64> =
            (0..vertices).map(|v| self.by_bend(v, reading).ln().min(most) + self.paint[v].ln()).collect();
        let first = asked.first().copied().unwrap_or(0.0);
        if asked.iter().all(|&a| a == first) {
            return asked;
        }
        match &self.smoothing {
            Smoothing::Heat(heat, time) => return heat.spread(&asked, *time),
            &Smoothing::Passes(passes) => {
                for _ in 0..passes {
                    let previous = asked.clone();
                    for v in 0..vertices {
                        let (mut sum, mut weight) = (previous[v] * areas[v], areas[v]);
                        for &nb in &self.topology.neighbors[v] {
                            sum += previous[nb as usize] * areas[nb as usize];
                            weight += areas[nb as usize];
                        }
                        if weight > 0.0 {
                            asked[v] = sum / weight;
                        }
                    }
                }
            }
        }
        asked
    }

    /// The sizes that go with what is `asked`, at the level of `reading`.
    fn sizes_at(&self, asked: &[f64], reading: &Reading) -> Vec<f64> {
        // A thin part is not smoothed away: its size is a bound, and the
        // others come down to it gently.
        let mut sizes: Vec<f64> = asked
            .iter()
            .zip(&self.thin)
            .map(|(asked, thin)| (reading.level * asked.exp()).min(*thin).clamp(reading.smallest, reading.largest))
            .collect();
        let least = sizes.iter().copied().fold(f64::INFINITY, f64::min);
        if sizes.iter().any(|&size| size > least) {
            grade(&mut sizes, &self.positions, &self.topology, self.gradation);
        }
        sizes
    }

    /// The edge the bend at `v` calls for, as a part of the level. When
    /// sizes are asked for it is the edge of so many quads to a turn. For a
    /// number it is nearer flat: a chord of length l on a circle of radius r
    /// strays from it by l² / 8r, so for the same error everywhere l goes
    /// as √r, which is half way, as a logarithm, between the edge of what is
    /// flat and that of so many quads to a turn. That is an adaptivity of
    /// 1; less is nearer flat still.
    fn by_bend(&self, v: usize, reading: &Reading) -> f64 {
        if self.follow == 0.0 {
            return 1.0;
        }
        let asked = (self.bend[v] / reading.flat).powf(self.follow);
        if reading.range.is_finite() { asked.clamp(1.0 / reading.range, reading.range) } else { asked }
    }

    /// The edge vertex `v` asks for under `reading`, before the smallest
    /// quad and any smoothing: what the bend asks, as far as the largest
    /// quad allows, by the paint, and no more than a thin part allows. As
    /// [`Demand::sizes`] has it.
    fn asks(&self, v: usize, reading: &Reading) -> f64 {
        ((reading.level * self.by_bend(v, reading)).min(reading.largest) * self.paint[v]).min(self.thin[v])
    }

    /// How many quads that makes: a region of area A holds A / s² of them.
    pub fn quads(&self, reading: &Reading) -> f64 {
        self.sizes(reading).iter().zip(&self.areas).map(|(size, area)| area / (size * size)).sum()
    }

    /// The share of the surface that calls for quads smaller than the
    /// smallest: what comes out coarser than its shape asks.
    pub fn below(&self, reading: &Reading) -> f64 {
        let (mut under, mut all) = (0.0, 0.0);
        for (v, &area) in self.areas.iter().enumerate() {
            let wanted = self.asks(v, reading);
            under += if wanted < reading.smallest { area } else { 0.0 };
            all += area;
        }
        if all > 0.0 { under / all } else { 0.0 }
    }

    /// The area of the surface measured.
    pub fn area(&self) -> f64 {
        self.areas.iter().sum()
    }

    /// The edge each vertex asks for under `reading`, before the smallest
    /// quad and any smoothing.
    pub fn asks_at_vertices(&self, reading: &Reading) -> Vec<f64> {
        (0..self.areas.len()).map(|v| self.asks(v, reading)).collect()
    }

    /// The area as the paint counts it: a region of the weight 1 holds
    /// `contrast` times the quads of one of the weight 0. What shares a
    /// number of quads between the pieces of a shape.
    pub fn painted_area(&self) -> f64 {
        self.areas.iter().zip(&self.paint).map(|(area, paint)| area / (paint * paint)).sum()
    }

    /// The edge the thin parts call for, at each of their vertices, and the
    /// area each stands for: what is found thin and is not a sheet. Whether
    /// that asks for anything depends on the largest quad: a limb found thin
    /// calls for an edge larger than most largest quads, and gets those.
    pub fn thin_parts(&self) -> Vec<(f64, f64)> {
        (0..self.areas.len()).filter(|&v| self.thin[v].is_finite()).map(|v| (self.thin[v], self.areas[v])).collect()
    }

    /// The reading that makes as many quads as quads of the edge
    /// `edge_length`, all alike, would: flat is how the surface typically
    /// bends, a bend may take the size `tuning.shape_range` times either
    /// way from there, and the level is looked for that gives the number.
    /// Thin parts keep what they call for, down to `tuning.finest` times
    /// less than `edge_length`: the others make up for them.
    pub fn for_as_many(&self, tuning: &Curvature, edge_length: f64) -> Reading {
        let logarithms: Vec<f64> = self.bend.iter().map(|bend| bend.ln()).collect();
        let flat = if self.follow > 0.0 { weighted_mean(&logarithms, &self.areas).exp() } else { edge_length };
        let mut reading = Reading {
            flat,
            level: edge_length,
            range: tuning.shape_range,
            largest: f64::INFINITY,
            smallest: edge_length / tuning.finest.max(1.0),
        };
        let area: f64 = self.areas.iter().sum();
        let quads = area / (edge_length * edge_length);
        // The higher the level, the larger the quads, the fewer. With no
        // largest quad, what is asked is the same at every level.
        let asked = self.asked(&reading);
        let (mut low, mut high) = ((edge_length / 64.0).ln(), (edge_length * 64.0).ln());
        for _ in 0..40 {
            let middle = 0.5 * (low + high);
            reading.level = middle.exp();
            let made: f64 =
                self.sizes_at(&asked, &reading).iter().zip(&self.areas).map(|(size, area)| area / (size * size)).sum();
            if made > quads {
                low = middle;
            } else {
                high = middle;
            }
        }
        reading.level = (0.5 * (low + high)).exp();
        reading
    }
}

impl Sizer for Curvature {
    fn kind(&self) -> Kind {
        Kind::Curvature
    }

    fn demand(&self, work: &WorkMesh, request: &Request) -> Result<Demand> {
        Demand::measure(self, work, request)
    }

    fn for_as_many(&self, demand: &Demand, edge_length: f64) -> Reading {
        demand.for_as_many(self, edge_length)
    }

    fn sheet(&self) -> f64 {
        self.sheet
    }

    fn size(&self, work: &WorkMesh, request: &Request) -> Result<Vec<f64>> {
        let demand = Demand::measure(self, work, request)?;
        let vertices = work.mesh.positions.len();
        let reading = match request.bounds {
            Some((largest, smallest)) => {
                if !(smallest.is_finite() && smallest > 0.0 && largest.is_finite() && largest >= smallest) {
                    return Err(Error::InvalidParams(format!(
                        "quads from {smallest} to {largest}: not a smallest and a largest size"
                    )));
                }
                Reading::between(largest, smallest)
            }
            None => {
                if request.adaptivity == 0.0 && request.painted.is_none() && request.quads_around == 0.0 {
                    return Ok(vec![1.0; vertices]);
                }
                demand.for_as_many(self, request.edge_length)
            }
        };
        let mut scale: Vec<f64> = demand.sizes(&reading).into_iter().map(|size| size / request.edge_length).collect();
        // The factors are of the edge of as many quads of one size: what is
        // left of a difference is taken out, the work mesh being another
        // than the one the number was counted on, or the bounds too tight
        // for the number asked for.
        keep_the_count(&mut scale, &work.areas);
        Ok(scale)
    }
}

/// Scales the factors so that the number of quads is the one the uniform
/// size gives: a region of area A holds A / (h s)² of them.
fn keep_the_count(scale: &mut [f64], areas: &[f64]) {
    let density = weighted_mean(&scale.iter().map(|s| 1.0 / (s * s)).collect::<Vec<_>>(), areas);
    if density.is_finite() && density > 0.0 {
        let correction = density.sqrt();
        for s in scale {
            *s *= correction;
        }
    }
}

/// Lowers the sizes so that none grows faster than `rate` per unit of
/// length away from a smaller one: the small ones are kept as they are and
/// the others follow, where smoothing would wash a small part out.
fn grade(scale: &mut [f64], positions: &[crate::math::Vec3], topology: &Topology, rate: f64) {
    // Factors are positive, so their bit patterns order like they do.
    let mut queue: BinaryHeap<Reverse<(u64, u32)>> =
        (0..scale.len()).map(|v| Reverse((scale[v].to_bits(), v as u32))).collect();
    while let Some(Reverse((bits, v))) = queue.pop() {
        let here = f64::from_bits(bits);
        if here > scale[v as usize] {
            continue;
        }
        for &next in &topology.neighbors[v as usize] {
            let allowed = here + rate * positions[v as usize].distance(positions[next as usize]);
            if allowed < scale[next as usize] {
                scale[next as usize] = allowed;
                queue.push(Reverse((allowed.to_bits(), next)));
            }
        }
    }
}

fn weighted_mean(values: &[f64], weights: &[f64]) -> f64 {
    let total: f64 = weights.iter().sum();
    if total > 0.0 { values.iter().zip(weights).map(|(v, w)| v * w).sum::<f64>() / total } else { 0.0 }
}

/// Barycentric coordinates of a point of a triangle.
fn barycentric([a, b, c]: [crate::math::Vec3; 3], p: crate::math::Vec3) -> [f64; 3] {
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
