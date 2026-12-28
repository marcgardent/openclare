//! Ways of closing the turns round the parts, each searched, and other
//! draws of the per-arc preference: the lengths to choose from.

use std::sync::{Mutex, mpsc};
// The system's clock, not `crate::clock`: only a run watched reads it, and
// no host watches on wasm, which has none.
use std::time::{Duration, Instant};

use rayon::prelude::*;

use crate::threads::pooled;

use super::closing::in_corridor;
use super::glimpse::Glimpse;
use super::kept::{Admission, deviation, fewest_first};
use super::{
    Experiment, Kept, Lengths, Problem, Progress, Quantizer, Report, Request, Result, Trace, WalkCancelling,
    experiment, slow_log, spirals, tubes,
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
        progress: &mut dyn Progress,
    ) -> Result<Vec<Kept>> {
        let request = problem.request;
        let admission = Admission::new(problem, &plain, trace);
        // Lengths that leave the structure broken are not mended by closing
        // loops, and each way would cost as long a search again.
        let sound = admission.plain_spirals.is_finite() && problem.intact(&plain.whole);
        let mut best = Best { plain: &plain, plain_spirals: admission.plain_spirals, told: None };
        let (mut kept, steps) =
            self.closed_ways(problem, &plain, &admission, sound, report, trace, &mut best, progress)?;
        let fewest = admission.fewest(&kept);
        let spiralling = sound && fewest > 0.0;
        if !request.hurry.is_set() {
            problem.pose_slow_rounds(&plain, &admission, fewest, sound, &mut kept, trace);
        }
        let draws = self.draws_room(request, report, spiralling);
        if draws > 0 && spiralling && !request.hurry.is_set() {
            let drawing = Drawing { plain: &plain, admission: &admission, fewest, draws, steps };
            self.other_draws(problem, &drawing, &mut kept, report, &mut best, progress)?;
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
        best: &mut Best,
        progress: &mut dyn Progress,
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
        progress.step(&format!("quantization 1/{}", steps.all))?;
        let mut kept = Vec::new();
        if let Some(closing) = &closing {
            let found = Found { ways: &ways, closing, admission, steps: steps.all };
            closer.search_ways(problem, &found, &mut kept, report, trace, best, progress)?;
        }
        kept.sort_by(fewest_first);
        Ok((kept, steps))
    }

    /// The quantizer that closes the ways: within a bound of work, each way
    /// has an even share of what the plain search left; with none left, the
    /// plain lengths are kept and no way is tried.
    fn closer(&self, request: &Request, report: &mut Report, ways: &mut Vec<Way>) -> Self {
        let hurried = Self { hurry: request.hurry.clone(), ..self.clone() };
        let Some(work) = request.closing_work else { return hurried };
        let share = work.saturating_sub(report.scans) / ways.len().max(1) as u64;
        if share == 0 && !ways.is_empty() {
            report.bounded = true;
            ways.clear();
        }
        Self { search_work: self.search_work.min(share), ..hurried }
    }

    /// Each way searched on a core of its own, then, if its lengths could be
    /// kept, closed by cuts a few rounds; the ones kept are added to `kept`,
    /// the same as if they had been searched in turn. Searched a few at a
    /// time, as many as there are threads, so that how far it is, and the
    /// best lengths so far, can be told between them. Hurried, the ways
    /// under way find nothing and no more are searched.
    #[allow(clippy::too_many_arguments)]
    fn search_ways(
        &self,
        problem: &Problem,
        found: &Found,
        kept: &mut Vec<Kept>,
        report: &mut Report,
        trace: &Trace,
        best: &mut Best,
        progress: &mut dyn Progress,
    ) -> Result<()> {
        let at_once = crate::threads::width();
        progress.count(super::SEARCHES_AT_ONCE, at_once);
        for (batch, some) in found.ways.chunks(at_once).enumerate() {
            if batch > 0 {
                progress.step(&format!("quantization {}/{}", 1 + batch * at_once, found.steps))?;
            }
            if self.hurry.is_set() {
                break;
            }
            let searched: Vec<Searched> = self.searched(problem, some, report, progress, |quantizer, way| {
                quantizer.search_way(problem, way, found.closing, found.admission)
            });
            found.admission.keep_ways(some, searched, kept, report, trace);
            progress.count(super::SEARCHES, 1 + batch * at_once + some.len());
            best.tell(problem, kept, report, progress);
        }
        Ok(())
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
    fn other_draws(
        &self,
        problem: &Problem,
        drawing: &Drawing,
        kept: &mut Vec<Kept>,
        report: &Report,
        best: &mut Best,
        progress: &mut dyn Progress,
    ) -> Result<()> {
        let Drawing { plain, admission, fewest, draws, steps } = *drawing;
        let clock = crate::clock::Instant::now();
        let at_once = crate::threads::width();
        let seeds: Vec<u64> = (1..=draws as u64).collect();
        // No further from the real lengths than the engine's choice: on the
        // ogre at 600 quads a draw spiralling less was 16 % further from the
        // shape on average.
        let engine_deviation = kept
            .first()
            .map_or(admission.most_deviation, |first| deviation(&first.lengths, &problem.real))
            .min(admission.most_deviation);
        // Each search for a walk goes on from the one before, for a fraction
        // of the work. Hurried, a draw under way finds nothing, its plain
        // lengths included.
        let drawer = Self { afresh: false, hurry: problem.request.hurry.clone(), ..self.clone() };
        let mut added = 0;
        progress.count(super::SEARCHES_AT_ONCE, at_once);
        for some in seeds.chunks(at_once) {
            progress.step(&format!("quantization {}/{}", steps.done + some[0] as usize, steps.all))?;
            if drawer.hurry.is_set() {
                break;
            }
            let drawn: Vec<_> = drawer
                .searched(problem, some, report, progress, |quantizer, &draw| quantizer.draw(problem, plain, draw));
            // Taken in the order of their seeds, as if drawn one after the
            // other.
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
            progress.count(super::SEARCHES, steps.done + some[some.len() - 1] as usize);
            best.tell(problem, kept, report, progress);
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
            // Its own first lengths, not those of the run.
            first: None,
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

    /// `search` of each of `some`, side by side, as a parallel map gives
    /// them. While they go, if `progress` watches, the lengths the first of
    /// them still under way stands at are shown to it every
    /// [`GLIMPSE_EVERY`]; the searches find the same either way. Called from
    /// a thread of the pool, where waiting would keep a core from the
    /// searches, they are only searched.
    fn searched<T: Sync, R: Send>(
        &self,
        problem: &Problem,
        some: &[T],
        report: &Report,
        progress: &mut dyn Progress,
        search: impl Fn(&Self, &T) -> R + Sync,
    ) -> Vec<R> {
        if !progress.watches() || rayon::current_thread_index().is_some() {
            return pooled(|| some.par_iter().map(|item| search(self, item)).collect());
        }
        let glimpses: Vec<Glimpse> = some.iter().map(|_| Glimpse::new()).collect();
        let results: Vec<Mutex<Option<R>>> = some.iter().map(|_| Mutex::new(None)).collect();
        let (ended, endings) = mpsc::channel::<usize>();
        let one = |index: usize, ended: mpsc::Sender<usize>| {
            let (result, item, search) = (&results[index], &some[index], &search);
            let watched = Self { glimpse: glimpses[index].clone(), ..self.clone() };
            move |_: &rayon::Scope<'_>| {
                // Said when the search ends, panicking or not: the panic is
                // then the scope's.
                let _end = Ending(ended, index);
                let found = search(&watched, item);
                *result.lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(found);
            }
        };
        let jobs: Vec<_> = (0..some.len()).map(|index| one(index, ended.clone())).collect();
        let mut watch = || {
            let mut under_way = vec![true; some.len()];
            let mut left = some.len();
            let mut asked: Option<usize> = None;
            while left > 0 {
                if let Some(lengths) = asked.and_then(|index| glimpses[index].take()) {
                    progress.trying(&problem.glimpsed(lengths, report));
                }
                asked = under_way.iter().position(|&going| going);
                if let Some(index) = asked {
                    glimpses[index].ask();
                }
                // Woken by a search that ends, or at the next look.
                let wake = Instant::now() + GLIMPSE_EVERY;
                while let Some(wait) = wake.checked_duration_since(Instant::now()) {
                    match endings.recv_timeout(wait) {
                        Ok(index) => {
                            under_way[index] = false;
                            left -= 1;
                            if left == 0 || asked == Some(index) {
                                break;
                            }
                        }
                        Err(_) => break,
                    }
                }
            }
        };
        // Watched from this thread: the searches run on the threads of the
        // pool.
        match crate::threads::pool() {
            Some(pool) => pool.in_place_scope(|scope| {
                jobs.into_iter().for_each(|job| scope.spawn(job));
                watch();
            }),
            None => rayon::in_place_scope(|scope| {
                jobs.into_iter().for_each(|job| scope.spawn(job));
                watch();
            }),
        }
        results
            .into_iter()
            .map(|result| {
                result
                    .into_inner()
                    .unwrap_or_else(|poisoned| poisoned.into_inner())
                    .expect("each search ends in its scope")
            })
            .collect()
    }
}

/// How often the search under way is looked at, when the run is watched.
const GLIMPSE_EVERY: Duration = Duration::from_millis(250);

/// Tells the one who watches that the search of that index ended.
struct Ending(mpsc::Sender<usize>, usize);

impl Drop for Ending {
    fn drop(&mut self) {
        let _ = self.0.send(self.1);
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

/// The ways of closing to search, what to search them on and keep them by,
/// and how many steps the quantization has.
struct Found<'a> {
    ways: &'a [Way],
    closing: &'a tubes::Closing,
    admission: &'a Admission<'a>,
    steps: usize,
}

/// The other draws to make, and what to keep them by.
#[derive(Clone, Copy)]
struct Drawing<'a> {
    plain: &'a Lengths,
    admission: &'a Admission<'a>,
    fewest: f64,
    draws: usize,
    steps: Steps,
}

/// The lengths the quantization would keep first were it hurried now, as
/// last told: the plain ones until lengths that close loops are kept.
pub(super) struct Best<'a> {
    plain: &'a Lengths,
    plain_spirals: f64,
    told: Option<Vec<i64>>,
}

impl Best<'_> {
    /// Tells `progress` of the first of `kept` (as they will be sorted, the
    /// fewest spirals first), if it is not what it was told last. The plain
    /// lengths were told before any way was searched.
    fn tell(&mut self, problem: &Problem, kept: &[Kept], report: &Report, progress: &mut dyn Progress) {
        let Some(first) = kept.iter().min_by(|a, b| fewest_first(a, b)) else { return };
        let unchanged = match &self.told {
            Some(told) => *told == first.lengths.whole,
            None => first.lengths.whole == self.plain.whole,
        };
        if unchanged {
            return;
        }
        self.told = Some(first.lengths.whole.clone());
        let plain = Kept { spirals: Some(self.plain_spirals), ..Kept::new(self.plain.clone()) };
        progress.better(&problem.finished(vec![first.clone(), plain], report));
    }
}
