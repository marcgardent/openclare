//! The command line (SPEC.md, §8.6, §14): a client of the service. `lab run`
//! submits one job or batch, follows its log and exits with its status; the
//! others ask, or say where things stand. Nothing is written here.

use std::io::{Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc;
use std::time::Duration;

use nix::sys::signal::{SigHandler, Signal, signal};

use crate::client::{Client, Failure};
use crate::home::Places;
use crate::mirror::Mirror;
use crate::model::Status;
use crate::runner::{ItemState, OrphanDecision, State};
use crate::settings::{Policy, Push, Settings};
use crate::store::History;
use crate::wire::{Asked, AskedBatch, AskedItem, Reply, Request, Snapshot};

/// What `lab run` was asked.
pub struct RunArguments {
    pub job: String,
    pub reference: Option<String>,
    /// Start although the job processors are not free, when the `wait` calm
    /// setting makes a timed job wait: the time will not count.
    pub force: bool,
    /// Return once the run is queued.
    pub detach: bool,
    pub threads: Option<u32>,
    /// Push the live memory to this machine's branch after the run, whatever the setting.
    pub push: bool,
    /// Of a batch: the axes kept to some of their values (SPEC.md, §6b).
    pub only: Vec<(String, Vec<String>)>,
    /// The timeout of each job, replaced for this launch.
    pub timeout: Option<crate::catalogue::Timeout>,
    /// Of a batch: run again the jobs already done (SPEC.md, §6b, R3).
    pub again: bool,
}

/// Set by the SIGINT handler: the submission is stopped and recorded, then lab exits.
static INTERRUPTED: AtomicBool = AtomicBool::new(false);

extern "C" fn on_interrupt(_: nix::libc::c_int) {
    INTERRUPTED.store(true, Ordering::SeqCst);
}

fn settings(places: &Places) -> Settings {
    Settings::load(&places.settings()).unwrap_or_else(|error| {
        eprintln!("lab: {error}: the default settings");
        Settings::default()
    })
}

/// The service, started if there is none; else what to exit with.
fn service(places: &Places) -> Result<Client, ExitCode> {
    Client::connect_or_start(places).map_err(|failure| {
        eprintln!("lab: {failure}");
        match failure {
            Failure::Held(_) => ExitCode::from(crate::HELD),
            Failure::Other(_) => ExitCode::FAILURE,
        }
    })
}

/// One request, what it did on stdout.
fn one(places: &Places, request: Request) -> ExitCode {
    let mut client = match service(places) {
        Ok(client) => client,
        Err(code) => return code,
    };
    match client.done(&request) {
        Ok(said) => {
            if !said.is_empty() {
                println!("{said}");
            }
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("lab: {error}");
            ExitCode::FAILURE
        }
    }
}

/// `lab fetch`: the mirror created if need be, then fetched, and the other
/// machines' memories read (SPEC.md, §4b).
pub fn fetch(places: &Places) -> ExitCode {
    one(places, Request::Fetch)
}

/// `lab push`: the mirror fetched, then the live memory pushed to this
/// machine's branch (SPEC.md, §4b), whatever the `push` setting says.
pub fn push(places: &Places) -> ExitCode {
    let mut client = match service(places) {
        Ok(client) => client,
        Err(code) => return code,
    };
    for request in [Request::Fetch, Request::Push] {
        match client.done(&request) {
            Ok(said) => println!("{said}"),
            Err(error) => {
                eprintln!("lab: {error}");
                return ExitCode::FAILURE;
            }
        }
    }
    ExitCode::SUCCESS
}

/// `lab report <batch>` (SPEC.md, §6b, R4).
pub fn report(places: &Places, batch: &str, launch: Option<&str>, reference: Option<&str>) -> ExitCode {
    let mut client = match service(places) {
        Ok(client) => client,
        Err(code) => return code,
    };
    let request = Request::Report {
        batch: batch.to_string(),
        launch: launch.map(str::to_string),
        reference: reference.map(str::to_string),
        catalogue: given(places),
    };
    match client.ask(&request) {
        Ok(Reply::Report { folder, ok, table }) => {
            println!("{table}");
            eprintln!("lab: the report and its records in {}", folder.display());
            if ok { ExitCode::SUCCESS } else { ExitCode::from(1) }
        }
        Ok(Reply::Error(error)) | Err(error) => {
            eprintln!("lab: {error}");
            ExitCode::from(2)
        }
        Ok(other) => {
            eprintln!("lab: an odd answer: {other:?}");
            ExitCode::FAILURE
        }
    }
}

/// The catalogue given by hand, by a path the service understands too.
pub fn given(places: &Places) -> Option<PathBuf> {
    places.catalogue.as_ref().map(|file| std::path::absolute(file).unwrap_or_else(|_| file.clone()))
}

/// `lab stop [<submission>] [--rest pause|cancel]`.
pub fn stop(places: &Places, submission: Option<u64>) -> ExitCode {
    one(places, Request::Stop { submission, then: Policy::CancelTheRest })
}

pub fn pause(places: &Places, submission: u64) -> ExitCode {
    one(places, Request::Pause { submission })
}

pub fn resume(places: &Places, submission: u64) -> ExitCode {
    one(places, Request::Resume { submission })
}

/// `lab orphan wait|kill`: what to do with what a dead service left running.
pub fn orphan(places: &Places, decision: OrphanDecision) -> ExitCode {
    let mut client = match service(places) {
        Ok(client) => client,
        Err(code) => return code,
    };
    let orphans = match client.snapshot() {
        Ok(snapshot) => snapshot.orphans,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::FAILURE;
        }
    };
    if orphans.is_empty() {
        println!("nothing was left running");
    }
    for orphan in orphans {
        match client.done(&Request::Decide { run: orphan.run.id.clone(), decision }) {
            Ok(_) => println!(
                "{}: {}",
                orphan.run.id,
                if decision == OrphanDecision::Wait { "waiting for it" } else { "killed" }
            ),
            Err(error) => eprintln!("lab: {error}"),
        }
    }
    ExitCode::SUCCESS
}

/// `lab queue`: every submission and its items, as the service has them.
pub fn queue(places: &Places) -> ExitCode {
    let snapshot = match Client::connect(places).and_then(|mut client| client.snapshot()) {
        Ok(snapshot) => snapshot,
        Err(_) if crate::lock::holder(places).is_none() => {
            if places.data.join("state.json").exists() {
                println!(
                    "no service runs, and the last one left work: `lab resume`, `lab orphan` or the window start it"
                );
            } else {
                println!("no service runs: nothing is queued");
            }
            return ExitCode::SUCCESS;
        }
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::FAILURE;
        }
    };
    for orphan in &snapshot.orphans {
        println!(
            "{} still runs from a service that ended (process group {}): `lab orphan wait` or `lab orphan kill`",
            orphan.run.id, orphan.group
        );
    }
    for submission in &snapshot.submissions {
        let state = submission.paused.as_ref().map(|why| format!(" · paused: {why}")).unwrap_or_default();
        println!("{} from {}, {} threads{state}", submission.id, submission.origin, submission.queue.threads);
        for item in snapshot.items.iter().filter(|item| item.submission == submission.id) {
            let said = match &item.state {
                ItemState::Waiting => "waiting".to_string(),
                ItemState::Running => "running".to_string(),
                ItemState::Cancelled => "cancelled".to_string(),
                ItemState::Done { status, run, .. } => format!("{} · {run}", status.text()),
            };
            println!("    {} on {} · {said}", item.name, item.target);
        }
    }
    if snapshot.submissions.is_empty() && snapshot.orphans.is_empty() {
        println!("nothing is queued");
    }
    ExitCode::SUCCESS
}

/// `lab log`: the end of the log of what runs, as it is now.
pub fn log(places: &Places) -> ExitCode {
    match Client::connect(places).and_then(|mut client| client.snapshot()) {
        Ok(Snapshot { current: Some(current), .. }) => {
            for line in crate::files::tail(&current.log, 200) {
                println!("{line}");
            }
            ExitCode::SUCCESS
        }
        _ => {
            eprintln!("lab: nothing runs");
            ExitCode::FAILURE
        }
    }
}

/// A log printed as it grows.
#[derive(Default)]
struct Follow {
    file: Option<(PathBuf, std::fs::File)>,
}

impl Follow {
    fn step(&mut self, path: Option<&Path>) {
        if let Some(path) = path
            && self.file.as_ref().is_none_or(|(known, _)| known != path)
        {
            self.rest();
            self.file = std::fs::File::open(path).ok().map(|file| (path.to_path_buf(), file));
        }
        self.rest();
    }

    fn rest(&mut self) {
        let Some((_, file)) = &mut self.file else { return };
        let mut bytes = Vec::new();
        let here = file.stream_position().unwrap_or(0);
        if file.seek(SeekFrom::Start(here)).is_ok() && file.read_to_end(&mut bytes).is_ok() {
            let mut stdout = std::io::stdout();
            let _ = stdout.write_all(&bytes);
            let _ = stdout.flush();
        }
    }
}

/// `lab run`: one job or batch submitted, its log on stdout, its status the exit code.
pub fn run(places: &Places, arguments: RunArguments) -> ExitCode {
    let mut client = match service(places) {
        Ok(client) => client,
        Err(code) => return code,
    };
    let before = match client.snapshot() {
        Ok(snapshot) => snapshot,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::FAILURE;
        }
    };
    let settings = before.settings.clone();
    let mirror = Mirror::new(&places.data, &settings.remote);
    let catalogue = match crate::service::catalogue(places, &mirror, None) {
        Ok(catalogue) => catalogue,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::from(2);
        }
    };
    let threads = arguments.threads.unwrap_or(settings.threads);
    let item = match asked(&catalogue, &arguments) {
        Ok(item) => item,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::from(2);
        }
    };
    let request = Request::Submit(Asked {
        origin: "cli".to_string(),
        items: vec![item],
        threads,
        comment: String::new(),
        papers: Vec::new(),
        on_failure: Policy::CancelTheRest,
        catalogue: given(places),
    });
    // Subscribed before it is submitted: nothing of it is missed.
    let mut follower = match service(places) {
        Ok(follower) => follower,
        Err(code) => return code,
    };
    // Safety: the handler only stores a flag.
    unsafe {
        let _ = signal(Signal::SIGINT, SigHandler::Handler(on_interrupt));
        let _ = signal(Signal::SIGTERM, SigHandler::Handler(on_interrupt));
    }
    let (submission, key) = match client.ask(&request) {
        Ok(Reply::Submitted { submission, keys }) => (submission, keys[0]),
        Ok(Reply::Error(error)) | Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::from(2);
        }
        Ok(other) => {
            eprintln!("lab: an odd answer: {other:?}");
            return ExitCode::FAILURE;
        }
    };
    eprintln!("lab: {}, {threads} threads · submission {submission}", arguments.job);
    if arguments.detach {
        return ExitCode::SUCCESS;
    }
    let (sender, snapshots) = mpsc::channel();
    let latest = match follower.snapshot().and_then(|first| follower.subscribe().map(|next| (first, next))) {
        Ok((first, mut next)) => {
            std::thread::spawn(move || {
                loop {
                    let snapshot = next.next();
                    let ended = snapshot.is_err();
                    if sender.send(snapshot).is_err() || ended {
                        return;
                    }
                }
            });
            first
        }
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::FAILURE;
        }
    };
    let mut said: Vec<String> = before.messages.clone();
    let mut follow = Follow::default();
    let mut stopping = false;
    let mut snapshot = latest;
    let state = loop {
        for line in snapshot
            .messages
            .iter()
            .cloned()
            .chain(snapshot.activity.clone())
            .chain(snapshot.waiting_for_calm.clone())
            .chain(ahead(&snapshot, key))
        {
            if !said.contains(&line) {
                eprintln!("lab: {line}");
                said.push(line);
            }
        }
        let current = snapshot.current.as_ref().filter(|current| current.key == key);
        follow.step(current.map(|current| current.whole.as_path()));
        match snapshot.items.iter().find(|item| item.key == key).map(|item| &item.state) {
            Some(ItemState::Waiting | ItemState::Running) => {}
            // Cleared from the queue by the other side, once over.
            None => break None,
            Some(state) => break Some(state.clone()),
        }
        if INTERRUPTED.swap(false, Ordering::SeqCst) && !stopping {
            stopping = true;
            eprintln!("lab: interrupted: stopping it, SIGTERM then SIGKILL after {} s", settings.stop_grace_seconds);
            if let Err(error) =
                client.done(&Request::Stop { submission: Some(submission), then: Policy::CancelTheRest })
            {
                eprintln!("lab: {error}");
            }
        }
        match snapshots.recv_timeout(Duration::from_millis(200)) {
            Ok(Ok(next)) => snapshot = next,
            Ok(Err(error)) => {
                eprintln!("lab: {error}; what it ran goes on: `lab queue`");
                return ExitCode::FAILURE;
            }
            Err(mpsc::RecvTimeoutError::Timeout) => {}
            Err(mpsc::RecvTimeoutError::Disconnected) => return ExitCode::FAILURE,
        }
    };
    follow.rest();
    let code = match state {
        Some(ItemState::Done { run, status, seconds }) => {
            let time =
                seconds.map(|seconds| format!(" in {}", crate::model::duration_text(seconds))).unwrap_or_default();
            eprintln!("lab: {} {}{time} · run {run}", arguments.job, status.text());
            match status {
                Status::Ok => ExitCode::SUCCESS,
                Status::Failed { code: Some(code), .. } => ExitCode::from(code.clamp(1, 255) as u8),
                _ => ExitCode::FAILURE,
            }
        }
        _ => {
            eprintln!("lab: {} did not run, or was cleared from the queue", arguments.job);
            ExitCode::FAILURE
        }
    };
    if arguments.push && settings.push != Push::Auto {
        match client.done(&Request::Push) {
            Ok(said) => eprintln!("lab: {said}"),
            Err(error) => eprintln!("lab: push: {error}"),
        }
    }
    code
}

/// The place of a waiting item: what is before it.
fn ahead(snapshot: &Snapshot, key: u64) -> Option<String> {
    let place = snapshot.items.iter().position(|item| item.key == key)?;
    if snapshot.items[place].state != ItemState::Waiting {
        return None;
    }
    let paused = |id: u64| snapshot.submissions.iter().any(|known| known.id == id && known.paused.is_some());
    if paused(snapshot.items[place].submission) {
        return Some("paused: `lab resume`, or the window".to_string());
    }
    if !snapshot.orphans.is_empty() {
        return Some("waiting: a run of a service that ended still lives, see `lab queue`".to_string());
    }
    let before = snapshot.items[..place]
        .iter()
        .filter(|item| {
            item.state == ItemState::Running || (item.state == ItemState::Waiting && !paused(item.submission))
        })
        .count();
    (before > 0).then(|| format!("waiting: {before} before it"))
}

/// The one item of a `lab run`, checked against the catalogue.
fn asked(catalogue: &crate::catalogue::Catalogue, arguments: &RunArguments) -> Result<AskedItem, String> {
    let name = &arguments.job;
    let mut item = AskedItem {
        name: name.clone(),
        target: arguments.reference.clone(),
        parameters: Default::default(),
        forced: arguments.force,
        batch: None,
    };
    let ask = crate::catalogue::CheckoutChoice::Ask;
    if let Some(batch) = catalogue.batch(name) {
        let problems: Vec<String> = catalogue
            .problems
            .iter()
            .filter(|problem| {
                problem.starts_with(&format!("batch {name}:"))
                    || batch.needs.iter().any(|need| problem.starts_with(&format!("dependency {need}:")))
            })
            .cloned()
            .collect();
        if !problems.is_empty() {
            return Err(problems.join("\nlab: "));
        }
        let has_ref_axis = batch.axis(crate::catalogue::REFERENCE_AXIS).is_some();
        if has_ref_axis && item.target.is_some() {
            return Err(format!("{name} has a ref axis: give its references with --axis ref=…"));
        }
        if !has_ref_axis && item.target.is_none() && batch.job.checkout == ask {
            return Err(format!("{name} says checkout = \"ask\": give --ref <reference>"));
        }
        batch.expand(&arguments.only)?;
        item.batch = Some(AskedBatch {
            cells: Vec::new(),
            only: arguments.only.clone(),
            timeout_seconds: arguments.timeout.map(|timeout| timeout.seconds),
            again: arguments.again,
        });
        return Ok(item);
    }
    let job = catalogue.job(name).ok_or_else(|| format!("no job nor batch named {name} in the catalogue"))?;
    let for_batch = [
        (!arguments.only.is_empty(), "--axis"),
        (arguments.timeout.is_some(), "--timeout"),
        (arguments.again, "--again"),
    ];
    if let Some((_, option)) = for_batch.iter().find(|(given, _)| *given) {
        return Err(format!("{name} is a job: {option} is for a batch"));
    }
    if item.target.is_none() && job.checkout == ask {
        return Err(format!("{name} says checkout = \"ask\": give --ref <reference>"));
    }
    Ok(item)
}

/// `lab status`: the mirror, the checkouts, what is under way, the history.
pub fn status(places: &Places) -> ExitCode {
    // Read only: the default settings are not written here when there are none.
    let settings = if places.settings().exists() { settings(places) } else { Settings::default() };
    let mirror = Mirror::new(&places.data, &settings.remote);
    println!("folder    {}", places.data.display());
    let service = crate::client::Client::connect(places).and_then(|mut client| client.snapshot()).ok();
    match &service {
        Some(snapshot) => {
            println!("service   process {}, {} submissions", snapshot.process, snapshot.submissions.len())
        }
        None => match crate::lock::holder(places) {
            Some(holder) => println!("held by   {holder}"),
            None => println!("service   none: the next command starts it"),
        },
    }
    let unpushed = crate::machines::unpushed(places, &mirror, &settings.machine).unwrap_or(0);
    let policy = match settings.push {
        Push::Ask => "on request",
        Push::Auto => "after every run",
        Push::Never => "never",
    };
    println!(
        "machine   {} · branch {} · {unpushed} runs not pushed · push {policy}",
        settings.machine,
        crate::mirror::runs_branch(&settings.machine)
    );
    let machines = mirror.machines();
    if !machines.is_empty() {
        println!("machines  {}", machines.join(" "));
    }
    if mirror.exists() {
        let fetched = mirror
            .last_fetch()
            .map(|at| chrono::DateTime::<chrono::Local>::from(at).format("%Y-%m-%d %H:%M").to_string())
            .unwrap_or_else(|| "never".to_string());
        let tags = mirror.tags();
        println!("mirror    {} ← {} · fetched {fetched}", mirror.path.display(), mirror.url);
        println!("tags      {}", tags.iter().map(|tag| tag.name.as_str()).collect::<Vec<_>>().join(" "));
        let checkouts = mirror.checkouts();
        println!("checkouts {}", if checkouts.is_empty() { "none".to_string() } else { checkouts.len().to_string() });
        for checkout in &checkouts {
            let short: String = checkout.head.chars().take(7).collect();
            let place = match tags.iter().find(|tag| tag.commit == checkout.head) {
                Some(tag) => tag.name.clone(),
                None if mirror.pushed(&checkout.head) => format!("off-tag {short}"),
                None => format!("orphan {short}"),
            };
            let prepared = std::fs::read_to_string(checkout.path.join(crate::runner::PREPARED))
                .map(|text| text.lines().count())
                .unwrap_or(0);
            println!("  {} · {place} · {prepared} prepares done", checkout.path.display());
        }
    } else {
        println!("mirror    none yet: `lab fetch` creates it from {}", mirror.url);
    }
    match std::fs::read_to_string(places.data.join("state.json")) {
        Ok(text) => match serde_json::from_str::<State>(&text) {
            Ok(state) => {
                match &state.current {
                    Some(current) => println!(
                        "under way {} on {} since {} (process group {})",
                        current.run.job,
                        current.run.checkout,
                        current.run.started.format("%H:%M:%S"),
                        current.group
                    ),
                    None => println!("under way nothing"),
                }
                if !state.items.is_empty() {
                    let names: Vec<String> =
                        state.items.iter().map(|item| format!("{} on {}", item.job, item.checkout)).collect();
                    println!("waiting   {}", names.join(", "));
                }
            }
            Err(error) => println!("state.json: {error}"),
        },
        Err(_) => println!("under way nothing"),
    }
    match History::read(&places.runs()) {
        Ok(history) => {
            let last = history.runs.last().map(|run| {
                format!(
                    "{} on {} at {}, {}",
                    run.job,
                    run.checkout,
                    run.started.format("%Y-%m-%d %H:%M"),
                    run.status.text()
                )
            });
            println!("history   {} runs · last: {}", history.runs.len(), last.unwrap_or_else(|| "none".to_string()));
            for problem in &history.problems {
                println!("  {problem}");
            }
        }
        Err(error) => println!("history   {error}"),
    }
    ExitCode::SUCCESS
}
