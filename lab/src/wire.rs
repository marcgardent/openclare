//! What the service and its clients say to each other (SPEC.md, §8.6): one
//! JSON message per line over `<lab>/lab.sock`.

use std::collections::BTreeMap;
use std::io::{BufRead, BufReader, Write};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;

use chrono::{DateTime, Local};
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};

use crate::model::{PaperRef, Run};
use crate::monitor::{Point, Process, Verdict};
use crate::runner::{Current, ItemState, LiveGrid, Orphan, OrphanDecision, Submission};
use crate::settings::{Policy, Settings};

/// Moves when a message changes shape: two numbers do not talk.
pub const PROTOCOL: u32 = 1;

/// A line longer than this is refused.
const LONGEST: u64 = 64 << 20;

pub fn socket(places: &crate::home::Places) -> PathBuf {
    places.data.join("lab.sock")
}

#[derive(Debug, Serialize, Deserialize)]
pub enum Request {
    /// The first message of every connection.
    Hello {
        protocol: u32,
    },
    Snapshot,
    /// This connection then receives a snapshot at each change, and nothing else is read from it.
    Subscribe,
    Submit(Asked),
    /// Stop what runs, when it is of that submission (any, if None), and what
    /// then of the rest of it.
    Stop {
        submission: Option<u64>,
        then: Policy,
    },
    /// Cancel an item waiting.
    Cancel {
        key: u64,
        revision: u64,
    },
    /// Put a waiting item in the place of another, both of one submission.
    Move {
        key: u64,
        revision: u64,
        to: u64,
    },
    Edit {
        key: u64,
        revision: u64,
        target: String,
        parameters: BTreeMap<String, String>,
    },
    /// Start an item although the machine is not calm.
    Force {
        key: u64,
    },
    Pause {
        submission: u64,
    },
    Resume {
        submission: u64,
    },
    CancelRest {
        submission: u64,
    },
    Decide {
        run: String,
        decision: OrphanDecision,
    },
    ClearFinished,
    DismissMessages,
    Fetch,
    Push,
    Report {
        batch: String,
        launch: Option<String>,
        reference: Option<String>,
        catalogue: Option<PathBuf>,
    },
    /// A record as edited; `before` is its `edited` when it was read.
    EditRecord {
        run: Box<Run>,
        before: Option<DateTime<chrono::FixedOffset>>,
    },
    AddRecord {
        run: Box<Run>,
    },
    Clean {
        paths: Vec<PathBuf>,
    },
    /// The settings as changed; `before` is what they were when read.
    Set {
        before: Box<Settings>,
        after: Box<Settings>,
    },
}

#[derive(Debug, Serialize, Deserialize)]
pub enum Reply {
    Welcome {
        protocol: u32,
        process: u32,
    },
    Snapshot(Box<Snapshot>),
    Submitted {
        submission: u64,
        keys: Vec<u64>,
    },
    Done(String),
    Report {
        folder: PathBuf,
        ok: bool,
        table: String,
    },
    /// The thing changed since the client saw it: nothing was done.
    Stale(String),
    Error(String),
}

/// What a submission asks: items, and what they share.
#[derive(Debug, Serialize, Deserialize)]
pub struct Asked {
    pub origin: String,
    pub items: Vec<AskedItem>,
    pub threads: u32,
    pub comment: String,
    pub papers: Vec<PaperRef>,
    pub on_failure: Policy,
    /// A catalogue given by hand, in place of the mirror's.
    pub catalogue: Option<PathBuf>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct AskedItem {
    pub name: String,
    /// The catalogue's, if None.
    pub target: Option<String>,
    /// Empty: the catalogue's.
    pub parameters: BTreeMap<String, String>,
    pub forced: bool,
    pub batch: Option<AskedBatch>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct AskedBatch {
    pub cells: Vec<BTreeMap<String, String>>,
    pub only: Vec<(String, Vec<String>)>,
    pub timeout_seconds: Option<f64>,
    pub again: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Snapshot {
    /// Moves at every change of what follows.
    pub revision: u64,
    pub process: u32,
    pub items: Vec<SeenItem>,
    pub submissions: Vec<Submission>,
    pub current: Option<Current>,
    pub stopping: bool,
    pub orphans: Vec<Orphan>,
    pub messages: Vec<String>,
    pub waiting_for_calm: Option<String>,
    pub activity: Option<String>,
    pub mirror_changes: u64,
    pub fetched: Option<(DateTime<Local>, String)>,
    pub pushed: Option<(DateTime<Local>, String)>,
    pub grid: Option<LiveGrid>,
    pub desktop: Option<crate::desktop::Desktop>,
    pub settings: Settings,
    pub verdict: Option<Verdict>,
    pub point: Option<Point>,
    /// How many samples the service took: `point` is new when it moves.
    pub samples: u64,
    pub heaviest: Vec<Process>,
    pub groups: Vec<i32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SeenItem {
    pub key: u64,
    pub submission: u64,
    pub revision: u64,
    pub name: String,
    pub timing_matters: bool,
    pub parameters: BTreeMap<String, String>,
    pub target: String,
    pub state: ItemState,
    pub forced: bool,
    pub batch: Option<AskedBatch>,
}

pub fn send<T: Serialize>(stream: &mut UnixStream, message: &T) -> Result<(), String> {
    let mut line = serde_json::to_string(message).map_err(|error| error.to_string())?;
    line.push('\n');
    stream.write_all(line.as_bytes()).map_err(|error| error.to_string())
}

/// The next message; None when the other end closed.
pub fn receive<T: DeserializeOwned>(reader: &mut BufReader<UnixStream>) -> Result<Option<T>, String> {
    let mut line = String::new();
    let read = std::io::Read::take(&mut *reader, LONGEST).read_line(&mut line).map_err(|error| error.to_string())?;
    if read == 0 {
        return Ok(None);
    }
    if !line.ends_with('\n') {
        return Err("a message cut short".to_string());
    }
    serde_json::from_str(&line).map(Some).map_err(|error| format!("a message not understood: {error}"))
}
