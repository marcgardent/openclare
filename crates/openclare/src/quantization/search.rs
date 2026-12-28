//! The search for whole lengths near the real ones, at the scale that gives
//! the number of quads asked for.

use super::flow::{Cost, Effort};
use super::{Lengths, Problem, Report, WalkCancelling, count_quads, lattice};

impl WalkCancelling {
    /// An effort of a search of its own, of at most `most` states looked at.
    pub(super) fn effort(&self, most: u64) -> Effort {
        let (hurry, glimpse) = (self.hurry.clone(), self.glimpse.clone());
        Effort { afresh: self.afresh, hurry, glimpse, ..Effort::at_most(most) }
    }

    /// Whole lengths near `real` at the scale that gives the number of quads
    /// asked for, balanced and leaving the structure intact: the lengths,
    /// the scale, the quads they make, and the arcs held from vanishing.
    /// Arcs are drawn to put a vertex on the folds of the surface. The
    /// search starts from nothing, or `from` lengths found for nearly the
    /// same targets: only what changed is left to find.
    pub(super) fn search(
        &self,
        problem: &Problem,
        real: &[f64],
        report: &mut Report,
        from: Option<&Lengths>,
    ) -> Lengths {
        let request = problem.request;
        let arcs = real.len();
        // From nothing, or from lengths already found for nearly the same
        // targets: their scale, and the arcs they had to hold open.
        let (mut x, mut lower, mut scale) = match from {
            Some(from) => (from.whole.clone(), from.lower_bounds.clone(), from.scale),
            None => (vec![0i64; arcs], vec![0i64; arcs], 1.0),
        };
        // The best assignment seen: lengths, scale, quads.
        let mut best: Option<(Vec<i64>, f64, usize)> = None;
        let mut bracket = Bracket::default();
        let rounds = if request.quads.is_some() { self.scale_rounds } else { 1 };
        let (scans_before, mut scale_count, mut separation_count) = (report.scans, 0, 0);
        for _ in 0..rounds {
            scale_count += 1;
            let target: Vec<f64> = real.iter().map(|length| scale * length).collect();
            let separation = self.separate(problem, &target, &mut x, &mut lower, report, scans_before);
            separation_count += separation.rounds;
            if separation.spent {
                // Out of work: what earlier scales gave, if they gave sound
                // lengths; none is kept from a search cut short.
                report.bounded = true;
                report.separated &= best.is_some();
                break;
            }
            report.separated &= separation.separated;

            let quads = count_quads(problem.tmesh, &x);
            let wanted = request.quads.unwrap_or(quads);
            let miss = |count: usize| count.abs_diff(wanted);
            if best.as_ref().is_none_or(|(_, _, kept)| miss(quads) < miss(*kept)) {
                best = Some((x.clone(), scale, quads));
            }
            if miss(quads) as f64 <= request.tolerance * wanted as f64 {
                break;
            }
            scale = bracket.next(scale, quads, wanted);
        }

        if std::env::var_os("OPENCLARE_DEBUG_WORK").is_some() {
            eprintln!(
                "  search: {scale_count} scales, {separation_count} separation rounds, {} scans",
                report.scans - scans_before
            );
        }
        // Cut short before any scale was done, the lengths say nothing: none,
        // which no one keeps.
        let (whole, scale, quads) = best.unwrap_or_else(|| (vec![0; arcs], 1.0, 0));
        Lengths { whole, scale, quads, lower_bounds: lower }
    }

    /// Whole lengths `x` near `target`, with the arcs whose closing breaks
    /// the structure held open in `lower`, round after round, within the
    /// work the search has left since `scans_before`.
    fn separate(
        &self,
        problem: &Problem,
        target: &[f64],
        x: &mut [i64],
        lower: &mut [i64],
        report: &mut Report,
        scans_before: u64,
    ) -> Separation {
        // Relative to the length: one edge more or less matters on a
        // short arc, not on a long one.
        let weight: Vec<f64> = target.iter().map(|length| 1.0 / (length + 1.0)).collect();
        let mut separation = Separation { separated: false, spent: false, rounds: 0 };
        for _ in 0..self.separation_rounds {
            separation.rounds += 1;
            let cost = Cost { target, weight: &weight, lower, bias: &[], folds: &problem.pull };
            let left = self.search_work.saturating_sub(report.scans - scans_before);
            let effort = problem.network.improve(x, &cost, self.effort(left));
            report.moves += effort.moves;
            report.scans += effort.scans;
            separation.spent = effort.is_spent();
            if separation.spent {
                break;
            }
            // The lengths are sound if the quad mesh they stand for is;
            // where it is not, something closed up that must not.
            let defects = lattice::build(problem.tmesh, x).defects(problem.tmesh, problem.request.merge_singularities);
            if defects.reopen.is_empty() {
                separation.separated = defects.is_empty();
                break;
            }
            for arc in defects.reopen {
                lower[arc] = 1;
            }
        }
        separation
    }
}

/// How the rounds of holding arcs open at one scale ended: whether the
/// lengths left the structure intact, whether the work ran out, and how
/// many rounds there were.
struct Separation {
    separated: bool,
    spent: bool,
    rounds: usize,
}

/// The scales known to give too few quads and too many.
#[derive(Default)]
struct Bracket {
    too_small: Option<f64>,
    too_large: Option<f64>,
}

impl Bracket {
    /// The scale to try after `scale`, which made `quads` of the `wanted`.
    pub(super) fn next(&mut self, scale: f64, quads: usize, wanted: usize) -> f64 {
        if quads < wanted {
            self.too_small = Some(scale);
        } else {
            self.too_large = Some(scale);
        }
        match (self.too_small, self.too_large) {
            (Some(low), Some(high)) => 0.5 * (low + high),
            // Quads go as the square of the scale; with none at all,
            // anything larger is a start.
            _ if quads == 0 => 2.0 * scale,
            _ => scale * (wanted as f64 / quads as f64).sqrt(),
        }
    }
}
