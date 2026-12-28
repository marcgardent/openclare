//! Quantization (stage M6): a whole length for every arc of the T-mesh.
//!
//! The quad mesh to come has a whole number of edges along every arc. Those
//! numbers must agree on the opposite sides of each rectangle, stay close to
//! the real lengths, add up to the number of quads asked for, and leave the
//! structure intact: an arc may shrink to nothing, which closes up a sliver
//! between two cuts, but not so that two singularities land on each other,
//! a singularity lands on a guide curve (#360) or a tube is pinched shut.
//!
//! The stage is a [`Quantizer`]; chains get one from [`create`].

mod closing;
mod experiment;
mod export;
mod first;
mod flow;
mod glimpse;
mod kept;
mod lattice;
mod lengths;
mod problem;
mod repair;
mod rings;
mod search;
mod trace;
mod tubes;
mod turns;
mod ways;

use std::fmt;
use std::str::FromStr;

use crate::error::{Error, Result};
use crate::math::Rng;
use crate::tmesh::TMesh;
use closing::{CUT_LEAN, CUT_LONGEST};
pub use experiment::{Experiment, slow_log};
pub use first::FirstLengths;
use kept::{Kept, budget, deviation, imported_then_plain, most_deviation, most_off_folds, off_folds, spirals};
pub use lattice::{Lattice, Source};
use lengths::{Lengths, count_quads};
use problem::{Problem, arc_folds, check_request, folds_by_arc, strip_network};
pub use rings::{NoRingSelector, Ring, RingProblem, RingSelector, Selector, Slow};
use trace::{Trace, process_cpu_seconds};
use turns::ring;

#[derive(Clone, Debug)]
pub struct Request {
    /// Number of quads to aim for. `None` keeps the scale of the T-mesh,
    /// whose lengths are already counted in quad edges.
    pub quads: Option<usize>,
    /// How far from that number is close enough, as a fraction of it.
    pub tolerance: f64,
    /// Lengths that close the ways round a part into rings are looked for,
    /// and kept where they make fewer spirals (DT-062).
    pub close_turns: bool,
    /// The slow quality mode: with loops closed, rounds of rings chosen by
    /// a solver from outside the core, their lengths added to those the
    /// engine chooses among. `None` for the engine alone.
    pub slow: Option<Slow>,
    /// Options for the experiments of the research: stages of the
    /// closing turned off, its system written out, lengths read in. None by
    /// default.
    pub experiment: Experiment,
    /// Singularities may merge across arcs of length zero where their
    /// indices add up to a valence of 3, 4 or 5, a 3 and a 5 giving a
    /// regular vertex, instead of holding an arc open between them (#171).
    pub merge_singularities: bool,
    /// Most states the closing of the loops of a piece may scan, its other
    /// draws included: each way round is searched within an even share of
    /// what the plain search left, the draws are as many as the rest leaves
    /// room for, and the plain lengths are kept where none closes within
    /// it. `None` for the engine's own bounds. A run that must end soon
    /// (in a browser, on one thread) gives one.
    pub closing_work: Option<u64>,
    /// Set by the host to have the closing end soon (see [`crate::hurry`]):
    /// the searches under way stop at their next step, none is started, and
    /// the best lengths found so far are kept. The plain lengths are always
    /// searched to the end: without them there is nothing to keep.
    pub hurry: crate::hurry::Hurry,
    /// Where the first lengths found are left, by whoever holds the T-mesh,
    /// for the next quantization of it that is asked the same of them: one
    /// for each T-mesh. `None`, the default, to have them searched each time.
    pub first: Option<FirstLengths>,
}

impl Default for Request {
    fn default() -> Self {
        Self {
            quads: None,
            tolerance: 0.02,
            close_turns: true,
            slow: None,
            experiment: Experiment::default(),
            merge_singularities: false,
            closing_work: None,
            hurry: Default::default(),
            first: None,
        }
    }
}

/// What a quantizer achieved.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Report {
    pub arcs: usize,
    /// Quads the lengths add up to, and how far that is from the number
    /// asked for, as a fraction of it.
    pub quads: usize,
    pub budget_error: Option<f64>,
    /// Factor applied to the real lengths to get there.
    pub scale: f64,
    /// Arcs given no length, and rectangles left with no area.
    pub zero_arcs: usize,
    pub collapsed_patches: usize,
    /// Arcs that had to be kept from shrinking to nothing for the structure
    /// to stay intact.
    pub held_arcs: usize,
    /// Mean and largest distance between a whole length and the scaled real
    /// one, in quad edges.
    pub deviation_mean: f64,
    pub deviation_max: f64,
    /// The opposite sides of every rectangle add up to the same.
    pub balanced: bool,
    /// The quad mesh the lengths stand for is a manifold with the topology
    /// of the surface, and its irregular vertices are the singularities of
    /// the T-mesh, each with the valence its index asks for: no two of them
    /// merged, nothing pinched.
    pub separated: bool,
    /// Improving moves made by the solver, over all its runs, and the states
    /// it looked at to find them.
    pub moves: usize,
    pub scans: u64,
    /// A search stopped at its bound before its end, or other draws were
    /// left out for the work there is.
    pub bounded: bool,
    /// Ways round a part found in the T-mesh, and those the lengths kept
    /// were looked for to bring back onto themselves (DT-062).
    pub turns: usize,
    pub turns_held: usize,
    /// Of the turns held, those these lengths leave room in their corridor:
    /// some strip of the quad mesh still goes their way round (DT-138).
    pub turns_in_corridor: usize,
    /// Share of the edges of the loops of the quad mesh the lengths stand
    /// for that wind as spirals, where it was counted: when loops are closed.
    pub spirals: Option<f64>,
    /// These lengths come from a round of the slow quality mode.
    pub from_selector: bool,
}

impl Report {
    pub fn is_valid(&self) -> bool {
        self.balanced && self.separated
    }
}

/// The whole lengths of a T-mesh.
#[derive(Clone, Debug)]
pub struct Quantization {
    /// Per arc of the T-mesh, in quad edges.
    pub lengths: Vec<u32>,
    pub report: Report,
    /// Where loops were closed, the other lengths that could have been kept,
    /// the best first (the fewest spirals), and last the lengths found
    /// without closing any: what to mesh instead if these fold over.
    pub candidates: Vec<Quantization>,
}

impl Quantization {
    /// Connectivity of the quad mesh these lengths stand for on `tmesh`.
    pub fn lattice(&self, tmesh: &TMesh) -> Lattice {
        let lengths: Vec<i64> = self.lengths.iter().map(|&length| length as i64).collect();
        lattice::build(tmesh, &lengths).lattice
    }

    /// Width and height of each patch of `tmesh` under these lengths: its
    /// first two sides.
    pub fn patch_sizes(&self, tmesh: &TMesh) -> Vec<[u32; 2]> {
        tmesh
            .patches
            .iter()
            .map(|patch| {
                let mut size = [0; 2];
                if let Some(side_of) = patch.side_of_each() {
                    for (&half, &side) in patch.boundary.iter().zip(&side_of) {
                        if side < 2 {
                            size[side as usize] += self.lengths[half as usize / 2];
                        }
                    }
                }
                size
            })
            .collect()
    }
}

/// Who follows a quantization, from the thread that called it.
pub trait Progress {
    /// How far it is ("quantization 3/12"), between its steps: a step is a
    /// search that can take a while. An error stops it there, and is what
    /// is given back.
    fn step(&mut self, step: &str) -> Result<()>;

    /// The lengths it would give if it were hurried now changed for
    /// better ones: first the plain lengths, then each that closes more
    /// loops. They are the first of what it gives in the end only if no
    /// better ones come after.
    fn better(&mut self, best: &Quantization) {
        let _ = best;
    }

    /// Whether it wants to see the lengths searched while a batch of
    /// searches is under way ([`Self::trying`]). Looking costs the searches
    /// a copy of their lengths now and then: what they find is the same.
    fn watches(&self) -> bool {
        false
    }

    /// The lengths one of the searches under way stands at, a few times a
    /// second while it goes, if [`Self::watches`]: not lengths it would
    /// keep, often not even sound ones.
    fn trying(&mut self, lengths: &Quantization) {
        let _ = lengths;
    }

    /// How many of something it has done so far, for a host to show:
    /// [`SEARCHES`], the searches ended, and [`SEARCHES_AT_ONCE`], how many
    /// go side by side. Nothing by default.
    fn count(&mut self, what: &str, value: usize) {
        let _ = (what, value);
    }
}

/// The searches a quantization has ended so far, the plain one first: told
/// as each batch ends ([`Progress::count`]).
pub const SEARCHES: &str = "searches";
/// How many searches go side by side, a batch: told before the first.
pub const SEARCHES_AT_ONCE: &str = "searches at once";

/// A function told of the steps alone.
impl<F: FnMut(&str) -> Result<()>> Progress for F {
    fn step(&mut self, step: &str) -> Result<()> {
        self(step)
    }
}

pub trait Quantizer {
    fn kind(&self) -> Kind;
    fn quantize(&self, tmesh: &TMesh, request: &Request) -> Result<Quantization>;

    /// [`Self::quantize`], telling `progress` how far it is and what it
    /// would give so far (see [`Progress`]).
    fn quantize_told(&self, tmesh: &TMesh, request: &Request, progress: &mut dyn Progress) -> Result<Quantization> {
        let _ = progress;
        self.quantize(tmesh, request)
    }
}

/// The quantizers [`create`] knows how to build.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// Minimum-deviation flow on the strip network (after Heistermann et al.
    /// 2023), solved approximately by cancelling improving walks.
    WalkCancelling,
}

impl Kind {
    pub const ALL: &[Kind] = &[Kind::WalkCancelling];

    pub fn name(self) -> &'static str {
        match self {
            Kind::WalkCancelling => "walk-cancelling",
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
            Error::InvalidParams(format!("unknown quantizer '{name}' (known: {})", known.join(", ")))
        })
    }
}

/// Builds the quantizer of that kind with its default tuning.
pub fn create(kind: Kind) -> Box<dyn Quantizer> {
    match kind {
        Kind::WalkCancelling => Box::new(WalkCancelling::default()),
    }
}

#[derive(Clone, Debug)]
pub struct WalkCancelling {
    /// Most changes of scale tried to reach the number of quads asked for.
    pub scale_rounds: usize,
    /// Most rounds of holding arcs open to keep the structure intact.
    pub separation_rounds: usize,
    /// Most states one search looks at: a search past it gives up, so that
    /// no shape keeps it going without end (#27).
    pub search_work: u64,
    /// What sets the number of other draws of a piece: as many as this many
    /// states leave room for, were each to cost what its first lengths did.
    /// An estimate, not a ceiling.
    pub total_work: u64,
    /// Spread of the preference given to each arc, as a fraction of its
    /// length, so that equal arcs do not all change together.
    pub jitter: f64,
    /// Whether its searches look for each walk afresh, or go on from the one
    /// before (see [`flow::Effort::afresh`]). The engine's own lengths are
    /// searched afresh, the other draws going on: with both going on,
    /// Suzanne at 5,000 quads had 5.5 % of its edges in spirals on average
    /// over eight draws, not 2.7 %, and Blub 6.0 %, not 2.1 %.
    pub(crate) afresh: bool,
    /// Its searches stop at their next step once this is set, and find
    /// nothing (see [`Request::hurry`]). Never set for the plain lengths.
    pub(crate) hurry: crate::hurry::Hurry,
    /// Offered the lengths of its searches as they go, for whoever watches
    /// the run (see [`glimpse`]). Never looked through for the plain lengths.
    pub(crate) glimpse: glimpse::Glimpse,
}

impl Default for WalkCancelling {
    fn default() -> Self {
        Self {
            scale_rounds: 24,
            separation_rounds: 200,
            search_work: SEARCH_WORK,
            total_work: TOTAL_WORK,
            jitter: 0.01,
            afresh: true,
            hurry: Default::default(),
            glimpse: Default::default(),
        }
    }
}

impl Quantizer for WalkCancelling {
    fn kind(&self) -> Kind {
        Kind::WalkCancelling
    }

    fn quantize(&self, tmesh: &TMesh, request: &Request) -> Result<Quantization> {
        self.quantize_told(tmesh, request, &mut |_: &str| Ok(()))
    }

    fn quantize_told(&self, tmesh: &TMesh, request: &Request, progress: &mut dyn Progress) -> Result<Quantization> {
        check_request(tmesh, request)?;
        let cpu_start = process_cpu_seconds();
        let trace = Trace::from_environment();
        let exact: Vec<f64> = tmesh.arcs.iter().map(|arc| arc.length).collect();
        let problem = Problem {
            tmesh,
            request,
            network: strip_network(tmesh),
            pull: folds_by_arc(tmesh),
            real: self.jittered(&exact, request.experiment.jitter_seed),
            exact,
            sphere: tubes::on_spheres(tmesh),
        };
        let mut report = Report { arcs: tmesh.arcs.len(), scale: 1.0, separated: true, ..Default::default() };
        let plain = match request.first.as_ref().and_then(|first| first.found_for(request)) {
            Some((plain, told)) => {
                report = told;
                plain
            }
            None => {
                let plain = self.plain_search(&problem, &mut report, &trace);
                if let Some(first) = &request.first {
                    first.keep(request, &plain, &report);
                }
                plain
            }
        };
        progress.count(SEARCHES, 1);
        progress.better(&problem.finished(vec![Kept::new(plain.clone())], &report));
        let kept = if let Some((scale, x)) = request.experiment.call_lengths(tmesh) {
            imported_then_plain(tmesh, plain, scale, x)
        } else if request.close_turns {
            self.closed_then_plain(&problem, plain, &mut report, &trace, progress)?
        } else {
            vec![Kept::new(plain)]
        };
        trace.work_done(&report, cpu_start);
        if let Some(directory) = request.experiment.export.as_deref() {
            export::call(directory, tmesh, &problem.real, &problem.exact, request, &kept);
        }
        trace.corridors_kept(&kept);
        Ok(problem.finished(kept, &report))
    }
}

impl WalkCancelling {
    /// The real lengths with a slight, fixed preference per arc. Arcs of
    /// equal length (a cube has nothing else) would all gain or lose an edge
    /// at the same scale, and the number of quads would jump by whole
    /// layers; the preference spreads them out. (An experiment may draw
    /// another.)
    fn jittered(&self, exact: &[f64], jitter_seed: u64) -> Vec<f64> {
        let seed = jitter_seed.wrapping_mul(1_000_003);
        exact
            .iter()
            .enumerate()
            .map(|(arc, length)| {
                length * (1.0 + self.jitter * (Rng::new((arc as u64).wrapping_add(seed)).next_f64() - 0.5))
            })
            .collect()
    }

    fn plain_search(&self, problem: &Problem, report: &mut Report, trace: &Trace) -> Lengths {
        let clock = crate::clock::Instant::now();
        let tmesh = problem.tmesh;
        let plain = self.search(problem, &problem.real, report, None);
        if trace.tubes {
            eprintln!(
                "plain search {:.1} s, {} arcs, {} patches",
                clock.elapsed().as_secs_f64(),
                tmesh.arcs.len(),
                tmesh.patches.len()
            );
        }
        plain
    }
}

/// See [`WalkCancelling::search_work`]: seven times the longest search of
/// the batch at 3,000 quads (the ogre, 138 million states).
const SEARCH_WORK: u64 = 1_000_000_000;

/// See [`WalkCancelling::total_work`]: a third more than the ogre at 3,000
/// quads with all its draws (12 thousand million states).
const TOTAL_WORK: u64 = 16_000_000_000;

/// The ways of closing them tried: the places along the sides of the
/// rectangles the ways round are looked for from, that share, and how many
/// times the side of the T-mesh (the side of a square of its area) a way
/// round may be. A limb whose field twists leans more than a body whose
/// field is merely tilted; on a blobby shape, loops go round the whole of
/// it. Holding more turns helps on some shapes and not on others, where
/// fewer of them can be closed together, so each way is tried.
const CLOSE_WAYS: &[(&[f64], f64, f64)] = &[
    (&[0.5], 0.05, 2.0),
    (&[0.2, 0.5, 0.8], 0.05, 2.0),
    (&[0.5], 0.12, 2.0),
    (&[0.2, 0.5, 0.8], 0.12, 2.0),
    (&[0.5], 0.05, 6.0),
    (&[0.2, 0.5, 0.8], 0.05, 6.0),
    (&[0.5], 0.12, 6.0),
    (&[0.2, 0.5, 0.8], 0.12, 6.0),
];
#[cfg(test)]
mod tests {
    use super::lengths::{PatchSizes, numbers};
    use super::repair::Shifts;
    use super::turns::turns_of;
    use super::*;
    use crate::mesh::primitives;
    use crate::{crossfield, preprocess, tmesh};

    /// The T-mesh of a cube with quads of side 0.1.
    fn cube() -> TMesh {
        layout(&primitives::cube(8), Some(30.0), 0.0, 0.1)
    }

    /// The T-mesh of `source`, its field aligned by `alignment`, with quads
    /// of side `edge_length`.
    fn layout(source: &crate::TriMesh, crease_angle: Option<f64>, alignment: f64, edge_length: f64) -> TMesh {
        let request = preprocess::Request { triangles: 8000, crease_angle, ..Default::default() };
        let work = preprocess::create(preprocess::Kind::Isotropic).preprocess(source, &request).unwrap();
        let field = crossfield::create(crossfield::Kind::Power)
            .solve(&work, &crossfield::Request { alignment, ..Default::default() })
            .unwrap();
        let request = tmesh::Request { edge_length, stop: Default::default() };
        tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &request).unwrap().tmesh
    }

    /// A tube open at both ends, of radius 1 and height 2, `around` by
    /// `along` squares cut in two.
    fn open_tube(around: u32, along: u32) -> crate::TriMesh {
        let mut mesh = crate::TriMesh::default();
        for j in 0..=along {
            for i in 0..around {
                let angle = std::f64::consts::TAU * i as f64 / around as f64;
                let z = 2.0 * j as f64 / along as f64 - 1.0;
                mesh.positions.push(crate::math::Vec3::new(angle.cos(), angle.sin(), z));
            }
        }
        for j in 0..along {
            for i in 0..around {
                let (a, b) = (j * around + i, j * around + (i + 1) % around);
                mesh.triangles.push([a, b, b + around]);
                mesh.triangles.push([a, b + around, a + around]);
            }
        }
        mesh
    }

    /// Every way round of the quad mesh that `quantized` makes of `tmesh`,
    /// and the lengths, as numbers.
    fn strips(tmesh: &TMesh, quantized: &Quantization) -> (Vec<tubes::Turn>, Vec<f64>) {
        let lengths: Vec<f64> = quantized.lengths.iter().map(|&length| length as f64).collect();
        (tubes::lattice_turns(tmesh, &lengths, 4, 1e9), lengths)
    }

    fn quantized(tmesh: &TMesh, quads: Option<usize>) -> Quantization {
        let request = Request { quads, ..Default::default() };
        WalkCancelling::default().quantize(tmesh, &request).unwrap()
    }

    #[test]
    fn a_strip_between_a_3_and_a_5_closes_up_only_when_they_may_merge() {
        // The strip is a fifth of a quad wide: closed up, it would merge the
        // pair; kept apart, it is held one quad wide.
        let (tmesh, across) = lattice::tests::disc_with_a_pair();
        let is_across = |arc: usize| {
            let [a, b] = tmesh.arcs[arc].nodes;
            across.contains(&(a.min(b), a.max(b)))
        };
        for merging in [false, true] {
            let request = Request { close_turns: false, merge_singularities: merging, ..Default::default() };
            let quantized = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            let report = &quantized.report;
            assert!(report.is_valid(), "merging {merging}: {report:?}");
            let width: Vec<u32> =
                (0..tmesh.arcs.len()).filter(|&arc| is_across(arc)).map(|arc| quantized.lengths[arc]).collect();
            if merging {
                assert_eq!((width, report.held_arcs, report.quads), (vec![0; 4], 0, 9));
            } else {
                assert_eq!((width, report.held_arcs, report.quads), (vec![1; 4], 1, 12));
            }
        }
    }

    /// Whether some way round of these, shift and length along added up, is
    /// odd: a ring of an odd number of quads, or the like.
    fn some_odd(tmesh: &TMesh, turns: &[tubes::Turn], lengths: &[f64]) -> bool {
        !tubes::broken_by(turns, &vec![true; tmesh.patches.len()], lengths, false).is_empty()
    }

    #[test]
    fn spheres_are_the_closed_pieces_of_genus_zero() {
        let cube = cube();
        assert!(tubes::on_spheres(&cube).iter().all(|&sphere| sphere));
        assert!(tubes::on_spheres(&twice(&cube)).iter().all(|&sphere| sphere), "two cubes are two spheres");
        let ball = layout(&primitives::icosphere(4), None, 0.0, 0.15);
        assert!(tubes::on_spheres(&ball).iter().all(|&sphere| sphere));
        // Genus one, or with a border: none.
        let torus = layout(&primitives::torus(1.0, 0.4, 96, 48), None, 0.0, 0.1);
        assert_eq!(torus.report.euler, 0);
        assert!(tubes::on_spheres(&torus).iter().all(|&sphere| !sphere));
        let tube = layout(&open_tube(48, 16), None, 0.0, 0.1);
        assert!(tube.arcs.iter().any(|arc| arc.border));
        assert!(tubes::on_spheres(&tube).iter().all(|&sphere| !sphere));
        let sheet = layout(&primitives::plane(24), None, 0.0, 0.1);
        assert!(tubes::on_spheres(&sheet).iter().all(|&sphere| !sphere));
    }

    #[test]
    fn on_a_sphere_every_way_round_is_even() {
        // The research note, Proposition "Parity of a turn on a sphere": at
        // whole lengths balancing every rectangle, the shift of a turn and
        // its length along add up to an even number; a ring has an even
        // number of quads round it.
        for (tmesh, budgets) in
            [(cube(), [300, 301, 1000]), (layout(&primitives::icosphere(4), None, 0.0, 0.15), [300, 333, 1000])]
        {
            let sphere = tubes::on_spheres(&tmesh);
            let real: Vec<f64> = tmesh.arcs.iter().map(|arc| arc.length).collect();
            let found = tubes::turns(&tmesh, 4, &[0.2, 0.5, 0.8], 1e9);
            assert!(!found.is_empty());
            for quads in budgets {
                let quantized = quantized(&tmesh, Some(quads));
                for candidate in std::iter::once(&quantized).chain(&quantized.candidates) {
                    let (walked, lengths) = strips(&tmesh, candidate);
                    assert!(!walked.is_empty());
                    assert_eq!(tubes::broken_by(&walked, &sphere, &lengths, true), Vec::new(), "{quads} quads");
                    // The turns found at the real lengths, taken at the whole ones.
                    assert_eq!(tubes::broken_by(&found, &sphere, &lengths, false), Vec::new(), "{quads} quads");
                }
            }
            // The coefficients are whole, and the length along is the way
            // round at the real lengths, which nearly balance.
            for turn in &found {
                assert!(turn.shift.iter().chain(&turn.along).all(|&(_, c)| c.fract() == 0.0));
                let along = tubes::value(&turn.along, &real).abs();
                assert!((along - turn.around).abs() < 1e-3 * turn.around.max(1.0), "{along} for {}", turn.around);
            }
        }
    }

    #[test]
    fn the_parity_of_ways_round_is_not_asked_of_a_torus_nor_of_an_open_tube() {
        // A torus of one grid has rings of as many quads as the grid is wide,
        // an open tube rings of as many as it is round: odd for some sizes.
        // The check is skipped there, as it must be: it would break.
        let torus = layout(&primitives::torus(1.0, 0.4, 96, 48), None, 0.05, 0.1);
        let tube = layout(&open_tube(48, 16), None, 0.0, 0.1);
        for tmesh in [torus, tube] {
            let sphere = tubes::on_spheres(&tmesh);
            assert!(sphere.iter().all(|&sphere| !sphere));
            let mut odd = false;
            for quads in [200, 230, 260, 290, 320] {
                let (walked, lengths) = strips(&tmesh, &quantized(&tmesh, Some(quads)));
                assert_eq!(tubes::broken_by(&walked, &sphere, &lengths, true), Vec::new(), "{quads} quads");
                odd |= some_odd(&tmesh, &walked, &lengths);
            }
            assert!(odd, "no ring of an odd number of quads at any size tried");
        }
    }

    /// The T-mesh of the largest piece of a model, for about `quads` quads,
    /// and whether that piece is closed.
    fn model(source: &crate::TriMesh, quads: usize) -> (TMesh, bool) {
        let mut pieces = source.pieces();
        pieces.sort_by_key(|(piece, _)| std::cmp::Reverse(piece.triangles.len()));
        let piece = &pieces[0].0;
        let closed = crate::mesh::Topology::build(piece).is_closed();
        let request = preprocess::Request { triangles: 30000, crease_angle: None, ..Default::default() };
        let work = preprocess::create(preprocess::Kind::Isotropic).preprocess(piece, &request).unwrap();
        let field = crossfield::create(crossfield::Kind::Power)
            .solve(&work, &crossfield::Request { alignment: 0.05, ..Default::default() })
            .unwrap();
        let request =
            tmesh::Request { edge_length: (piece.surface_area() / quads as f64).sqrt(), stop: Default::default() };
        (tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &request).unwrap().tmesh, closed)
    }

    /// What is proven of turns, checked on the model `source` at a budget
    /// of the batch: the parity where its largest piece is a sphere, the
    /// length along everywhere. Whether some way round was odd.
    fn check_model(source: &crate::TriMesh) -> (bool, bool) {
        let (tmesh, closed) = model(source, 3000);
        let sphere = tubes::on_spheres(&tmesh);
        assert!(sphere.iter().all(|&on| on == sphere[0]));
        let found = tubes::turns(&tmesh, 4, &[0.2, 0.5, 0.8], 1e9);
        let mut odd = false;
        for quads in [3000] {
            let quantized = quantized(&tmesh, Some(quads));
            for candidate in std::iter::once(&quantized).chain(&quantized.candidates) {
                let (walked, lengths) = strips(&tmesh, candidate);
                assert_eq!(tubes::broken_by(&walked, &sphere, &lengths, true), Vec::new(), "{quads} quads");
                assert_eq!(tubes::broken_by(&found, &sphere, &lengths, false), Vec::new(), "{quads} quads");
                odd |= some_odd(&tmesh, &walked, &lengths) || some_odd(&tmesh, &found, &lengths);
            }
        }
        assert_eq!(sphere[0], closed && tmesh.report.euler == 2);
        (sphere[0], odd)
    }

    #[test]
    fn the_ogre_is_a_sphere_and_its_ways_round_are_even() {
        let source = crate::mesh::obj::read_obj(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets/ogre.obj")).unwrap();
        let (sphere, odd) = check_model(&source);
        assert!(sphere && !odd);
    }

    #[test]
    #[ignore = "needs the models of the bench: bench/out/<model>/source.obj, or OPENCLARE_BENCH_OUT"]
    fn models_with_borders_are_not_asked_for_the_parity() {
        let out = std::env::var("OPENCLARE_BENCH_OUT")
            .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../bench/out").to_string());
        for name in ["suzanne", "jerry"] {
            let source = crate::mesh::obj::read_obj(format!("{out}/{name}/source.obj")).unwrap();
            let (sphere, _) = check_model(&source);
            assert!(!sphere, "{name} has borders");
        }
    }

    #[test]
    fn the_balances_keep_the_handshake() {
        // The research note, Lemma "Handshake": each arc is on one side of
        // a rectangle per half on a rim, so its column has entries +1 or -1,
        // two of them on a closed surface: the balances of whole lengths add
        // up to an even number. On a border an arc has one.
        let stations = |tmesh: &TMesh| -> Vec<tubes::Expression> {
            let weight = vec![1.0; tmesh.arcs.len()];
            let real: Vec<f64> = tmesh.arcs.iter().map(|arc| arc.length).collect();
            assert!(tubes::Closing::new(tmesh, &real, &weight, 0.0).is_some());
            let mut rows = Vec::new();
            for patch in &tmesh.patches {
                let side_of = patch.side_of_each().unwrap();
                for pair in 0..2 {
                    rows.push(
                        patch
                            .boundary
                            .iter()
                            .zip(&side_of)
                            .filter(|&(_, &side)| side as usize % 2 == pair)
                            .map(|(&half, &side)| (half as usize / 2, if side < 2 { 1.0 } else { -1.0 }))
                            .collect(),
                    );
                }
            }
            rows
        };
        let cube = cube();
        let rows = stations(&cube);
        assert_eq!(tubes::unbalanced_columns(&cube, &rows), Vec::<usize>::new());
        for seed in 0..20u64 {
            let mut rng = Rng::new(seed);
            let x: Vec<f64> = (0..cube.arcs.len()).map(|_| (rng.next_f64() * 20.0).floor() - 10.0).collect();
            let total: f64 = rows.iter().map(|row| tubes::value(row, &x)).sum();
            assert_eq!(total.rem_euclid(2.0), 0.0);
        }
        let tube = layout(&open_tube(48, 16), None, 0.0, 0.1);
        let rows = stations(&tube);
        assert_eq!(tubes::unbalanced_columns(&tube, &rows), Vec::<usize>::new());
        // An arc on the border alone: one entry, and an odd total.
        let border = tube.arcs.iter().position(|arc| arc.border).unwrap();
        let mut x = vec![0.0; tube.arcs.len()];
        x[border] = 1.0;
        let total: f64 = rows.iter().map(|row| tubes::value(row, &x)).sum();
        assert_eq!(total.rem_euclid(2.0), 1.0);
    }

    /// Two copies of `one` side by side in one T-mesh, exactly alike.
    fn twice(one: &TMesh) -> TMesh {
        let (nodes, arcs, patches, traces) =
            (one.nodes.len() as u32, one.arcs.len() as u32, one.patches.len() as u32, one.traces.len() as u32);
        let mut out = one.clone();
        out.nodes.extend(
            one.nodes.iter().map(|node| tmesh::Node {
                arcs: node.arcs.iter().map(|half| half + 2 * arcs).collect(),
                ..node.clone()
            }),
        );
        out.arcs.extend(one.arcs.iter().map(|arc| tmesh::Arc {
            nodes: arc.nodes.map(|node| node + nodes),
            patches: arc.patches.map(|patch| patch + patches),
            trace: arc.trace + traces,
            ..arc.clone()
        }));
        out.patches.extend(one.patches.iter().map(|patch| tmesh::Patch {
            boundary: patch.boundary.iter().map(|half| half + 2 * arcs).collect(),
            ..patch.clone()
        }));
        out.traces.extend(one.traces.iter().cloned());
        out
    }

    /// A selector that writes down the problems it is given, and chooses
    /// the lengths `answer` makes of each.
    struct Recording {
        problems: std::sync::Mutex<Vec<RingProblem>>,
        answer: fn(&RingProblem) -> Option<Vec<i64>>,
    }

    impl RingSelector for Recording {
        fn name(&self) -> &str {
            "recording"
        }

        fn select(&self, problem: &RingProblem) -> Option<Vec<i64>> {
            self.problems.lock().unwrap().push(problem.clone());
            (self.answer)(problem)
        }
    }

    fn slow(answer: fn(&RingProblem) -> Option<Vec<i64>>) -> (std::sync::Arc<Recording>, Slow) {
        let recording = std::sync::Arc::new(Recording { problems: Default::default(), answer });
        let selector = Selector(recording.clone());
        (recording, Slow { selector, time_limit: std::time::Duration::from_secs(1), work_limit: None })
    }

    /// The T-mesh of a sphere, whose loops the engine closes, some of them.
    fn ball() -> TMesh {
        layout(&primitives::icosphere(4), None, 0.0, 0.15)
    }

    /// The T-mesh of a thick torus, whose loops the engine leaves winding
    /// as spirals, some of them, at most numbers of quads.
    fn ring() -> TMesh {
        layout(&primitives::torus(1.0, 0.5, 64, 32), None, 0.0, 0.1)
    }

    #[test]
    fn shifts_and_quads_kept_between_walks_are_those_worked_out_anew() {
        let tmesh = ring();
        let x: Vec<i64> = quantized(&tmesh, Some(600)).lengths.iter().map(|&length| length as i64).collect();
        let every = tubes::lattice_turns(&tmesh, &numbers(&x), 4, 1e9);
        assert!(!every.is_empty());
        let anew = |x: &[i64]| Shifts::total(&Shifts::each(&every, x));
        let (mut shifts, sizes) = (Shifts::new(&every, x.len()), PatchSizes::of(&tmesh));
        let mut rng = Rng::new(3);
        let mut at = x.clone();
        for _ in 0..40 {
            // A few arcs changed, as by a walk; taken one time in two.
            let mut moved = at.clone();
            for _ in 0..3 {
                let arc = (rng.next_f64() * x.len() as f64) as usize;
                moved[arc] = (moved[arc] + if rng.next_f64() < 0.5 { -1 } else { 1 }).max(0);
            }
            assert_eq!(shifts.at(&at).to_bits(), anew(&at).to_bits());
            assert_eq!(shifts.after(&at, &moved).to_bits(), anew(&moved).to_bits());
            assert_eq!(sizes.quads(&moved), count_quads(&tmesh, &moved));
            if rng.next_f64() < 0.5 {
                at = moved;
            }
        }
    }

    #[test]
    fn the_corridor_of_each_strip_kept_is_that_of_its_walk_alone() {
        // Strips found again and again are kept once, and only then given
        // their corridor: the same as walking that strip alone gives.
        let tmesh = ball();
        let lengths = numbers(&quantized(&tmesh, Some(600)).lengths.iter().map(|&l| l as i64).collect::<Vec<_>>());
        let strips = tubes::lattice_turns(&tmesh, &lengths, 4, 1e9);
        assert!(!strips.is_empty());
        for strip in &strips {
            let alone = tubes::walk(&tmesh, &lengths, strip.patch, strip.side, strip.offset).unwrap();
            assert_eq!(alone.corridor, strip.corridor);
            assert_eq!(alone.shift, strip.shift);
        }
    }

    #[test]
    fn the_walk_of_every_strip_holds_at_the_lengths_it_was_walked_at() {
        // Each condition of a walk says the strip crosses an arc half a quad
        // edge or more from either end: the strips of whole lengths cross at
        // the middles of quad edges, so they all hold, with room to spare.
        for tmesh in [cube(), ball()] {
            let quantized = quantized(&tmesh, Some(600));
            let lengths: Vec<f64> = quantized.lengths.iter().map(|&length| length as f64).collect();
            let walks = tubes::lattice_walks(&tmesh, &lengths, 4, 1e9);
            assert!(!walks.is_empty());
            assert_eq!(walks.len(), tubes::lattice_turns(&tmesh, &lengths, 4, 1e9).len());
            for (strip, conditions) in &walks {
                assert_eq!(conditions.len() % 2, 0, "two conditions per crossing");
                for (row, constant) in conditions {
                    assert!(tubes::value(row, &lengths) + constant >= -1e-9, "{strip:?}");
                }
            }
            // Each strip goes round its own corridor at the lengths it was
            // walked at.
            for (strip, _) in &walks {
                assert!(strip.corridor.room(&lengths).0 >= 0.0, "{strip:?}");
            }
        }
    }

    #[test]
    fn a_turn_that_is_a_strip_has_room_in_its_corridor() {
        // At whole lengths, the strips of the quad mesh are the walks from the
        // middles of quad edges (Proposition "Completeness at given lengths"
        // of the closing-loops paper). Where one from the first side of a
        // turn found at the real lengths crosses the same arcs, it passes
        // every node on the same side, the singular ones among them: the
        // turn has room in its corridor.
        for tmesh in [cube(), ball()] {
            let found = tubes::turns(&tmesh, 4, &[0.2, 0.5, 0.8], 1e9);
            for quads in [300, 600] {
                let quantized = quantized(&tmesh, Some(quads));
                let lengths: Vec<f64> = quantized.lengths.iter().map(|&length| length as f64).collect();
                let crossed = |turn: &tubes::Turn| -> Vec<(usize, u32)> {
                    turn.crossings.iter().map(|&(patch, half, ..)| (patch, half)).collect()
                };
                let (mut strips, mut with_room) = (0, 0);
                for turn in &found {
                    let rim = &tmesh.patches[turn.patch];
                    let side_of = rim.side_of_each().unwrap();
                    let side: u32 = rim
                        .boundary
                        .iter()
                        .zip(&side_of)
                        .filter(|&(_, &side)| side as usize == turn.side)
                        .map(|(&half, _)| quantized.lengths[half as usize / 2])
                        .sum();
                    let strip = (0..side).any(|k| {
                        tubes::walk(&tmesh, &lengths, turn.patch, turn.side, k as f64 + 0.5)
                            .is_some_and(|way| crossed(&way) == crossed(turn))
                    });
                    let room = turn.corridor.room(&lengths).0 >= 0.0;
                    assert!(room || !strip, "{quads} quads, turn from rectangle {}", turn.patch);
                    strips += strip as usize;
                    with_room += room as usize;
                }
                assert!(strips > 0, "{quads} quads: no turn is a strip");
                assert!(with_room >= strips);
            }
        }
    }

    #[test]
    fn turns_kept_in_their_corridor_still_give_sound_lengths() {
        // With the corridors of the turns kept as constraints (DT-138), the
        // lengths are as sound as without, and each candidate counts, of the
        // turns it held, those it leaves room in their corridor.
        let corridors = Experiment { corridors: true, ..Default::default() };
        for tmesh in [ball(), ring()] {
            for quads in [400, 600] {
                let request = Request { quads: Some(quads), experiment: corridors.clone(), ..Default::default() };
                let quantized = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
                for candidate in std::iter::once(&quantized).chain(&quantized.candidates) {
                    assert!(candidate.report.is_valid(), "{quads} quads");
                    assert!(candidate.report.turns_in_corridor <= candidate.report.turns_held, "{quads} quads");
                }
            }
        }
    }

    #[test]
    fn a_search_out_of_work_gives_no_sound_lengths_and_more_work_changes_nothing() {
        let tmesh = cube();
        let request = Request { quads: Some(600), ..Default::default() };
        let usual = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
        assert!(!usual.report.bounded && usual.report.is_valid());
        let roomy = WalkCancelling { search_work: u64::MAX, total_work: u64::MAX, ..Default::default() };
        assert_eq!(roomy.quantize(&tmesh, &request).unwrap().lengths, usual.lengths);
        let starved = WalkCancelling { search_work: 1, ..Default::default() };
        let starved = starved.quantize(&tmesh, &request).unwrap();
        assert!(starved.report.bounded && !starved.report.is_valid());
    }

    /// The first lengths a quantization leaves serve the next that asks the
    /// same of them, loops closed or not, and no other.
    #[test]
    fn first_lengths_left_give_what_they_would_be_found_again_as() {
        let tmesh = ring();
        let first = FirstLengths::default();
        let plain = Request { quads: Some(400), close_turns: false, first: Some(first.clone()), ..Default::default() };
        WalkCancelling::default().quantize(&tmesh, &plain).unwrap();
        let closing = Request { close_turns: true, ..plain.clone() };
        let more = Request { quads: Some(500), ..closing.clone() };
        for (request, serves) in [(closing, true), (more, false)] {
            assert_eq!(first.found_for(&request).is_some(), serves);
            let alone = Request { first: None, ..request.clone() };
            let with = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            let without = WalkCancelling::default().quantize(&tmesh, &alone).unwrap();
            assert_eq!((with.lengths, with.report), (without.lengths, without.report));
        }
    }

    /// Keeps the lengths it is told are the best so far, and hurries the
    /// run at its step `hurry_at` (the first is 1).
    struct Following {
        told: Vec<Vec<u32>>,
        steps: usize,
        hurry: crate::hurry::Hurry,
        hurry_at: Option<usize>,
    }

    impl Progress for Following {
        fn step(&mut self, _: &str) -> Result<()> {
            self.steps += 1;
            if self.hurry_at == Some(self.steps) {
                self.hurry.set();
            }
            Ok(())
        }

        fn better(&mut self, best: &Quantization) {
            self.told.push(best.lengths.clone());
        }
    }

    #[test]
    fn the_best_lengths_are_told_as_they_come_and_the_last_told_is_what_is_kept() {
        for (tmesh, quads) in [(ball(), 600), (ring(), 400)] {
            let request = Request { quads: Some(quads), ..Default::default() };
            let mut following = Following { told: Vec::new(), steps: 0, hurry: Default::default(), hurry_at: None };
            let quantized = WalkCancelling::default().quantize_told(&tmesh, &request, &mut following).unwrap();
            let unfollowed = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            assert_eq!(quantized.lengths, unfollowed.lengths, "{quads} quads");
            assert_eq!(quantized.report, unfollowed.report, "{quads} quads");
            // The plain lengths first: what the draft keeps.
            let plain = Request { close_turns: false, ..request.clone() };
            let draft = WalkCancelling::default().quantize(&tmesh, &plain).unwrap();
            assert_eq!(following.told.first(), Some(&draft.lengths), "{quads} quads");
            assert_eq!(following.told.last(), Some(&quantized.lengths), "{quads} quads");
            assert!(following.told.windows(2).all(|pair| pair[0] != pair[1]), "{quads} quads");
        }
    }

    /// Watches the searches under way, and keeps the lengths it is shown.
    struct Watching {
        tried: Vec<Quantization>,
    }

    impl Progress for Watching {
        fn step(&mut self, _: &str) -> Result<()> {
            Ok(())
        }

        fn watches(&self) -> bool {
            true
        }

        fn trying(&mut self, lengths: &Quantization) {
            self.tried.push(lengths.clone());
        }
    }

    #[test]
    fn the_searches_under_way_are_shown_and_find_the_same() {
        for (tmesh, quads) in [(ball(), 600), (ring(), 400)] {
            let request = Request { quads: Some(quads), ..Default::default() };
            let mut watching = Watching { tried: Vec::new() };
            let watched = WalkCancelling::default().quantize_told(&tmesh, &request, &mut watching).unwrap();
            let unwatched = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            assert_eq!(watched.lengths, unwatched.lengths, "{quads} quads");
            assert_eq!(watched.report, unwatched.report, "{quads} quads");
            // Each search is looked at as it begins, and shown once it moves.
            // The ball has no ways round its parts, nor lengths spiralling to
            // draw again: nothing is searched in batches, nothing is shown.
            assert_eq!(watching.tried.is_empty(), quads == 600, "{quads} quads");
            assert!(watching.tried.iter().all(|tried| tried.lengths.len() == tmesh.arcs.len()), "{quads} quads");
        }
    }

    #[test]
    fn a_repair_keeps_to_its_work_and_ends_when_hurried() {
        let tmesh = ring();
        let request = Request { quads: Some(400), ..Default::default() };
        let quantizer = WalkCancelling::default();
        let real: Vec<f64> = tmesh.arcs.iter().map(|arc| arc.length).collect();
        let problem = Problem {
            tmesh: &tmesh,
            request: &request,
            network: strip_network(&tmesh),
            pull: folds_by_arc(&tmesh),
            exact: real.clone(),
            real,
            sphere: tubes::on_spheres(&tmesh),
        };
        let trace = Trace::from_environment();
        let mut report = Report::default();
        let plain = quantizer.plain_search(&problem, &mut report, &trace);
        let ways = problem.ways(&plain, &mut report, &trace);
        let repaired = |way: &ways::Way, effort: flow::Effort| {
            let mut x = plain.whole.clone();
            let mut report = Report::default();
            let target: Vec<f64> = problem.real.iter().map(|length| plain.scale * length).collect();
            repair::repair(
                &tmesh,
                &problem.network,
                &problem.pull,
                &target,
                &plain.lower_bounds,
                &mut x,
                &way.found,
                &way.held.iter().collect::<Vec<_>>(),
                &[],
                None,
                &problem.sphere,
                false,
                &effort,
                &mut report,
            );
            (x, report)
        };
        let free_work = |way: &ways::Way| repaired(way, flow::Effort::at_most(SEARCH_WORK)).1;
        let way = ways.iter().max_by_key(|way| free_work(way).moves).unwrap();
        let free = free_work(way);
        assert!(free.moves > 0 && !free.bounded, "nothing to repair: {free:?}");
        // Each of its two passes goes past its work by one round of the
        // search at most, which looks at every state once.
        let states = 4 * tmesh.arcs.len() as u64 + 1;
        let most = free.scans / 8;
        let (x, starved) = repaired(way, flow::Effort::at_most(most));
        assert!(starved.bounded && starved.scans <= 2 * (most + states), "{} scans for {most}", starved.scans);
        assert!(problem.balanced_and_intact(&x), "the walks taken leave the lengths sound");
        let hurry = crate::hurry::Hurry::new();
        hurry.set();
        let (x, hurried) = repaired(way, flow::Effort { hurry, ..flow::Effort::at_most(SEARCH_WORK) });
        assert_eq!((x, hurried.scans), (plain.whole.clone(), 0));
        // Given little to close the loops with, the whole run stays within
        // sight of it: unbounded, the repairs alone took four times that.
        let work =
            2 * quantizer.quantize(&tmesh, &Request { close_turns: false, ..request.clone() }).unwrap().report.scans;
        let closed = quantizer.quantize(&tmesh, &Request { closing_work: Some(work), ..request.clone() }).unwrap();
        assert!(closed.report.scans < 2 * work, "{} scans for {work}", closed.report.scans);
    }

    #[test]
    fn hurried_from_the_start_the_plain_lengths_are_kept() {
        let tmesh = ball();
        let hurry = crate::hurry::Hurry::new();
        hurry.set();
        let request = Request { quads: Some(600), hurry, ..Default::default() };
        let hurried = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
        let plain = Request { close_turns: false, hurry: Default::default(), ..request };
        let draft = WalkCancelling::default().quantize(&tmesh, &plain).unwrap();
        assert!(hurried.report.is_valid());
        assert_eq!(hurried.lengths, draft.lengths);
    }

    #[test]
    fn hurried_on_the_way_the_best_told_so_far_is_kept() {
        let tmesh = ball();
        let hurry = crate::hurry::Hurry::new();
        let request = Request { quads: Some(600), hurry: hurry.clone(), ..Default::default() };
        // Hurried at the second step: some ways searched, or all of them.
        let mut following = Following { told: Vec::new(), steps: 0, hurry, hurry_at: Some(2) };
        let hurried = WalkCancelling::default().quantize_told(&tmesh, &request, &mut following).unwrap();
        assert!(hurried.report.is_valid());
        assert_eq!(following.told.last(), Some(&hurried.lengths));
    }

    #[test]
    fn other_draws_are_as_many_as_the_work_leaves_room_for() {
        let ball = ball();
        let request = Request {
            quads: Some(600),
            experiment: Experiment { extra_draws: None, ..Default::default() },
            ..Default::default()
        };
        let usual = WalkCancelling::default().quantize(&ball, &request).unwrap();
        let none = WalkCancelling { total_work: 1, ..Default::default() }.quantize(&ball, &request).unwrap();
        assert!(none.report.is_valid());
        assert!(none.report.scans <= usual.report.scans);
        let plain = Request { experiment: Experiment { extra_draws: Some(0), ..Default::default() }, ..request };
        assert_eq!(none.lengths, WalkCancelling::default().quantize(&ball, &plain).unwrap().lengths);
    }

    #[test]
    fn without_a_selector_the_slow_quality_changes_nothing() {
        let tmesh = ball();
        for quads in [400, 600] {
            let standard = quantized(&tmesh, Some(quads));
            let mute =
                Slow { selector: Selector::default(), time_limit: std::time::Duration::from_secs(1), work_limit: None };
            let request = Request { quads: Some(quads), slow: Some(mute), ..Default::default() };
            let slow = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            assert_eq!(slow.lengths, standard.lengths);
            assert_eq!(slow.report, standard.report);
            let lengths = |q: &Quantization| q.candidates.iter().map(|c| c.lengths.clone()).collect::<Vec<_>>();
            assert_eq!(lengths(&slow), lengths(&standard));
        }
    }

    #[test]
    fn other_draws_are_posed_where_the_selector_would_be_and_never_spiral_more() {
        for (tmesh, quads) in [(cube(), 300), (ball(), 400), (ring(), 400)] {
            let without = Experiment { extra_draws: Some(0), ..Experiment::default() };
            let request = Request { quads: Some(quads), experiment: without, ..Default::default() };
            let standard = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            let experiment = Experiment { extra_draws: Some(3), ..Experiment::default() };
            let request = Request { quads: Some(quads), experiment, ..Default::default() };
            let drawn = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            assert!(drawn.report.is_valid(), "{quads} quads");
            if standard.report.spirals == Some(0.0) {
                assert_eq!(drawn.lengths, standard.lengths, "{quads} quads");
                assert_eq!(drawn.report, standard.report, "{quads} quads");
            } else {
                let spirals = |q: &Quantization| q.report.spirals.unwrap_or(f64::INFINITY);
                assert!(spirals(&drawn) <= spirals(&standard), "{quads} quads");
            }
        }
    }

    #[test]
    fn where_the_engine_leaves_no_spiral_the_selector_is_not_asked() {
        let mut without_spirals = 0;
        let mut with_spirals = 0;
        for (tmesh, quads) in [(cube(), 300), (ball(), 400), (ball(), 600), (ring(), 400)] {
            let standard = quantized(&tmesh, Some(quads));
            let (recording, same) = slow(|problem| Some(problem.reference.clone()));
            let request = Request { quads: Some(quads), slow: Some(same), ..Default::default() };
            let quantized = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
            let asked = recording.problems.lock().unwrap().len();
            if standard.report.spirals == Some(0.0) {
                without_spirals += 1;
                assert_eq!(asked, 0, "{quads} quads");
                assert_eq!(quantized.lengths, standard.lengths);
                assert_eq!(quantized.report, standard.report);
            } else {
                with_spirals += 1;
                assert!(asked > 0, "{quads} quads");
            }
        }
        assert!(
            without_spirals > 0 && with_spirals > 0,
            "{without_spirals} cases without spirals, {with_spirals} with"
        );
    }

    #[test]
    fn the_selector_is_asked_from_the_engine_lengths_and_what_it_gives_is_kept_only_if_it_spirals_less() {
        // Where the engine leaves spirals: elsewhere the selector is not
        // asked.
        let tmesh = ring();
        let quads = 400;
        let standard = quantized(&tmesh, Some(quads));
        assert!(standard.report.spirals.is_some_and(|spirals| spirals > 0.0));
        // A selector that finds nothing: the rounds stay on the engine's
        // lengths, which the problem admits, and nothing changes.
        let (recording, nothing) = slow(|_| None);
        let request = Request { quads: Some(quads), slow: Some(nothing), ..Default::default() };
        let quantized = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
        assert_eq!(quantized.lengths, standard.lengths);
        let problems = recording.problems.lock().unwrap();
        // Each round then starts where the one before ended, with no new
        // ring: the same problem, asked only once.
        assert_eq!(problems.len(), 1);
        let first = &problems[0];
        assert_eq!(first.reference, standard.lengths.iter().map(|&length| length as i64).collect::<Vec<_>>());
        assert!(first.admits(&first.reference));
        assert_eq!(first.count_quads(&first.reference), standard.report.quads);
        assert!(!first.rings.is_empty());
        // Walked at those lengths, every ring keeps its walk there; those
        // they bring back onto themselves are closed.
        let reference: Vec<f64> = first.reference.iter().map(|&length| length as f64).collect();
        for ring in &first.rings {
            assert!(ring.walk.iter().all(|(row, constant)| tubes::value(row, &reference) + constant >= -1e-9));
            assert_eq!(ring.closed_by(&first.reference), tubes::value(&ring.shift, &reference).abs() < 0.5);
        }
        // A selector whose lengths leave a rectangle unbalanced is not
        // listened to.
        let (_, unbalanced) = slow(|problem| {
            let mut x = problem.reference.clone();
            x[0] += 1;
            Some(x)
        });
        let request = Request { quads: Some(quads), slow: Some(unbalanced), ..Default::default() };
        let quantized = WalkCancelling::default().quantize(&tmesh, &request).unwrap();
        assert_eq!(quantized.lengths, standard.lengths);
        assert!(!quantized.report.from_selector);
        assert!(quantized.candidates.iter().all(|candidate| !candidate.report.from_selector));
    }

    #[test]
    fn two_rings_alike_are_both_held() {
        let one = cube();
        let both = twice(&one);
        // Lengths a little off, the same on both copies, for the belts
        // round each cube to come back beside themselves by as much.
        let real: Vec<f64> = both
            .arcs
            .iter()
            .enumerate()
            .map(|(arc, a)| a.length * (1.0 + 0.02 * (Rng::new((arc % one.arcs.len()) as u64).next_f64() - 0.5)))
            .collect();
        let (_, held) = turns_of(&both, &real, &[0.5], 0.05, 6.0);
        let first = held.iter().filter(|turn| turn.patch < one.patches.len()).count();
        let second = held.len() - first;
        assert!(first > 0, "no belt round the cube held");
        assert_eq!(first, second, "the belts of one cube crowd out those of the other");
        // The same belt from another face, or the other way round, is the
        // same ring: three belts round a cube.
        assert_eq!(first, 3);
    }
}
