//! The window's side of the service (SPEC.md, §8.6): a thread that receives
//! the snapshots, another that sends what the screens ask, in order. The
//! screens never wait for either.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::{Receiver, Sender, channel};
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Duration, Instant};

use eframe::egui;

use super::App;
use crate::catalogue::{Catalogue, Job, Timeout};
use crate::client::Client;
use crate::home::Places;
use crate::runner::{BatchChoice, Item, ItemState};
use crate::wire::{Asked, AskedBatch, AskedItem, Reply, Request, SeenItem, Snapshot};

/// Between two tries to reach the service.
const AGAIN: Duration = Duration::from_secs(1);
/// Between two tries to start it.
const START_AGAIN: Duration = Duration::from_secs(30);

/// The keys of the draft's items start here: the service's never reach it.
pub(super) const DRAFTS: u64 = 1 << 40;

pub(super) struct Link {
    latest: Arc<Mutex<Option<Snapshot>>>,
    /// Why the service cannot be reached, if it cannot.
    pub lost: Arc<Mutex<Option<String>>>,
    /// What the service refused, for the window alone.
    pub notices: Arc<Mutex<Vec<String>>>,
    requests: Sender<Request>,
    /// Changes of the settings sent and not answered yet.
    settings_sent: Arc<AtomicUsize>,
    places: Places,
    context: egui::Context,
    seen: u64,
    process: u32,
    samples: u64,
}

pub(super) fn held<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

impl Link {
    pub fn new(places: Places, first: Snapshot, context: egui::Context) -> Link {
        let (requests, asked) = channel();
        let link = Link {
            latest: Arc::new(Mutex::new(Some(first))),
            lost: Arc::new(Mutex::new(None)),
            notices: Arc::new(Mutex::new(Vec::new())),
            requests,
            settings_sent: Arc::new(AtomicUsize::new(0)),
            places: places.clone(),
            context: context.clone(),
            seen: 0,
            process: 0,
            samples: 0,
        };
        let (latest, lost, seen_by) = (link.latest.clone(), link.lost.clone(), context.clone());
        let followed = places.clone();
        std::thread::spawn(move || follow(&followed, &latest, &lost, &seen_by));
        let (notices, sent) = (link.notices.clone(), link.settings_sent.clone());
        std::thread::spawn(move || answer(&places, &asked, &notices, &sent, &context));
        link
    }

    /// Asked in order; a refusal becomes a notice.
    pub fn ask(&self, request: Request) {
        if matches!(request, Request::Set { .. }) {
            self.settings_sent.fetch_add(1, Ordering::SeqCst);
        }
        let _ = self.requests.send(request);
    }

    /// A long request (a fetch, a push, a clean): on a thread and a connection of its own.
    pub fn ask_apart(&self, request: Request) {
        let (places, notices, context) = (self.places.clone(), self.notices.clone(), self.context.clone());
        std::thread::spawn(move || {
            // What a fetch or a push has to say, the service shows everyone.
            let shown = matches!(request, Request::Fetch | Request::Push);
            let answer = Client::connect(&places)
                .map_err(|error| (false, error))
                .and_then(|mut client| client.done(&request).map_err(|error| (shown, error)));
            if let Err((false, error)) = answer {
                held(&notices).push(error);
            }
            context.request_repaint();
        });
    }

    pub fn notice(&self, text: String) {
        held(&self.notices).push(text);
    }
}

/// Receives the snapshots for as long as the window lives.
fn follow(places: &Places, latest: &Mutex<Option<Snapshot>>, lost: &Mutex<Option<String>>, context: &egui::Context) {
    let mut started: Option<Instant> = Some(Instant::now());
    loop {
        // A service that ended is started again, but not over and over.
        let may_start = started.is_none_or(|at| at.elapsed() >= START_AGAIN);
        let client = match Client::connect(places) {
            Err(_) if may_start => {
                started = Some(Instant::now());
                Client::connect_or_start(places).map_err(|failure| failure.to_string())
            }
            client => client,
        };
        let error = match client.and_then(Client::subscribe) {
            Ok(mut snapshots) => loop {
                match snapshots.next() {
                    Ok(snapshot) => {
                        *held(latest) = Some(snapshot);
                        *held(lost) = None;
                        context.request_repaint();
                    }
                    Err(error) => break error,
                }
            },
            Err(error) => error,
        };
        *held(lost) = Some(error);
        context.request_repaint();
        std::thread::sleep(AGAIN);
    }
}

/// Sends what the screens ask, one after the other.
fn answer(
    places: &Places,
    asked: &Receiver<Request>,
    notices: &Mutex<Vec<String>>,
    settings_sent: &AtomicUsize,
    context: &egui::Context,
) {
    let mut client: Option<Client> = None;
    while let Ok(request) = asked.recv() {
        let set = matches!(request, Request::Set { .. });
        if client.is_none() {
            client = Client::connect(places).ok();
        }
        let answer = match &mut client {
            Some(client) => client.done(&request),
            None => Err("the service does not answer: nothing was done".to_string()),
        };
        if let Err(error) = answer {
            held(notices).push(error);
            // The connection may be what failed: the next request takes another.
            client = None;
        }
        if set {
            settings_sent.fetch_sub(1, Ordering::SeqCst);
        }
        context.request_repaint();
    }
}

impl App {
    /// The last snapshot taken into what the screens draw, when it is new:
    /// the service's items replaced, the draft kept.
    pub(super) fn take_snapshot(&mut self) {
        let snapshot = match &*held(&self.link.latest) {
            Some(snapshot) if (snapshot.process, snapshot.revision) != (self.link.process, self.link.seen) => {
                snapshot.clone()
            }
            _ => return,
        };
        if snapshot.process != self.link.process {
            // Another service: its keys are its own.
            self.edited.clear();
        }
        self.link.process = snapshot.process;
        self.link.seen = snapshot.revision;
        if self.link.settings_sent.load(Ordering::SeqCst) == 0 {
            self.settings = snapshot.settings.clone();
        }
        if snapshot.samples != self.link.samples
            && let Some(point) = &snapshot.point
        {
            self.link.samples = snapshot.samples;
            self.watch.points.push_back(point.clone());
            while self.watch.points.len() > 600 {
                self.watch.points.pop_front();
            }
        }
        self.watch.heaviest = snapshot.heaviest;
        self.watch.groups = snapshot.groups;
        if let Some(verdict) = snapshot.verdict {
            self.verdict = verdict;
        }
        let catalogue = self.catalogue.as_ref().ok().cloned().map(Arc::new);
        let mut items: Vec<Item> = Vec::new();
        for seen in &snapshot.items {
            let mut item = item_of(seen, catalogue.as_ref());
            // What is being typed stays, unless the item moved on meanwhile.
            if let Some((revision, target, parameters)) = self.edited.get(&seen.key) {
                if *revision == seen.revision && seen.state == ItemState::Waiting {
                    item.target = target.clone();
                    item.parameters = parameters.clone();
                } else {
                    self.edited.remove(&seen.key);
                }
            }
            items.push(item);
        }
        let mut shared = held(&self.shared);
        items.extend(shared.items.drain(..).filter(|item| item.submission == 0));
        shared.items = items;
        shared.queue = snapshot
            .current
            .as_ref()
            .and_then(|current| snapshot.submissions.iter().find(|known| known.id == current.submission))
            .map(|submission| submission.queue.clone())
            .unwrap_or_default();
        shared.submissions = snapshot.submissions;
        shared.current = snapshot.current;
        shared.orphans = snapshot.orphans;
        shared.messages = snapshot.messages;
        shared.waiting_for_calm = snapshot.waiting_for_calm;
        shared.activity = snapshot.activity;
        shared.mirror_changes = snapshot.mirror_changes;
        shared.fetched = snapshot.fetched;
        shared.pushed = snapshot.pushed;
        shared.grid = snapshot.grid;
        shared.desktop = snapshot.desktop;
    }

    /// The settings changed on a screen: told to the service, which keeps them.
    pub(super) fn set_settings(&mut self, change: impl FnOnce(&mut crate::settings::Settings)) {
        let before = self.settings.clone();
        change(&mut self.settings);
        if before != self.settings {
            self.link.ask(Request::Set { before: Box::new(before), after: Box::new(self.settings.clone()) });
        }
    }

    /// The draft, submitted as one: it leaves the window once the service has it.
    pub(super) fn submit(&mut self) {
        let items: Vec<AskedItem> = held(&self.shared)
            .items
            .iter()
            .filter(|item| item.submission == 0)
            .map(|item| AskedItem {
                name: item.job.name.clone(),
                // A batch with a ref axis has no reference of its own.
                target: Some(item.target.clone()),
                parameters: item.parameters.clone(),
                forced: item.forced,
                batch: item.batch.as_ref().map(|choice| AskedBatch {
                    cells: choice.cells.clone(),
                    only: choice.only.clone(),
                    timeout_seconds: choice.timeout.map(|timeout| timeout.seconds),
                    again: choice.again,
                }),
            })
            .collect();
        let queue = self.queue_settings();
        let asked = Request::Submit(Asked {
            origin: "window".to_string(),
            items,
            threads: queue.threads,
            comment: queue.comment,
            papers: queue.papers,
            on_failure: self.settings.on_failure,
            catalogue: crate::headless::given(&self.places),
        });
        match Client::connect(&self.places).and_then(|mut client| client.ask(&asked)) {
            Ok(Reply::Submitted { .. }) => held(&self.shared).items.retain(|item| item.submission != 0),
            Ok(Reply::Error(error)) | Err(error) => self.link.notice(error),
            Ok(other) => self.link.notice(format!("an odd answer: {other:?}")),
        }
    }

    /// What the queue screen did to the items, told to the service: `before`
    /// is each of its waiting items as the screen found it.
    pub(super) fn tell_edits(&mut self, context: &egui::Context, before: &BTreeMap<u64, Item>) {
        let after: Vec<Item> = held(&self.shared).items.clone();
        for item in after.iter().filter(|item| item.submission != 0 && item.state == ItemState::Waiting) {
            let Some(known) = before.get(&item.key) else { continue };
            if known.target != item.target || known.parameters != item.parameters {
                self.edited
                    .entry(item.key)
                    .and_modify(|(_, target, parameters)| {
                        *target = item.target.clone();
                        *parameters = item.parameters.clone();
                    })
                    .or_insert((item.revision, item.target.clone(), item.parameters.clone()));
            }
        }
        // Sent once nothing is being typed any more.
        if context.memory(|memory| memory.focused()).is_none() {
            for (key, (revision, target, parameters)) in std::mem::take(&mut self.edited) {
                self.link.ask(Request::Edit { key, revision, target, parameters });
            }
        }
    }
}

/// An item of the service as the screens draw it, its job found in the
/// window's catalogue; a job it does not know shows by its name alone.
fn item_of(seen: &SeenItem, catalogue: Option<&Arc<Catalogue>>) -> Item {
    let job = catalogue
        .and_then(|catalogue| {
            catalogue.job(&seen.name).cloned().or_else(|| catalogue.batch(&seen.name).map(|batch| batch.job.clone()))
        })
        .unwrap_or_else(|| Job { timing_matters: seen.timing_matters, ..unknown(&seen.name) });
    Item {
        key: seen.key,
        submission: seen.submission,
        revision: seen.revision,
        job,
        parameters: seen.parameters.clone(),
        target: seen.target.clone(),
        state: seen.state.clone(),
        forced: seen.forced,
        batch: seen.batch.as_ref().zip(catalogue).map(|(batch, catalogue)| BatchChoice {
            catalogue: catalogue.clone(),
            cells: batch.cells.clone(),
            only: batch.only.clone(),
            timeout: batch.timeout_seconds.map(|seconds| Timeout { seconds }),
            again: batch.again,
        }),
    }
}

fn unknown(name: &str) -> Job {
    let table: toml::Table =
        format!("name = \"{name}\"\ncategory = \"build\"\ncommand = \"\"").parse().expect("a job of three keys");
    toml::Value::Table(table).try_into().expect("a job of three keys")
}
