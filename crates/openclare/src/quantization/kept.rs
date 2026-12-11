//! Lengths kept to choose from, and the terms on which closed lengths are
//! kept instead of the plain ones.

use super::ways::{Candidate, Searched, Way};
use super::{Experiment, Lengths, Problem, Report, Request, Trace, arc_folds, count_quads, lattice};
use crate::tmesh::TMesh;

/// The terms on which closed lengths are kept instead of the plain ones:
/// fewer spirals, within the budget of quads, not too far from the real
/// lengths nor off the folds of the surface.
pub(super) struct Admission<'a> {
    pub(super) real: &'a [f64],
    pub(super) plain_spirals: f64,
    pub(super) wanted: usize,
    pub(super) allowed: usize,
    pub(super) most_deviation: f64,
    pub(super) folds: Vec<(usize, f64, f64)>,
    pub(super) most_off_folds: f64,
}

impl<'a> Admission<'a> {
    pub(super) fn new(problem: &'a Problem<'_>, plain: &Lengths, trace: &Trace) -> Self {
        let (tmesh, real, experiment) = (problem.tmesh, &problem.real[..], &problem.request.experiment);
        // As near the number of quads asked for as the plain search, or
        // within the tolerance: fewer spirals do not buy a different mesh.
        let (wanted, allowed) = budget(problem.request, plain);
        if trace.tubes {
            eprintln!("plain lengths: deviation {:.3}", deviation(plain, real));
        }
        let most_deviation = most_deviation(deviation(plain, real), experiment);
        // How far the vertices along the arcs are from the folds of the
        // surface they cross; closing loops may not take them further off
        // than the plain lengths left them, by more than chance would.
        let folds = arc_folds(tmesh);
        let most_off_folds = most_off_folds(&folds, &plain.whole, experiment);
        if trace.tubes {
            eprintln!(
                "plain lengths: {} folds crossed, off them by {:.2}",
                folds.len(),
                off_folds(&folds, &plain.whole)
            );
        }
        let plain_spirals = spirals(tmesh, &plain.whole);
        Admission { real, plain_spirals, wanted, allowed, most_deviation, folds, most_off_folds }
    }

    pub(super) fn within_budget(&self, tried: &Lengths) -> bool {
        tried.quads.abs_diff(self.wanted) <= self.allowed && deviation(tried, self.real) <= self.most_deviation
    }

    /// Whether `tried`, with its `spirals`, is kept beside the lengths
    /// already `kept`.
    pub(super) fn admits(&self, tried: &Lengths, spirals: f64, kept: &[Kept]) -> bool {
        spirals < self.plain_spirals - 1e-9
            && self.within_budget(tried)
            && off_folds(&self.folds, &tried.whole) <= self.most_off_folds
            && kept.iter().all(|other| other.lengths.whole != tried.whole)
    }

    /// The spirals of the first lengths kept, the plain ones' if none is.
    pub(super) fn fewest(&self, kept: &[Kept]) -> f64 {
        kept.first().map_or(self.plain_spirals, |first| first.spirals.unwrap_or(self.plain_spirals))
    }

    /// The candidates of the ways that are admitted, the work they took
    /// added to `report`.
    pub(super) fn keep_ways(
        &self,
        ways: &[Way],
        searched: Vec<Searched>,
        report: &mut Report,
        trace: &Trace,
    ) -> Vec<Kept> {
        let mut kept: Vec<Kept> = Vec::new();
        for (way, searched) in ways.iter().zip(searched) {
            report.moves += searched.moves;
            report.scans += searched.scans;
            report.bounded |= searched.bounded;
            for (round, candidate) in searched.candidates.into_iter().enumerate() {
                if trace.tubes {
                    self.trace_candidate(way, round, &candidate);
                }
                if self.admits(&candidate.lengths, candidate.spirals, &kept) {
                    kept.push(Kept {
                        spirals: Some(candidate.spirals),
                        held: candidate.held,
                        in_corridor: candidate.in_corridor,
                        way: Some((way.index, round)),
                        ..Kept::new(candidate.lengths)
                    });
                }
            }
        }
        kept
    }

    fn trace_candidate(&self, way: &Way, round: usize, candidate: &Candidate) {
        eprintln!(
            "closing from {:?} leaning up to {}, {} long, round {round}: spirals {:.3} deviation {:.3} quads {} off folds {:.2} (plain {:.3})",
            way.offsets,
            way.lean,
            way.longest,
            candidate.spirals,
            deviation(&candidate.lengths, self.real),
            candidate.lengths.quads,
            off_folds(&self.folds, &candidate.lengths.whole),
            self.plain_spirals
        );
    }
}

/// The fewest spirals first; of equal ones, the one kept first.
pub(super) fn fewest_first(a: &Kept, b: &Kept) -> std::cmp::Ordering {
    a.spirals.partial_cmp(&b.spirals).unwrap_or(std::cmp::Ordering::Equal)
}

/// (Experiment.) Whole lengths worked out outside the engine, taken as they
/// are, the plain ones after them. Counted as closing a turn, so that the
/// plain lengths are meshed instead if they fold.
pub(super) fn imported_then_plain(tmesh: &TMesh, plain: Lengths, scale: Option<f64>, x: Vec<i64>) -> Vec<Kept> {
    let quads = count_quads(tmesh, &x);
    let imported =
        Lengths { whole: x, scale: scale.unwrap_or(plain.scale), quads, lower_bounds: plain.lower_bounds.clone() };
    let plain_spirals = spirals(tmesh, &plain.whole);
    vec![
        Kept { spirals: Some(spirals(tmesh, &imported.whole)), held: 1, ..Kept::new(imported) },
        Kept { spirals: Some(plain_spirals), ..Kept::new(plain) },
    ]
}

/// Lengths kept to choose from: their spirals, where they were counted, the
/// turns they held, whether a round of the slow quality mode found them,
/// and the way of closing and the round of cuts that did.
pub(super) struct Kept {
    pub(super) lengths: Lengths,
    pub(super) spirals: Option<f64>,
    pub(super) held: usize,
    pub(super) in_corridor: usize,
    pub(super) from_selector: bool,
    pub(super) way: Option<(usize, usize)>,
}

impl Kept {
    pub(super) fn new(lengths: Lengths) -> Self {
        Self { lengths, spirals: None, held: 0, in_corridor: 0, from_selector: false, way: None }
    }
}

/// Share of the edges of the loops of the quad mesh whole lengths `x` make
/// of `tmesh` that wind as spirals; infinite where the loops cannot be
/// followed.
pub(super) fn spirals(tmesh: &TMesh, x: &[i64]) -> f64 {
    let lattice = lattice::build(tmesh, x).lattice;
    let mesh = crate::mesh::PolyMesh {
        positions: vec![crate::math::Vec3::ZERO; lattice.sources.len()],
        faces: lattice.quads.iter().map(|quad| quad.to_vec()).collect(),
    };
    crate::metrics::edge_loops(&mesh).map_or(f64::INFINITY, |loops| loops.spiral_share)
}

/// The number of quads lengths closing loops aim at, and how far from it
/// they may be: as near as the `plain` lengths, or within the tolerance.
pub(super) fn budget(request: &Request, plain: &Lengths) -> (usize, usize) {
    let wanted = request.quads.unwrap_or(plain.quads);
    (wanted, plain.quads.abs_diff(wanted).max((request.tolerance * wanted as f64) as usize))
}

/// How far whole lengths are from the `real` ones at their scale, in quad
/// edges, on average.
pub(super) fn deviation(Lengths { whole: x, scale, .. }: &Lengths, real: &[f64]) -> f64 {
    x.iter().zip(real).map(|(&length, real)| (length as f64 - scale * real).abs()).sum::<f64>() / x.len().max(1) as f64
}

/// The most deviation lengths closing loops may have, from the `plain`
/// search's ([`DEVIATION_GROWTH`], [`DEVIATION_SLACK`]); an experiment may
/// lift the cap or its floor.
pub(super) fn most_deviation(plain: f64, experiment: &Experiment) -> f64 {
    if !experiment.deviation_cap {
        f64::INFINITY
    } else if !experiment.deviation_floor {
        DEVIATION_GROWTH * plain
    } else {
        (DEVIATION_GROWTH * plain).max(plain + DEVIATION_SLACK)
    }
}

/// How far the vertices along the arcs are from the `folds` of the surface
/// they cross, in quad edges, each by how sharp the fold is, all added up.
pub(super) fn off_folds(folds: &[(usize, f64, f64)], x: &[i64]) -> f64 {
    folds
        .iter()
        .map(|&(arc, share, sharpness)| {
            let at = share * x[arc] as f64;
            sharpness * (at - at.round()).abs()
        })
        .sum()
}

/// The most lengths closing loops may be off the `folds`: as far as the
/// `plain` lengths, and as much more as chance would, half an edge times
/// the square root of the number of folds; an experiment may lift it.
pub(super) fn most_off_folds(folds: &[(usize, f64, f64)], plain: &[i64], experiment: &Experiment) -> f64 {
    if !experiment.fold_guard {
        return f64::INFINITY;
    }
    let chance = 0.5 * folds.iter().map(|&(.., sharpness)| sharpness * sharpness).sum::<f64>().sqrt();
    off_folds(folds, plain) + chance + 1e-9
}

/// How many times further from the real lengths than the plain search's
/// the lengths closing loops may be: beyond, the quads are stretched and
/// the surface followed less closely for it. On a T-mesh whose plain lengths
/// are already close, a share of so little is too tight: they may always be
/// that much further, in quad edges.
const DEVIATION_GROWTH: f64 = 1.5;
const DEVIATION_SLACK: f64 = 0.2;
