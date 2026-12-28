//! The first whole lengths of a T-mesh, those searched before any loop is
//! closed: a draft keeps them, and the run that closes the loops starts from
//! the same.

use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use super::experiment::Experiment;
use super::lengths::Lengths;
use super::{Report, Request};

/// The first lengths found for one T-mesh, with the report so far: held with
/// it, and shared by the clones. Empty until a quantization has found them.
#[derive(Clone, Debug, Default)]
pub struct FirstLengths(Arc<Mutex<Option<Found>>>);

#[derive(Debug)]
struct Found {
    asked: Asked,
    lengths: Lengths,
    report: Report,
}

/// What the search of the first lengths reads of a [`Request`].
#[derive(Debug, PartialEq)]
struct Asked {
    quads: Option<usize>,
    tolerance: f64,
    merge_singularities: bool,
    experiment: Experiment,
}

impl Asked {
    fn of(request: &Request) -> Self {
        Self {
            quads: request.quads,
            tolerance: request.tolerance,
            merge_singularities: request.merge_singularities,
            experiment: request.experiment.clone(),
        }
    }
}

impl FirstLengths {
    fn found(&self) -> MutexGuard<'_, Option<Found>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Those found for a request that asks the same of them.
    pub(super) fn found_for(&self, request: &Request) -> Option<(Lengths, Report)> {
        let found = self.found();
        let found = found.as_ref().filter(|found| found.asked == Asked::of(request))?;
        Some((found.lengths.clone(), found.report.clone()))
    }

    pub(super) fn keep(&self, request: &Request, lengths: &Lengths, report: &Report) {
        let found = Found { asked: Asked::of(request), lengths: lengths.clone(), report: report.clone() };
        *self.found() = Some(found);
    }
}
