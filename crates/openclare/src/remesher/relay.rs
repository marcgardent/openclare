//! What a computation on another thread tells of itself, passed on to the
//! thread that follows it.

use std::sync::mpsc;

use crate::error::{Error, Result};
use crate::recorder::{OwnedShape, Recorder, STAGES, Shape};
use crate::stop::Stop;

/// What is told from another thread: the stage it begins, or what it shows,
/// copied.
pub(super) enum Told {
    Stage(String),
    Shape(String, OwnedShape),
    Count(String, usize),
}

impl Told {
    /// Said again to `recorder`. A stage it refuses is an error, unless it
    /// has `refused` one before: it is then told of no other stage.
    pub(super) fn pass_on(self, recorder: &mut dyn Recorder, refused: bool) -> Result<()> {
        match self {
            Told::Shape(path, shape) => recorder.record(&path, shape.shape()),
            Told::Count(what, value) => recorder.count(&what, value),
            Told::Stage(stage) if !refused => return recorder.begin(&stage),
            Told::Stage(_) => {}
        }
        Ok(())
    }
}

/// What a recorder listens to, asked before: threads that do not speak to it
/// themselves show what it wants.
#[derive(Clone, PartialEq)]
pub(super) struct Listening {
    listening: bool,
    wanted: Vec<&'static str>,
}

impl Listening {
    pub(super) fn of(recorder: &dyn Recorder) -> Self {
        Self {
            listening: recorder.is_listening(),
            wanted: STAGES.iter().copied().filter(|&stage| recorder.wants(stage)).collect(),
        }
    }
}

/// What a computation on another thread tells of its stages and shows of
/// them: passed on to the thread that was asked for the mesh, which alone
/// speaks to whoever follows the run, and which says back by `stop` when it
/// is to end.
pub(super) struct Relay {
    pub(super) told: mpsc::Sender<Told>,
    pub(super) stop: Stop,
    pub(super) to: Listening,
}

impl Recorder for Relay {
    fn is_listening(&self) -> bool {
        self.to.listening
    }

    fn wants(&self, stage: &str) -> bool {
        self.to.wanted.contains(&stage)
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        if self.to.listening {
            // Nobody to show it to any more: the run is ending.
            let _ = self.told.send(Told::Shape(path.to_string(), OwnedShape::of(shape)));
        }
    }

    fn begin(&mut self, stage: &str) -> Result<()> {
        if self.stop.is_set() {
            return Err(Error::Cancelled);
        }
        let _ = self.told.send(Told::Stage(stage.to_string()));
        Ok(())
    }

    fn count(&mut self, what: &str, value: usize) {
        let _ = self.told.send(Told::Count(what.to_string(), value));
    }
}
