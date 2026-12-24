//! The queue and its runner (SPEC.md, section 8).
//!
//! The window and the runner share the queue behind a mutex. The runner is a
//! thread of its own, so a queue goes on while the window is not drawn. It
//! fetches the mirror before a queue and on request, resolves the reference
//! of each item and checks that commit out, then runs one job at a time: its
//! prepare, then its command, each `bash -c` in a process group of its own,
//! stdout and stderr in the run's log; then it writes the record.
//! `state.json` says, at every step, what is under way, so that a run left
//! behind by an app that died can be recorded.

use std::collections::{BTreeMap, BTreeSet};
use std::fs::File;
use std::io::Write;
use std::os::unix::process::{CommandExt, ExitStatusExt};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitStatus, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime};

use chrono::{DateTime, FixedOffset, Local};
use nix::sys::resource::{Resource, setrlimit};
use nix::sys::signal::{Signal, killpg};
use nix::unistd::Pid;
use serde::{Deserialize, Serialize};

use crate::catalogue::{Catalogue, Job, local_path, render};
use crate::files;
use crate::home::{GitState, Places};
use crate::machine;
use crate::mirror::{Mirror, Target};
use crate::model::{Calm, FORMAT, FileRef, Git, Machine, PaperRef, Prepare, Run, Source, Status, Threads};
use crate::monitor::{self, Calmness, Point, Verdict, Watch};
use crate::settings::{CalmSettings, Policy, Push};

/// How often the runner looks at its child.
const TICK: Duration = Duration::from_millis(200);

/// What a run records of its calm until the monitor exists (milestone M3).
pub const NOT_MEASURED: &str = "not measured: lab ran without its monitor";

/// The file at the root of a checkout of the mirror that lists the prepares
/// done in it (SPEC.md, §7.3): one per line, "<when>\t<job>\t<command>".
pub const PREPARED: &str = ".lab-prepared";

/// A moment, comparable across processes: milliseconds of the system's clock.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Moment(pub u64);

impl Moment {
    pub fn now() -> Moment {
        Moment(SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_or(0, |since| since.as_millis() as u64))
    }

    pub fn elapsed(&self) -> Duration {
        Duration::from_millis(Moment::now().0.saturating_sub(self.0))
    }
}

/// One `lab run`, or one press of Run in the window (SPEC.md, §8.6): its
/// items share its settings, and its failure policy touches them alone.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Submission {
    pub id: u64,
    /// "cli" or "window".
    pub origin: String,
    pub queue: QueueSettings,
    /// Waiting for Marc: why. Its items do not start.
    pub paused: Option<String>,
}

#[derive(Clone, Debug)]
pub struct Item {
    pub key: u64,
    /// 0: not submitted yet.
    pub submission: u64,
    /// Moves with every edit: an edit made on another revision is refused.
    pub revision: u64,
    pub job: Job,
    /// The values chosen for the job's parameters.
    pub parameters: BTreeMap<String, String>,
    /// Where it runs, as typed: a reference, or a folder (`Target::parse`).
    pub target: String,
    pub state: ItemState,
    /// Started although the machine was not calm: its time cannot be reported.
    pub forced: bool,
    /// A batch (SPEC.md, §6b, R3): `job` is its template, run by `batch::run`.
    pub batch: Option<BatchChoice>,
}

/// A batch in the queue: the cells chosen, the timeout and whether to run
/// again the jobs done (SPEC.md, §6b, R3), from the catalogue the window shows.
#[derive(Clone, Debug)]
pub struct BatchChoice {
    pub catalogue: Arc<Catalogue>,
    /// The cells kept, each its axes' values; empty: every cell.
    pub cells: Vec<BTreeMap<String, String>>,
    /// Axes restricted by hand, any reference for `ref` (`--axis`).
    pub only: Vec<(String, Vec<String>)>,
    pub timeout: Option<crate::catalogue::Timeout>,
    pub again: bool,
}

/// The grid of the batch under way, or of the last one, as the window shows it.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct LiveGrid {
    pub batch: String,
    pub launch: String,
    pub width: u32,
    pub cells: Vec<LiveCell>,
    pub ended: bool,
    /// What the launch does now: "making engine: 2 to make", "prepare on main", "the jobs".
    pub phase: String,
    /// The dependencies met, in order: their text and state.
    pub dependencies: Vec<(String, LiveState)>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct LiveCell {
    pub values: Vec<(String, String)>,
    pub estimate: Option<f64>,
    pub state: LiveState,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum LiveState {
    Waiting,
    Running(Moment),
    /// Its record written: the grid then shows the record.
    Ended {
        status: Status,
    },
    /// Done before: the grid shows that record.
    Skipped,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ItemState {
    Waiting,
    Running,
    Done { run: String, status: Status, seconds: Option<f64> },
    Cancelled,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Mode {
    Idle,
    Running,
    /// Waiting for Marc: why.
    Paused(String),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Phase {
    Prepare,
    Command,
}

/// What every run of a queue shares, fixed when Run is pressed.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct QueueSettings {
    pub id: String,
    pub comment: String,
    pub papers: Vec<PaperRef>,
    pub threads: u32,
    pub on_failure: Option<Policy>,
    pub grace_seconds: u32,
}

/// The run under way, as the window shows it.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Current {
    pub key: u64,
    pub submission: u64,
    pub job: String,
    pub phase: Phase,
    pub started: Moment,
    /// The log of what runs now: a batch's follows its jobs.
    pub log: PathBuf,
    /// The log of the whole: the run's, or the batch's launch.
    pub whole: PathBuf,
    pub stopping: bool,
}

/// A run of an app that died, whose processes still live.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Orphan {
    pub run: Run,
    pub group: i32,
    /// When its leader started (`start_time`): a group of the same number is another.
    pub start: Option<u64>,
    /// Marc's answer: wait for it, or kill it.
    pub decision: Option<OrphanDecision>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum OrphanDecision {
    Wait,
    Kill,
}

#[derive(Debug, Default)]
pub struct Shared {
    pub items: Vec<Item>,
    pub submissions: Vec<Submission>,
    /// The settings of the submission under way, or of the last one.
    pub queue: QueueSettings,
    pub current: Option<Current>,
    /// Stop asked, and what to do with the rest of the queue then.
    pub stop: Option<Policy>,
    /// What went wrong, for the window to show.
    pub messages: Vec<String>,
    pub orphans: Vec<Orphan>,
    /// The jobs of the batch under way, for `state.json`.
    pub batch_runs: Vec<SavedCurrent>,
    /// A clean is under way: nothing starts.
    pub cleaning: bool,
    /// Why the item at the head of the queue waits: its timing matters and
    /// the machine is not calm.
    pub waiting_for_calm: Option<String>,
    /// What the runner does with the mirror now: "fetching", "checking out e13fadb".
    pub activity: Option<String>,
    /// Counts the fetches and the checkouts added: the window reads the mirror again when it moves.
    pub mirror_changes: u64,
    /// What the last fetch said, and when.
    pub fetched: Option<(DateTime<Local>, String)>,
    /// What the last push said, and when.
    pub pushed: Option<(DateTime<Local>, String)>,
    /// The batch under way, or the last one (R3).
    pub grid: Option<LiveGrid>,
    /// What lab last did to the desktop's processors (SPEC.md, §7.5).
    pub desktop: Option<crate::desktop::Desktop>,
    next_key: u64,
    next_submission: u64,
}

impl Shared {
    pub fn add(&mut self, job: Job, target: String) -> u64 {
        self.next_key += 1;
        let parameters = job.parameters.clone();
        self.items.push(Item {
            key: self.next_key,
            submission: 0,
            revision: 0,
            job,
            parameters,
            target,
            state: ItemState::Waiting,
            forced: false,
            batch: None,
        });
        self.next_key
    }

    /// A batch at the end of the queue, some of its cells or all (R3).
    pub fn add_batch(&mut self, batch: &crate::catalogue::Batch, choice: BatchChoice) -> u64 {
        let key = self.add(batch.job.clone(), batch.job.checkout.initial());
        if let Some(item) = self.items.iter_mut().find(|item| item.key == key) {
            item.batch = Some(choice);
        }
        key
    }

    /// The items not submitted yet become one submission, run with these settings.
    pub fn submit(&mut self, origin: &str, mut queue: QueueSettings) -> u64 {
        // Two submissions of one second: their ids differ all the same.
        let base = queue.id.clone();
        let mut count = 1;
        while self.submissions.iter().any(|known| known.queue.id == queue.id) {
            count += 1;
            queue.id = format!("{base}-{count}");
        }
        self.next_submission += 1;
        let id = self.next_submission;
        for item in self.items.iter_mut().filter(|item| item.submission == 0 && item.state == ItemState::Waiting) {
            item.submission = id;
        }
        self.submissions.push(Submission { id, origin: origin.to_string(), queue, paused: None });
        id
    }

    /// The keys of the items added from now on are above `key`.
    pub fn number_from(&mut self, key: u64) {
        self.next_key = key;
    }

    #[cfg(test)]
    pub fn start(&mut self, queue: QueueSettings) {
        self.submit("test", queue);
    }

    pub fn submission(&self, id: u64) -> Option<&Submission> {
        self.submissions.iter().find(|submission| submission.id == id)
    }

    /// The item of `key`, waiting and submitted to a submission not paused.
    fn may_start(&self, item: &Item) -> bool {
        item.state == ItemState::Waiting
            && self.submission(item.submission).is_some_and(|submission| submission.paused.is_none())
    }

    pub fn mode(&self) -> Mode {
        if self.current.is_some()
            || self.items.iter().any(|item| item.state == ItemState::Running || self.may_start(item))
        {
            return Mode::Running;
        }
        self.items
            .iter()
            .filter(|item| item.state == ItemState::Waiting)
            .find_map(|item| self.submission(item.submission)?.paused.clone())
            .map_or(Mode::Idle, Mode::Paused)
    }

    pub fn pause(&mut self, id: u64, why: &str) {
        if let Some(submission) = self.submissions.iter_mut().find(|submission| submission.id == id) {
            submission.paused = Some(why.to_string());
        }
    }

    /// The items of a submission still waiting, cancelled.
    pub fn cancel_waiting(&mut self, id: u64) {
        for item in &mut self.items {
            if item.state == ItemState::Waiting && item.submission == id {
                item.state = ItemState::Cancelled;
            }
        }
    }

    pub fn running(&self) -> bool {
        self.current.is_some() || !self.orphans.is_empty()
    }
}

/// The file that says what is under way.
#[derive(Debug, Default, Serialize, Deserialize)]
pub struct State {
    /// As lab before amendment S wrote it: one queue for every item.
    #[serde(default)]
    pub queue: QueueSettings,
    #[serde(default)]
    pub submissions: Vec<Submission>,
    pub items: Vec<SavedItem>,
    pub current: Option<SavedCurrent>,
    /// The jobs of a batch under way, and what earlier services left running.
    #[serde(default)]
    pub others: Vec<SavedCurrent>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct SavedItem {
    #[serde(default)]
    pub submission: u64,
    pub job: String,
    pub parameters: BTreeMap<String, String>,
    /// The target as typed.
    pub checkout: String,
    /// A batch's choice (R3); absent for a job.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub batch: Option<SavedBatch>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct SavedBatch {
    pub cells: Vec<BTreeMap<String, String>>,
    #[serde(default)]
    pub only: Vec<(String, Vec<String>)>,
    pub timeout_seconds: Option<f64>,
    pub again: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SavedCurrent {
    /// The record as begun: what is known at the start.
    pub run: Run,
    pub group: i32,
    #[serde(default)]
    pub start: Option<u64>,
}

/// When a process started, in ticks since the boot (/proc/<pid>/stat, field 22).
pub fn start_time(pid: i32) -> Option<u64> {
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    stat.rsplit_once(')')?.1.split_whitespace().nth(19)?.parse().ok()
}

/// Whether the group of a saved run still lives: its leader, if there, is the
/// one that started then (a pid is not given again while its group lives).
fn saved_alive(group: i32, start: Option<u64>) -> bool {
    group_alive(group)
        && match (start, start_time(group)) {
            (Some(then), Some(now)) => then == now,
            _ => true,
        }
}

fn state_path(places: &Places) -> PathBuf {
    places.data.join("state.json")
}

/// The record of a run, written to runs.jsonl; to refused.jsonl if it still
/// names a local path once scrubbed, so that it is kept but never copied
/// into the repository.
pub fn write_record(places: &Places, run: &Run) -> Result<(), String> {
    let line = serde_json::to_string(run).map_err(|error| error.to_string())?;
    if let Some(path) = local_path(&line) {
        files::append_line(&places.data.join("refused.jsonl"), &line)?;
        return Err(format!(
            "the record of {} names a local path ({path}): kept in refused.jsonl, not in runs.jsonl",
            run.id
        ));
    }
    crate::store::append(&places.runs(), &line)
}

/// A run left behind by an app that ended during it (SPEC.md, section 8.5):
/// recorded `Interrupted` if its processes are gone, else handed to Marc;
/// the items that were waiting come back, the queue paused.
pub fn recover(places: &Places, catalogue: Option<&Catalogue>, shared: &mut Shared) {
    let Ok(text) = std::fs::read_to_string(state_path(places)) else { return };
    let state: State = match serde_json::from_str(&text) {
        Ok(state) => state,
        Err(error) => {
            shared.messages.push(format!("state.json: {error}"));
            return;
        }
    };
    let mut why = None;
    // A record written just before the end is not written again as interrupted.
    let written: BTreeSet<String> = crate::store::History::read(&places.runs())
        .map(|history| history.runs.into_iter().map(|run| run.id).collect())
        .unwrap_or_default();
    for current in state.current.into_iter().chain(state.others) {
        let name = current.run.job.clone();
        if written.contains(&current.run.id) {
            continue;
        }
        if saved_alive(current.group, current.start) {
            why = Some(format!("The last session ended during {name}, whose processes still run."));
            shared.orphans.push(Orphan {
                run: current.run,
                group: current.group,
                start: current.start,
                decision: None,
            });
        } else {
            let mut run = current.run;
            let log = run.log.as_ref().map(|log| places.data.join(&log.path));
            let ended =
                log.as_deref().and_then(|log| std::fs::metadata(log).and_then(|metadata| metadata.modified()).ok());
            run.ended = ended.map(|ended| DateTime::<Local>::from(ended).fixed_offset());
            run.status = Status::Interrupted;
            run.calm.reason = "the app ended during the run: its calm during it is not known".to_string();
            if let Err(error) = write_record(places, &run) {
                shared.messages.push(error);
            }
            why.get_or_insert(format!("The last session ended during {name}: recorded as interrupted."));
        }
    }
    let paused = why.unwrap_or_else(|| "The last session ended with jobs waiting.".to_string());
    shared.submissions = state.submissions;
    if shared.submissions.is_empty() && !state.items.is_empty() {
        // A state written before amendment S: its items are one submission.
        shared.submissions.push(Submission { id: 1, origin: "window".to_string(), queue: state.queue, paused: None });
    }
    for submission in &mut shared.submissions {
        submission.paused = Some(paused.clone());
    }
    shared.next_submission = shared.submissions.iter().map(|submission| submission.id).max().unwrap_or(0);
    for saved in state.items {
        let submission = saved.submission.max(1);
        // "." named the clone lab sat in, before M7: the clone it is started in now, if any.
        let target = match (saved.checkout.as_str(), &places.home) {
            (".", Some(home)) => home.to_string_lossy().into_owned(),
            (".", None) => {
                shared.messages.push(format!(
                    "state.json: {} was queued in a clone lab no longer knows: not queued again",
                    saved.job
                ));
                continue;
            }
            _ => saved.checkout,
        };
        if let Some(choice) = &saved.batch {
            match catalogue.and_then(|catalogue| catalogue.batch(&saved.job).map(|batch| (catalogue, batch))) {
                Some((catalogue, batch)) => {
                    let choice = BatchChoice {
                        catalogue: Arc::new(catalogue.clone()),
                        cells: choice.cells.clone(),
                        only: choice.only.clone(),
                        timeout: choice.timeout_seconds.map(|seconds| crate::catalogue::Timeout { seconds }),
                        again: choice.again,
                    };
                    let key = shared.add_batch(batch, choice);
                    if let Some(item) = shared.items.iter_mut().find(|item| item.key == key) {
                        item.target = target;
                        item.submission = submission;
                    }
                }
                None => shared
                    .messages
                    .push(format!("state.json: the batch {} is not in the catalogue: not queued again", saved.job)),
            }
            continue;
        }
        match catalogue.and_then(|catalogue| catalogue.job(&saved.job)).cloned() {
            Some(job) => {
                let key = shared.add(job, target);
                if let Some(item) = shared.items.iter_mut().find(|item| item.key == key) {
                    item.parameters = saved.parameters;
                    item.submission = submission;
                }
            }
            None => {
                shared.messages.push(format!("state.json: {} is not in the catalogue: not queued again", saved.job))
            }
        }
    }
    let kept: BTreeSet<u64> = shared.items.iter().map(|item| item.submission).collect();
    shared.submissions.retain(|submission| kept.contains(&submission.id));
    if shared.items.is_empty() && !shared.orphans.is_empty() {
        shared.messages.push(paused);
    }
    // state.json stays: the runner writes it again at its first step. If the
    // app dies before, the next one reads it again, and the record of an
    // interrupted run, written again under the same id, is read once.
}

/// The shared queue, a poisoned lock taken all the same.
fn locked(shared: &Arc<Mutex<Shared>>) -> std::sync::MutexGuard<'_, Shared> {
    shared.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

pub fn group_alive(group: i32) -> bool {
    group > 0 && killpg(Pid::from_raw(group), None).is_ok()
}

pub fn signal(group: i32, signal: Signal) {
    if group > 0 {
        let _ = killpg(Pid::from_raw(group), signal);
    }
}

/// Marc stops a recovered orphan: SIGTERM, then SIGKILL after the grace.
pub fn kill_group(group: i32, grace: Duration) {
    signal(group, Signal::SIGTERM);
    let asked = Instant::now();
    while group_alive(group) && asked.elapsed() < grace {
        std::thread::sleep(TICK);
    }
    signal(group, Signal::SIGKILL);
}

/// A job under way, held by the runner thread.
struct Running {
    key: u64,
    /// None until the first launch.
    child: Option<Child>,
    phase: Phase,
    phase_started: Instant,
    run: Run,
    /// The root of the checkout, and the working directory in it.
    root: PathBuf,
    directory: PathBuf,
    command: String,
    environment: BTreeMap<String, String>,
    memory_limit_gb: Option<u32>,
    log: File,
    heartbeat: Heartbeat,
    /// The processors it is pinned to; empty: any.
    cpus: Vec<usize>,
    outputs: Vec<String>,
    since: SystemTime,
    stop_sent: Option<Instant>,
    killed: bool,
    /// The prepare under way, to remember once done: its key, and the command as executed.
    prepare_key: Option<(String, String)>,
    during: During,
    /// The limit of the command, its prepare excluded (SPEC.md, §6b).
    timeout: Option<Duration>,
    timed_out: bool,
}

/// The monitor's samples taken while a run's command was measured.
#[derive(Default)]
pub struct During {
    /// When the measured command started: earlier samples do not count.
    since: Option<Instant>,
    last: Option<Instant>,
    /// The last sample from before the command, for a run too short to have its own.
    earlier: Option<Point>,
    foreign: Vec<f64>,
    /// Some sample did not measure the job processors.
    off_job_cpus: bool,
    load1_max: f64,
    memory_peak: u64,
    vram_peak: Option<u64>,
}

impl During {
    /// The samples of a command started now.
    pub fn starting() -> During {
        During { since: Some(Instant::now()), ..During::default() }
    }

    /// The monitor's last point, if it is new and mostly after the start.
    pub fn take(&mut self, watch: &Watch) {
        let Some(point) = watch.latest().filter(|point| self.last.is_none_or(|last| point.at > last)) else {
            return;
        };
        self.last = Some(point.at);
        // A sample covers the time since the one before it.
        let previous = watch.points.len().checked_sub(2).map(|index| watch.points[index].at);
        let middle = previous.map_or(point.at, |previous| previous + point.at.saturating_duration_since(previous) / 2);
        if self.since.is_some_and(|since| middle < since) {
            self.earlier = Some(point.clone());
        } else {
            self.add(point);
        }
    }

    fn add(&mut self, point: &Point) {
        // Pinned, the foreign CPU on the job processors (SPEC.md, §7.5).
        self.off_job_cpus |= point.foreign_jobs.is_none();
        self.foreign.push(point.foreign_jobs.unwrap_or(point.foreign));
        self.load1_max = self.load1_max.max(point.load[0]);
        self.memory_peak = self.memory_peak.max(point.memory_used);
        if let Some((used, _)) = point.vram {
            self.vram_peak = Some(self.vram_peak.unwrap_or(0).max(used));
        }
    }

    /// The load during the run and the calm verdict written into its record.
    pub fn apply(&self, run: &mut Run, calm: &CalmSettings) {
        if self.foreign.is_empty()
            && let Some(point) = &self.earlier
        {
            let mut short = During::default();
            short.add(point);
            return short.apply(run, calm);
        }
        if !self.foreign.is_empty() {
            let mean = self.foreign.iter().sum::<f64>() / self.foreign.len() as f64;
            let peak = self.foreign.iter().copied().fold(0.0, f64::max);
            if let Some(load) = &mut run.load {
                load.during = Some(crate::model::During {
                    samples: self.foreign.len() as u32,
                    foreign_cpu_mean: mean,
                    foreign_cpu_peak: peak,
                    load1_max: self.load1_max,
                    memory_used_peak: self.memory_peak,
                    vram_used_peak: self.vram_peak,
                });
            }
            run.calm.during = mean < calm.foreign_cpu_mean_max && peak < calm.foreign_cpu_peak_max;
            if !run.calm.during {
                let place = match calm.job_cpus.trim() {
                    "" => String::new(),
                    cpus => format!(" on the job processors {cpus}"),
                };
                let reason = format!("foreign CPU{place} mean {mean:.1} %, peak {peak:.1} % during the run");
                run.calm.reason =
                    if run.calm.reason.is_empty() { reason } else { format!("{}; {reason}", run.calm.reason) };
            }
        }
        if run.calm.forced {
            run.calm.reason = if run.calm.reason.is_empty() {
                "started anyway".to_string()
            } else {
                format!("started anyway; {}", run.calm.reason)
            };
        }
        // On job processors only what ran on them during the measure counts;
        // without, the machine must also have been calm before the start.
        let on_job_cpus = !self.foreign.is_empty() && !self.off_job_cpus;
        run.calm.timing_valid = (on_job_cpus || run.calm.before) && run.calm.during && !run.calm.forced;
    }
}

pub struct Runner {
    shared: Arc<Mutex<Shared>>,
    places: Places,
    mirror: Mirror,
    machine: Machine,
    repaint: Box<dyn Fn() + Send>,
    running: Option<Running>,
    /// The prepares done in local checkouts this session: queue, folder, commit, command.
    prepared: Vec<(String, String)>,
    /// The queue the mirror was fetched for (SPEC.md, §8.1: before every queue).
    fetched_queue: Option<String>,
    ids: BTreeSet<String>,
    /// What state.json holds, as last written: None for no file.
    written: Option<Option<String>>,
    /// The monitor and its thresholds; without them the calm is not measured.
    monitor: Option<(Arc<Mutex<Watch>>, Arc<Mutex<CalmSettings>>)>,
    /// Since when the head of the queue waits for a calm machine.
    waiting_since: Option<DateTime<Local>>,
    /// When the live memory is pushed to this machine's branch, and the
    /// machine's name (SPEC.md, §4b): never, until `with_push` says.
    push: Push,
    machine_name: String,
    /// The desktop's processors while lab keeps it pinned to them (SPEC.md, §7.5).
    desktop_pinned: Option<Vec<usize>>,
    /// Whether the desktop was looked at once: what an earlier session left pinned is freed then.
    desktop_looked: bool,
}

impl Runner {
    pub fn new(
        shared: Arc<Mutex<Shared>>,
        places: Places,
        mirror: Mirror,
        machine: Machine,
        repaint: Box<dyn Fn() + Send>,
    ) -> Runner {
        let ids = crate::store::History::read(&places.runs())
            .map(|history| history.runs.into_iter().map(|run| run.id).collect())
            .unwrap_or_default();
        Runner {
            shared,
            places,
            mirror,
            machine,
            repaint,
            running: None,
            prepared: Vec::new(),
            fetched_queue: None,
            ids,
            written: None,
            monitor: None,
            waiting_since: None,
            push: Push::Never,
            machine_name: crate::machine::hostname(),
            desktop_pinned: None,
            desktop_looked: false,
        }
    }

    /// The push policy and the name of this machine: `Auto` pushes the live
    /// memory after every record written; every policy but `Never` pushes on
    /// request.
    pub fn with_push(mut self, push: Push, machine_name: String) -> Runner {
        self.push = push;
        self.machine_name = machine_name;
        self
    }

    /// The monitor whose verdict holds a job whose timing matters, and whose
    /// samples make the calm of each record.
    pub fn with_monitor(mut self, watch: Arc<Mutex<Watch>>, calm: Arc<Mutex<CalmSettings>>) -> Runner {
        self.monitor = Some((watch, calm));
        self
    }

    /// A sample of the machine: /proc, and the monitor's last point when there is one.
    fn sample(&self) -> crate::model::Sample {
        let mut sample = machine::sample();
        if let Some((watch, _)) = &self.monitor
            && let Some(point) = monitor::lock(watch).latest()
        {
            sample.cpu_percent = Some(point.cpu);
            sample.foreign_cpu_percent = Some(point.foreign);
            sample.vram_used_bytes = point.vram.map(|(used, _)| used);
            sample.gpu_percent = point.gpu;
        }
        sample
    }

    /// The job processors of the settings (SPEC.md, §7.5); empty: no pinning.
    fn job_cpus(&self) -> Vec<usize> {
        let Some((_, calm)) = self.monitor.as_ref() else { return Vec::new() };
        let text = calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).job_cpus.clone();
        crate::cpus::job_cpus(&text).unwrap_or_default()
    }

    fn verdict(&self) -> Option<Verdict> {
        let (watch, calm) = self.monitor.as_ref()?;
        let calm = calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).clone();
        Some(monitor::lock(watch).verdict(&calm))
    }

    /// Why a timed job would not start cleanly now, and whether that is judged
    /// on the job processors.
    fn held(&self) -> Option<(String, bool)> {
        let (watch, calm) = self.monitor.as_ref()?;
        let calm = calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).clone();
        let watch = monitor::lock(watch);
        watch.holds(&calm).map(|why| (why, watch.on_job_cpus()))
    }

    /// Whether a job whose timing matters waits for a calm machine (the `wait`
    /// calm setting). Off by default: it starts at once and its time does not
    /// count when the machine was not calm (SPEC.md, §7.2).
    fn waits_for_calm(&self) -> bool {
        self.monitor.as_ref().is_some_and(|(_, calm)| calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).wait)
    }

    /// The runner's thread: a step every tick, for as long as the app lives.
    pub fn spawn(mut self) {
        std::thread::Builder::new()
            .name("runner".to_string())
            .spawn(move || {
                loop {
                    self.step();
                    std::thread::sleep(TICK);
                }
            })
            .expect("the runner thread starts");
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, Shared> {
        self.shared.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    fn message(&self, text: String) {
        self.lock().messages.push(text);
        (self.repaint)();
    }

    /// One look: the run under way, else the orphan, else the next item.
    pub fn step(&mut self) {
        self.look();
        let busy = self.running.is_some() || {
            let shared = self.lock();
            !shared.orphans.is_empty() || shared.mode() == Mode::Running
        };
        self.desktop_follow(busy);
        self.save_state();
    }

    /// The desktop off the job processors while something runs, every
    /// processor back once nothing does (SPEC.md, §7.5); at the first look,
    /// what a session that ended without freeing it left pinned is freed.
    fn desktop_follow(&mut self, busy: bool) {
        let Some((_, calm)) = self.monitor.as_ref() else { return };
        let calm = calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).clone();
        let job_cpus = crate::cpus::job_cpus(&calm.job_cpus).unwrap_or_default();
        if job_cpus.is_empty() {
            return;
        }
        let desktop = crate::desktop::cpus(&job_cpus);
        let first_look = !self.desktop_looked;
        self.desktop_looked = true;
        match (&self.desktop_pinned, busy && calm.pin_desktop) {
            (None, true) => {
                let moved = crate::desktop::pin(&desktop);
                self.lock().desktop = Some(crate::desktop::Desktop::Pinned {
                    cpus: crate::cpus::text(&desktop),
                    moved,
                    since: Local::now(),
                });
                self.desktop_pinned = Some(desktop);
                (self.repaint)();
            }
            (Some(pinned), false) => {
                let moved = crate::desktop::free(pinned);
                self.lock().desktop =
                    Some(crate::desktop::Desktop::Freed { moved, at: Local::now(), why: "nothing runs".to_string() });
                self.desktop_pinned = None;
                (self.repaint)();
            }
            (None, false) if first_look => {
                let moved = crate::desktop::free(&desktop);
                if moved.any() {
                    self.lock().desktop = Some(crate::desktop::Desktop::Freed {
                        moved,
                        at: Local::now(),
                        why: "left pinned by an earlier session".to_string(),
                    });
                    (self.repaint)();
                }
            }
            _ => {}
        }
    }

    fn look(&mut self) {
        if self.running.is_some() {
            self.watch();
            return;
        }
        if self.watch_orphan() {
            return;
        }
        // A job whose timing matters waits, at the head of the queue, for a calm machine.
        let head = {
            let shared = self.lock();
            if shared.cleaning {
                return;
            }
            shared
                .items
                .iter()
                .find(|item| shared.may_start(item))
                .map(|item| (item.job.clone(), item.forced, item.submission))
        };
        let Some((job, forced, submission)) = head else {
            self.waiting_since = None;
            self.lock().waiting_for_calm = None;
            return;
        };
        // The mirror is fetched once before each queue that runs on a reference.
        let queue_id = self.lock().submission(submission).map(|known| known.queue.id.clone()).unwrap_or_default();
        if self.fetched_queue.as_deref() != Some(queue_id.as_str())
            && self.lock().items.iter().any(|item| {
                item.submission == submission
                    && item.state == ItemState::Waiting
                    && matches!(Target::parse(&item.target), Target::Reference(_))
            })
        {
            self.fetched_queue = Some(queue_id);
            self.fetch();
        }
        if !forced
            && job.timing_matters
            && self.waits_for_calm()
            && let Some((why, on_job_cpus)) = self.held()
        {
            let since = *self.waiting_since.get_or_insert_with(Local::now);
            self.lock().waiting_for_calm = Some(format!(
                "{} waits for {} since {} ({why})",
                job.name,
                if on_job_cpus { "free job processors" } else { "a calm machine" },
                since.format("%H:%M"),
            ));
            (self.repaint)();
            return;
        }
        self.waiting_since = None;
        self.lock().waiting_for_calm = None;
        let next = {
            let mut shared = self.lock();
            let key = shared.items.iter().find(|item| shared.may_start(item)).map(|item| item.key);
            let found = match key {
                Some(key) if !shared.cleaning => shared.items.iter_mut().find(|item| item.key == key),
                _ => None,
            };
            found
                .map(|item| {
                    item.state = ItemState::Running;
                    item.clone()
                })
                .map(|item| {
                    let queue = shared.submission(item.submission).map(|known| known.queue.clone()).unwrap_or_default();
                    shared.queue = queue.clone();
                    (item, queue)
                })
        };
        match next {
            Some((item, queue)) if item.batch.is_some() => self.run_batch(&item, &queue),
            Some((item, queue)) => {
                if let Err(error) = self.begin(&item, &queue) {
                    self.message(format!("{}: {error}", item.job.name));
                    self.settle(
                        item.key,
                        ItemState::Cancelled,
                        queue.on_failure.or(Some(Policy::PauseAndAsk)),
                        &format!("{} could not start.", item.job.name),
                    );
                }
            }
            None => self.save_state(),
        }
        (self.repaint)();
    }

    /// A batch of the queue, run to its end on this thread (SPEC.md, §6b,
    /// R3): its lines in `logs/<launch>.log`, its cells in `Shared::grid`.
    fn run_batch(&mut self, item: &Item, queue: &QueueSettings) {
        let choice = item.batch.clone().expect("a batch item");
        let name = item.job.name.clone();
        let Some(batch) = choice.catalogue.batch(&name).cloned() else {
            self.message(format!("{name}: no batch of that name in the catalogue"));
            self.settle(item.key, ItemState::Cancelled, Some(Policy::PauseAndAsk), &format!("{name} could not start."));
            return;
        };
        let begun = Instant::now();
        let relative = format!("logs/{}-{name}.log", Local::now().format("%Y%m%d-%H%M%S"));
        let path = self.places.data.join(&relative);
        let log = std::fs::create_dir_all(path.parent().expect("logs/ has a parent"))
            .and_then(|_| File::create(&path))
            .map_err(|error| format!("{}: {error}", path.display()));
        let mut log = match log {
            Ok(log) => log,
            Err(error) => {
                self.message(error);
                self.settle(
                    item.key,
                    ItemState::Cancelled,
                    Some(Policy::PauseAndAsk),
                    &format!("{name} could not start."),
                );
                return;
            }
        };
        {
            let mut shared = self.lock();
            shared.current = Some(Current {
                key: item.key,
                submission: item.submission,
                job: name.clone(),
                phase: Phase::Command,
                started: Moment::now(),
                log: path.clone(),
                whole: path.clone(),
                stopping: false,
            });
            shared.grid = Some(LiveGrid { batch: name.clone(), ..LiveGrid::default() });
        }
        (self.repaint)();
        let has_ref_axis = batch.axis(crate::catalogue::REFERENCE_AXIS).is_some();
        // The batch runs here to its end: the desktop goes off the job processors first.
        self.desktop_follow(true);
        let options = crate::batch::Options {
            only: choice.only.clone(),
            reference: (!has_ref_axis).then(|| item.target.clone()),
            timeout: choice.timeout,
            threads: queue.threads,
            grace: Duration::from_secs(u64::from(queue.grace_seconds.max(1))),
            forced: item.forced,
            comment: queue.comment.clone(),
            papers: queue.papers.clone(),
            cells: choice.cells.clone(),
            again: choice.again,
            cpus: self.job_cpus(),
        };
        let shared = self.shared.clone();
        let stopped = || locked(&shared).stop.is_some();
        let repaint = &self.repaint;
        let mut say = |line: String| {
            log_line(&mut log, &line);
            repaint();
        };
        let data = self.places.clone();
        let mut progress = |progress: crate::batch::Progress| {
            let mut shared = locked(&shared);
            // What lives now, in state.json before anything else: a service that dies leaves it (§8.5).
            match &progress {
                crate::batch::Progress::Launched(saved) => {
                    shared.batch_runs.push((**saved).clone());
                    write_state(&data, &state_of(&shared, None));
                    return;
                }
                crate::batch::Progress::Recorded(id) => {
                    shared.batch_runs.retain(|saved| saved.run.id != *id);
                    write_state(&data, &state_of(&shared, None));
                    return;
                }
                _ => {}
            }
            let planned = matches!(progress, crate::batch::Progress::Planned { .. });
            // The log of what runs now, for the run panel: the job's own, not the launch's.
            let follow = match &progress {
                crate::batch::Progress::Follow(log) | crate::batch::Progress::Started { log, .. } => Some(log.clone()),
                _ => None,
            };
            if let (Some(log), Some(current)) = (follow, shared.current.as_mut()) {
                current.log = log;
            }
            let Some(grid) = shared.grid.as_mut() else { return };
            match progress {
                crate::batch::Progress::Planned { launch, width, cells } => {
                    grid.launch = launch;
                    grid.width = width;
                    grid.cells = cells
                        .into_iter()
                        .map(|(values, estimate)| LiveCell { values, estimate, state: LiveState::Waiting })
                        .collect();
                }
                crate::batch::Progress::Started { index, .. } => {
                    if let Some(cell) = grid.cells.get_mut(index) {
                        cell.state = LiveState::Running(Moment::now());
                    }
                }
                crate::batch::Progress::Ended { index, status } => {
                    if let Some(cell) = grid.cells.get_mut(index) {
                        cell.state = LiveState::Ended { status };
                    }
                }
                crate::batch::Progress::Skipped { index } => {
                    if let Some(cell) = grid.cells.get_mut(index) {
                        cell.state = LiveState::Skipped;
                    }
                }
                crate::batch::Progress::Phase(phase) => grid.phase = phase,
                crate::batch::Progress::Dependency { text, state } => {
                    let state = match state {
                        crate::batch::DependencyState::Cached => LiveState::Skipped,
                        crate::batch::DependencyState::Started => LiveState::Running(Moment::now()),
                        crate::batch::DependencyState::Ended(status) => LiveState::Ended { status },
                    };
                    match grid.dependencies.iter_mut().find(|(known, _)| *known == text) {
                        Some(found) => found.1 = state,
                        None => grid.dependencies.push((text, state)),
                    }
                }
                crate::batch::Progress::Follow(_)
                | crate::batch::Progress::Launched(_)
                | crate::batch::Progress::Recorded(_) => {}
            }
            if planned {
                write_state(&data, &state_of(&shared, None));
            }
            drop(shared);
            repaint();
        };
        let mut context = crate::batch::Context {
            places: &self.places,
            mirror: &self.mirror,
            machine: self.machine.clone(),
            monitor: self.monitor.clone(),
            stopped: &stopped,
            say: &mut say,
            progress: &mut progress,
        };
        let result = crate::batch::run(&mut context, &choice.catalogue, &batch, &options);
        let stop = {
            let mut shared = locked(&shared);
            shared.batch_runs.clear();
            shared.stop
        };
        let (status, summary) = match &result {
            Ok(summary) => {
                log_line(&mut log, &summary.counts());
                if stop.is_some() {
                    (Status::Stopped, format!("{name} was stopped: {}.", summary.counts()))
                } else if summary.all_ok() {
                    (Status::Ok, String::new())
                } else {
                    (Status::Failed { code: None, signal: None }, format!("{name}: {}.", summary.counts()))
                }
            }
            Err(error) => {
                log_line(&mut log, error);
                (Status::Failed { code: None, signal: None }, format!("{name}: {error}"))
            }
        };
        // A launch ends with its batch's report, its table in the launch's log (R4).
        if batch.report.is_some() && stop.is_none() {
            let reference = (!has_ref_axis).then(|| item.target.clone());
            match crate::report::make(&self.places, &self.mirror, &batch, None, reference.as_deref(), queue.threads) {
                Ok(made) => {
                    log_line(&mut log, &format!("report in {}:", made.folder.display()));
                    for line in crate::report::table(&made).lines() {
                        log_line(&mut log, line);
                    }
                }
                Err(error) => log_line(&mut log, &format!("report: {error}")),
            }
        }
        let launch = result.as_ref().map(|summary| summary.launch.clone()).unwrap_or_default();
        if let Some(grid) = locked(&shared).grid.as_mut() {
            grid.ended = true;
        }
        if self.push == Push::Auto && result.is_ok() {
            self.push_memory();
        }
        let policy = match &status {
            Status::Ok => None,
            Status::Stopped => stop.or(Some(Policy::PauseAndAsk)),
            _ => queue.on_failure.or(Some(Policy::PauseAndAsk)),
        };
        let seconds = Some(begun.elapsed().as_secs_f64());
        // The batch wrote state.json on its own: what is in it is not what `written` says.
        self.written = None;
        self.settle(item.key, ItemState::Done { run: launch, status, seconds }, policy, &summary);
    }

    fn unique_id(&mut self, started: &DateTime<FixedOffset>, job: &str) -> String {
        let base = format!("{}-{job}", started.format("%Y%m%d-%H%M%S"));
        let mut id = base.clone();
        let mut count = 1;
        while self.ids.contains(&id) {
            count += 1;
            id = format!("{base}-{count}");
        }
        self.ids.insert(id.clone());
        id
    }

    /// Pushes the live memory to this machine's branch (SPEC.md, §4b); what
    /// went wrong goes to the messages.
    fn push_memory(&mut self) {
        {
            let mut shared = self.lock();
            if self.push == Push::Never {
                shared.messages.push("push: the setting says never".to_string());
                return;
            }
            shared.activity = Some("pushing".to_string());
        }
        (self.repaint)();
        let result = crate::machines::push(&self.places, &self.mirror, &self.machine_name);
        let mut shared = self.lock();
        shared.activity = None;
        shared.mirror_changes += 1;
        match result {
            Ok(said) => shared.pushed = Some((Local::now(), said)),
            Err(error) => shared.messages.push(format!("push: {error}")),
        }
        drop(shared);
        (self.repaint)();
    }

    /// Fetches the mirror, creating it from the clone lab was started in or
    /// from the remote (SPEC.md, §2); what went wrong goes to the messages.
    fn fetch(&mut self) {
        {
            let mut shared = self.lock();
            shared.activity = Some(if self.mirror.exists() { "fetching" } else { "creating the mirror" }.to_string());
        }
        (self.repaint)();
        let seed = self.places.seed();
        let result = self.mirror.fetch(seed.as_deref());
        let machines = crate::machines::refresh(&self.places, &self.mirror);
        let mut shared = self.lock();
        if let Err(error) = machines {
            shared.messages.push(format!("machines: {error}"));
        }
        shared.activity = None;
        shared.mirror_changes += 1;
        match result {
            Ok(said) => shared.fetched = Some((Local::now(), said)),
            Err(error) => shared.messages.push(format!("mirror: {error}")),
        }
        drop(shared);
        (self.repaint)();
    }

    /// The checkout an item runs in, with what git says of it: the folder
    /// given by hand, or the commit its reference names, checked out of the
    /// mirror if not already (SPEC.md, §8.1).
    /// The folder the item runs in, its git state and its target, with a note
    /// when the reference asked is unknown and `main` runs instead: lab warns,
    /// it never keeps a run from starting (SPEC.md, §8.1).
    fn checkout(&self, item: &Item) -> Result<(PathBuf, GitState, Target, Option<String>), String> {
        resolve_checkout(&self.mirror, &item.target, &|activity| {
            let mut shared = self.lock();
            if activity.is_none() {
                shared.mirror_changes += 1;
            }
            shared.activity = activity;
            drop(shared);
            (self.repaint)();
        })
    }

    fn begin(&mut self, item: &Item, queue: &QueueSettings) -> Result<(), String> {
        let (checkout, git, target, note) = self.checkout(item)?;
        if let Some(note) = &note {
            self.message(format!("{}: {note}", item.job.name));
        }
        let pushed = self.mirror.pushed(&git.commit);
        // The catalogue of the commit run, when it has one with this job (SPEC.md, §2).
        let mut catalogue_line = "catalogue: the one lab shows".to_string();
        let mut job = item.job.clone();
        if let Target::Reference(_) = &target
            && let Ok(at_commit) = Catalogue::read(&checkout.join("lab").join("jobs.toml"))
        {
            match at_commit.job(&job.name) {
                Some(found) => {
                    job = found.clone();
                    catalogue_line = format!("catalogue: lab/jobs.toml at {}", git.short);
                }
                None => catalogue_line = format!("catalogue: lab/jobs.toml at {} has no {}", git.short, job.name),
            }
        }
        let job = &job;
        let before = self.verdict();
        let held = self.held();
        let on_job_cpus = self.monitor.as_ref().is_some_and(|(watch, _)| monitor::lock(watch).on_job_cpus());
        if job.timing_matters
            && !item.forced
            && let Some((why, _)) = &held
        {
            self.message(if on_job_cpus {
                format!("{}: {why}; its time will not count if that goes on", job.name)
            } else {
                format!("{}: started on a machine not calm ({why}); its time will not count", job.name)
            });
        }
        let started = Local::now().fixed_offset();
        let id = self.unique_id(&started, &job.name);
        // One CPU, the first core of the job processors (SPEC.md, §7.5).
        let cpus = crate::cpus::cores(&self.job_cpus()).into_iter().next().unwrap_or_default();
        let setting = queue.threads;
        let threads = job.effective_threads(setting);
        let reference = target.recorded();
        let recorded = job.values(setting, &git.short, &reference, None, &item.parameters);
        let executed = job.values(setting, &git.short, &reference, Some(&checkout.to_string_lossy()), &item.parameters);
        let command = render(&job.command, &executed)?;
        let environment = job.environment_for(&executed)?;
        let directory = checkout.join(render(&job.directory, &executed)?);
        let log_relative = format!("logs/{id}.log");
        let log_path = self.places.data.join(&log_relative);
        std::fs::create_dir_all(log_path.parent().expect("logs/ has a parent")).map_err(|error| error.to_string())?;
        let mut log = File::create(&log_path).map_err(|error| format!("{}: {error}", log_path.display()))?;
        log_line(&mut log, &format!("checkout: {reference} at {} in {}", git.commit, checkout.display()));
        log_line(&mut log, &catalogue_line);
        if let Some(note) = &note {
            log_line(&mut log, &format!("reference: {note}"));
        }
        let scrub = Scrub::new(&checkout);
        let run = Run {
            format: FORMAT,
            id: id.clone(),
            job: job.name.clone(),
            source: Source::App,
            queue: Some(queue.id.clone()),
            started,
            ended: None,
            seconds: None,
            status: Status::Interrupted,
            prepare: None,
            command: scrub.text(&render(&job.command, &recorded)?),
            environment: job
                .environment_for(&recorded)?
                .into_iter()
                .map(|(name, value)| (name, scrub.text(&value)))
                .collect(),
            parameters: item.parameters.iter().map(|(name, value)| (name.clone(), scrub.text(value))).collect(),
            checkout: reference.clone(),
            directory: job.directory.clone(),
            git: Some(Git { commit: git.commit.clone(), dirty: git.dirty, branch: git.branch.clone(), pushed }),
            threads: Some(Threads {
                setting,
                effective: threads,
                cpus: (!cpus.is_empty()).then(|| crate::cpus::text(&cpus)),
            }),
            memory_limit_gb: job.memory_limit_gb,
            machine: Some(self.machine.clone()),
            load: Some(crate::model::Load { at_start: self.sample(), at_end: None, during: None }),
            calm: Calm {
                before: before.as_ref().is_some_and(|verdict| verdict.calmness == Calmness::Calm),
                during: false,
                forced: item.forced,
                timing_valid: false,
                reason: match &before {
                    None => NOT_MEASURED.to_string(),
                    Some(verdict) if !on_job_cpus && verdict.calmness != Calmness::Calm => {
                        format!("not calm at the start: {}", verdict.text)
                    }
                    Some(_) => String::new(),
                },
            },
            comment: queue.comment.clone(),
            papers: if queue.papers.is_empty() {
                job.paper.map(|paper| vec![PaperRef { paper, label: String::new() }]).unwrap_or_default()
            } else {
                queue.papers.clone()
            },
            log: Some(FileRef { path: log_relative, bytes: 0, sha256: None }),
            outputs: Vec::new(),
            edited: None,
            cell: None,
            timeout_seconds: job.timeout.map(|timeout| timeout.seconds),
            tools: crate::tools::read(&checkout),
            dependencies: BTreeMap::new(),
            cache: None,
        };
        let mut running = Running {
            key: item.key,
            child: None,
            phase: Phase::Command,
            phase_started: Instant::now(),
            run,
            root: checkout.clone(),
            directory,
            command,
            environment,
            memory_limit_gb: job.memory_limit_gb,
            log,
            heartbeat: Heartbeat::new(),
            cpus: cpus.clone(),
            outputs: job.outputs.clone(),
            since: SystemTime::now(),
            stop_sent: None,
            killed: false,
            prepare_key: None,
            during: During::default(),
            timeout: job.timeout.map(|timeout| Duration::from_secs_f64(timeout.seconds)),
            timed_out: false,
        };
        // A prepare is a build: every core of the job processors (SPEC.md, §7.5).
        let build_cpus = self.job_cpus();
        let prepare = match &job.prepare {
            Some(prepare) => {
                let threads = crate::batch::build_threads(&build_cpus).to_string();
                let (mut built, mut built_recorded) = (executed.clone(), recorded.clone());
                built.insert("threads".to_string(), threads.clone());
                built_recorded.insert("threads".to_string(), threads);
                Some((
                    render(prepare, &built)?,
                    scrub.text(&render(prepare, &built_recorded)?),
                    job.environment_for(&built)?,
                ))
            }
            None => None,
        };
        match prepare {
            Some((executed, recorded, built_environment)) => {
                // Once per checkout of the mirror, `.lab-prepared` remembering it; once per
                // queue in a local folder, which may change between two queues (SPEC.md, §7.3).
                let (key, done) = match &target {
                    Target::Reference(_) => {
                        let key = format!("{}\n{executed}", checkout.display());
                        (key, prepared_in(&checkout, &executed))
                    }
                    Target::Local(_) => {
                        let key = format!("{}\n{}\n{}\n{executed}", queue.id, checkout.display(), git.commit);
                        let done = self.prepared.iter().find(|(done, _)| !git.dirty && done == &key);
                        (key, done.map(|(_, why)| why.clone()))
                    }
                };
                match done {
                    Some(why) => {
                        log_line(&mut running.log, &format!("prepare skipped: {why}"));
                        running.run.prepare = Some(Prepare {
                            command: recorded,
                            seconds: 0.0,
                            status: Status::Ok,
                            skipped_because: Some(why),
                        });
                        self.launch(&mut running, Phase::Command)?;
                    }
                    None => {
                        running.prepare_key = Some((key, executed.clone()));
                        running.run.prepare = Some(Prepare {
                            command: recorded,
                            seconds: 0.0,
                            status: Status::Ok,
                            skipped_because: None,
                        });
                        let command = std::mem::replace(&mut running.command, executed);
                        let environment = std::mem::replace(&mut running.environment, built_environment);
                        let cpus = std::mem::replace(&mut running.cpus, build_cpus);
                        self.launch(&mut running, Phase::Prepare)?;
                        running.command = command;
                        running.environment = environment;
                        running.cpus = cpus;
                    }
                }
            }
            None => self.launch(&mut running, Phase::Command)?,
        }
        {
            let mut shared = self.lock();
            shared.current = Some(Current {
                key: item.key,
                submission: item.submission,
                job: job.name.clone(),
                phase: running.phase,
                started: Moment::now(),
                log: log_path.clone(),
                whole: log_path,
                stopping: false,
            });
        }
        self.running = Some(running);
        self.save_state();
        Ok(())
    }

    /// Starts the prepare or the command of a run; `running.command` is
    /// what is executed.
    fn launch(&self, running: &mut Running, phase: Phase) -> Result<(), String> {
        let word = if phase == Phase::Prepare { "prepare" } else { "command" };
        log_line(&mut running.log, &format!("{word}: {}", running.command));
        let child = spawn_shell(
            &running.command,
            &running.directory,
            &running.environment,
            running.memory_limit_gb,
            &running.cpus,
            &running.log,
        )?;
        if let Some((watch, _)) = &self.monitor {
            monitor::lock(watch).groups = vec![child.id() as i32];
        }
        running.child = Some(child);
        if phase == Phase::Command {
            running.during = During::starting();
        }
        running.phase = phase;
        running.phase_started = Instant::now();
        running.heartbeat = Heartbeat::new();
        Ok(())
    }

    fn watch(&mut self) {
        let (stop, grace) = {
            let shared = self.lock();
            (shared.stop, Duration::from_secs(u64::from(shared.queue.grace_seconds.max(1))))
        };
        if let (Some((watch, _)), Some(running)) = (&self.monitor, self.running.as_mut()) {
            running.during.take(&monitor::lock(watch));
        }
        let running = self.running.as_mut().expect("a run under way");
        let Some(child) = running.child.as_mut() else { return };
        let group = child.id() as i32;
        if running.phase == Phase::Command
            && !running.timed_out
            && stop.is_none()
            && let Some(limit) = running.timeout
            && running.phase_started.elapsed() >= limit
        {
            log_line(
                &mut running.log,
                &format!(
                    "past its timeout of {}: SIGTERM to the process group",
                    crate::model::duration_text(limit.as_secs_f64())
                ),
            );
            signal(group, Signal::SIGTERM);
            running.stop_sent = Some(Instant::now());
            running.timed_out = true;
        }
        if running.timed_out
            && let Some(sent) = running.stop_sent
            && !running.killed
            && sent.elapsed() >= grace
        {
            log_line(&mut running.log, &format!("still running after {} s: SIGKILL to the group", grace.as_secs()));
            signal(group, Signal::SIGKILL);
            running.killed = true;
        }
        if stop.is_some() {
            match running.stop_sent {
                None => {
                    log_line(&mut running.log, "stopped by Marc: SIGTERM to the process group");
                    signal(group, Signal::SIGTERM);
                    running.stop_sent = Some(Instant::now());
                    // The field, not self.lock(): self.running is borrowed.
                    if let Some(current) =
                        &mut self.shared.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).current
                    {
                        current.stopping = true;
                    }
                }
                Some(sent) if !running.killed && sent.elapsed() >= grace => {
                    log_line(
                        &mut running.log,
                        &format!("still running after {} s: SIGKILL to the group", grace.as_secs()),
                    );
                    signal(group, Signal::SIGKILL);
                    running.killed = true;
                }
                Some(_) => {}
            }
        }
        let status = match monitor::reap(child) {
            Ok(Some(status)) => status,
            Ok(None) => {
                running.heartbeat.tick(&mut running.log, group, running.phase_started);
                return;
            }
            Err(error) => {
                log_line(&mut running.log, &format!("waiting for the shell failed: {error}"));
                return;
            }
        };
        let seconds = running.phase_started.elapsed().as_secs_f64();
        if group_alive(group) {
            log_line(
                &mut running.log,
                "processes of the group still alive after the shell ended: SIGTERM, then SIGKILL",
            );
            kill_group(group, grace);
        }
        log_line(&mut running.log, &format!("{} after {seconds:.1} s", describe(status)));
        let stopped = stop.is_some();
        if running.phase == Phase::Prepare {
            let prepare = running.run.prepare.as_mut().expect("a prepare was begun");
            prepare.seconds = seconds;
            prepare.status = status_of(status, stopped);
            if status.success() && !stopped {
                if let Some((key, executed)) = running.prepare_key.take() {
                    let why = format!("done for {} on {}", running.run.job, Local::now().format("%Y-%m-%d %H:%M"));
                    if running.run.checkout == "local" {
                        self.prepared.push((key, why));
                    } else if let Err(error) = remember_prepared(&running.root, &running.run.job, &executed) {
                        log_line(&mut running.log, &format!("{PREPARED}: {error}"));
                    }
                }
                let mut running = self.running.take().expect("a run under way");
                match self.launch(&mut running, Phase::Command) {
                    Ok(()) => {
                        if let Some(current) = &mut self.lock().current {
                            current.phase = Phase::Command;
                        }
                        self.running = Some(running);
                        self.save_state();
                    }
                    Err(error) => {
                        self.running = Some(running);
                        self.finish(Status::Failed { code: None, signal: None }, None, &error);
                    }
                }
                return;
            }
            let why = if stopped { "stopped during its prepare".to_string() } else { "its prepare failed".to_string() };
            self.finish(status_of(status, stopped), None, &why);
            return;
        }
        let status = if running.timed_out && !stopped { Status::TimedOut } else { status_of(status, stopped) };
        self.finish(status, Some(seconds), "");
    }

    /// The record written, the item settled, the policy applied.
    fn finish(&mut self, status: Status, seconds: Option<f64>, why: &str) {
        let mut running = self.running.take().expect("a run under way");
        let ended = Local::now().fixed_offset();
        let root = running.root.clone();
        let run = &mut running.run;
        run.ended = Some(ended);
        run.seconds = seconds;
        run.status = status.clone();
        let at_end = self.sample();
        if let Some(load) = &mut run.load {
            load.at_end = Some(at_end);
        }
        if let Some((watch, calm)) = &self.monitor {
            {
                let mut watch = monitor::lock(watch);
                watch.groups.clear();
                watch.our_last_end = Some(Instant::now());
            }
            let calm = calm.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).clone();
            running.during.apply(run, &calm);
        }
        let mut outputs: BTreeSet<String> = BTreeSet::new();
        for pattern in &running.outputs {
            outputs.extend(files::glob(&root, pattern).into_iter().map(|path| path.to_string_lossy().into_owned()));
        }
        // And the tracked files the run changed: those git shows modified, written since it started.
        outputs.extend(changed(&root));
        run.outputs = outputs
            .iter()
            .filter(|path| !path.ends_with("runs.jsonl"))
            .filter_map(|path| files::output(&root, Path::new(path), running.since))
            .collect();
        if let Some(log) = &mut run.log {
            log.bytes = std::fs::metadata(self.places.data.join(&log.path)).map(|metadata| metadata.len()).unwrap_or(0);
        }
        if !why.is_empty() {
            log_line(&mut running.log, why);
        }
        match write_record(&self.places, run) {
            Ok(()) if self.push == Push::Auto => self.push_memory(),
            Ok(()) => {}
            Err(error) => self.message(error),
        }
        let policy = {
            let shared = self.lock();
            match &status {
                Status::Ok => None,
                Status::Stopped => shared.stop.or(Some(Policy::PauseAndAsk)),
                _ => shared.queue.on_failure.or(Some(Policy::PauseAndAsk)),
            }
        };
        let summary = match &status {
            Status::Stopped => format!("{} was stopped.", run.job),
            Status::Ok => String::new(),
            other => format!(
                "{} {}{}.",
                run.job,
                other.text(),
                if why.is_empty() { String::new() } else { format!(": {why}") }
            ),
        };
        let done = ItemState::Done { run: run.id.clone(), status, seconds };
        self.settle(running.key, done, policy, &summary);
    }

    fn settle(&mut self, key: u64, state: ItemState, policy: Option<Policy>, summary: &str) {
        {
            let mut shared = self.lock();
            if let Some(item) = shared.items.iter_mut().find(|item| item.key == key) {
                item.state = state;
            }
            shared.current = None;
            shared.stop = None;
            let id = shared.items.iter().find(|item| item.key == key).map_or(0, |item| item.submission);
            match policy {
                None | Some(Policy::Continue) => {}
                Some(Policy::PauseAndAsk) => {
                    if shared.items.iter().any(|item| item.state == ItemState::Waiting && item.submission == id) {
                        shared.pause(id, summary);
                    }
                }
                Some(Policy::CancelTheRest) => shared.cancel_waiting(id),
            }
        }
        self.save_state();
        (self.repaint)();
    }

    /// What a dead service left running, each once Marc said what to do with
    /// it. True while one holds the queue.
    fn watch_orphan(&mut self) -> bool {
        let (orphans, grace) = {
            let shared = self.lock();
            (shared.orphans.clone(), Duration::from_secs(u64::from(shared.queue.grace_seconds.max(1))))
        };
        if orphans.is_empty() {
            return false;
        }
        if let Some((watch, _)) = &self.monitor {
            monitor::lock(watch).groups = orphans.iter().map(|orphan| orphan.group).collect();
        }
        for orphan in orphans {
            let alive = saved_alive(orphan.group, orphan.start);
            let status = match orphan.decision {
                Some(OrphanDecision::Kill) if alive => {
                    kill_group(orphan.group, grace);
                    Status::Stopped
                }
                _ if alive => continue,
                _ => Status::Interrupted,
            };
            let mut run = orphan.run;
            run.status = status;
            run.ended = Some(Local::now().fixed_offset());
            run.calm.reason =
                "the app ended during the run: its exit status and its calm during it are not known".to_string();
            if let Err(error) = write_record(&self.places, &run) {
                self.message(error);
            }
            self.lock().orphans.retain(|known| known.run.id != run.id);
            self.save_state();
            (self.repaint)();
        }
        let held = !self.lock().orphans.is_empty();
        if !held && let Some((watch, _)) = &self.monitor {
            monitor::lock(watch).groups.clear();
        }
        held
    }

    /// state.json as the queue is now: written when it changed, removed
    /// when nothing waits and nothing runs.
    fn save_state(&mut self) {
        let state = {
            let shared = self.lock();
            let current = self.running.as_ref().map(|running| {
                let group = running.child.as_ref().map_or(0, |child| child.id() as i32);
                SavedCurrent { run: running.run.clone(), group, start: start_time(group) }
            });
            state_of(&shared, current)
        };
        let path = state_path(&self.places);
        let empty = state.current.is_none() && state.others.is_empty() && state.items.is_empty();
        let text = (!empty).then(|| serde_json::to_string_pretty(&state).expect("a state serializes"));
        if self.written.as_ref() == Some(&text) {
            return;
        }
        let result = match &text {
            None => match std::fs::remove_file(&path) {
                Err(error) if error.kind() != std::io::ErrorKind::NotFound => {
                    Err(format!("{}: {error}", path.display()))
                }
                _ => Ok(()),
            },
            Some(text) => crate::store::write_atomically(&path, text.as_bytes()),
        };
        match result {
            Ok(()) => self.written = Some(text),
            Err(error) => self.message(error),
        }
    }
}

/// The state of a queue: what waits, what runs, what earlier services left. A
/// batch under way waits with the cells it has not ended.
pub fn state_of(shared: &Shared, current: Option<SavedCurrent>) -> State {
    let left = |item: &Item, choice: &BatchChoice| match &shared.grid {
        Some(grid) if item.state == ItemState::Running && grid.batch == item.job.name && !grid.cells.is_empty() => grid
            .cells
            .iter()
            .filter(|cell| matches!(cell.state, LiveState::Waiting | LiveState::Running(_)))
            .map(|cell| cell.values.iter().cloned().collect())
            .collect::<Vec<_>>(),
        _ => choice.cells.clone(),
    };
    let items: Vec<SavedItem> = shared
        .items
        .iter()
        .filter(|item| item.state == ItemState::Waiting || (item.state == ItemState::Running && item.batch.is_some()))
        .map(|item| SavedItem {
            submission: item.submission,
            job: item.job.name.clone(),
            parameters: item.parameters.clone(),
            checkout: item.target.clone(),
            batch: item.batch.as_ref().map(|choice| SavedBatch {
                cells: left(item, choice),
                only: choice.only.clone(),
                timeout_seconds: choice.timeout.map(|timeout| timeout.seconds),
                again: choice.again,
            }),
        })
        // A batch under way whose every cell ended has nothing left to wait for.
        .filter(|saved| {
            let done = shared.grid.as_ref().is_some_and(|grid| {
                grid.batch == saved.job
                    && !grid.cells.is_empty()
                    && shared.current.as_ref().is_some_and(|current| current.job == saved.job)
            });
            !(done && saved.batch.as_ref().is_some_and(|batch| batch.cells.is_empty()))
        })
        .collect();
    let others = shared
        .orphans
        .iter()
        .map(|orphan| SavedCurrent { run: orphan.run.clone(), group: orphan.group, start: orphan.start })
        .chain(shared.batch_runs.iter().cloned())
        .collect();
    State { queue: shared.queue.clone(), submissions: shared.submissions.clone(), items, current, others }
}

/// state.json written at once, whatever it held.
fn write_state(places: &Places, state: &State) {
    let text = serde_json::to_string_pretty(state).expect("a state serializes");
    if let Err(error) = crate::store::write_atomically(&state_path(places), text.as_bytes()) {
        eprintln!("lab: {error}");
    }
}

/// The folder a target runs in, its git state and its target as run, with
/// a note when the reference asked is unknown and `main` runs instead: lab
/// warns, it never keeps a run from starting (SPEC.md, §8.1). `activity`
/// hears "checking out …" before a checkout and None after.
pub fn resolve_checkout(
    mirror: &Mirror,
    text: &str,
    activity: &dyn Fn(Option<String>),
) -> Result<(PathBuf, GitState, Target, Option<String>), String> {
    let mut target = Target::parse(text);
    let mut note = None;
    let root = match &target {
        Target::Local(path) => {
            if !path.is_dir() {
                return Err(format!("{}: no such folder", path.display()));
            }
            path.clone()
        }
        Target::Reference(reference) => {
            let (reference, hash) = match mirror.resolve(reference) {
                Ok(hash) => (reference.clone(), hash),
                Err(error) if reference != crate::mirror::MAIN => {
                    let hash = mirror.resolve(crate::mirror::MAIN)?;
                    let short: String = hash.chars().take(7).collect();
                    note = Some(format!("{error}; run on {} ({short}) instead", crate::mirror::MAIN));
                    (crate::mirror::MAIN.to_string(), hash)
                }
                Err(error) => return Err(error),
            };
            let short: String = hash.chars().take(7).collect();
            activity(Some(format!("checking out {reference} ({short})")));
            let added = mirror.checkout(&hash);
            activity(None);
            added?
        }
    };
    if note.is_some() {
        target = Target::Reference(crate::mirror::MAIN.to_string());
    }
    let mut git = GitState::read(&root)?;
    if let Target::Reference(reference) = &target {
        git.branch = Some(reference.clone());
    }
    Ok((root, git, target, note))
}

/// Why the prepare of `command` need not run again in this checkout, if
/// `.lab-prepared` says it ran (SPEC.md, §7.3).
pub fn prepared_in(checkout: &Path, command: &str) -> Option<String> {
    let text = std::fs::read_to_string(checkout.join(PREPARED)).ok()?;
    text.lines().filter_map(|line| line.split_once('\t')).find_map(|(when, rest)| {
        let (job, done) = rest.split_once('\t')?;
        (done == command).then(|| format!("done for {job} on {}", when.get(..16).unwrap_or(when).replace('T', " ")))
    })
}

/// A prepare done, written in the checkout's `.lab-prepared` as executed.
pub fn remember_prepared(checkout: &Path, job: &str, executed: &str) -> Result<(), String> {
    let when = Local::now().format("%Y-%m-%dT%H:%M:%S");
    files::append_line(&checkout.join(PREPARED), &format!("{when}\t{job}\t{executed}"))
}

/// `bash -c <command>` in `directory`, in a process group of its own, with
/// the memory cap, stdin from /dev/null, stdout and stderr to `log`
/// (SPEC.md, §8.1).
pub fn spawn_shell(
    line: &str,
    directory: &Path,
    environment: &BTreeMap<String, String>,
    memory_limit_gb: Option<u32>,
    cpus: &[usize],
    log: &File,
) -> Result<Child, String> {
    let output = log.try_clone().map_err(|error| error.to_string())?;
    let errors = log.try_clone().map_err(|error| error.to_string())?;
    let mut command = Command::new("bash");
    command
        .arg("-c")
        .arg(line)
        .current_dir(directory)
        .envs(environment)
        .stdin(Stdio::null())
        .stdout(output)
        .stderr(errors)
        .process_group(0);
    if let Some(gigabytes) = memory_limit_gb {
        // As `ulimit -v`, whose unit is the kilobyte: 32 GB is 32,000,000 kB.
        let bytes = u64::from(gigabytes) * 1_000_000 * 1024;
        // Safety: only setrlimit, async-signal-safe, between fork and exec.
        unsafe {
            command.pre_exec(move || setrlimit(Resource::RLIMIT_AS, bytes, bytes).map_err(std::io::Error::from));
        }
    }
    if !cpus.is_empty() {
        // The job's processors (SPEC.md, §7.5): its children inherit them.
        let mut set = nix::sched::CpuSet::new();
        for &cpu in cpus {
            set.set(cpu).map_err(|error| format!("processor {cpu}: {error}"))?;
        }
        // Safety: only sched_setaffinity, a system call, between fork and exec.
        unsafe {
            command.pre_exec(move || {
                nix::sched::sched_setaffinity(nix::unistd::Pid::from_raw(0), &set).map_err(std::io::Error::from)
            });
        }
    }
    command.spawn().map_err(|error| format!("bash: {error}"))
}

/// How long a job's log may stay quiet before lab writes what runs.
pub const QUIET: Duration = Duration::from_secs(30);

/// While a job's log stays quiet (a compilation under cmake, a solver), a
/// line every `QUIET`: how long the job has run, how long its log has been
/// quiet, and the processes of its group under way.
pub struct Heartbeat {
    size: u64,
    changed: Instant,
    said: Instant,
}

impl Default for Heartbeat {
    fn default() -> Heartbeat {
        Heartbeat::new()
    }
}

impl Heartbeat {
    pub fn new() -> Heartbeat {
        let now = Instant::now();
        Heartbeat { size: 0, changed: now, said: now }
    }

    /// Called at each look at the job; `started` is when its command began.
    pub fn tick(&mut self, log: &mut File, group: i32, started: Instant) {
        let size = log.metadata().map_or(0, |metadata| metadata.len());
        if size != self.size {
            self.size = size;
            self.changed = Instant::now();
            return;
        }
        if self.changed.elapsed() < QUIET || self.said.elapsed() < QUIET {
            return;
        }
        self.said = Instant::now();
        log_line(
            log,
            &format!(
                "running for {}, nothing written for {}; under way: {}",
                crate::model::duration_text(started.elapsed().as_secs_f64()),
                crate::model::duration_text(self.changed.elapsed().as_secs_f64()),
                group_processes(group)
            ),
        );
        // Lab's own line is not the job's: the quiet goes on.
        self.size = log.metadata().map_or(0, |metadata| metadata.len());
    }
}

/// The processes of a group, by name, the most numerous first: "cc1plus ×4, cmake, make".
fn group_processes(group: i32) -> String {
    let mut names: BTreeMap<String, usize> = BTreeMap::new();
    let Ok(entries) = std::fs::read_dir("/proc") else { return "unknown".to_string() };
    for entry in entries.flatten() {
        let Ok(stat) = std::fs::read_to_string(entry.path().join("stat")) else { continue };
        // pid (comm) state ppid pgrp …: comm may hold spaces, the last ')' ends it.
        let (Some(open), Some(close)) = (stat.find('('), stat.rfind(')')) else { continue };
        let pgrp = stat[close + 1..].split_whitespace().nth(2).and_then(|field| field.parse::<i32>().ok());
        if pgrp == Some(group) {
            *names.entry(stat[open + 1..close].to_string()).or_default() += 1;
        }
    }
    if names.is_empty() {
        return "no process".to_string();
    }
    let mut counted: Vec<(String, usize)> = names.into_iter().collect();
    counted.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
    counted
        .iter()
        .take(8)
        .map(|(name, count)| if *count == 1 { name.clone() } else { format!("{name} ×{count}") })
        .collect::<Vec<_>>()
        .join(", ")
}

pub fn log_line(log: &mut File, text: &str) {
    let _ = writeln!(log, "== lab {}: {text}", Local::now().format("%H:%M:%S"));
}

pub fn describe(status: ExitStatus) -> String {
    match (status.code(), status.signal()) {
        (Some(code), _) => format!("exit {code}"),
        (None, Some(signal)) => format!("killed by signal {signal}"),
        _ => "ended".to_string(),
    }
}

pub fn status_of(status: ExitStatus, stopped: bool) -> Status {
    if stopped {
        return Status::Stopped;
    }
    match (status.code(), status.signal()) {
        (Some(0), _) => Status::Ok,
        (code, signal) => Status::Failed { code, signal },
    }
}

/// The tracked files that differ from HEAD in a checkout.
pub fn changed(checkout: &Path) -> BTreeSet<String> {
    let output =
        Command::new("git").arg("-C").arg(checkout).args(["status", "--porcelain", "--untracked-files=no"]).output();
    let Ok(output) = output else { return BTreeSet::new() };
    String::from_utf8_lossy(&output.stdout).lines().filter_map(|line| line.get(3..)).map(str::to_string).collect()
}

/// Local paths written as a record keeps them: the checkout as `{repo}`,
/// the home folder as `~`.
pub struct Scrub {
    checkout: String,
    home: Option<String>,
}

impl Scrub {
    pub fn new(checkout: &Path) -> Scrub {
        Scrub {
            checkout: checkout.to_string_lossy().into_owned(),
            home: dirs::home_dir().map(|home| home.to_string_lossy().into_owned()),
        }
    }

    pub fn text(&self, text: &str) -> String {
        let mut text = text.replace(&self.checkout, "{repo}");
        if let Some(home) = &self.home {
            text = text.replace(home.as_str(), "~");
        }
        text
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::catalogue::Catalogue;
    use crate::store::History;

    /// A data folder of its own under target/, empty.
    fn places(name: &str) -> Places {
        let lab = Path::new(env!("CARGO_MANIFEST_DIR"));
        let data = lab.join("target").join("test-data").join(name);
        let _ = std::fs::remove_dir_all(&data);
        std::fs::create_dir_all(&data).unwrap();
        Places { home: Some(lab.parent().unwrap().to_path_buf()), data, catalogue: None }
    }

    /// A mirror that is not there: the tests on local folders never touch it.
    fn no_mirror(places: &Places) -> Mirror {
        Mirror::new(&places.data, "nowhere/none")
    }

    #[test]
    fn the_processes_of_a_group_are_named() {
        let places = places("group-processes");
        let log = File::create(places.data.join("log")).unwrap();
        let mut child =
            spawn_shell("sleep 5 & sleep 5 & wait", &places.data, &BTreeMap::new(), None, &[], &log).unwrap();
        std::thread::sleep(Duration::from_millis(300));
        let group = child.id() as i32;
        let said = group_processes(group);
        kill_group(group, Duration::from_secs(2));
        let _ = child.wait();
        assert!(said.contains("sleep ×2"), "{said}");
        assert!(said.contains("bash"), "{said}");
    }

    fn new_runner(shared: &Arc<Mutex<Shared>>, places: &Places) -> Runner {
        Runner::new(shared.clone(), places.clone(), no_mirror(places), machine::machine("test"), Box::new(|| {}))
    }

    fn jobs(text: &str) -> Catalogue {
        let catalogue = Catalogue::parse(text).unwrap();
        assert!(catalogue.problems.is_empty(), "{:?}", catalogue.problems);
        catalogue
    }

    /// This repository as a local folder, the target of the tests.
    fn home(places: &Places) -> String {
        places.home.clone().unwrap().to_string_lossy().into_owned()
    }

    /// Runs the queue until the runner has nothing left to do; `act` may
    /// change the queue at every step, as the window would.
    fn run(places: &Places, catalogue: &Catalogue, names: &[&str], act: impl Fn(&mut Shared)) -> Arc<Mutex<Shared>> {
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            for name in names {
                queue.add(catalogue.job(name).unwrap().clone(), home(places));
            }
            queue.start(QueueSettings {
                id: "test".to_string(),
                comment: "a test".to_string(),
                threads: 3,
                grace_seconds: 1,
                on_failure: Some(Policy::Continue),
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, places);
        let begun = Instant::now();
        loop {
            runner.step();
            {
                let mut queue = shared.lock().unwrap();
                act(&mut queue);
                if queue.mode() != Mode::Running && runner.running.is_none() {
                    break;
                }
            }
            assert!(begun.elapsed() < Duration::from_secs(30), "the queue took too long");
            std::thread::sleep(Duration::from_millis(20));
        }
        shared
    }

    const JOBS: &str = r#"
        [[job]]
        name = "fine"
        category = "build"
        command = "echo threads $RAYON_NUM_THREADS {threads} in {repo}; ulimit -v"
        prepare = "echo prepared"
        memory_limit_gb = 2
        [[job]]
        name = "also-fine"
        category = "build"
        command = "true"
        prepare = "echo prepared"
        [[job]]
        name = "broken"
        category = "build"
        command = "exit 3"
        [[job]]
        name = "broken-prepare"
        category = "build"
        command = "echo never"
        prepare = "false"
        [[job]]
        name = "long"
        category = "build"
        command = "sleep 30"
        [[job]]
        name = "stubborn"
        category = "build"
        command = "trap '' TERM; sleep 30"
        [[job]]
        name = "too-slow"
        category = "build"
        command = "sleep 30"
        timeout = "1s"
    "#;

    const LITTLE: &str = r#"
        [[batch]]
        name = "little"
        category = "build"
        command = "echo {model} {budget} > {out}/said.txt; test {model} != slow || sleep 30"
        threads = 1
        [batch.axes]
        model = ["a", "slow"]
        budget = [1, 2]
        [[job]]
        name = "after"
        category = "build"
        command = "true"
    "#;

    /// A batch in the window's queue (SPEC.md, §6b, R3): the cells chosen, its
    /// timeout, its grid; the queue goes on after it; a second time, a cell done
    /// is skipped.
    #[test]
    fn a_batch_in_the_queue_runs_its_cells_chosen_then_the_rest() {
        let places = places("queue-batch");
        let catalogue = Arc::new(jobs(LITTLE));
        let chosen = |cells: &[(&str, &str)]| -> Vec<BTreeMap<String, String>> {
            cells
                .iter()
                .map(|(model, budget)| {
                    [("model".to_string(), model.to_string()), ("budget".to_string(), budget.to_string())].into()
                })
                .collect()
        };
        let target = home(&places);
        let queue_it = |cells: Vec<BTreeMap<String, String>>, after: bool| {
            let catalogue = catalogue.clone();
            let target = target.clone();
            move |queue: &mut Shared| {
                let batch = catalogue.batch("little").unwrap();
                let choice = BatchChoice {
                    catalogue: catalogue.clone(),
                    cells: cells.clone(),
                    only: Vec::new(),
                    timeout: Some(crate::catalogue::Timeout { seconds: 1.0 }),
                    again: false,
                };
                let key = queue.add_batch(batch, choice);
                queue.items.iter_mut().find(|item| item.key == key).unwrap().target = target.clone();
                if after {
                    queue.add(catalogue.job("after").unwrap().clone(), target.clone());
                }
            }
        };
        let shared = run_with(&places, queue_it(chosen(&[("slow", "1"), ("a", "2")]), true));
        let queue = shared.lock().unwrap();
        let states: Vec<&ItemState> = queue.items.iter().map(|item| &item.state).collect();
        assert!(
            matches!(states[0], ItemState::Done { status: Status::Failed { .. }, .. }),
            "a cell timed out: {states:?}"
        );
        assert!(matches!(states[1], ItemState::Done { status: Status::Ok, .. }), "the queue went on: {states:?}");
        let grid = queue.grid.clone().unwrap();
        assert!(grid.ended);
        assert_eq!(grid.cells.len(), 2);
        assert!(matches!(grid.cells[0].state, LiveState::Ended { status: Status::Ok }), "{:?}", grid.cells);
        assert!(matches!(grid.cells[1].state, LiveState::Ended { status: Status::TimedOut }), "{:?}", grid.cells);
        drop(queue);
        let runs = crate::store::History::read(&places.runs()).unwrap().runs;
        let little: Vec<&Run> = runs.iter().filter(|run| run.job == "little").collect();
        assert_eq!(little.len(), 2);
        assert!(little.iter().all(|run| run.comment == "a test" && run.timeout_seconds == Some(1.0)));
        assert_eq!(runs.iter().filter(|run| run.job == "after").count(), 1);
        // Again, the cell done: skipped, nothing recorded, the item ok.
        let shared = run_with(&places, queue_it(chosen(&[("a", "2")]), false));
        let queue = shared.lock().unwrap();
        assert!(matches!(queue.items[0].state, ItemState::Done { status: Status::Ok, .. }));
        assert!(matches!(queue.grid.as_ref().unwrap().cells[0].state, LiveState::Skipped));
        drop(queue);
        assert_eq!(crate::store::History::read(&places.runs()).unwrap().runs.len(), 3);
    }

    /// A queue filled by `fill`, then run to its end.
    fn run_with(places: &Places, fill: impl Fn(&mut Shared)) -> Arc<Mutex<Shared>> {
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            fill(&mut queue);
            queue.start(QueueSettings {
                id: "test".to_string(),
                comment: "a test".to_string(),
                threads: 3,
                grace_seconds: 1,
                on_failure: Some(Policy::Continue),
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, places);
        let begun = Instant::now();
        loop {
            runner.step();
            if shared.lock().unwrap().mode() != Mode::Running && runner.running.is_none() {
                break;
            }
            assert!(begun.elapsed() < Duration::from_secs(30), "the queue took too long");
            std::thread::sleep(Duration::from_millis(20));
        }
        shared
    }

    /// A job past its timeout is ended and recorded `TimedOut`; the queue goes on.
    #[test]
    fn a_job_past_its_timeout_is_timed_out() {
        let places = places("timeout");
        let catalogue = jobs(JOBS);
        run(&places, &catalogue, &["too-slow", "also-fine"], |_| {});
        let runs = History::read(&places.runs()).unwrap().runs;
        assert_eq!(runs[0].status, Status::TimedOut);
        assert_eq!(runs[0].timeout_seconds, Some(1.0));
        assert!(runs[0].seconds.unwrap() < 5.0, "{:?}", runs[0].seconds);
        assert_eq!(runs[1].status, Status::Ok);
        assert_eq!(runs[1].timeout_seconds, None, "a [[job]] has no timeout unless it sets one");
        assert!(runs[1].tools.contains_key("rustc"), "{:?}", runs[1].tools);
        assert!(runs[1].cell.is_none());
    }

    #[test]
    fn a_queue_records_each_run() {
        let places = places("queue");
        let catalogue = jobs(JOBS);
        run(&places, &catalogue, &["fine", "also-fine", "broken", "broken-prepare"], |_| {});
        let history = History::read(&places.runs()).unwrap();
        assert!(history.problems.is_empty(), "{:?}", history.problems);
        let runs = &history.runs;
        assert_eq!(runs.len(), 4);
        let statuses: Vec<String> = runs.iter().map(|run| run.status.text()).collect();
        assert_eq!(statuses, ["ok", "ok", "failed (3)", "failed (1)"]);
        // {repo} kept in the record, filled in the command executed.
        let fine = &runs[0];
        assert_eq!(fine.command, "echo threads $RAYON_NUM_THREADS 1 in {repo}; ulimit -v");
        assert_eq!(fine.checkout, "local");
        assert!(!fine.git.as_ref().unwrap().pushed, "no mirror to say so");
        assert_eq!(fine.environment["RAYON_NUM_THREADS"], "1", "one CPU a job");
        assert_eq!(fine.comment, "a test");
        assert!(fine.seconds.is_some() && fine.git.is_some() && fine.machine.is_some());
        let log = std::fs::read_to_string(places.data.join(&fine.log.as_ref().unwrap().path)).unwrap();
        assert!(log.contains("prepared"), "{log}");
        assert!(log.contains(&format!("threads 1 1 in {}", home(&places))), "{log}");
        assert!(log.contains("2000000"), "the memory cap is ulimit -v 2000000: {log}");
        // The same prepare on the same commit runs once per queue in a local folder, if it is clean.
        let also = runs[1].prepare.as_ref().unwrap();
        let dirty = runs[1].git.as_ref().unwrap().dirty;
        assert_eq!(also.skipped_because.is_some(), !dirty, "{also:?}");
        assert!(runs[3].seconds.is_none(), "the command of a failed prepare does not run");
        assert_eq!(runs[3].prepare.as_ref().unwrap().status, Status::Failed { code: Some(1), signal: None });
        assert!(!places.data.join("state.json").exists(), "nothing is under way any more");
    }

    #[test]
    fn stop_terms_then_kills_and_pauses_the_rest() {
        let places = places("stop");
        let catalogue = jobs(JOBS);
        let begun = Instant::now();
        let shared = run(&places, &catalogue, &["stubborn", "fine"], |queue| {
            let started =
                queue.current.as_ref().is_some_and(|current| current.started.elapsed() > Duration::from_millis(300));
            if started && queue.stop.is_none() {
                queue.stop = Some(Policy::PauseAndAsk);
            }
        });
        // The shell ignores SIGTERM: SIGKILL after the grace of one second.
        assert!(begun.elapsed() >= Duration::from_secs(1) && begun.elapsed() < Duration::from_secs(10));
        let queue = shared.lock().unwrap();
        assert!(matches!(queue.mode(), Mode::Paused(_)), "{:?}", queue.mode());
        assert_eq!(queue.items[1].state, ItemState::Waiting, "the rest waits for Marc");
        let history = History::read(&places.runs()).unwrap();
        assert_eq!(history.runs.len(), 1, "the stopped run is recorded");
        assert_eq!(history.runs[0].status, Status::Stopped);
        let log = std::fs::read_to_string(places.data.join(&history.runs[0].log.as_ref().unwrap().path)).unwrap();
        assert!(log.contains("SIGTERM") && log.contains("SIGKILL"), "{log}");
    }

    #[test]
    fn a_run_left_behind_is_recorded_interrupted() {
        let places = places("recover");
        let catalogue = jobs(JOBS);
        // A queue stopped in the middle of `long`, as if the app had died:
        // its state written, its process group killed behind its back.
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            queue.add(catalogue.job("long").unwrap().clone(), home(&places));
            queue.add(catalogue.job("fine").unwrap().clone(), home(&places));
            queue.start(QueueSettings {
                id: "test".to_string(),
                threads: 2,
                grace_seconds: 1,
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, &places);
        runner.step();
        let mut child = runner.running.as_mut().unwrap().child.take().unwrap();
        let group = child.id() as i32;
        assert!(places.data.join("state.json").exists());
        std::mem::forget(runner);
        kill_group(group, Duration::from_secs(1));
        // Reaped, as init reaps the children of an app that died.
        child.wait().unwrap();
        let mut again = Shared::default();
        recover(&places, Some(&catalogue), &mut again);
        assert!(matches!(again.mode(), Mode::Paused(_)), "{:?}", again.mode());
        assert_eq!(again.items.len(), 1, "fine waits again");
        assert_eq!(again.items[0].job.name, "fine");
        let history = History::read(&places.runs()).unwrap();
        assert_eq!(history.runs.len(), 1);
        assert_eq!(history.runs[0].status, Status::Interrupted);
        assert!(history.runs[0].ended.is_some());
        // The file stays until a runner writes what is left: fine, waiting.
        let again = Arc::new(Mutex::new(again));
        let mut runner = new_runner(&again, &places);
        runner.step();
        let state: State =
            serde_json::from_str(&std::fs::read_to_string(places.data.join("state.json")).unwrap()).unwrap();
        assert!(state.current.is_none());
        assert_eq!(state.items.len(), 1);
        again.lock().unwrap().cancel_waiting(1);
        runner.step();
        assert!(!places.data.join("state.json").exists(), "nothing waits any more");
    }

    /// A monitor that saw a machine busy with something else: one sample far
    /// above the peak, two minutes after it started.
    fn busy_watch() -> Arc<Mutex<Watch>> {
        let point = |foreign: f64| crate::monitor::Point {
            at: Instant::now(),
            cpu: foreign,
            per_thread: Vec::new(),
            ours: 0.0,
            foreign,
            foreign_jobs: None,
            load: [0.2, 0.2, 0.2],
            memory_used: 1,
            memory_total: 2,
            vram: None,
            gpu: None,
        };
        Arc::new(Mutex::new(Watch {
            points: vec![point(60.0)].into(),
            started: Some(Instant::now() - Duration::from_secs(120)),
            ..Watch::default()
        }))
    }

    fn timed_job() -> Catalogue {
        jobs("[[job]]\nname = \"timed\"\ncategory = \"experiment\"\ncommand = \"true\"\ntiming_matters = true\n")
    }

    /// A sample `seconds_ago`, with this foreign CPU on the whole machine and on the job processors.
    fn sample(seconds_ago: u64, foreign: f64, foreign_jobs: f64) -> Point {
        Point {
            at: Instant::now() - Duration::from_secs(seconds_ago),
            cpu: foreign,
            per_thread: Vec::new(),
            ours: 0.0,
            foreign,
            foreign_jobs: Some(foreign_jobs),
            load: [4.0, 0.0, 0.0],
            memory_used: 0,
            memory_total: 1,
            vram: None,
            gpu: None,
        }
    }

    /// The record of one timed job run with job processors: the machine loaded
    /// before the start, then these samples during the command.
    fn timed_run(name: &str, foreign: f64, foreign_jobs: f64) -> (Run, Vec<String>) {
        let places = places(name);
        let catalogue = jobs(
            "[[job]]\nname = \"timed\"\ncategory = \"experiment\"\ncommand = \"sleep 0.4\"\ntiming_matters = true\n",
        );
        // Before the start the job processors were busy, as after a prepare or an earlier load.
        let watch = Arc::new(Mutex::new(Watch {
            points: (1..30).rev().map(|second| sample(second * 2, 60.0, 40.0)).collect(),
            started: Some(Instant::now() - Duration::from_secs(120)),
            ..Watch::default()
        }));
        let calm = Arc::new(Mutex::new(CalmSettings::default()));
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            queue.add(catalogue.job("timed").unwrap().clone(), home(&places));
            queue.start(QueueSettings {
                id: "test".to_string(),
                threads: 1,
                grace_seconds: 1,
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, &places).with_monitor(watch.clone(), calm);
        let begun = Instant::now();
        while shared.lock().unwrap().mode() == Mode::Running || runner.running.is_some() {
            std::thread::sleep(Duration::from_millis(50));
            watch.lock().unwrap().points.push_back(sample(0, foreign, foreign_jobs));
            runner.step();
            assert!(begun.elapsed() < Duration::from_secs(10));
        }
        let run = History::read(&places.runs()).unwrap().runs[0].clone();
        let messages = shared.lock().unwrap().messages.clone();
        (run, messages)
    }

    #[test]
    fn load_before_the_start_or_on_other_processors_does_not_refuse_a_time() {
        let (run, messages) = timed_run("other-processors", 60.0, 0.5);
        assert!(!run.calm.before && run.calm.during && run.calm.timing_valid, "{:?}", run.calm);
        assert!(run.calm.reason.is_empty(), "{}", run.calm.reason);
        assert!(!messages.iter().any(|message| message.contains("will not count")), "{messages:?}");
    }

    #[test]
    fn foreign_load_on_the_job_processors_refuses_a_time() {
        let (run, _) = timed_run("job-processors", 60.0, 40.0);
        assert!(!run.calm.during && !run.calm.timing_valid, "{:?}", run.calm);
        assert!(run.calm.reason.contains("during the run"), "{}", run.calm.reason);
    }

    #[test]
    fn samples_from_before_the_command_do_not_count() {
        let mut watch = Watch::default();
        watch.points.push_back(sample(6, 0.0, 90.0));
        let mut during = During::starting();
        watch.points.push_back(sample(4, 0.0, 90.0));
        during.take(&watch);
        assert!(during.foreign.is_empty(), "a sample that ended before the command");
        watch.points.push_back(sample(0, 0.0, 1.0));
        during.since = Some(Instant::now() - Duration::from_secs(3));
        during.take(&watch);
        assert_eq!(during.foreign, vec![1.0]);
    }

    #[test]
    fn a_job_whose_timing_matters_starts_at_once_by_default_its_time_not_counting() {
        let places = places("calm-at-once");
        let catalogue = timed_job();
        let watch = busy_watch();
        let calm = Arc::new(Mutex::new(CalmSettings::default()));
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            queue.add(catalogue.job("timed").unwrap().clone(), home(&places));
            queue.start(QueueSettings {
                id: "test".to_string(),
                threads: 1,
                grace_seconds: 1,
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, &places).with_monitor(watch, calm);
        let begun = Instant::now();
        while shared.lock().unwrap().mode() == Mode::Running || runner.running.is_some() {
            runner.step();
            assert!(begun.elapsed() < Duration::from_secs(10));
            std::thread::sleep(Duration::from_millis(20));
        }
        let shared = shared.lock().unwrap();
        assert!(shared.waiting_for_calm.is_none(), "it did not wait");
        assert!(
            shared.messages.iter().any(|message| message.contains("its time will not count")),
            "{:?}",
            shared.messages
        );
        let run = &History::read(&places.runs()).unwrap().runs[0];
        assert!(!run.calm.forced && !run.calm.before && !run.calm.timing_valid, "{:?}", run.calm);
        assert!(run.calm.reason.starts_with("not calm at the start"), "{}", run.calm.reason);
    }

    #[test]
    fn a_job_whose_timing_matters_waits_for_calm_when_the_setting_says_so_unless_forced() {
        let places = places("calm");
        let catalogue = timed_job();
        let watch = busy_watch();
        let calm = Arc::new(Mutex::new(CalmSettings { wait: true, ..CalmSettings::default() }));
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            queue.add(catalogue.job("timed").unwrap().clone(), home(&places));
            queue.start(QueueSettings {
                id: "test".to_string(),
                threads: 1,
                grace_seconds: 1,
                ..QueueSettings::default()
            });
        }
        let mut runner = new_runner(&shared, &places).with_monitor(watch.clone(), calm);
        runner.step();
        assert!(runner.running.is_none(), "it waits");
        assert!(shared.lock().unwrap().waiting_for_calm.as_ref().unwrap().contains("waits for a calm machine"));
        shared.lock().unwrap().items[0].forced = true;
        let begun = Instant::now();
        while shared.lock().unwrap().mode() == Mode::Running || runner.running.is_some() {
            runner.step();
            assert!(begun.elapsed() < Duration::from_secs(10));
            std::thread::sleep(Duration::from_millis(20));
        }
        let run = &History::read(&places.runs()).unwrap().runs[0];
        assert!(run.calm.forced && !run.calm.before && !run.calm.timing_valid, "{:?}", run.calm);
        assert!(run.calm.reason.starts_with("started anyway"), "{}", run.calm.reason);
    }

    /// A queue on a reference: the mirror fetched, the commit checked out once,
    /// the prepare done once per checkout, the record naming the reference.
    #[test]
    fn a_queue_on_a_reference_checks_the_commit_out_once() {
        let places = places("reference");
        let seed = crate::mirror::tests::seed();
        let mirror = Mirror::new(&places.data, &seed.to_string_lossy());
        let catalogue = jobs(
            r#"
            [[job]]
            name = "where"
            category = "build"
            command = "git rev-parse HEAD; echo on {ref} at {commit}; cat .lab-prepared"
            prepare = "echo prepared {ref} > prepared.txt"
            checkout = "v0.7.0"
            "#,
        );
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            let job = catalogue.job("where").unwrap().clone();
            queue.add(job.clone(), job.checkout.initial());
            queue.add(job.clone(), "v0.7.0".to_string());
            queue.add(job, "no-such-reference".to_string());
            queue.start(QueueSettings {
                id: "test".to_string(),
                threads: 1,
                grace_seconds: 1,
                on_failure: Some(Policy::Continue),
                ..QueueSettings::default()
            });
        }
        let mut runner =
            Runner::new(shared.clone(), places.clone(), mirror.clone(), machine::machine("test"), Box::new(|| {}));
        let begun = Instant::now();
        loop {
            runner.step();
            if shared.lock().unwrap().mode() != Mode::Running && runner.running.is_none() {
                break;
            }
            assert!(begun.elapsed() < Duration::from_secs(120), "the queue took too long");
            std::thread::sleep(Duration::from_millis(20));
        }
        let shared = shared.lock().unwrap();
        assert!(mirror.exists(), "the mirror was created before the queue");
        assert!(shared.fetched.is_some() && shared.mirror_changes >= 2, "{:?}", shared.fetched);
        let history = History::read(&places.runs()).unwrap();
        assert_eq!(history.runs.len(), 3, "the item on an unknown reference ran on main");
        assert!(
            shared.messages.iter().any(|message| message.contains("no-such-reference") && message.contains("main")),
            "{:?}",
            shared.messages
        );
        assert!(matches!(shared.items[2].state, ItemState::Done { .. }), "{:?}", shared.items[2].state);
        let third = &history.runs[2];
        assert_eq!(third.checkout, "main");
        assert_eq!(third.git.as_ref().unwrap().branch.as_deref(), Some("main"));
        let first = &history.runs[0];
        let git = first.git.as_ref().unwrap();
        assert_eq!(first.checkout, "v0.7.0");
        assert!(git.commit.starts_with("e13fadb") && git.pushed && !git.dirty, "{git:?}");
        assert_eq!(git.branch.as_deref(), Some("v0.7.0"));
        assert_eq!(first.command, "git rev-parse HEAD; echo on v0.7.0 at e13fadb; cat .lab-prepared");
        let checkout = mirror.checkouts.join("e13fadb");
        assert!(checkout.join("prepared.txt").is_file(), "the prepare ran in the checkout");
        assert_eq!(std::fs::read_to_string(checkout.join("prepared.txt")).unwrap(), "prepared v0.7.0\n");
        let log = std::fs::read_to_string(places.data.join(&first.log.as_ref().unwrap().path)).unwrap();
        assert!(log.contains(&format!("on v0.7.0 at e13fadb")) && log.contains("checkout: v0.7.0 at e13fadb"), "{log}");
        assert!(first.prepare.as_ref().unwrap().skipped_because.is_none());
        let second = history.runs[1].prepare.as_ref().unwrap();
        assert!(
            second.skipped_because.as_deref().is_some_and(|why| why.starts_with("done for where on")),
            "{second:?}"
        );
        assert_eq!(mirror.checkouts().len(), 2, "one checkout for the two runs on v0.7.0, one for main");
        let third_log = std::fs::read_to_string(places.data.join(&third.log.as_ref().unwrap().path)).unwrap();
        assert!(
            third_log.contains("reference: no-such-reference") && third_log.contains("checkout: main at"),
            "{third_log}"
        );
        assert_eq!(prepared_in(&checkout, "nothing"), None);
    }

    /// The policy `auto`: the record of each run pushed to this machine's
    /// branch as soon as it is written; a push on request too.
    #[test]
    fn the_memory_is_pushed_after_a_run_when_the_policy_says_so() {
        let places = places("runner-push");
        let mirror = crate::mirror::tests::mirror("runner-push-mirror");
        let remote = crate::mirror::tests::remote_of(&mirror);
        let catalogue = jobs("[[job]]\nname = \"quick\"\ncategory = \"build\"\ncommand = \"true\"\n");
        let shared = Arc::new(Mutex::new(Shared::default()));
        {
            let mut queue = shared.lock().unwrap();
            let job = catalogue.job("quick").unwrap().clone();
            queue.add(job, home(&places));
            queue.start(QueueSettings {
                id: "push".to_string(),
                threads: 1,
                grace_seconds: 1,
                ..QueueSettings::default()
            });
        }
        let mut runner =
            Runner::new(shared.clone(), places.clone(), mirror.clone(), machine::machine("test"), Box::new(|| {}))
                .with_push(Push::Auto, "box".to_string());
        let begun = Instant::now();
        loop {
            runner.step();
            if shared.lock().unwrap().mode() != Mode::Running && runner.running.is_none() {
                break;
            }
            assert!(begun.elapsed() < Duration::from_secs(60), "the queue took too long");
            std::thread::sleep(Duration::from_millis(20));
        }
        let (pushed, messages) = {
            let shared = shared.lock().unwrap();
            (shared.pushed.clone(), shared.messages.clone())
        };
        assert!(messages.is_empty(), "{messages:?}");
        assert_eq!(pushed.unwrap().1, "created lab/runs-box with 1 runs");
        let at_remote = std::process::Command::new("git")
            .args(["-C", &remote.to_string_lossy(), "show", "lab/runs-box:runs.jsonl"])
            .output()
            .unwrap();
        let text = String::from_utf8_lossy(&at_remote.stdout);
        assert_eq!(History::parse(&text).runs.len(), 1, "{text}");
        assert_eq!(crate::machines::unpushed(&places, &mirror, "box").unwrap(), 0);
        // On request, with nothing new, the branch is written again as it is.
        runner.push_memory();
        assert_eq!(shared.lock().unwrap().pushed.clone().unwrap().1, "pushed 1 runs to lab/runs-box");
    }

    #[test]
    fn a_record_that_names_a_local_path_is_kept_apart() {
        let places = places("refused");
        let mut run: Run =
            serde_json::from_str(include_str!("../tests/fixtures/runs.jsonl").lines().next().unwrap()).unwrap();
        run.parameters.insert("export".to_string(), ["", "home", "someone", "export"].join("/"));
        assert!(write_record(&places, &run).unwrap_err().contains("refused.jsonl"));
        assert!(!places.runs().exists());
        assert!(places.data.join("refused.jsonl").exists());
    }
}
