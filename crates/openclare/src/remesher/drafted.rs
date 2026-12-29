//! What a draft lays out, kept for the run that closes its loops.
//!
//! A draft ([`RemeshConfig::draft`]) and the run after it, on the same shape
//! with the same settings, lay each piece out alike: they part at the whole
//! lengths. The draft leaves its layouts here, each under all it was made
//! from, and the next run takes those it would make again. What they told as
//! they were made is told again then, so that a run says and shows the same
//! with them as without.
//!
//! They serve one run: they go as it takes them, those it does not want go
//! when it ends, and those of a draft go when another begins.

use std::sync::{Mutex, MutexGuard, PoisonError};

use crate::config::RemeshConfig;
use crate::error::Result;
use crate::hurry::Hurry;
use crate::math::Vec3;
use crate::preprocess::{GuideCurve, source_key};
use crate::recorder::{OwnedShape, Recorder, Shape};

use super::ImposedPole;
use super::piece::{Attempt, LaidOut, Piece};
use super::quad_layout::QuadLayout;
use super::relay::{Listening, Told};

/// Most triangles of all the work meshes kept: four times those a piece is
/// given at most ([`QuadLayout::max_triangles`]). A layout on 128,000 takes
/// about 36 MB. Of a model of many large pieces, the first laid out are kept.
const MOST_TRIANGLES: usize = 480_000;

/// All that a layout is made from, and who it was told to. Every setting
/// counts, whether laying out reads it or not, but for those that make a
/// draft of a run: a setting to come counts too.
#[derive(PartialEq)]
pub(super) struct Asked {
    /// See [`source_key`].
    source: u64,
    /// The bits of each weight painted.
    density: Option<Vec<u64>>,
    curves: Vec<GuideCurve>,
    lines: Vec<[Vec3; 2]>,
    held: Vec<[Vec3; 2]>,
    poles: Vec<ImposedPole>,
    hard: Vec<[Vec3; 2]>,
    config: RemeshConfig,
    least: usize,
    triangles_per_quad: f64,
    max_triangles: usize,
    locked_clearance: f64,
    attempt: Attempt,
    /// What is told again is what this listener wanted.
    listening: Listening,
}

impl Asked {
    fn of(chain: &QuadLayout, piece: &Piece, attempt: Attempt, recorder: &dyn Recorder) -> Self {
        let Piece { input, guides, config, least } = *piece;
        Self {
            source: source_key(input),
            density: guides.density.map(|weights| weights.iter().map(|weight| weight.to_bits()).collect()),
            curves: guides.curves.to_vec(),
            lines: guides.lines.to_vec(),
            held: guides.held.to_vec(),
            poles: guides.poles.to_vec(),
            hard: guides.hard.to_vec(),
            config: RemeshConfig { draft: false, close_loops: true, hurry: Hurry::default(), ..config.clone() },
            least,
            triangles_per_quad: chain.triangles_per_quad,
            max_triangles: chain.max_triangles,
            locked_clearance: chain.locked_clearance,
            attempt,
            listening: Listening::of(recorder),
        }
    }
}

/// What tells a layout made by a draft from others, and what it told.
pub(super) struct Origin {
    asked: Asked,
    told: Vec<Told>,
}

static KEPT: Mutex<Vec<(Origin, LaidOut)>> = Mutex::new(Vec::new());

fn kept() -> MutexGuard<'static, Vec<(Origin, LaidOut)>> {
    KEPT.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Drops all that is kept.
pub(super) fn forget() {
    // (Freed once the others may go on.)
    let _dropped = std::mem::take(&mut *kept());
}

/// Keeps `laid`, made by a draft, for the run after it.
pub(super) fn keep(origin: Origin, laid: LaidOut) {
    let mut kept = kept();
    let held: usize = kept.iter().map(|(_, laid)| laid.triangles()).sum();
    if held + laid.triangles() <= MOST_TRIANGLES {
        kept.push((origin, laid));
    }
}

/// The layout a draft made of `piece` by `chain` as `attempt` says, if one is
/// kept, told to `recorder` as if it was made now.
pub(super) fn take(
    chain: &QuadLayout,
    piece: &Piece,
    attempt: Attempt,
    recorder: &mut dyn Recorder,
) -> Option<Result<LaidOut>> {
    if kept().is_empty() {
        return None;
    }
    let asked = Asked::of(chain, piece, attempt, recorder);
    let (origin, laid) = {
        let mut kept = kept();
        let at = kept.iter().position(|(origin, _)| origin.asked == asked)?;
        kept.swap_remove(at)
    };
    Some(origin.told.into_iter().try_for_each(|told| told.pass_on(recorder, false)).map(|()| laid.taken()))
}

/// `lay_out` for a draft: what it makes comes with its [`Origin`].
pub(super) fn laid_by_draft(
    chain: &QuadLayout,
    piece: &Piece,
    attempt: Attempt,
    recorder: &mut dyn Recorder,
    lay_out: impl FnOnce(&mut dyn Recorder) -> Result<LaidOut>,
) -> Result<(Origin, LaidOut)> {
    let asked = Asked::of(chain, piece, attempt, recorder);
    let mut heard = Heard { to: recorder, told: Vec::new() };
    let laid = lay_out(&mut heard)?;
    Ok((Origin { asked, told: heard.told }, laid))
}

/// Passes on what it is told, and keeps it to be told again.
struct Heard<'a> {
    to: &'a mut dyn Recorder,
    told: Vec<Told>,
}

impl Recorder for Heard<'_> {
    fn is_listening(&self) -> bool {
        self.to.is_listening()
    }

    fn wants(&self, stage: &str) -> bool {
        self.to.wants(stage)
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        if self.to.is_listening() {
            self.told.push(Told::Shape(path.to_string(), OwnedShape::of(shape)));
        }
        self.to.record(path, shape);
    }

    fn begin(&mut self, stage: &str) -> Result<()> {
        self.told.push(Told::Stage(stage.to_string()));
        self.to.begin(stage)
    }

    fn count(&mut self, what: &str, value: usize) {
        self.told.push(Told::Count(what.to_string(), value));
        self.to.count(what, value);
    }
}
