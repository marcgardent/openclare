//! Work begun ahead: what a run may need next, done on the cores it leaves
//! free, and taken where it comes to it.
//!
//! The run is the same as if nothing was done ahead. It goes through the same
//! steps in the same order, and where it comes to one begun ahead, takes what
//! that made instead of doing it; what the step told of its stages is told
//! then, and a stop said to one of them ends the run there. What the run does
//! not come to is dropped, and told to nobody.

use std::collections::BTreeSet;
use std::panic::{AssertUnwindSafe, catch_unwind, resume_unwind};
use std::sync::{Arc, Condvar, Mutex, MutexGuard, PoisonError, mpsc};
use std::thread::Scope;

use crate::error::{Error, Result};
use crate::recorder::Recorder;
use crate::stop::Stop;

use super::relay::{Listening, Relay, Told};

/// The threads at work on the pieces of all runs, and the work begun ahead
/// that waits for a core, by its turn.
struct Cores {
    busy: usize,
    waiting: BTreeSet<u64>,
    turns: u64,
}

static CORES: Mutex<Cores> = Mutex::new(Cores { busy: 0, waiting: BTreeSet::new(), turns: 0 });
/// Told when a core is freed, or work begun ahead is wanted now or dropped.
static CHANGED: Condvar = Condvar::new();

fn cores() -> MutexGuard<'static, Cores> {
    CORES.lock().unwrap_or_else(PoisonError::into_inner)
}

/// A core taken by a run for one of its pieces, while it is held.
pub(super) struct Busy;

impl Busy {
    pub(super) fn new() -> Self {
        cores().busy += 1;
        Self
    }
}

impl Drop for Busy {
    fn drop(&mut self) {
        cores().busy -= 1;
        CHANGED.notify_all();
    }
}

/// Where work begun ahead stands with the cores; changed with [`CORES`] held.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Turn {
    Waiting,
    /// It has a core of its own.
    Working,
    /// The run waits for it: it works on the core the run leaves.
    Wanted,
    Dropped,
}

struct Place(Mutex<Turn>);

impl Place {
    fn turn(&self) -> MutexGuard<'_, Turn> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Waits for one of `most` cores, after the work begun before, or for the
    /// run to want this now. False once it is dropped.
    fn enter(&self, turn: u64, most: usize) -> bool {
        let mut cores = cores();
        let entered = loop {
            match *self.turn() {
                Turn::Dropped => break false,
                Turn::Wanted | Turn::Working => break true,
                Turn::Waiting => {}
            }
            if cores.busy < most && cores.waiting.first() == Some(&turn) {
                cores.busy += 1;
                *self.turn() = Turn::Working;
                break true;
            }
            cores = CHANGED.wait(cores).unwrap_or_else(PoisonError::into_inner);
        };
        cores.waiting.remove(&turn);
        CHANGED.notify_all();
        entered
    }

    /// Wanted now, dropped, or done: a core of its own is given back.
    fn becomes(&self, next: Turn) {
        let mut cores = cores();
        let was = std::mem::replace(&mut *self.turn(), next);
        if was == Turn::Working {
            cores.busy -= 1;
        }
        CHANGED.notify_all();
    }
}

/// One piece of work begun ahead: what it tells, then what it made. Dropped,
/// it is told to stop.
struct Begun<T> {
    told: mpsc::Receiver<Told>,
    made: mpsc::Receiver<std::thread::Result<T>>,
    place: Arc<Place>,
    stop: Stop,
}

impl<T> Drop for Begun<T> {
    fn drop(&mut self) {
        self.stop.set();
        self.place.becomes(Turn::Dropped);
    }
}

/// The work begun ahead for one piece, by what it is.
pub(super) struct Ahead<K, T> {
    /// Each begun once: `None` once taken or forgotten.
    begun: Mutex<Vec<(K, Option<Begun<T>>)>>,
    /// Nothing is begun, on one thread, or any more.
    over: Stop,
    /// How many cores may be at work, those of the run and of all others
    /// included, for one more to be taken.
    most: usize,
}

impl<K: PartialEq + Copy, T: Send> Ahead<K, T> {
    /// Work is only begun ahead if it is `worth` it, and `threads` leave a
    /// core for it. Not from a thread of the pool: waiting there for work that
    /// needs the pool could wait for ever.
    ///
    /// Half of the threads at most are at work: two threads of one core share
    /// its memory, and the run itself, which has them all at work in its long
    /// stages, is slowed down by more. On four cores of two threads, three to
    /// five at work took about the same time, six up to a quarter longer.
    pub(super) fn new(worth: bool, threads: usize) -> Self {
        let over = Stop::new();
        if !worth || threads <= 1 || rayon::current_thread_index().is_some() {
            over.set();
        }
        Self { begun: Mutex::new(Vec::new()), over, most: threads.div_ceil(2).max(2) }
    }

    /// The most threads at work on what is begun, beside that of the run.
    pub(super) fn beside(&self) -> usize {
        if self.is_open() { self.most - 1 } else { 0 }
    }

    /// Whether anything can be begun.
    pub(super) fn is_open(&self) -> bool {
        !self.over.is_set()
    }

    fn begun(&self) -> MutexGuard<'_, Vec<(K, Option<Begun<T>>)>> {
        self.begun.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Begins `work`, known as `key`, on a thread of `scope`, as soon as a
    /// core is free, unless it was before. It is given the stop it is to look
    /// at and what it tells its stages to, for whoever is `listening`.
    pub(super) fn begin<'scope>(
        &self,
        scope: &'scope Scope<'scope, '_>,
        key: K,
        listening: Listening,
        work: impl FnOnce(&Stop, &mut dyn Recorder) -> T + Send + 'scope,
    ) where
        T: 'scope,
    {
        let mut begun = self.begun();
        if self.over.is_set() || begun.iter().any(|(known, _)| *known == key) {
            return;
        }
        let ((teller, told), (maker, made)) = (mpsc::channel(), mpsc::channel());
        let (stop, place) = (Stop::new(), Arc::new(Place(Mutex::new(Turn::Waiting))));
        let turn = {
            let mut cores = cores();
            cores.turns += 1;
            let turn = cores.turns;
            cores.waiting.insert(turn);
            turn
        };
        begun.push((key, Some(Begun { told, made, place: Arc::clone(&place), stop: stop.clone() })));
        let most = self.most;
        scope.spawn(move || {
            if !place.enter(turn, most) {
                return;
            }
            let mut relay = Relay { told: teller, stop: stop.clone(), to: listening };
            // A panic is the run's only if it comes to this work.
            let done = catch_unwind(AssertUnwindSafe(|| work(&stop, &mut relay)));
            place.becomes(Turn::Dropped);
            drop(relay);
            let _ = maker.send(done);
        });
    }

    /// What the work `key` made, waited for if it is not done, its stages
    /// told to `recorder`; `None` if it was not begun. The error of a
    /// recorder that says to stop stops the work.
    pub(super) fn take(&self, key: K, recorder: &mut dyn Recorder) -> Option<Result<T>> {
        let begun = self.begun().iter_mut().find(|(known, _)| *known == key)?.1.take()?;
        begun.place.becomes(Turn::Wanted);
        for told in &begun.told {
            if let Err(error) = told.pass_on(recorder, false) {
                return Some(Err(error));
            }
        }
        Some(match begun.made.recv() {
            Ok(Ok(made)) => Ok(made),
            Ok(Err(panic)) => resume_unwind(panic),
            Err(_) => Err(Error::Cancelled),
        })
    }

    /// The work of which `which` is true is no longer wanted.
    pub(super) fn forget(&self, which: impl Fn(&K) -> bool) {
        self.begun().iter_mut().filter(|(key, _)| which(key)).for_each(|(_, begun)| *begun = None);
    }

    /// Nothing is wanted any more once what this gives is dropped: to be
    /// held in the scope the work is begun in, which waits for its threads.
    pub(super) fn until_dropped(&self) -> Until<'_, K, T> {
        Until(self)
    }
}

pub(super) struct Until<'a, K: PartialEq + Copy, T: Send>(&'a Ahead<K, T>);

impl<K: PartialEq + Copy, T: Send> Drop for Until<'_, K, T> {
    fn drop(&mut self) {
        // With the list held, as work under way may begin some more.
        let mut begun = self.0.begun();
        self.0.over.set();
        begun.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::recorder::{Shape, Silent};

    /// More cores than the other tests of this process take.
    const MANY: usize = 1000;

    /// Keeps the stages told, and says to stop at one of them.
    #[derive(Default)]
    struct Told {
        stages: Vec<String>,
        stop_at: Option<&'static str>,
    }

    impl Recorder for Told {
        fn is_listening(&self) -> bool {
            false
        }

        fn record(&mut self, _: &str, _: Shape<'_>) {}

        fn begin(&mut self, stage: &str) -> Result<()> {
            self.stages.push(stage.to_string());
            if self.stop_at == Some(stage) { Err(Error::Cancelled) } else { Ok(()) }
        }
    }

    /// Goes on for as long as it is not told to stop.
    fn endless(stop: &Stop) -> Result<()> {
        loop {
            stop.check()?;
            std::thread::yield_now();
        }
    }

    #[test]
    fn what_is_taken_tells_its_stages_then_and_what_is_not_tells_nothing() {
        let ahead = Ahead::new(true, MANY);
        let mut told = Told::default();
        std::thread::scope(|scope| {
            let _until = ahead.until_dropped();
            for key in 0..3 {
                ahead.begin(scope, key, Listening::of(&Silent), move |_, recorder| {
                    recorder.begin(&format!("first of {key}"))?;
                    recorder.begin(&format!("last of {key}"))?;
                    Ok::<_, Error>(10 * key)
                });
            }
            assert!(ahead.take(7, &mut told).is_none(), "never begun");
            assert_eq!(ahead.take(2, &mut told).unwrap().unwrap().unwrap(), 20);
            assert_eq!(ahead.take(0, &mut told).unwrap().unwrap().unwrap(), 0);
            assert!(ahead.take(0, &mut told).is_none(), "taken before");
        });
        assert_eq!(told.stages, ["first of 2", "last of 2", "first of 0", "last of 0"]);
    }

    #[test]
    fn a_stop_said_to_a_stage_stops_the_work_and_what_was_begun_beside_it() {
        let ahead = Ahead::new(true, MANY);
        let mut told = Told { stop_at: Some("long"), ..Default::default() };
        // The scope ends only once both have.
        let ended = std::thread::scope(|scope| {
            let _until = ahead.until_dropped();
            for key in ["taken", "beside"] {
                ahead.begin(scope, key, Listening::of(&Silent), |stop, recorder| {
                    recorder.begin("short")?;
                    recorder.begin("long")?;
                    endless(stop)
                });
            }
            ahead.take("taken", &mut told).unwrap()
        });
        assert!(matches!(ended, Err(Error::Cancelled)));
        assert_eq!(told.stages, ["short", "long"]);
    }

    #[test]
    fn work_no_longer_wanted_begins_no_other_stage() {
        let ahead = Ahead::new(true, MANY);
        let (tell, after) = mpsc::channel();
        std::thread::scope(|scope| {
            let _until = ahead.until_dropped();
            let (begun, is_begun) = mpsc::channel();
            ahead.begin(scope, 1, Listening::of(&Silent), move |stop, recorder| {
                begun.send(()).unwrap();
                let _ = endless(stop);
                tell.send(recorder.begin("next").is_err()).unwrap();
            });
            is_begun.recv().unwrap();
            ahead.forget(|&key| key == 1);
            assert!(after.recv().unwrap());
            // Nor can it be begun again.
            ahead.begin(scope, 1, Listening::of(&Silent), |_, _| ());
            assert!(ahead.take(1, &mut Silent).is_none());
        });
    }

    #[test]
    fn a_panic_is_that_of_the_run_that_comes_to_it() {
        let run = |key: u32| {
            let ahead = Ahead::new(true, MANY);
            catch_unwind(AssertUnwindSafe(|| {
                std::thread::scope(|scope| {
                    let _until = ahead.until_dropped();
                    ahead.begin(scope, 1, Listening::of(&Silent), |_, _| panic!("on purpose"));
                    ahead.begin(scope, 2, Listening::of(&Silent), |_, _| ());
                    ahead.take(key, &mut Silent).unwrap().unwrap()
                })
            }))
        };
        assert!(run(1).is_err());
        assert!(run(2).is_ok());
    }

    #[test]
    fn nothing_is_begun_on_one_thread_or_from_the_pool() {
        assert!(Ahead::<u32, ()>::new(true, 2).is_open());
        assert!(!Ahead::<u32, ()>::new(true, 1).is_open());
        assert!(!Ahead::<u32, ()>::new(false, 8).is_open());
        let pool = rayon::ThreadPoolBuilder::new().num_threads(1).build().unwrap();
        assert!(!pool.install(|| Ahead::<u32, ()>::new(true, 8).is_open()));
    }
}
