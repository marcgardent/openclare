//! Ways of closing the turns round the parts, each searched, and other
//! draws of the per-arc preference: the lengths to choose from.

use rayon::prelude::*;

use super::closing::in_corridor;
use super::kept::{Admission, deviation, fewest_first};
use super::{
    Experiment, Kept, Lengths, Problem, Quantizer, Report, Request, Result, Trace, WalkCancelling, experiment,
    slow_log, spirals, tubes,
};

impl WalkCancelling {
    /// Ways round a part that the whole lengths shift wind their loops into
    /// helices (DT-062). Lengths closing them are looked for in more than
    /// one way; where the spirals end up is sensitive to every length, so
    /// each way's quad mesh is built and its spirals counted. The lengths
    /// kept, the fewest spirals first, as near the number of quads asked for
    /// as the plain lengths; the plain lengths last.
    pub(super) fn closed_then_plain(
        &self,
        problem: &Problem,
        plain: Lengths,
        report: &mut Report,
        trace: &Trace,
        told: &mut dyn FnMut(&str) -> Result<()>,
    ) -> Result<Vec<Kept>> {
        let request = problem.request;
        let admission = Admission::new(problem, &plain, trace);
        // Lengths that leave the structure broken are not mended by closing
        // loops, and each way would cost as long a search again.
        let sound = admission.plain_spirals.is_finite() && problem.intact(&plain.whole);
        let (mut kept, steps) = self.closed_ways(problem, &plain, &admission, sound, report, trace, told)?;
        let fewest = admission.fewest(&kept);
        let spiralling = sound && fewest > 0.0;
        problem.pose_slow_rounds(&plain, &admission, fewest, sound, &mut kept, trace);
        let draws = self.draws_room(request, report, spiralling);
        if draws > 0 && spiralling {
            self.other_draws(problem, &plain, &admission, fewest, draws, &mut kept, steps, told)?;
        }
        kept.truncate(1 + MORE_CANDIDATES);
        kept.push(Kept { spirals: Some(admission.plain_spirals), ..Kept::new(plain) });
        Ok(kept)
    }

    /// The lengths each way of closing gave that are kept, the fewest
    /// spirals first, none where the plain lengths are not `sound`; and the
    /// steps told, those done and all of them.
    #[allow(clippy::too_many_arguments)]
    fn closed_ways(
        &self,
        problem: &Problem,
        plain: &Lengths,
        admission: &Admission,
        sound: bool,
        report: &mut Report,
        trace: &Trace,
        told: &mut dyn FnMut(&str) -> Result<()>,
    ) -> Result<(Vec<Kept>, Steps)> {
        let request = problem.request;
        let closing = if sound { problem.closing() } else { None };
        let mut ways = match &closing {
            Some(_) => problem.ways(plain, report, trace),
            None => Vec::new(),
        };
        let closer = self.closer(request, report, &mut ways);
        let steps =
            Steps { done: 1 + ways.len(), all: 1 + ways.len() + request.experiment.extra_draws.unwrap_or(OTHER_DRAWS) };
        told(&format!("quantization 1/{}", steps.all))?;
        let searched = match &closing {
            Some(closing) => closer.search_ways(problem, &ways, closing, admission, steps.all, told)?,
            None => Vec::new(),
        };
        let mut kept = admission.keep_ways(&ways, searched, report, trace);
        kept.sort_by(fewest_first);
        Ok((kept, steps))
    }

    /// The quantizer that closes the ways: within a bound of work, each way
    /// has an even share of what the plain search left; with none left, the
    /// plain lengths are kept and no way is tried.
    fn closer(&self, request: &Request, report: &mut Report, ways: &mut Vec<Way>) -> Self {
        let Some(work) = request.closing_work else { return self.clone() };
        let share = work.saturating_sub(report.scans) / ways.len().max(1) as u64;
        if share == 0 && !ways.is_empty() {
            report.bounded = true;
            ways.clear();
        }
        Self { search_work: self.search_work.min(share), ..self.clone() }
    }

    /// Each way searched on a core of its own, then, if its lengths could be
    /// kept, closed by cuts a few rounds; the ones kept are the same as if
    /// they had been searched in turn. Searched a few at a time, as many as
    /// there are threads, so that how far it is can be told between them.
    fn search_ways(
        &self,
        problem: &Problem,
        ways: &[Way],
        closing: &tubes::Closing,
        admission: &Admission,
        steps: usize,
        told: &mut dyn FnMut(&str) -> Result<()>,
    ) -> Result<Vec<Searched>> {
        let at_once = rayon::current_num_threads().max(1);
        let mut searched = Vec::with_capacity(ways.len());
        for (batch, some) in ways.chunks(at_once).enumerate() {
            if batch > 0 {
                told(&format!("quantization {}/{steps}", 1 + batch * at_once))?;
            }
            searched.extend(
                some.par_iter().map(|way| self.search_way(problem, way, closing, admission)).collect::<Vec<_>>(),
            );
        }
        Ok(searched)
    }

    fn search_way(&self, problem: &Problem, way: &Way, closing: &tubes::Closing, admission: &Admission) -> Searched {
        let experiment = &problem.request.experiment;
        let mut own = Report::default();
        let first = self.closed_search(problem, &mut own, &way.found, &way.held, false, None, closing, Some(way.index));
        // Only lengths that could be kept are refined by cuts; lengths given
        // by an experiment are taken as they are.
        let cut = if admission.within_budget(&first)
            && experiment.cut_rounds
            && experiment.way_lengths(problem.tmesh, way.index).is_none()
        {
            self.cut_rounds(problem, &mut own, &way.found, &way.held, &first, closing)
        } else {
            Vec::new()
        };
        let in_first = in_corridor(&way.held, &first.whole);
        let candidates = std::iter::once((first, way.held.len(), in_first))
            .chain(cut)
            .map(|(lengths, held, in_corridor)| Candidate {
                spirals: spirals(problem.tmesh, &lengths.whole),
                lengths,
                held,
                in_corridor,
            })
            .collect();
        Searched { candidates, moves: own.moves, scans: own.scans, bounded: own.bounded }
    }

    /// How many other draws the work of the piece leaves room for: each
    /// costs about what the engine's own lengths did, the same on any
    /// machine. Fewer than asked, where they would have been posed, bounds
    /// the run.
    fn draws_room(&self, request: &Request, report: &mut Report, posed: bool) -> usize {
        let asked = request.experiment.extra_draws.unwrap_or(OTHER_DRAWS);
        let total = request.closing_work.map_or(self.total_work, |work| work.min(self.total_work));
        let room = total.saturating_sub(report.scans) / report.scans.max(1);
        let draws = asked.min(usize::try_from(room).unwrap_or(usize::MAX));
        report.bounded |= draws < asked && posed;
        draws
    }

    /// Other draws of the per-arc preference, each closed as the engine
    /// closes its own, posed where the slow rounds would be (lengths that
    /// still spiral) and kept on the same terms: choosing among more lengths
    /// is most of what lowers the spirals (DT-089). Drawn side by side,
    /// looked at in the order of their seeds; the first is told after the
    /// `steps` done.
    #[allow(clippy::too_many_arguments)]
    fn other_draws(
        &self,
        problem: &Problem,
        plain: &Lengths,
        admission: &Admission,
        fewest: f64,
        draws: usize,
        kept: &mut Vec<Kept>,
        steps: Steps,
        told: &mut dyn FnMut(&str) -> Result<()>,
    ) -> Result<()> {
        let clock = crate::clock::Instant::now();
        let at_once = rayon::current_num_threads().max(1);
        let seeds: Vec<u64> = (1..=draws as u64).collect();
        let mut drawn = Vec::with_capacity(draws);
        for some in seeds.chunks(at_once) {
            told(&format!("quantization {}/{}", steps.done + some[0] as usize, steps.all))?;
            drawn.extend(some.par_iter().map(|&draw| self.draw(problem, plain, draw)).collect::<Vec<_>>());
        }
        // No further from the real lengths than the engine's choice: on the
        // ogre at 600 quads a draw spiralling less was 16 % further from the
        // shape on average.
        let engine_deviation = kept
            .first()
            .map_or(admission.most_deviation, |first| deviation(&first.lengths, &problem.real))
            .min(admission.most_deviation);
        let mut added = 0;
        for (tried, held) in drawn.into_iter().flatten() {
            if deviation(&tried, &problem.real) > engine_deviation {
                continue;
            }
            let spirals = spirals(problem.tmesh, &tried.whole);
            if admission.admits(&tried, spirals, kept) && problem.balanced_and_intact(&tried.whole) {
                added += 1;
                kept.push(Kept { spirals: Some(spirals), held, ..Kept::new(tried) });
            }
        }
        let first_before = kept.first().map(|first| first.lengths.whole.clone());
        kept.sort_by(fewest_first);
        slow_log(&format!(
            "draws {}: {added} kept, first {} at {:.5} (engine {fewest:.5}), {:.1} s",
            experiment::call_name(problem.tmesh),
            if kept.first().map(|first| &first.lengths.whole) == first_before.as_ref() { "engine" } else { "draw" },
            admission.fewest(kept),
            clock.elapsed().as_secs_f64()
        ));
        Ok(())
    }

    /// One other draw, closed: only the lengths its closing kept, with the
    /// turns they hold; its plain ones are no other candidate.
    fn draw(&self, problem: &Problem, plain: &Lengths, draw: u64) -> Option<(Lengths, usize)> {
        let request = problem.request;
        let experiment = &request.experiment;
        let other = Request {
            slow: None,
            experiment: Experiment {
                jitter_seed: experiment.jitter_seed.wrapping_add(draw),
                extra_draws: Some(0),
                export: None,
                ..experiment.clone()
            },
            ..request.clone()
        };
        let drawn = self.quantize(problem.tmesh, &other).ok()?;
        (drawn.report.turns_held > 0).then(|| {
            let lengths = Lengths {
                whole: drawn.lengths.iter().map(|&length| length as i64).collect(),
                scale: drawn.report.scale,
                quads: drawn.report.quads,
                lower_bounds: plain.lower_bounds.clone(),
            };
            (lengths, drawn.report.turns_held)
        })
    }
}

/// A way of closing turns: its place in [`super::CLOSE_WAYS`] and its terms, the
/// turns it found and those it holds.
pub(super) struct Way {
    pub(super) index: usize,
    pub(super) offsets: &'static [f64],
    pub(super) lean: f64,
    pub(super) longest: f64,
    pub(super) found: Vec<tubes::Turn>,
    pub(super) held: Vec<tubes::Turn>,
}

/// Lengths a way's closing gave, by its first search or by a round of cuts,
/// with their spirals, the turns they hold and those left in their corridor.
pub(super) struct Candidate {
    pub(super) spirals: f64,
    pub(super) lengths: Lengths,
    pub(super) held: usize,
    pub(super) in_corridor: usize,
}

/// What the search of one way gave, and the work it took.
pub(super) struct Searched {
    pub(super) candidates: Vec<Candidate>,
    pub(super) moves: usize,
    pub(super) scans: u64,
    pub(super) bounded: bool,
}

/// Other draws of the per-arc preference closed where the engine's own
/// lengths still spiral, each one as long as the engine's closing: 12 lower
/// the spiral share of the batch from 5.85 % to 4.31 % and the male body's
/// from 1.65 % to 1.46 %, for four times the mean time (DT-089).
const OTHER_DRAWS: usize = 12;

/// Lengths kept besides those with the fewest spirals, to mesh instead if
/// those fold over (before the plain lengths, always kept last).
const MORE_CANDIDATES: usize = 2;

/// How far the quantization of a piece is told: the steps done, of all.
#[derive(Clone, Copy)]
struct Steps {
    done: usize,
    all: usize,
}
