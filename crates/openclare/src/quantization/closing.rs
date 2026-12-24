//! Whole lengths that bring turns back onto themselves: the least change
//! of the lengths aimed at, the search, the repair, and rounds of cuts.

use super::lengths::numbers;
use super::repair::repair;
use super::trace::work;
use super::turns::{check_turns, debug_turns};
use super::{Lengths, Problem, Report, Trace, WalkCancelling, count_quads, export, flow, tubes};

impl WalkCancelling {
    /// Whole lengths for `tmesh` with the turns `held` brought back onto
    /// themselves: the lengths aimed at changed as little as can be for
    /// that (turns that cannot all be are let go, the worst first), the
    /// search, then walks taken one at a time that shift `every` turn less.
    /// Outside the rounds of `cut`s, arcs the least change would shorten
    /// below nothing are held at nothing so that the turns stay closed; in
    /// them, the walks keep to the budget and none is aimed at a turn alone,
    /// and the search starts `from` the lengths of the round before. The
    /// least change is solved with `closing`, its part for the rectangles
    /// factorized once for all. A `way` of closing (its place in
    /// [`super::CLOSE_WAYS`]; none in the rounds of cuts) is what the files of the
    /// experiment options are read and written for.
    #[allow(clippy::too_many_arguments)]
    pub(super) fn closed_search(
        &self,
        problem: &Problem,
        report: &mut Report,
        every: &[tubes::Turn],
        held: &[tubes::Turn],
        cut: bool,
        from: Option<&Lengths>,
        closing: &tubes::Closing,
        way: Option<usize>,
    ) -> Lengths {
        let trace = Trace::from_environment();
        let experiment = &problem.request.experiment;
        let clock = crate::clock::Instant::now();
        let mut least = LeastChange::projected(problem, held, cut, closing, way);
        if trace.tubes {
            eprintln!(
                "  projected {} times, {} turns kept, {:.1} s",
                least.projections,
                least.held.len(),
                clock.elapsed().as_secs_f64()
            );
        }
        let clock = crate::clock::Instant::now();
        let mut found = self.search(problem, &least.aimed, report, from);
        if trace.tubes {
            eprintln!("  searched in {:.1} s", clock.elapsed().as_secs_f64());
        }
        // The turns kept that went round as strips at the real lengths at
        // this scale, or at the lengths of the round before, are kept in
        // their corridor (DT-138).
        let reference: Vec<f64> = match from {
            Some(from) => numbers(&from.whole),
            None => problem.real.iter().map(|length| found.scale * length).collect(),
        };
        let corridors = Corridors::of(&least.held, &reference, experiment.corridors);
        // (Experiment.) Whole lengths worked out outside the engine, taken
        // as they are, with no repair: the search gave the scale and the
        // arcs held from vanishing.
        if let Some(imported) = way.and_then(|way| experiment.way_lengths(problem.tmesh, way)) {
            found.whole = imported;
        } else {
            let effort = flow::Effort { hurry: self.hurry.clone(), ..flow::Effort::at_most(self.search_work) };
            let mending = Mending::new(problem, every, &least.held, corridors, cut, &found.whole, effort);
            mending.mend(&least.aimed, &mut found, report);
            self.widen(&mut least, &mending, &mut found, report, &trace);
        }
        trace_closed(&trace, problem, every, held, &least.held, &reference, &found);
        let lengths = Lengths { quads: count_quads(problem.tmesh, &found.whole), ..found };
        if let (Some(directory), Some(way)) = (experiment.export.as_deref(), way) {
            export::way(directory, problem.tmesh, &problem.real, way, &lengths, every, held, &least.held);
        }
        lengths
    }

    /// Constraint generation: where the whole lengths took turns kept out
    /// of their corridor, the width of each at its narrowest is asked of
    /// the least change as well, wider by as much as it lacked, and the
    /// lengths looked for again from these; kept if fewer turns are out and
    /// no more shifted.
    fn widen(
        &self,
        least: &mut LeastChange,
        mending: &Mending,
        found: &mut Lengths,
        report: &mut Report,
        trace: &Trace,
    ) {
        let (problem, corridors) = (mending.problem, &mending.corridors);
        let rounds = if least.given() { 0 } else { CORRIDOR_ROUNDS };
        for _ in 0..rounds {
            let out = corridors.lost(&found.whole);
            if out.is_empty() {
                break;
            }
            let Some(widened) = least.widened(corridors, &out, &numbers(&found.whole), found.scale) else { break };
            let from = Lengths { quads: count_quads(problem.tmesh, &found.whole), ..found.clone() };
            let mut again = self.search(problem, &widened, report, Some(&from));
            // Cut short before it gave any lengths.
            if again.quads == 0 {
                break;
            }
            mending.mend(&widened, &mut again, report);
            if trace.corridors {
                eprintln!(
                    "  corridors widened: {} turns out of {} -> {}, {} held shifted -> {}",
                    out.len(),
                    corridors.0.len(),
                    corridors.lost(&again.whole).len(),
                    shifted(&least.held, &found.whole),
                    shifted(&least.held, &again.whole)
                );
            }
            if corridors.lost(&again.whole).len() >= out.len()
                || shifted(&least.held, &again.whole) > shifted(&least.held, &found.whole)
            {
                break;
            }
            *found = again;
            least.aimed = widened;
        }
    }

    /// Closing by cuts: every strip of quads the lengths of `first` make is
    /// walked, from the middle of every quad edge along the sides of the
    /// rectangles, which finds every one that comes back; those that come
    /// back beside themselves although the real lengths bring them back to
    /// within [`CUT_LEAN`] of their way round are held as well, and the
    /// lengths looked for again, from the lengths of the round before. A few
    /// rounds, each giving lengths to choose from, with the number of turns
    /// held and of those left in their corridor.
    pub(super) fn cut_rounds(
        &self,
        problem: &Problem,
        report: &mut Report,
        every: &[tubes::Turn],
        held: &[tubes::Turn],
        first: &Lengths,
        closing: &tubes::Closing,
    ) -> Vec<(Lengths, usize, usize)> {
        let Problem { tmesh, network, real, sphere, .. } = problem;
        // A way and the same way taken the other way round are one ring.
        let key = |turn: &tubes::Turn| -> Vec<(usize, i64)> {
            let sign = turn.shift.first().map_or(1.0, |&(_, c)| c.signum());
            turn.shift.iter().map(|&(arc, c)| (arc, (sign * c).round() as i64)).collect()
        };
        let (mut every, mut held) = (every.to_vec(), held.to_vec());
        let mut known_every: std::collections::HashSet<_> = every.iter().map(key).collect();
        let mut known_held: std::collections::HashSet<_> = held.iter().map(key).collect();
        let mut out = Vec::new();
        let mut current = first.clone();
        for round in 0..CUT_ROUNDS {
            if self.hurry.is_set() {
                break;
            }
            let Lengths { whole: x, scale, quads, lower_bounds: lower } = &current;
            let lengths: Vec<f64> = x.iter().map(|&length| length as f64).collect();
            let side = (*quads as f64).sqrt().max(1.0);
            let mut undue = 0;
            let strips = tubes::lattice_turns(tmesh, &lengths, 4, CUT_LONGEST * side);
            check_turns(tmesh, network, &strips, sphere, x, true);
            for strip in strips {
                // How far the real lengths bring it back beside itself, in
                // quad edges: beyond the lean, it winds round as the field
                // does, and is not held.
                let field = scale * tubes::value(&strip.shift, real);
                if field.abs() > CUT_LEAN * strip.around {
                    continue;
                }
                if tubes::value(&strip.shift, &lengths).abs() >= 0.5 && known_held.insert(key(&strip)) {
                    // Of one sign and on an arc held open, it is never closed
                    // (the research note, Remark "Sign-definite turns"):
                    // counted, still held.
                    let one_sign =
                        strip.shift.iter().all(|&(_, c)| c > 0.0) || strip.shift.iter().all(|&(_, c)| c < 0.0);
                    if one_sign && strip.shift.iter().any(|&(arc, _)| lower[arc] >= 1) {
                        work::count(&work::NEVER_CLOSED_HELD);
                    }
                    undue += 1;
                    held.push(strip.clone());
                }
                if known_every.insert(key(&strip)) {
                    every.push(strip);
                }
            }
            if std::env::var_os("OPENCLARE_DEBUG_TUBES").is_some() {
                eprintln!("  cut round {round}: {undue} strips more held, {} in all", held.len());
            }
            if undue == 0 {
                break;
            }
            let next = self.closed_search(problem, report, &every, &held, true, Some(&current), closing, None);
            if next.whole == current.whole {
                break;
            }
            out.push((next.clone(), held.len(), in_corridor(&held, &next.whole)));
            current = next;
        }
        out
    }
}

/// The least change of the lengths aimed at that brings the turns held
/// back onto themselves, and the rows it is asked of: the turns held, then
/// the widths of the corridors taken out.
struct LeastChange<'a> {
    held: Vec<&'a tubes::Turn>,
    rows: tubes::Rows<'a>,
    active: Vec<usize>,
    widths: Vec<(usize, f64)>,
    aimed: Vec<f64>,
    /// How many times it was projected: [`usize::MAX`] where an experiment
    /// gave the lengths aimed at.
    projections: usize,
    pin: bool,
}

impl<'a> LeastChange<'a> {
    /// The least change that closes the turns `asked` held, those that
    /// cannot all be let go, the worst first. (Experiment.) The lengths
    /// aimed at and the turns closed may be worked out outside the engine:
    /// with the lengths, nothing is left for the projection to do; without,
    /// it closes those turns alone.
    fn projected(
        problem: &Problem,
        asked: &'a [tubes::Turn],
        cut: bool,
        closing: &'a tubes::Closing,
        way: Option<usize>,
    ) -> Self {
        let experiment = &problem.request.experiment;
        let mut held: Vec<&tubes::Turn> = asked.iter().collect();
        let mut aimed = problem.real.to_vec();
        let mut projections = 0;
        if let Some((values, closed)) = way.and_then(|way| experiment.aimed(problem.tmesh, way)) {
            held = closed.into_iter().filter_map(|k| asked.get(k)).collect();
            if let Some(values) = values {
                aimed = values;
                projections = usize::MAX;
            }
        }
        let mut rows = tubes::Rows::new(closing);
        let active = held.iter().map(|turn| rows.push(turn.shift.clone())).collect();
        let pin = !cut && experiment.active_set;
        let mut least = Self { held, rows, active, widths: Vec::new(), aimed, projections, pin };
        least.project();
        least
    }

    fn given(&self) -> bool {
        self.projections == usize::MAX
    }

    fn project(&mut self) {
        while !self.held.is_empty() && !self.given() {
            self.projections += 1;
            let Some(closed) = self.rows.closed(&self.active, &vec![0.0; self.held.len()], self.pin) else { break };
            let left: Vec<f64> = self.held.iter().map(|turn| tubes::value(&turn.shift, &closed).abs()).collect();
            let (worst, at) =
                left.iter().enumerate().fold((0.0, 0), |(w, a), (k, &v)| if v > w { (v, k) } else { (w, a) });
            if worst <= 1e-3 {
                self.aimed = closed;
                break;
            }
            self.held.remove(at);
            self.active.remove(at);
        }
    }

    /// Lengths aimed at that also give each corridor `out` its width at its
    /// narrowest at the `lengths`, wider by as much as it lacked, besides
    /// all that was asked before.
    fn widened(&mut self, corridors: &Corridors, out: &[usize], lengths: &[f64], scale: f64) -> Option<Vec<f64>> {
        for &k in out {
            let (room, j, i) = corridors.0[k].room(lengths);
            let width = corridors.0[k].width(j, i);
            let aim = (scale * tubes::value(&width, &self.aimed) - room).max(1.0 + CORRIDOR_MARGIN) / scale;
            self.widths.push((self.rows.push(width), aim));
        }
        let rows: Vec<usize> = self.active.iter().copied().chain(self.widths.iter().map(|&(row, _)| row)).collect();
        let aims: Vec<f64> = self.active.iter().map(|_| 0.0).chain(self.widths.iter().map(|&(_, aim)| aim)).collect();
        self.rows.closed(&rows, &aims, self.pin)
    }
}

/// The corridors the whole lengths are to keep the turns held in.
struct Corridors<'a>(Vec<&'a tubes::Corridor>);

impl<'a> Corridors<'a> {
    /// Those of the turns `held` that have room at the `reference` lengths,
    /// if corridors are `kept` at all.
    pub(super) fn of(held: &[&'a tubes::Turn], reference: &[f64], kept: bool) -> Self {
        Self(
            held.iter()
                .map(|&turn| &turn.corridor)
                .filter(|corridor| kept && corridor.room(reference).0 >= 0.0)
                .collect(),
        )
    }

    /// The corridors the whole lengths `x` take their turn out of.
    fn lost(&self, x: &[i64]) -> Vec<usize> {
        let lengths = numbers(x);
        (0..self.0.len()).filter(|&k| self.0[k].room(&lengths).0 < 0.0).collect()
    }
}

/// The repair after each search: walks that shift `every` turn less, kept
/// to the budget of quads in the rounds of cuts, aimed at the turns held
/// where the experiment asks, keeping the corridors.
struct Mending<'a> {
    problem: &'a Problem<'a>,
    every: &'a [tubes::Turn],
    aimed_at: Vec<&'a tubes::Turn>,
    corridors: Corridors<'a>,
    budget: Option<(usize, usize)>,
    /// The most each repair may do, and what cuts it short.
    effort: flow::Effort,
}

impl<'a> Mending<'a> {
    /// The repair of the lengths `x` the first search gave.
    pub(super) fn new(
        problem: &'a Problem<'a>,
        every: &'a [tubes::Turn],
        held: &[&'a tubes::Turn],
        corridors: Corridors<'a>,
        cut: bool,
        x: &[i64],
        effort: flow::Effort,
    ) -> Self {
        let request = problem.request;
        let (budget, aimed_at) = if cut {
            let wanted = request.quads.unwrap_or_else(|| count_quads(problem.tmesh, x));
            (Some((wanted, (request.tolerance * wanted as f64) as usize)), Vec::new())
        } else if !request.experiment.aimed_repair {
            (None, Vec::new())
        } else {
            (None, held.to_vec())
        };
        Self { problem, every, aimed_at, corridors, budget, effort }
    }

    /// Repairs the whole `lengths` the search gave for the lengths `aimed`
    /// at.
    fn mend(&self, aimed: &[f64], lengths: &mut Lengths, report: &mut Report) {
        let Problem { tmesh, network, pull, sphere, request, .. } = self.problem;
        let target: Vec<f64> = aimed.iter().map(|length| lengths.scale * length).collect();
        let x = &mut lengths.whole;
        repair(
            tmesh,
            network,
            pull,
            &target,
            &lengths.lower_bounds,
            x,
            self.every,
            &self.aimed_at,
            &self.corridors.0,
            self.budget,
            sphere,
            request.merge_singularities,
            &self.effort,
            report,
        );
        check_turns(tmesh, network, self.every, sphere, x, false);
    }
}

/// How many of the turns `held` the whole lengths `x` leave shifted.
pub(super) fn shifted(held: &[&tubes::Turn], x: &[i64]) -> usize {
    let lengths = numbers(x);
    held.iter().filter(|turn| tubes::value(&turn.shift, &lengths).abs() >= 0.5).count()
}

/// Debug output of a closed search: the turns of `every` that its lengths
/// leave shifted, the turns `held` left in their corridor, and how many of
/// those kept, `asked` and found are still shifted.
fn trace_closed(
    trace: &Trace,
    problem: &Problem,
    every: &[tubes::Turn],
    asked: &[tubes::Turn],
    held: &[&tubes::Turn],
    reference: &[f64],
    found: &Lengths,
) {
    let x = &found.whole;
    if trace.turns {
        debug_turns(problem.tmesh, every, x, &problem.real, found.scale, held);
    }
    if trace.corridors {
        let room = |lengths: &[f64]| held.iter().filter(|turn| turn.corridor.room(lengths).0 >= 0.0).count();
        eprintln!(
            "corridors round: {} kept, {} with room before, {} after",
            held.len(),
            room(reference),
            room(&numbers(x))
        );
    }
    if trace.tubes {
        let lengths: Vec<f64> = x.iter().map(|&length| length as f64).collect();
        let open = |turns: &mut dyn Iterator<Item = &tubes::Turn>| {
            turns.filter(|turn| tubes::value(&turn.shift, &lengths).abs() >= 0.5).count()
        };
        eprintln!(
            "  after the integer search: {} of {} kept turns, {} of {} held, {} of {} found still shifted",
            open(&mut held.iter().copied()),
            held.len(),
            open(&mut asked.iter()),
            asked.len(),
            open(&mut every.iter()),
            every.len()
        );
    }
}

/// How many of `turns` the whole lengths `x` leave room in their corridor.
pub(super) fn in_corridor(turns: &[tubes::Turn], x: &[i64]) -> usize {
    let lengths = numbers(x);
    turns.iter().filter(|turn| turn.corridor.room(&lengths).0 >= 0.0).count()
}

/// Most rounds of constraint generation for the corridors of the turns
/// kept, and how much wider than a quad edge, in quad edges, the least change
/// is asked to make each corridor taken out.
const CORRIDOR_ROUNDS: usize = 2;
const CORRIDOR_MARGIN: f64 = 0.5;

/// Rounds of closing by cuts after each way: every strip of the quad mesh
/// walked, those the real lengths would close held as well.
const CUT_ROUNDS: usize = 3;

/// How far beside itself, as a share of its way round, the real lengths may
/// bring a strip back for it to be held as a ring.
pub(super) const CUT_LEAN: f64 = 0.12;

/// How many times the side of the quad mesh (the side of a square of its
/// quads) a strip walked for the cuts may go before it is given up.
pub(super) const CUT_LONGEST: f64 = 6.0;
