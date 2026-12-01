//! A client of the service (SPEC.md, §8.6): the connection, and how the
//! service is started when there is none.

use std::io::BufReader;
use std::os::unix::net::UnixStream;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use crate::home::Places;
use crate::wire::{self, PROTOCOL, Reply, Request, Snapshot};

/// What a service is started with, of the environment of its first client.
const KEPT: [&str; 14] = [
    "PATH",
    "LANG",
    "LC_ALL",
    "CARGO_HOME",
    "RUSTUP_HOME",
    "ELAN_HOME",
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "SSH_AUTH_SOCK",
    "DBUS_SESSION_BUS_ADDRESS",
    "XDG_RUNTIME_DIR",
    "XDG_DATA_HOME",
    "OPENCLARE_LAB_NO_PIN",
];

/// How long a started service has to answer.
const START: Duration = Duration::from_secs(20);

#[derive(Debug)]
pub enum Failure {
    /// Another lab, which does not answer, holds the folder.
    Held(String),
    Other(String),
}

impl std::fmt::Display for Failure {
    fn fmt(&self, formatter: &mut std::fmt::Formatter) -> std::fmt::Result {
        match self {
            Failure::Held(text) | Failure::Other(text) => formatter.write_str(text),
        }
    }
}

pub struct Client {
    stream: UnixStream,
    reader: BufReader<UnixStream>,
}

impl Client {
    /// The service of the folder, if one answers.
    pub fn connect(places: &Places) -> Result<Client, String> {
        let stream = UnixStream::connect(wire::socket(places)).map_err(|error| error.to_string())?;
        let reader = BufReader::new(stream.try_clone().map_err(|error| error.to_string())?);
        let mut client = Client { stream, reader };
        match client.ask(&Request::Hello { protocol: PROTOCOL })? {
            Reply::Welcome { .. } => Ok(client),
            Reply::Error(error) => Err(error),
            other => Err(format!("an odd welcome: {other:?}")),
        }
    }

    /// The service of the folder, started if there is none.
    pub fn connect_or_start(places: &Places) -> Result<Client, Failure> {
        match Client::connect(places) {
            Ok(client) => return Ok(client),
            // Someone answered, and refused: starting another would not help.
            Err(error) if UnixStream::connect(wire::socket(places)).is_ok() => return Err(Failure::Other(error)),
            Err(_) => {}
        }
        // A holder without a socket is a service that starts, or an older lab.
        let begun = Instant::now();
        while let Some(holder) = crate::lock::holder(places) {
            if let Ok(client) = Client::connect(places) {
                return Ok(client);
            }
            if begun.elapsed() > Duration::from_secs(3) {
                return Err(Failure::Held(format!(
                    "another lab holds the folder {}: {holder}. Nothing was done.",
                    places.data.display()
                )));
            }
            std::thread::sleep(Duration::from_millis(100));
        }
        start(places).map_err(Failure::Other)?;
        let begun = Instant::now();
        loop {
            match Client::connect(places) {
                Ok(client) => return Ok(client),
                Err(error) if begun.elapsed() > START => {
                    return Err(Failure::Other(format!(
                        "the service was started and does not answer ({error}): see `journalctl --user -u '{}-*'`",
                        unit(places)
                    )));
                }
                Err(_) => std::thread::sleep(Duration::from_millis(100)),
            }
        }
    }

    pub fn ask(&mut self, request: &Request) -> Result<Reply, String> {
        wire::send(&mut self.stream, request)?;
        wire::receive(&mut self.reader)?.ok_or_else(|| "the service ended".to_string())
    }

    /// What the service says it did; its refusal as an error.
    pub fn done(&mut self, request: &Request) -> Result<String, String> {
        match self.ask(request)? {
            Reply::Done(said) => Ok(said),
            Reply::Stale(error) | Reply::Error(error) => Err(error),
            other => Err(format!("an odd answer: {other:?}")),
        }
    }

    pub fn snapshot(&mut self) -> Result<Snapshot, String> {
        match self.ask(&Request::Snapshot)? {
            Reply::Snapshot(snapshot) => Ok(*snapshot),
            Reply::Error(error) => Err(error),
            other => Err(format!("an odd answer: {other:?}")),
        }
    }

    /// This connection then only brings snapshots, with `next`.
    pub fn subscribe(mut self) -> Result<Snapshots, String> {
        wire::send(&mut self.stream, &Request::Subscribe)?;
        Ok(Snapshots { reader: self.reader })
    }
}

pub struct Snapshots {
    reader: BufReader<UnixStream>,
}

impl Snapshots {
    /// The next snapshot; an error once the service is gone.
    pub fn next(&mut self) -> Result<Snapshot, String> {
        match wire::receive(&mut self.reader)? {
            Some(Reply::Snapshot(snapshot)) => Ok(*snapshot),
            Some(other) => Err(format!("an odd answer: {other:?}")),
            None => Err("the service ended".to_string()),
        }
    }
}

/// The name of the service's units: the folder's. Each has the process that
/// started it behind: a unit whose service died stays while its jobs live, and
/// its name cannot be taken again. Of two started at once, one gets the lock.
fn unit(places: &Places) -> String {
    use sha2::{Digest, Sha256};
    let digest = Sha256::digest(places.data.to_string_lossy().as_bytes());
    let short: String = digest.iter().take(4).map(|byte| format!("{byte:02x}")).collect();
    format!("openclare-lab-{short}")
}

/// Starts the service in a unit of the user's systemd: it outlives the
/// terminal, and its jobs outlive it (`KillMode=process`, §8.5).
fn start(places: &Places) -> Result<(), String> {
    let by_hand = "start it by hand: `lab serve`";
    let lab =
        std::env::current_exe().map_err(|error| format!("no service runs, and lab does not find itself: {error}"))?;
    let data = std::path::absolute(&places.data).map_err(|error| error.to_string())?;
    let mut command = Command::new("systemd-run");
    command.args(["--user", "--collect", "--quiet", "--property=KillMode=process"]);
    command.arg(format!("--unit={}-{}", unit(places), std::process::id()));
    if let Some(home) = &places.home {
        command.arg(format!("--working-directory={}", home.display()));
    }
    for name in KEPT {
        if std::env::var_os(name).is_some() {
            command.arg(format!("--setenv={name}"));
        }
    }
    command.arg("--").arg(lab).arg("--data").arg(data);
    if let Some(catalogue) = &places.catalogue {
        command.arg("--catalogue").arg(std::path::absolute(catalogue).map_err(|error| error.to_string())?);
    }
    let output = command
        .arg("serve")
        .stdin(Stdio::null())
        .output()
        .map_err(|error| format!("no service runs, and systemd-run could not start one ({error}): {by_hand}"))?;
    if output.status.success() {
        return Ok(());
    }
    let said = String::from_utf8_lossy(&output.stderr).trim().to_string();
    Err(format!("no service runs, and systemd-run could not start one ({said}): {by_hand}"))
}
