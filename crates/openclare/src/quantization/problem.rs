//! What every search for the whole lengths of one T-mesh works from, and
//! the quantization it finishes with.

use super::flow::Network;
use super::kept::{Admission, fewest_first};
use super::turns::{check_turns, turns_of};
use super::ways::Way;
use super::{
    CLOSE_WAYS, Kept, Lengths, Quantization, Report, Request, Slow, Trace, count_quads, experiment, lattice,
    process_cpu_seconds, rings, slow_log, spirals, tubes,
};
use crate::error::{Error, Result};
use crate::tmesh::TMesh;

/// What every search for the whole lengths of one T-mesh works from.
pub(super) struct Problem<'a> {
    pub(super) tmesh: &'a TMesh,
    pub(super) request: &'a Request,
    pub(super) network: Network,
    /// Per arc, the folds of the surface it crosses: how far along it, as a
    /// share of its length, and how sharp. The search is drawn to put a
    /// vertex on each, for an edge of the quad mesh to run along it.
    pub(super) pull: Vec<Vec<(f64, f64)>>,
    /// The lengths of the arcs in the parametrization.
    pub(super) exact: Vec<f64>,
    /// The lengths searched for: the exact ones, jittered.
    pub(super) real: Vec<f64>,
    /// Per piece, whether it is a sphere: where the parity of turns holds.
    pub(super) sphere: Vec<bool>,
}

impl Problem<'_> {
    /// Whether the whole lengths `x` leave the structure of the T-mesh
    /// intact.
    pub(super) fn intact(&self, x: &[i64]) -> bool {
        lattice::build(self.tmesh, x).defects(self.tmesh, self.request.merge_singularities).is_empty()
    }

    pub(super) fn balanced_and_intact(&self, x: &[i64]) -> bool {
        self.network.is_balanced(x) && self.intact(x)
    }

    /// The least change of the real lengths that closes turns, its part for
    /// the rectangles solved once for every way.
    pub(super) fn closing(&self) -> Option<tubes::Closing> {
        let weight: Vec<f64> = self.real.iter().map(|length| 1.0 / (length + 1.0)).collect();
        tubes::Closing::new(self.tmesh, &self.real, &weight, self.request.experiment.active_set_floor)
    }

    /// The ways of closing tried, each with the turns it holds; the same
    /// turns held twice would give the same lengths.
    pub(super) fn ways(&self, plain: &Lengths, report: &mut Report, trace: &Trace) -> Vec<Way> {
        let mut ways: Vec<Way> = Vec::new();
        let mut tried_held: Vec<Vec<Vec<(usize, i64)>>> = Vec::new();
        for (index, &(offsets, lean, longest)) in CLOSE_WAYS.iter().enumerate() {
            if !self.request.experiment.tries(index) {
                continue;
            }
            let clock = crate::clock::Instant::now();
            // Shifts are read at the lengths of the parametrization, which
            // keep the balances: a shift is defined modulo them, and at the
            // jittered lengths its value would depend on how it is written
            // (DT-162).
            let (found, held) = turns_of(self.tmesh, &self.exact, offsets, lean, longest);
            if trace.tubes {
                eprintln!(
                    "turns from {offsets:?} leaning up to {lean}, {longest} long: {} found, {} held, {:.1} s",
                    found.len(),
                    held.len(),
                    clock.elapsed().as_secs_f64()
                );
            }
            let key: Vec<Vec<(usize, i64)>> =
                held.iter().map(|turn| turn.shift.iter().map(|&(arc, c)| (arc, c.round() as i64)).collect()).collect();
            if held.is_empty() || tried_held.contains(&key) {
                continue;
            }
            tried_held.push(key);
            report.turns = report.turns.max(found.len());
            ways.push(Way { index, offsets, lean, longest, found, held });
        }
        for way in &ways {
            check_turns(self.tmesh, &self.network, &way.found, &self.sphere, &plain.whole, false);
        }
        ways
    }

    /// The slow rounds where they are posed: `sound` lengths that still
    /// spiral, a selector that chooses something. Asked for and not posed, it says so
    /// in the trace of the work.
    pub(super) fn pose_slow_rounds(
        &self,
        plain: &Lengths,
        admission: &Admission,
        fewest: f64,
        sound: bool,
        kept: &mut Vec<Kept>,
        trace: &Trace,
    ) {
        let slow = self.request.slow.as_ref().filter(|slow| sound && fewest > 0.0 && !slow.selector.0.is_mute());
        if let Some(slow) = slow {
            self.slow_rounds(plain, admission, fewest, slow, kept, trace);
        } else if self.request.slow.is_some() && trace.work {
            eprintln!("slow quality: not posed, the engine's lengths spiral {fewest:.4}, sound {sound}");
        }
    }

    /// The slow quality mode: rounds of rings chosen by the selector from
    /// the lengths with the fewest spirals, each round's lengths kept on the
    /// same terms as the engine's own, after them where they spiral as much.
    /// Where the engine's lengths already wind no loop into a spiral, the
    /// rounds cannot make fewer, and are not posed: the piece is then the
    /// standard quality's to the byte.
    fn slow_rounds(
        &self,
        plain: &Lengths,
        admission: &Admission,
        fewest: f64,
        slow: &Slow,
        kept: &mut Vec<Kept>,
        trace: &Trace,
    ) {
        let (clock, cpu) = (crate::clock::Instant::now(), process_cpu_seconds());
        let start = kept.first().map_or(plain, |first| &first.lengths).clone();
        let found = rings::rounds(
            self.tmesh,
            &self.real,
            &start,
            admission.wanted,
            admission.allowed,
            admission.most_deviation,
            slow,
            self.request.merge_singularities,
        );
        let mut added = 0;
        for (round, (x, lower, closed)) in found.into_iter().enumerate() {
            let quads = count_quads(self.tmesh, &x);
            let tried = Lengths { whole: x, scale: start.scale, quads, lower_bounds: lower };
            let spirals = spirals(self.tmesh, &tried.whole);
            slow_log(&format!(
                "round {} {round}: spirals {spirals:.5} (engine {fewest:.5}, plain {:.5}), {closed} rings closed, same as start {}",
                experiment::call_name(self.tmesh),
                admission.plain_spirals,
                tried.whole == start.whole
            ));
            if admission.admits(&tried, spirals, kept) && self.balanced_and_intact(&tried.whole) {
                added += 1;
                kept.push(Kept {
                    spirals: Some(spirals),
                    held: closed.max(1),
                    from_selector: true,
                    ..Kept::new(tried)
                });
            }
        }
        kept.sort_by(fewest_first);
        let first_is = if kept.first().is_some_and(|first| first.from_selector) { "selector" } else { "engine" };
        slow_log(&format!(
            "piece {}: {added} kept, first {first_is} at {:.5}, {:.1} s, cpu {:.1} s",
            experiment::call_name(self.tmesh),
            admission.fewest(kept),
            clock.elapsed().as_secs_f64(),
            process_cpu_seconds() - cpu
        ));
        if trace.work {
            eprintln!(
                "slow quality: {} rounds by {}, {added} lengths kept, {:.1} s, cpu {:.1} s; the first is the {first_is}'s",
                rings::ROUNDS,
                slow.selector.0.name(),
                clock.elapsed().as_secs_f64(),
                process_cpu_seconds() - cpu,
            );
        }
    }

    /// The quantization of the T-mesh at the first lengths kept, with the
    /// others as candidates.
    /// The lengths `x` a search stood at when looked at (see
    /// [`super::glimpse`]), as the quantization they would give.
    pub(super) fn glimpsed(&self, x: Vec<i64>, report: &Report) -> Quantization {
        let quads = count_quads(self.tmesh, &x);
        let lower_bounds = vec![0; x.len()];
        self.finished(vec![Kept::new(Lengths { whole: x, scale: report.scale, quads, lower_bounds })], report)
    }

    pub(super) fn finished(&self, kept: Vec<Kept>, report: &Report) -> Quantization {
        let mut kept = kept.into_iter().map(|kept| {
            let Lengths { whole: x, scale, quads, lower_bounds: lower } = kept.lengths;
            let report = Report {
                turns_held: kept.held,
                turns_in_corridor: kept.in_corridor,
                spirals: kept.spirals,
                from_selector: kept.from_selector,
                ..report.clone()
            };
            finished(self.tmesh, &self.network, &self.exact, self.request, &x, scale, quads, &lower, report)
        });
        let first = kept.next().expect("the plain lengths are always kept");
        Quantization { candidates: kept.collect(), ..first }
    }
}

pub(super) fn check_request(tmesh: &TMesh, request: &Request) -> Result<()> {
    if tmesh.patches.iter().any(|patch| patch.sides.is_none()) {
        return Err(Error::InvalidMesh("the T-mesh is not a partition into rectangles".into()));
    }
    if request.quads == Some(0) || !(request.tolerance.is_finite() && request.tolerance >= 0.0) {
        return Err(Error::InvalidParams("quantization needs a positive number of quads and tolerance".into()));
    }
    Ok(())
}

/// Per arc, the folds of the surface it crosses: how far along it, as a
/// share of its length, and how sharp.
pub(super) fn folds_by_arc(tmesh: &TMesh) -> Vec<Vec<(f64, f64)>> {
    let mut pull = vec![Vec::new(); tmesh.arcs.len()];
    for (arc, share, sharpness) in arc_folds(tmesh) {
        pull[arc].push((share, sharpness));
    }
    pull
}

/// The lengths `x` at `scale`, making `quads`, with the arcs `lower` held
/// from vanishing, and what they achieve added to `report`.
#[allow(clippy::too_many_arguments)]
pub(super) fn finished(
    tmesh: &TMesh,
    network: &Network,
    exact: &[f64],
    request: &Request,
    x: &[i64],
    scale: f64,
    quads: usize,
    lower: &[i64],
    mut report: Report,
) -> Quantization {
    let arcs = x.len();
    report.scale = scale;
    report.quads = quads;
    report.budget_error = request.quads.map(|wanted| quads.abs_diff(wanted) as f64 / wanted as f64);
    report.balanced = network.is_balanced(x);
    let built = lattice::build(tmesh, x);
    // A singularity the T-mesh gives a wrong valence leaves no lengths
    // sound: the search could not mend it, but the result is no less wrong.
    let defects = built.defects(tmesh, request.merge_singularities);
    report.separated &= defects.is_empty() && defects.wrong_singularities == 0 && built.euler() == tmesh.report.euler;
    report.zero_arcs = x.iter().filter(|&&length| length == 0).count();
    report.held_arcs = lower.iter().zip(x).filter(|&(&bound, &length)| bound > 0 && length == bound).count();
    let deviations: Vec<f64> =
        x.iter().zip(exact).map(|(&length, real)| (length as f64 - scale * real).abs()).collect();
    report.deviation_mean = deviations.iter().sum::<f64>() / arcs.max(1) as f64;
    report.deviation_max = deviations.iter().fold(0.0, |a, &b| a.max(b));

    let quantization =
        Quantization { lengths: x.iter().map(|&length| length as u32).collect(), report, candidates: Vec::new() };
    let collapsed = quantization.patch_sizes(tmesh).iter().filter(|size| size[0] == 0 || size[1] == 0).count();
    Quantization { report: Report { collapsed_patches: collapsed, ..quantization.report }, ..quantization }
}

/// The folds of the surface the arcs of `tmesh` cross: the arc, how far
/// along it, as a share of its length, and how sharp the fold is, from 0 to
/// 1 (as for a crease).
pub(super) fn arc_folds(tmesh: &TMesh) -> Vec<(usize, f64, f64)> {
    let mut folds = Vec::new();
    for (index, arc) in tmesh.arcs.iter().enumerate() {
        let length = arc.span[1] - arc.span[0];
        if length <= 0.0 {
            continue;
        }
        for &(time, turn) in &tmesh.traces[arc.trace as usize].folds {
            if time > arc.span[0] && time < arc.span[1] {
                let sharpness = ((turn - FOLD_SOFT) / (FOLD_SHARP - FOLD_SOFT)).clamp(0.0, 1.0);
                folds.push((index, (time - arc.span[0]) / length, sharpness));
            }
        }
    }
    folds
}

/// The strip network of `tmesh`: one station per pair of opposite sides of
/// each patch, each arc tied to the side it lies on in the patch on its
/// left and in the patch on its right.
pub(super) fn strip_network(tmesh: &TMesh) -> Network {
    let mut ends = vec![[None; 2]; tmesh.arcs.len()];
    for (index, patch) in tmesh.patches.iter().enumerate() {
        let Some(side_of) = patch.side_of_each() else { continue };
        for (&half, &side) in patch.boundary.iter().zip(&side_of) {
            let station = 2 * index as u32 + side as u32 % 2;
            ends[half as usize / 2][half as usize % 2] = Some(2 * station + side as u32 / 2);
        }
    }
    Network::new(ends)
}

/// Fold of the surface, in degrees, from which an arc crossing it is drawn
/// to put a vertex on it, and from which it is drawn the most (as a crease
/// gets its weight; how much is [`super::flow::FOLD_PULL`]).
const FOLD_SOFT: f64 = 30.0;
const FOLD_SHARP: f64 = 70.0;
