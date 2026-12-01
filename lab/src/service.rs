//! `lab serve` (SPEC.md, §8.6): the one process that owns the queue, the
//! runner, the monitor, the mirror, the records and the settings of a folder.
//! Its clients, the command line and the window, ask it over a Unix socket.

use std::collections::BTreeMap;
use std::io::BufReader;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::Path;
use std::process::ExitCode;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Condvar, Mutex, MutexGuard};
use std::time::{Duration, Instant};

use crate::catalogue::{Catalogue, Timeout};
use crate::home::Places;
use crate::mirror::{MAIN, Mirror};
use crate::monitor::Watch;
use crate::runner::{BatchChoice, ItemState, QueueSettings, Runner, Shared, recover};
use crate::settings::{CalmSettings, Policy, Settings};
use crate::wire::{self, Asked, AskedBatch, PROTOCOL, Reply, Request, SeenItem, Snapshot};

/// Without work nor client for that long, the service ends.
const IDLE: Duration = Duration::from_secs(600);
/// How often what changed is looked for.
const LOOK: Duration = Duration::from_millis(150);
/// A client that does not take what it is sent for that long is dropped.
const PATIENCE: Duration = Duration::from_secs(10);

/// Set by SIGTERM and SIGINT: the service ends, the jobs go on (§8.5).
static ENDED: AtomicBool = AtomicBool::new(false);

extern "C" fn on_end(_: nix::libc::c_int) {
    ENDED.store(true, Ordering::SeqCst);
}

fn held<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

/// The catalogue as every side reads it (§2): the file given by hand, else
/// `lab/jobs.toml` at `main` of the mirror, else the clone lab is started in.
pub fn catalogue(places: &Places, mirror: &Mirror, given: Option<&Path>) -> Result<Catalogue, String> {
    if let Some(file) = given.or(places.catalogue.as_deref()) {
        return Catalogue::read(file);
    }
    if mirror.exists()
        && let Some(text) = mirror.show(MAIN, "lab/jobs.toml")
    {
        return Catalogue::parse(&text).map_err(|error| format!("lab/jobs.toml at {MAIN} of the mirror: {error}"));
    }
    match places.catalogue_file() {
        Some(file) => Catalogue::read(&file),
        None => Err("no catalogue: run `lab fetch` first, or give one with --catalogue".to_string()),
    }
}

struct Service {
    places: Places,
    mirror: Mirror,
    shared: Arc<Mutex<Shared>>,
    settings: Mutex<Settings>,
    calm: Arc<Mutex<CalmSettings>>,
    watch: Arc<Mutex<Watch>>,
    samples: Arc<AtomicUsize>,
    /// The last snapshot, its revision moved whenever its text did.
    published: Mutex<(Arc<Snapshot>, String)>,
    changed: Condvar,
    clients: AtomicUsize,
}

/// A client counted for as long as its connection lives.
struct Counted<'a>(&'a AtomicUsize);

impl Drop for Counted<'_> {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

/// Runs the service until nothing needs it; the locks are held by the caller.
pub fn serve(places: Places, messages: Vec<String>) -> ExitCode {
    let settings = match Settings::load(&places.settings()) {
        Ok(settings) => settings,
        Err(error) => {
            eprintln!("lab: {error}: the default settings");
            Settings::default()
        }
    };
    // Safety: the handlers only store a flag.
    unsafe {
        use nix::sys::signal::{SigHandler, Signal, signal};
        let _ = signal(Signal::SIGTERM, SigHandler::Handler(on_end));
        let _ = signal(Signal::SIGINT, SigHandler::Handler(on_end));
        let _ = signal(Signal::SIGHUP, SigHandler::SigIgn);
        let _ = signal(Signal::SIGPIPE, SigHandler::SigIgn);
    }
    // The folder is ours: a socket there is what a dead service left.
    let path = wire::socket(&places);
    let _ = std::fs::remove_file(&path);
    let bound = UnixListener::bind(&path).and_then(|listener| {
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
        listener.set_nonblocking(true)?;
        Ok(listener)
    });
    let listener = match bound {
        Ok(listener) => listener,
        Err(error) => {
            eprintln!("lab: {}: {error}", path.display());
            return ExitCode::FAILURE;
        }
    };
    let mirror = Mirror::new(&places.data, &settings.remote);
    let known = catalogue(&places, &mirror, None);
    let mut shared = Shared::default();
    recover(&places, known.as_ref().ok(), &mut shared);
    shared.messages.extend(messages);
    let shared = Arc::new(Mutex::new(shared));
    let watch = Arc::new(Mutex::new(Watch::default()));
    let calm = Arc::new(Mutex::new(settings.calm.clone()));
    let samples = Arc::new(AtomicUsize::new(0));
    let period = Duration::from_secs(u64::from(settings.sample_seconds.clamp(1, 5)));
    let counted = samples.clone();
    let sampled = Box::new(move || {
        counted.fetch_add(1, Ordering::SeqCst);
    });
    crate::monitor::spawn(watch.clone(), calm.clone(), period, sampled);
    let machine = crate::machine::machine(&settings.machine_label);
    Runner::new(shared.clone(), places.clone(), mirror.clone(), machine, Box::new(|| {}))
        .with_monitor(watch.clone(), calm.clone())
        .with_push(settings.push, settings.machine.clone())
        .spawn();
    let first = Arc::new(Snapshot {
        revision: 0,
        process: std::process::id(),
        items: Vec::new(),
        submissions: Vec::new(),
        current: None,
        stopping: false,
        orphans: Vec::new(),
        messages: Vec::new(),
        waiting_for_calm: None,
        activity: None,
        mirror_changes: 0,
        fetched: None,
        pushed: None,
        grid: None,
        desktop: None,
        settings: settings.clone(),
        verdict: None,
        point: None,
        samples: 0,
        heaviest: Vec::new(),
        groups: Vec::new(),
    });
    let service = Arc::new(Service {
        places,
        mirror,
        shared,
        settings: Mutex::new(settings),
        calm,
        watch,
        samples,
        published: Mutex::new((first, String::new())),
        changed: Condvar::new(),
        clients: AtomicUsize::new(0),
    });
    service.publish();
    eprintln!("lab: serving {}", service.places.data.display());
    let mut needed = Instant::now();
    while !ENDED.load(Ordering::SeqCst) {
        loop {
            match listener.accept() {
                Ok((stream, _)) => {
                    service.clients.fetch_add(1, Ordering::SeqCst);
                    let service = service.clone();
                    std::thread::spawn(move || {
                        let _counted = Counted(&service.clients);
                        service.converse(stream);
                    });
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => break,
                Err(error) => {
                    eprintln!("lab: {error}");
                    break;
                }
            }
        }
        service.publish();
        let busy = {
            let shared = held(&service.shared);
            shared.running() || shared.mode() != crate::runner::Mode::Idle || shared.activity.is_some()
        };
        if busy || service.clients.load(Ordering::SeqCst) > 0 {
            needed = Instant::now();
        }
        if needed.elapsed() >= IDLE {
            break;
        }
        std::thread::sleep(LOOK);
    }
    let _ = std::fs::remove_file(&path);
    ExitCode::SUCCESS
}

impl Service {
    fn lock(&self) -> MutexGuard<'_, Shared> {
        held(&self.shared)
    }

    /// The snapshot taken again; its revision moves when it differs.
    fn publish(&self) {
        let mut snapshot = {
            let settings = held(&self.settings).clone();
            let watch = crate::monitor::lock(&self.watch);
            let verdict = Some(watch.verdict(&settings.calm));
            let (point, heaviest, groups) = (watch.latest().cloned(), watch.heaviest.clone(), watch.groups.clone());
            drop(watch);
            let shared = self.lock();
            Snapshot {
                revision: 0,
                process: std::process::id(),
                items: shared
                    .items
                    .iter()
                    .filter(|item| item.submission != 0)
                    .map(|item| SeenItem {
                        key: item.key,
                        submission: item.submission,
                        revision: item.revision,
                        name: item.job.name.clone(),
                        timing_matters: item.job.timing_matters,
                        parameters: item.parameters.clone(),
                        target: item.target.clone(),
                        state: item.state.clone(),
                        forced: item.forced,
                        batch: item.batch.as_ref().map(|choice| AskedBatch {
                            cells: choice.cells.clone(),
                            only: choice.only.clone(),
                            timeout_seconds: choice.timeout.map(|timeout| timeout.seconds),
                            again: choice.again,
                        }),
                    })
                    .collect(),
                submissions: shared.submissions.clone(),
                current: shared.current.clone(),
                stopping: shared.stop.is_some(),
                orphans: shared.orphans.clone(),
                messages: shared.messages.clone(),
                waiting_for_calm: shared.waiting_for_calm.clone(),
                activity: shared.activity.clone(),
                mirror_changes: shared.mirror_changes,
                fetched: shared.fetched.clone(),
                pushed: shared.pushed.clone(),
                grid: shared.grid.clone(),
                desktop: shared.desktop.clone(),
                settings,
                verdict,
                point,
                samples: self.samples.load(Ordering::SeqCst) as u64,
                heaviest,
                groups,
            }
        };
        let text = serde_json::to_string(&snapshot).unwrap_or_default();
        let mut published = held(&self.published);
        if published.1 != text {
            snapshot.revision = published.0.revision + 1;
            *published = (Arc::new(snapshot), text);
            self.changed.notify_all();
        }
    }

    fn snapshot(&self) -> Reply {
        self.publish();
        Reply::Snapshot(Box::new((*held(&self.published).0).clone()))
    }

    fn converse(&self, mut stream: UnixStream) {
        let _ = stream.set_nonblocking(false);
        let _ = stream.set_write_timeout(Some(PATIENCE));
        let Ok(reading) = stream.try_clone() else { return };
        let mut reader = BufReader::new(reading);
        let mut greeted = false;
        loop {
            let request = match wire::receive::<Request>(&mut reader) {
                Ok(Some(request)) => request,
                Ok(None) => return,
                Err(error) => {
                    let _ = wire::send(&mut stream, &Reply::Error(error));
                    return;
                }
            };
            let reply = match request {
                Request::Hello { protocol } if protocol == PROTOCOL => {
                    greeted = true;
                    Reply::Welcome { protocol: PROTOCOL, process: std::process::id() }
                }
                Request::Hello { protocol } => Reply::Error(format!(
                    "this lab speaks protocol {protocol}, the service {PROTOCOL}: it was installed at another time. \
                     Once nothing runs, end it (kill {}) and start again",
                    std::process::id()
                )),
                _ if !greeted => Reply::Error("the first message is Hello".to_string()),
                Request::Subscribe => return self.stream(stream),
                request => self.answer(request),
            };
            let refused = !greeted;
            if wire::send(&mut stream, &reply).is_err() || refused {
                return;
            }
        }
    }

    /// Every snapshot, as it changes, until the client leaves.
    fn stream(&self, mut stream: UnixStream) {
        let mut sent = None;
        loop {
            let snapshot = {
                let mut published = held(&self.published);
                let begun = Instant::now();
                while Some(published.0.revision) == sent && begun.elapsed() < Duration::from_secs(1) {
                    published = self
                        .changed
                        .wait_timeout(published, Duration::from_secs(1))
                        .unwrap_or_else(|poisoned| poisoned.into_inner())
                        .0;
                }
                published.0.clone()
            };
            if Some(snapshot.revision) == sent {
                // Nothing new: has the client left?
                let mut byte = [0u8; 1];
                let _ = stream.set_nonblocking(true);
                let gone = matches!(std::io::Read::read(&mut stream, &mut byte), Ok(0));
                let _ = stream.set_nonblocking(false);
                if gone {
                    return;
                }
                continue;
            }
            sent = Some(snapshot.revision);
            if wire::send(&mut stream, &Reply::Snapshot(Box::new((*snapshot).clone()))).is_err() {
                return;
            }
        }
    }

    fn answer(&self, request: Request) -> Reply {
        let done = |()| Reply::Done(String::new());
        let reply = match request {
            Request::Hello { .. } | Request::Subscribe => Reply::Error("not here".to_string()),
            Request::Snapshot => return self.snapshot(),
            Request::Submit(asked) => self.submit(asked).unwrap_or_else(Reply::Error),
            Request::Stop { submission, then } => self.stop(submission, then).map_or_else(Reply::Error, Reply::Done),
            Request::Cancel { key, revision } => {
                self.edit(key, revision, |shared, index| shared.items[index].state = ItemState::Cancelled)
            }
            Request::Move { key, revision, to } => self.move_item(key, revision, to),
            Request::Edit { key, revision, target, parameters } => self.edit(key, revision, |shared, index| {
                shared.items[index].target = target;
                shared.items[index].parameters = parameters;
            }),
            Request::Force { key } => {
                let mut shared = self.lock();
                match shared.items.iter_mut().find(|item| item.key == key && item.state == ItemState::Waiting) {
                    Some(item) => {
                        item.forced = true;
                        Reply::Done(String::new())
                    }
                    None => Reply::Stale("the item does not wait any more".to_string()),
                }
            }
            Request::Pause { submission } => {
                let mut shared = self.lock();
                shared.pause(submission, "Paused by hand.");
                shared.waiting_for_calm = None;
                done(())
            }
            Request::Resume { submission } => {
                let mut shared = self.lock();
                match shared.submissions.iter_mut().find(|known| known.id == submission) {
                    Some(known) => {
                        known.paused = None;
                        done(())
                    }
                    None => Reply::Error(format!("no submission {submission}")),
                }
            }
            Request::CancelRest { submission } => {
                self.lock().cancel_waiting(submission);
                done(())
            }
            Request::Decide { run, decision } => {
                let mut shared = self.lock();
                match shared.orphans.iter_mut().find(|orphan| orphan.run.id == run) {
                    Some(orphan) => {
                        orphan.decision = Some(decision);
                        done(())
                    }
                    None => Reply::Stale(format!("{run} ended already")),
                }
            }
            Request::ClearFinished => {
                let mut shared = self.lock();
                shared.items.retain(|item| matches!(item.state, ItemState::Waiting | ItemState::Running));
                let kept: Vec<u64> = shared.items.iter().map(|item| item.submission).collect();
                shared.submissions.retain(|submission| kept.contains(&submission.id));
                done(())
            }
            Request::DismissMessages => {
                self.lock().messages.clear();
                done(())
            }
            Request::Fetch => self.fetch(),
            Request::Push => self.push(),
            Request::Report { batch, launch, reference, catalogue: given } => self
                .report(&batch, launch.as_deref(), reference.as_deref(), given.as_deref())
                .unwrap_or_else(Reply::Error),
            Request::EditRecord { run, before } => {
                match crate::store::replace_if(&self.places.runs(), &run, before.as_ref()) {
                    Ok(true) => done(()),
                    Ok(false) => Reply::Stale(format!("{} was edited meanwhile: nothing was saved", run.id)),
                    Err(error) => Reply::Error(error),
                }
            }
            Request::AddRecord { run } => {
                crate::runner::write_record(&self.places, &run).map_or_else(Reply::Error, done)
            }
            Request::Clean { paths } => self.clean(&paths).map_or_else(Reply::Error, Reply::Done),
            Request::Set { before, after } => {
                let mut settings = held(&self.settings);
                if *settings != *before {
                    Reply::Stale("the settings were changed meanwhile: nothing was saved".to_string())
                } else {
                    match after.save(&self.places.settings()) {
                        Ok(()) => {
                            *held(&self.calm) = after.calm.clone();
                            *settings = *after;
                            done(())
                        }
                        Err(error) => Reply::Error(error),
                    }
                }
            }
        };
        self.publish();
        reply
    }

    fn submit(&self, asked: Asked) -> Result<Reply, String> {
        let catalogue = Arc::new(catalogue(&self.places, &self.mirror, asked.catalogue.as_deref())?);
        // Every name looked up before anything is queued: all of it, or nothing.
        for item in &asked.items {
            if catalogue.job(&item.name).is_none() && catalogue.batch(&item.name).is_none() {
                return Err(format!("no job nor batch named {} in the catalogue", item.name));
            }
        }
        if asked.items.is_empty() {
            return Err("nothing to run".to_string());
        }
        let grace_seconds = held(&self.settings).stop_grace_seconds;
        let mut shared = self.lock();
        let mut keys = Vec::new();
        for item in asked.items {
            let key = match catalogue.job(&item.name) {
                Some(job) => shared.add(job.clone(), job.checkout.initial()),
                None => {
                    let batch = catalogue.batch(&item.name).expect("looked up above");
                    let chosen = item.batch.unwrap_or_default();
                    let choice = BatchChoice {
                        catalogue: catalogue.clone(),
                        cells: chosen.cells,
                        only: chosen.only,
                        timeout: chosen.timeout_seconds.map(|seconds| Timeout { seconds }),
                        again: chosen.again,
                    };
                    shared.add_batch(batch, choice)
                }
            };
            let added = shared.items.iter_mut().find(|added| added.key == key).expect("just added");
            if let Some(target) = item.target {
                added.target = target;
            }
            if !item.parameters.is_empty() {
                added.parameters = item.parameters;
            }
            added.forced = item.forced;
            keys.push(key);
        }
        let queue = QueueSettings {
            id: chrono::Local::now().format("%Y%m%d-%H%M%S").to_string(),
            comment: asked.comment,
            papers: asked.papers,
            threads: asked.threads.max(1),
            on_failure: Some(asked.on_failure),
            grace_seconds,
        };
        let submission = shared.submit(&asked.origin, queue);
        Ok(Reply::Submitted { submission, keys })
    }

    fn stop(&self, submission: Option<u64>, then: Policy) -> Result<String, String> {
        let mut shared = self.lock();
        let current = shared.current.as_ref().map(|current| current.submission);
        // An item taken but not begun yet (a fetch, a checkout) is of a submission too.
        let taken = shared.items.iter().find(|item| item.state == ItemState::Running).map(|item| item.submission);
        let running = current.or(taken);
        let target = submission.or(running).ok_or("nothing runs")?;
        if shared.submission(target).is_none() {
            return Err(format!("no submission {target}"));
        }
        let hit = running == Some(target);
        if hit {
            shared.stop = Some(then);
        }
        match then {
            Policy::CancelTheRest => shared.cancel_waiting(target),
            Policy::PauseAndAsk if !hit => shared.pause(target, "Paused by hand."),
            _ => {}
        }
        Ok(if hit { "stopping".to_string() } else { "it was not running".to_string() })
    }

    /// `change` made on a waiting item, if it is still as the client saw it.
    fn edit(&self, key: u64, revision: u64, change: impl FnOnce(&mut Shared, usize)) -> Reply {
        let mut shared = self.lock();
        match shared.items.iter().position(|item| item.key == key) {
            Some(index)
                if shared.items[index].revision == revision && shared.items[index].state == ItemState::Waiting =>
            {
                shared.items[index].revision += 1;
                change(&mut shared, index);
                Reply::Done(String::new())
            }
            _ => Reply::Stale("the item changed or started meanwhile: nothing was done".to_string()),
        }
    }

    fn move_item(&self, key: u64, revision: u64, to: u64) -> Reply {
        let place = {
            let shared = self.lock();
            let of = |key: u64| shared.items.iter().find(|item| item.key == key);
            match (of(key), of(to)) {
                (Some(item), Some(other))
                    if item.submission == other.submission && other.state == ItemState::Waiting =>
                {
                    shared.items.iter().position(|item| item.key == to)
                }
                _ => return Reply::Error("an item moves among the waiting ones of its submission".to_string()),
            }
        };
        self.edit(key, revision, |shared, index| {
            let item = shared.items.remove(index);
            let place = place.unwrap_or(index).min(shared.items.len());
            shared.items.insert(place, item);
        })
    }

    fn fetch(&self) -> Reply {
        let what = if self.mirror.exists() { "fetching" } else { "creating the mirror" };
        self.lock().activity = Some(what.to_string());
        self.publish();
        let result = self.mirror.fetch(self.places.seed().as_deref());
        let machines = crate::machines::refresh(&self.places, &self.mirror);
        let mut shared = self.lock();
        shared.activity = None;
        shared.mirror_changes += 1;
        if let Err(error) = machines {
            shared.messages.push(format!("machines: {error}"));
        }
        match result {
            Ok(said) => {
                shared.fetched = Some((chrono::Local::now(), said.clone()));
                Reply::Done(said)
            }
            Err(error) => {
                shared.messages.push(format!("mirror: {error}"));
                Reply::Error(error)
            }
        }
    }

    fn push(&self) -> Reply {
        let machine = held(&self.settings).machine.clone();
        self.lock().activity = Some("pushing".to_string());
        self.publish();
        let result = crate::machines::push(&self.places, &self.mirror, &machine);
        let mut shared = self.lock();
        shared.activity = None;
        shared.mirror_changes += 1;
        match result {
            Ok(said) => {
                shared.pushed = Some((chrono::Local::now(), said.clone()));
                Reply::Done(said)
            }
            Err(error) => {
                shared.messages.push(format!("push: {error}"));
                Reply::Error(error)
            }
        }
    }

    fn report(
        &self,
        batch: &str,
        launch: Option<&str>,
        reference: Option<&str>,
        given: Option<&Path>,
    ) -> Result<Reply, String> {
        let catalogue = catalogue(&self.places, &self.mirror, given)?;
        let batch = catalogue.batch(batch).ok_or(format!("no batch named {batch} in the catalogue"))?;
        let threads = held(&self.settings).threads;
        let made = crate::report::make(&self.places, &self.mirror, batch, launch, reference, threads)?;
        Ok(Reply::Report { table: crate::report::table(&made), folder: made.folder, ok: made.ok })
    }

    /// Checkouts of the mirror removed, while nothing runs nor starts.
    fn clean(&self, paths: &[std::path::PathBuf]) -> Result<String, String> {
        {
            let mut shared = self.lock();
            if shared.cleaning || shared.running() || shared.mode() == crate::runner::Mode::Running {
                return Err("something runs: the checkouts are cleaned once nothing does".to_string());
            }
            shared.cleaning = true;
        }
        let known: BTreeMap<_, _> =
            self.mirror.checkouts().into_iter().map(|checkout| (checkout.path, checkout.head)).collect();
        let mut errors = Vec::new();
        for path in paths {
            match known.contains_key(path) {
                true => errors.extend(self.mirror.remove_checkout(path).err()),
                false => errors.push(format!("{}: not a checkout of the mirror", path.display())),
            }
        }
        let mut shared = self.lock();
        shared.cleaning = false;
        shared.mirror_changes += 1;
        if errors.is_empty() { Ok(format!("{} checkouts removed", paths.len())) } else { Err(errors.join("; ")) }
    }
}
