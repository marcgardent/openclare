//! lab: the record and the launcher of openclare's computations (SPEC.md).
//!
//!     lab [options]                      the window
//!     lab [options] run <job> [--ref <reference>] [--force] [--threads <n>] [--push]
//!     lab [options] run <batch> [--axis <name>=<value>,…]… [--timeout <duration>] [--again] [--ref <reference>] [--force] [--threads <n>] [--push]
//!     lab [options] report <batch> [--launch <id>] [--ref <reference>]
//!     lab [options] fetch
//!     lab [options] push
//!     lab [options] status
//!
//! `--data <folder>` uses another folder than `~/.openclare-lab` (for
//! example `tests/fixtures`, to see the history on the made-up runs of the
//! tests); without it, the first start moves the files of the earlier
//! folders, `~/.local/share/openclare-lab` and `~/.config/openclare-lab`,
//! into `~/.openclare-lab` once. `--catalogue <file>` reads the catalogue
//! from that file in place of `lab/jobs.toml` at `main` of the mirror.
//!
//! The window takes `--tab <state|queue|batches|history|catalogue|machine>`,
//! `--queue <job, batch or sequence>` (repeatable), `--run <id>` to select that
//! run in the history, `--batch <name>` to show that batch's grid, `--start` to press Run (or go on with a queue left paused), and
//! `--screenshot <file.ppm> [--after <seconds>]`, a picture of the window,
//! not of the screen, taken that many seconds after opening, then the window
//! closes, even during a run, as an app that dies would.
//!
//! `run` runs one job without a window and exits with its status (§14):
//! on the reference given, else the job's own; `--force` starts it although
//! the machine is not calm when the `wait` calm setting makes it wait, its
//! time then not counting; `--push` pushes the
//! live memory to this machine's branch after the run, whatever the setting.
//! `run` on a batch (§6b) runs its grid, one line per job that starts and
//! ends; `--axis model=ogre,pig` keeps those values of an axis (any reference
//! for `ref`), `--timeout 20s` replaces the timeout of each of its jobs, and
//! a job done before (same command, commit, tools and dependencies, ended ok)
//! is skipped unless `--again`; it exits 0 when every job is ok.
//! `report` writes the last record of each cell of a batch to records.json and
//! runs the batch's `report` on it (§6b, R4), printing its table.
//! `fetch` fetches the mirror, creating it if need be. `push` fetches, then
//! pushes the live memory. `status` says where things stand.
//!
//! `serve` is the service that owns the folder (§8.6): every other command and
//! the window ask it, and start it when there is none. `queue` lists what it
//! has, `log` ends the log of what runs, `stop`, `pause` and `resume` act on a
//! submission, `orphan` decides of what a dead service left running. A second
//! `serve` exits with 75.

// Without the window, what only its screens read is there all the same.
#![cfg_attr(not(feature = "window"), allow(dead_code))]

#[cfg(feature = "window")]
mod app;
mod batch;
mod catalogue;
mod client;
mod cpus;
mod desktop;
mod files;
mod headless;
mod home;
mod lock;
mod machine;
mod machines;
mod mirror;
mod model;
mod monitor;
mod report;
mod runner;
mod service;
mod settings;
mod state;
mod store;
mod tools;
mod wire;

use std::path::PathBuf;
use std::process::ExitCode;

const USAGE: &str = "usage: lab [--data <folder>] [--catalogue <file>] [--tab <name>] [--queue <job>]... [--start] [--run <id>] [--batch <name>] [--screenshot <file.ppm> [--after <seconds>]]
       lab [--data <folder>] [--catalogue <file>] run <job or batch> [--ref <reference>] [--force] [--threads <n>] [--push] [--timeout <90s|30m|2h>] [--again] [--detach] [--axis <name>=<value>,...]...
       lab [--data <folder>] [--catalogue <file>] report <batch> [--launch <id>] [--ref <reference or folder>]
       lab [--data <folder>] [--catalogue <file>] serve
       lab [--data <folder>] queue | log | stop [<submission>] | pause <submission> | resume <submission> | orphan wait|kill
       lab [--data <folder>] fetch
       lab [--data <folder>] push
       lab [--data <folder>] status";

/// The exit code of a command refused because another lab holds the folder
/// or the processors: EX_TEMPFAIL of sysexits.h, "try again later".
const HELD: u8 = 75;

enum Command {
    Window,
    Run(headless::RunArguments),
    Report { batch: String, launch: Option<String>, reference: Option<String> },
    Fetch,
    Push,
    Status,
    Serve,
    Queue,
    Log,
    Stop(Option<u64>),
    Pause(u64),
    Resume(u64),
    Orphan(runner::OrphanDecision),
}

/// What the window is opened on.
#[derive(Default)]
struct Opening {
    tab: Option<String>,
    /// Jobs, batches or sequences put in the draft.
    queue: Vec<String>,
    /// The run selected in the history.
    run: Option<String>,
    /// The batch whose grid the Batches screen shows.
    batch: Option<String>,
    screenshot: Option<PathBuf>,
    /// Seconds before the picture is taken.
    after: f64,
    /// Press Run, or go on with a queue left paused.
    start: bool,
}

const TABS: [&str; 6] = ["state", "queue", "batches", "history", "catalogue", "machine"];

fn main() -> ExitCode {
    let mut data = None;
    let mut catalogue = None;
    let mut opening = Opening::default();
    let mut command: Option<Command> = None;
    let mut arguments = std::env::args().skip(1);
    while let Some(argument) = arguments.next() {
        match (argument.as_str(), &mut command) {
            ("--start", None) => opening.start = true,
            ("--force", Some(Command::Run(run))) => run.force = true,
            ("--again", Some(Command::Run(run))) => run.again = true,
            ("--push", Some(Command::Run(run))) => run.push = true,
            ("run", None) => match arguments.next() {
                Some(job) => {
                    command = Some(Command::Run(headless::RunArguments {
                        job,
                        reference: None,
                        force: false,
                        detach: false,
                        threads: None,
                        push: false,
                        only: Vec::new(),
                        timeout: None,
                        again: false,
                    }))
                }
                None => return usage(),
            },
            ("report", None) => match arguments.next() {
                Some(batch) => command = Some(Command::Report { batch, launch: None, reference: None }),
                None => return usage(),
            },
            ("fetch", None) => command = Some(Command::Fetch),
            ("push", None) => command = Some(Command::Push),
            ("status", None) => command = Some(Command::Status),
            ("serve", None) => command = Some(Command::Serve),
            ("queue", None) => command = Some(Command::Queue),
            ("log", None) => command = Some(Command::Log),
            ("stop", None) => {
                command = match arguments.next().map(|text| text.parse()) {
                    None => Some(Command::Stop(None)),
                    Some(Ok(id)) => Some(Command::Stop(Some(id))),
                    Some(Err(_)) => return usage(),
                }
            }
            ("pause" | "resume", None) => match arguments.next().and_then(|text| text.parse().ok()) {
                Some(id) if argument == "pause" => command = Some(Command::Pause(id)),
                Some(id) => command = Some(Command::Resume(id)),
                None => return usage(),
            },
            ("orphan", None) => match arguments.next().as_deref() {
                Some("wait") => command = Some(Command::Orphan(runner::OrphanDecision::Wait)),
                Some("kill") => command = Some(Command::Orphan(runner::OrphanDecision::Kill)),
                _ => return usage(),
            },
            ("--detach", Some(Command::Run(run))) => run.detach = true,
            _ => match (argument.as_str(), arguments.next(), &mut command) {
                ("--data", Some(folder), _) => data = Some(PathBuf::from(folder)),
                ("--catalogue", Some(file), _) => catalogue = Some(PathBuf::from(file)),
                ("--ref", Some(reference), Some(Command::Run(run))) => run.reference = Some(reference),
                ("--ref", Some(given), Some(Command::Report { reference, .. })) => *reference = Some(given),
                ("--launch", Some(given), Some(Command::Report { launch, .. })) => *launch = Some(given),
                ("--threads", Some(count), Some(Command::Run(run))) if count.parse::<u32>().is_ok_and(|n| n > 0) => {
                    run.threads = count.parse().ok()
                }
                ("--timeout", Some(text), Some(Command::Run(run))) => match catalogue::Timeout::parse(&text) {
                    Ok(timeout) => run.timeout = Some(timeout),
                    Err(error) => {
                        eprintln!("lab: {error}");
                        return usage();
                    }
                },
                ("--axis", Some(text), Some(Command::Run(run))) => match text.split_once('=') {
                    Some((name, values)) if !values.is_empty() => {
                        run.only.push((name.to_string(), values.split(',').map(str::to_string).collect()))
                    }
                    _ => return usage(),
                },
                ("--tab", Some(name), None) if TABS.contains(&name.as_str()) => opening.tab = Some(name),
                ("--queue", Some(name), None) => opening.queue.push(name),
                ("--run", Some(id), None) => opening.run = Some(id),
                ("--batch", Some(name), None) => opening.batch = Some(name),
                ("--screenshot", Some(file), None) => opening.screenshot = Some(PathBuf::from(file)),
                ("--after", Some(seconds), None) if seconds.parse::<f64>().is_ok() => {
                    opening.after = seconds.parse().unwrap_or(0.0)
                }
                _ => return usage(),
            },
        }
    }
    let start = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let places = match home::Places::find(&start, data, catalogue) {
        Ok(places) => places,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::FAILURE;
        }
    };
    let command = command.unwrap_or(Command::Window);
    // `lab status | head` ends quietly, as a shell command does.
    // Safety: the default disposition of SIGPIPE, set before any thread starts.
    unsafe {
        let _ = nix::sys::signal::signal(nix::sys::signal::Signal::SIGPIPE, nix::sys::signal::SigHandler::SigDfl);
    }
    match command {
        Command::Serve => serve(places),
        Command::Run(arguments) => headless::run(&places, arguments),
        Command::Report { batch, launch, reference } => {
            headless::report(&places, &batch, launch.as_deref(), reference.as_deref())
        }
        Command::Fetch => headless::fetch(&places),
        Command::Push => headless::push(&places),
        Command::Status => headless::status(&places),
        Command::Queue => headless::queue(&places),
        Command::Log => headless::log(&places),
        Command::Stop(submission) => headless::stop(&places, submission),
        Command::Pause(submission) => headless::pause(&places, submission),
        Command::Resume(submission) => headless::resume(&places, submission),
        Command::Orphan(decision) => headless::orphan(&places, decision),
        Command::Window => window(places, opening),
    }
}

/// The service: the locks first, before anything in the folder is read or
/// moved (SPEC.md, §8.6), held until it ends.
fn serve(places: home::Places) -> ExitCode {
    let _held = match lock::take(&places, "lab serve", true) {
        Ok(held) => held,
        Err(error) => {
            eprintln!("lab: {error}");
            return ExitCode::from(HELD);
        }
    };
    let mut messages = Vec::new();
    if Some(&places.data) == home::default_folder().as_ref() {
        match home::migrate(&places.data, &home::earlier_folders()) {
            Ok(said) => messages = said,
            Err(error) => {
                eprintln!("lab: {error}");
                return ExitCode::FAILURE;
            }
        }
    }
    service::serve(places, messages)
}

#[cfg(not(feature = "window"))]
fn window(_: home::Places, _: Opening) -> ExitCode {
    eprintln!("lab: built without its window");
    ExitCode::FAILURE
}

fn usage() -> ExitCode {
    eprintln!("{USAGE}");
    ExitCode::from(2)
}

#[cfg(feature = "window")]
fn window(places: home::Places, opening: Opening) -> ExitCode {
    let first = client::Client::connect_or_start(&places)
        .and_then(|mut client| client.snapshot().map_err(client::Failure::Other));
    let first = match first {
        Ok(first) => first,
        Err(failure) => {
            eprintln!("lab: {failure}");
            let code = if matches!(failure, client::Failure::Held(_)) { HELD } else { 1 };
            refused_window(failure.to_string());
            return ExitCode::from(code);
        }
    };
    let options = eframe::NativeOptions {
        viewport: eframe::egui::ViewportBuilder::default()
            .with_title("lab · openclare")
            .with_inner_size([1440.0, 900.0])
            .with_min_inner_size([960.0, 600.0]),
        ..Default::default()
    };
    let result = eframe::run_native(
        "openclare-lab",
        options,
        Box::new(|creation| {
            creation.egui_ctx.set_theme(eframe::egui::Theme::Dark);
            Ok(Box::new(app::App::new(places, opening, first, creation.egui_ctx.clone())))
        }),
    );
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("lab: {error}");
            ExitCode::FAILURE
        }
    }
}

#[cfg(feature = "window")]
/// Why the window did not open, shown where the menu's user sees it.
fn refused_window(error: String) {
    if std::env::var_os("DISPLAY").is_none() && std::env::var_os("WAYLAND_DISPLAY").is_none() {
        return;
    }
    let options = eframe::NativeOptions {
        viewport: eframe::egui::ViewportBuilder::default()
            .with_title("lab · already open")
            .with_inner_size([560.0, 150.0])
            .with_resizable(false),
        ..Default::default()
    };
    let _ = eframe::run_native(
        "openclare-lab",
        options,
        Box::new(|creation| {
            creation.egui_ctx.set_theme(eframe::egui::Theme::Dark);
            Ok(Box::new(app::Refusal { error }))
        }),
    );
}
