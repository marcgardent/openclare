use crate::clock::Instant;
use std::collections::HashSet;
use std::ops::ControlFlow;
use std::sync::OnceLock;
use std::thread::Scope;

use crate::config::RemeshConfig;
use crate::crossfield::CrossField;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::memo::Room;
use crate::mesh::{PolyMesh, TriMesh};
use crate::meshing;
use crate::pipeline::Report;
use crate::preprocess::{self, WorkMesh};
use crate::quantization;
use crate::recorder::{self, Recorder, Shape};
use crate::relax::{self, Features, Relaxer};
use crate::spatial::Bvh;
use crate::tmesh;

use super::ahead::{Ahead, Busy};
use super::drafted;
use super::integer_grid::fall_back;
use super::quad_layout::QuadLayout;
use super::relay::Listening;
use super::settle::{Lines, breaks_a_hard_edge, fitted_subdivided, lines_of, lost_curves, settle, turned_over, unfold};
use super::sizes::{Fields, WorkSize, fields, shrink_looked_at};
use super::{Guides, OTHER_TIME, Stopwatch};
use crate::threads;

/// Rectangles from which a layout of more rectangles than quads asked for is
/// given up, for the other chain. Every rectangle left open holds a quad at
/// least, so most of them would have to close up; the quantization holds
/// arcs open again, round after round, for the singularities to stay apart,
/// and looks for the number at ever smaller scales, at a cost that grows
/// faster than the number of arcs: hours for a watermill whose railings ask
/// for small quads (5,500 rectangles for 3,000 quads; DT-155). A field with
/// that many singularities is noise at the size of the quads asked for.
/// A smaller layout is quantized all the same, in seconds, and the nearest
/// it comes to the number is kept: a sphere asked for four quads, or a
/// small piece then done again on a finer work mesh (`remesh_stitched`).
const UNDERFED_LAYOUT: usize = 1000;

/// A layout of `rectangles` the quantization is not to be asked `quads` of
/// (see [`UNDERFED_LAYOUT`]).
fn underfed(rectangles: usize, quads: f64) -> bool {
    rectangles > UNDERFED_LAYOUT && rectangles as f64 > quads
}

/// Which runs of the chain are finished (quantized and meshed) once the map
/// is made: whether a map that lets go of lines is worth going on with.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Hold {
    /// Every run: what it lets go of is told with the mesh.
    Any,
    /// Runs whose map holds the locked curves drawn: a mesh without one of
    /// them is not wanted (#389).
    Locked,
    /// Runs whose map holds every line, curves drawn and hard edges alike:
    /// a run tried in case it does better than one already finished.
    All,
}

/// Which tries a run on one work mesh makes where its map folds or lets go
/// of a line. The first run of a piece makes them all: without its acute
/// corners held, with no singularity cancelled across its lines, with its
/// curves let go round acute corners. The runs after it, on other work
/// meshes or with hard edges let go, make the last alone, which is what
/// holds loops on another work mesh (`loops_let_go_together_leave_the_edges_of_a_cube_whole`).
/// On the demo head, where the map folds whatever is tried, the others cost
/// one layout of 20 to 40 s on each work mesh, for the same mesh.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Tries {
    All,
    LastOnly,
}

/// What is done where a curve drawn meets a hard edge at an acute angle.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Corners {
    /// The corner is given a quarter turn.
    Held,
    /// The field matches the two lines as it will.
    Free,
    /// The curve is let go round it.
    Released,
}

/// Why lines are let go round the tips where two meet at an acute angle.
const TIPS_LET_GO: &str = "let go round tips where two lines meet at an acute angle";

/// Why hard edges of the shape are let go, with lines drawn on it.
const EDGE_LET_GO: &str = "a hard edge is let go of or broken";

/// Why the curves are let go when a piece is done again without its lines.
const LINES_DROPPED: &str = "the map folds over with them, and with the hard edges near them";

/// Why a curve is let go that the map kept on grid lines: they were given no
/// length, and the curve came out as a single vertex, or none.
const CURVE_LOST: &str = "a curve came out with no edge along it";

const UNDERFED: &str = "the layout has more rectangles than quads asked for";

/// Why a try is not finished: it would come out as the one before did.
const SAME_LAYOUT: &str = "the same field on the same work mesh as a try before: not finished again";

const NOTHING_TO_RELEASE: &str = "no acute corner to let them go round: the same as a try before";

/// Why a piece is laid out again with its curves let go round acute
/// corners, with singularities cancelled across its lines, then without.
const RELEASED: &str = "done again with its curves let go round acute corners";
const RELEASED_NOT_CANCELLED: &str =
    "done again with its curves let go round acute corners and no singularities cancelled across its lines";

/// Tells that the piece is laid out again, and why: as a note, and to the
/// host as a stage of its own, [`recorder::AGAIN`] then `why`, by which it
/// counts the tries of a piece. A stop asked for here ends the run, as at
/// any stage.
fn again(recorder: &mut dyn Recorder, why: &str) -> Result<()> {
    again_under(recorder, "notes/lines", why)
}

/// [`again`], the note filed under `path`.
pub(super) fn again_under(recorder: &mut dyn Recorder, path: &str, why: &str) -> Result<()> {
    recorder.record(path, Shape::Note(why));
    let said = why.strip_prefix("done again ").unwrap_or(why);
    recorder.begin(&format!("{}: {said}", recorder::AGAIN))
}

/// The work meshes a piece is tried again on, when a line drawn on it is let
/// go: how many times the triangles of the first. Whether the map folds with
/// the lines hangs on how the triangles fall more than on the size of the
/// quads. Of 38 runs where it folded (564 loop files on a cube), the first leaves
/// 14, the second 9 and the third 2; a fourth, at 0.75, none less.
const OTHER_WORK_MESHES: [f64; 3] = [1.15, 0.87, 1.32];

/// How far round a locked curve, in quad edges, the hard edges found by
/// their angle give way to it once a run let go of it; then all of them
/// do (#389). On a box, a loop that cuts across an edge takes a stretch of
/// it; on a low-poly head, whose facets are as many hard edges, the loop is
/// held at last without them.
const LOCKED_CLEARANCE: f64 = 2.0;

/// How bad what a run on a piece with lines drawn lets go of is, the lines
/// round acute tips aside, the worst first: no mesh, the other chain, a hard
/// edge of the shape, a line drawn, nothing but a quad turned over; then how
/// few edges run along the curves.
fn badness(run: &Result<(PolyMesh, Report)>) -> (u8, std::cmp::Reverse<usize>) {
    let Ok((_, report)) = run else { return (5, std::cmp::Reverse(0)) };
    let worst = if report.fell_back {
        4
    } else if report.line_causes.iter().any(|(cause, _)| *cause == EDGE_LET_GO) {
        3
    } else if report.guides_let_go > 0 {
        2
    } else {
        u8::from(report.turned_over > 0)
    };
    (worst, std::cmp::Reverse(report.curve_edges.len()))
}

enum LayoutOutcome {
    /// The mesh, its report, and how many edges of the hard edges of the
    /// shape followed where they can be (see [`RemeshConfig::edge_angle`])
    /// the map let go of.
    Done(PolyMesh, Report, usize),
    FallBack {
        cause: &'static str,
        underfed: bool,
    },
    /// The map lets go of a line, on a run asked to hold them all: not
    /// quantized nor meshed, since only a run that holds them is wanted.
    /// The report so far, and the edges of the shape let go.
    LetGo(Report, usize),
}

/// A run of the chain on a piece: its mesh and report, or why there is none.
type Run = Result<(PolyMesh, Report)>;

/// A connected piece and what is asked of it: the lines drawn on it, its
/// settings, and the fewest triangles its work mesh is given.
#[derive(Clone, Copy)]
pub(super) struct Piece<'a> {
    pub(super) input: &'a TriMesh,
    pub(super) guides: &'a Guides<'a>,
    pub(super) config: &'a RemeshConfig,
    pub(super) least: usize,
}

impl Piece<'_> {
    /// Whether curves or lines are drawn on it.
    fn drawn(&self) -> bool {
        !self.guides.curves.is_empty() || !self.guides.lines.is_empty()
    }

    /// The lines drawn on it that must be kept.
    fn held_lines(&self) -> Vec<[Vec3; 2]> {
        self.guides.lines.iter().copied().filter(|line| self.guides.held.contains(line)).collect()
    }

    /// `report` tells that every curve of the piece was let go, for `cause`.
    fn let_go_of_all(&self, report: &mut Report, cause: &'static str) {
        report.guides_let_go = 1;
        report.line_causes = vec![(cause, 1)];
        report.curves_let_go = (0..self.guides.curves.len() as u32).collect();
    }
}

/// How one run lays a piece out: with singularities cancelled across its
/// lines or not, and what is done at its acute corners.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Attempt {
    across_lines: bool,
    corners: Corners,
}

impl Attempt {
    /// The run as asked: singularities cancelled across the lines, acute
    /// corners held.
    const PLAIN: Self = Self { across_lines: true, corners: Corners::Held };

    const fn new(across_lines: bool, corners: Corners) -> Self {
        Self { across_lines, corners }
    }
}

/// A piece laid out: all that is made of it before the long part of a run,
/// the whole lengths and the mesh. It does not depend on which runs are
/// finished ([`Hold`]).
pub(super) struct LaidOut {
    work: WorkMesh,
    field: CrossField,
    layout: tmesh::Layout,
    edge_length: f64,
    quads: f64,
    /// The report so far, and the edges of the shape the map let go of.
    report: Report,
    shape_let_go: usize,
    released_alike: bool,
    /// Its first whole lengths, once they are found.
    first_lengths: quantization::FirstLengths,
}

impl LaidOut {
    pub(super) fn triangles(&self) -> usize {
        self.work.mesh.triangles.len()
    }

    /// Taken by another run than the one that made it: the time it took is
    /// not of that run.
    pub(super) fn taken(mut self) -> Self {
        self.report.timings.clear();
        self
    }

    fn is_underfed(&self) -> bool {
        underfed(self.layout.tmesh.patches.len(), self.quads)
    }

    /// Whether the run it is of will come out as one that lets go of a line
    /// (see [`LayoutOutcome::misses`]), as the map tells already.
    fn misses(&self) -> bool {
        (self.report.guides_let_go > 0 || self.shape_let_go > 0) && !self.is_underfed()
    }

    fn missing(&self) -> Missing {
        Missing {
            held_corners: self.report.corners_held > 0,
            near_acute_corners: self.report.acute_corners > 0 || self.shape_let_go > 0,
            released_alike: self.released_alike,
        }
    }
}

/// What the tries after a run that lets go of a line hang on.
#[derive(Clone, Copy)]
struct Missing {
    /// See [`LayoutOutcome::held_corners`].
    held_corners: bool,
    /// See [`LayoutOutcome::near_acute_corners`].
    near_acute_corners: bool,
    /// See [`Fields::released_alike`].
    released_alike: bool,
}

/// The other ways of laying a piece out a run comes to, in turn, as long as
/// none holds every line, but for those likely to come out as one before:
/// those with its curves held, then those with them let go round corners.
fn other_attempts(tries: Tries, missing: Missing, reach: f64) -> [Vec<Attempt>; 2] {
    let Missing { held_corners, near_acute_corners, released_alike } = missing;
    let (all, cancels) = (tries == Tries::All, reach > 0.0);
    let made = |ways: [(bool, Attempt); 2]| ways.into_iter().filter(|(made, _)| *made).map(|(_, way)| way).collect();
    [
        made([
            (all && held_corners, Attempt::new(true, Corners::Free)),
            (all && cancels, Attempt::new(false, Corners::Held)),
        ]),
        made([
            (near_acute_corners && !released_alike, Attempt::new(true, Corners::Released)),
            (near_acute_corners && cancels && !(all && released_alike), Attempt::new(false, Corners::Released)),
        ]),
    ]
}

/// The layouts a run on a piece may come to, begun on the cores it leaves
/// free: each by its work mesh, 0 for the first, then those of
/// [`OTHER_WORK_MESHES`], and by how it is laid out. Only the layouts: they
/// take seconds, mostly on one core, where the long part of a run has all of
/// them at work and is not worth doing for a run that may not be wanted.
type LayoutsAhead = Ahead<(usize, Attempt), Result<LaidOut>>;

/// What a layout begun ahead begins in turn, if its map lets go of a line.
#[derive(Clone, Copy)]
enum Then {
    Nothing,
    /// The first of its work mesh: the tries after it.
    Tries,
    /// The last with its curves held: what comes after those, for a first
    /// layout that let go of this.
    Rest(Missing),
}

/// Where a run on one work mesh begins its layouts ahead.
#[derive(Clone, Copy)]
struct Side<'scope, 'env> {
    ahead: &'scope LayoutsAhead,
    /// Taken with the first of them, to be held until they are over.
    room: &'scope OnceLock<Room>,
    scope: &'scope Scope<'scope, 'env>,
    /// The work mesh of the run.
    mesh: usize,
    /// The chain and the piece that are done again on other work meshes when
    /// the run lets go of a line, if they are.
    others: Option<(&'scope QuadLayout, Piece<'scope>)>,
}

impl<'scope> Side<'scope, '_> {
    /// Begins `piece` laid out by `chain` as `attempt` says.
    fn begin(self, chain: &QuadLayout, piece: Piece<'scope>, attempt: Attempt, then: Then, recorder: &dyn Recorder) {
        if !self.ahead.is_open() {
            return;
        }
        self.room.get_or_init(|| Room::for_more(OTHER_WORK_MESHES.len()));
        let chain = chain.clone();
        self.ahead.begin(self.scope, (self.mesh, attempt), Listening::of(recorder), move |stop, recorder| {
            let chain = QuadLayout { stop: stop.clone(), ..chain };
            let laid = chain.lay_out(piece, attempt, recorder);
            if let Ok(laid) = &laid
                && laid.misses()
            {
                match then {
                    Then::Nothing => {}
                    Then::Tries => self.begin_tries(&chain, piece, Tries::LastOnly, laid.missing(), recorder),
                    Then::Rest(missing) => self.begin_rest(&chain, piece, Tries::All, missing, recorder),
                }
            }
            laid
        });
    }

    /// Begins the first of the [`other_attempts`] of `piece` on this work
    /// mesh: those a run that lets go of a line comes to for sure. The rest
    /// follows once they let go of one too: each takes memory and slows the
    /// others down, for nothing if one of them holds.
    fn begin_tries(
        self,
        chain: &QuadLayout,
        piece: Piece<'scope>,
        tries: Tries,
        missing: Missing,
        recorder: &dyn Recorder,
    ) {
        let [held, _] = other_attempts(tries, missing, piece.config.singularity_reach);
        for (k, &attempt) in held.iter().enumerate() {
            let then = if k + 1 == held.len() { Then::Rest(missing) } else { Then::Nothing };
            self.begin(chain, piece, attempt, then, recorder);
        }
        if held.is_empty() {
            self.begin_rest(chain, piece, tries, missing, recorder);
        }
    }

    /// Begins the last of the [`other_attempts`] of `piece` on this work
    /// mesh, then the first on the others.
    fn begin_rest(
        self,
        chain: &QuadLayout,
        piece: Piece<'scope>,
        tries: Tries,
        missing: Missing,
        recorder: &dyn Recorder,
    ) {
        let [_, released] = other_attempts(tries, missing, piece.config.singularity_reach);
        for attempt in released {
            self.begin(chain, piece, attempt, Then::Nothing, recorder);
        }
        self.begin_other_work_meshes(recorder);
    }

    /// Begins the piece laid out on the other work meshes it is tried on.
    fn begin_other_work_meshes(self, recorder: &dyn Recorder) {
        let Some((chain, piece)) = self.others else { return };
        for (k, times) in OTHER_WORK_MESHES.into_iter().enumerate() {
            let (chain, piece) = chain.on_work_mesh(piece, times);
            let side = Self { mesh: k + 1, others: None, ..self };
            side.begin(&chain, piece, Attempt::PLAIN, Then::Tries, recorder);
        }
    }
}

/// A run on one work mesh: the piece, where its layouts are begun ahead, and
/// the tries finished that let go of a line, by what tells how they come out.
struct OnWorkMesh<'scope, 'env> {
    piece: Piece<'scope>,
    side: Side<'scope, 'env>,
    tries: Tries,
    /// The tries laid out, each with whether it is the same with its curves
    /// let go round acute corners.
    laid: Vec<(Attempt, bool)>,
    missed: Vec<(WorkMesh, CrossField)>,
    /// Of a draft: where its layout comes from, to keep it (see `drafted`).
    origin: Option<drafted::Origin>,
}

impl Hold {
    /// Whether a map read into `report` lets go of what must be held, with
    /// `shape_let_go` edges of the hard edges of the shape let go.
    fn lets_go(self, report: &Report, guides: &Guides, shape_let_go: usize) -> bool {
        match self {
            Hold::Any => false,
            Hold::Locked => {
                report.curves_let_go.iter().any(|&k| guides.curves.get(k as usize).is_some_and(|c| !c.free))
            }
            Hold::All => report.guides_let_go > 0 || shape_let_go > 0,
        }
    }
}

impl LayoutOutcome {
    /// Whether its map lets go of any line, curves drawn and hard edges
    /// alike.
    fn misses(&self) -> bool {
        match self {
            LayoutOutcome::Done(_, report, shape) => report.guides_let_go > 0 || *shape > 0,
            LayoutOutcome::LetGo(..) => true,
            LayoutOutcome::FallBack { underfed, .. } => !underfed,
        }
    }

    /// Whether acute corners were held in the field it was made from.
    fn held_corners(&self) -> bool {
        matches!(self, LayoutOutcome::Done(_, report, _) | LayoutOutcome::LetGo(report, _) if report.corners_held > 0)
    }

    /// Whether what it lets go of may lie round acute corners.
    fn near_acute_corners(&self) -> bool {
        match self {
            LayoutOutcome::Done(_, report, shape) | LayoutOutcome::LetGo(report, shape) => {
                report.acute_corners > 0 || *shape > 0
            }
            LayoutOutcome::FallBack { .. } => true,
        }
    }
}

/// A curve lost is counted as let go once a run is over: within it, it would
/// have the curves let go round their corners, or all of them, for one that
/// is lost.
fn count_lost(run: &mut Run) {
    if let Ok((_, report)) = run
        && report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST)
    {
        report.guides_let_go = report.guides_let_go.max(1);
    }
}

/// The locked curves drawn on a piece, by their index: those its runs must
/// not let go of.
struct Locked(Vec<usize>);

impl Locked {
    fn of(guides: &Guides) -> Self {
        Self((0..guides.curves.len()).filter(|&k| !guides.curves[k].free).collect())
    }

    fn is_empty(&self) -> bool {
        self.0.is_empty()
    }

    /// The locked curves `run` let go of.
    fn let_go(&self, run: &Run) -> Vec<usize> {
        match run {
            Ok((_, report)) => {
                let all = report.fell_back
                    || report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST || *cause == LINES_DROPPED);
                let let_go: HashSet<usize> = report.curves_let_go.iter().map(|&k| k as usize).collect();
                self.0.iter().copied().filter(|k| all || let_go.contains(k)).collect()
            }
            Err(Error::Numerical(_)) => self.0.clone(),
            Err(_) => Vec::new(),
        }
    }

    /// Whether `run` is better than `than`: it holds more of the locked
    /// curves, then it is less bad.
    fn better(&self, run: &Run, than: &Run) -> bool {
        (self.let_go(run).len(), badness(run)) < (self.let_go(than).len(), badness(than))
    }

    /// `other`, its lost curves counted, kept in place of `kept` where it is
    /// better. An error other than a numerical one ends the piece with it.
    fn weigh(&self, kept: &mut Run, mut other: Run) -> ControlFlow<Run> {
        count_lost(&mut other);
        if let Err(error) = &other
            && !matches!(error, Error::Numerical(_))
        {
            return ControlFlow::Break(other);
        }
        if self.better(&other, kept) {
            *kept = other;
        }
        ControlFlow::Continue(())
    }

    /// `kept`, unless it let go of a locked curve: then the error that names
    /// them.
    fn held(&self, kept: Run) -> Run {
        let let_go = self.let_go(&kept);
        if let_go.is_empty() {
            return kept;
        }
        let cause = match &kept {
            Ok((_, report)) => report.line_causes.first().map_or("the map folds over with it", |(cause, _)| cause),
            Err(_) => "no mesh could be made with it",
        };
        Err(Error::CurveLetGo { curves: let_go, cause: cause.to_string() })
    }
}

/// The settings a piece with lines drawn is done again under, each with how
/// far round a locked curve the hard edges found by their angle give way to
/// it: as asked; then, with a locked curve and hard edges found by their
/// angle, those edges let go near the curve, then all of them.
fn phases(locked: &Locked, config: &RemeshConfig) -> Vec<(f64, RemeshConfig)> {
    let mut phases = vec![(0.0, config.clone())];
    if !locked.is_empty() && config.edge_angle.is_some() {
        phases.push((LOCKED_CLEARANCE, config.clone()));
        phases.push((0.0, RemeshConfig { edge_angle: None, ..config.clone() }));
    }
    phases
}

/// What is told of a phase after the first (see [`phases`]).
fn phase_note(config: &RemeshConfig, clearance: f64) -> String {
    if config.edge_angle.is_some() {
        format!("done again with the hard edges found by their angle let go within {clearance} quads of a locked curve")
    } else {
        "done again without the hard edges found by their angle: they give way to a locked curve".to_string()
    }
}

/// Whether the run `kept` is worth doing again on another work mesh: it
/// failed on the numbers, or let go of something, unless it had too few
/// quads for its layout, since more triangles do not make for more quads.
fn worth_another_work_mesh(kept: &Run) -> bool {
    match kept {
        Err(Error::Numerical(_)) => true,
        Err(_) => false,
        Ok((_, report)) => badness(kept).0 > 0 && !report.fallback_causes.iter().any(|(cause, _)| *cause == UNDERFED),
    }
}

/// Reads what the map of `layout` let go of into `report`: the lines, the
/// curves drawn and why. Returns how many edges of the hard edges of the
/// shape it let go of.
fn read_map(work: &WorkMesh, layout: &tmesh::Layout, report: &mut Report) -> usize {
    let map = &layout.map.report;
    report.map_inversions = layout.tmesh.report.map_inversions;
    report.guides_let_go = map.guides_off_grid as usize;
    let shape_let_go = if work.shape_guide_edges.is_empty() {
        0
    } else {
        let shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
        map.loose_guides.iter().filter(|edge| shape.contains(*edge)).count()
    };
    let loose: HashSet<[u32; 2]> = map.loose_guides.iter().copied().collect();
    let mut curves_let_go: Vec<u32> =
        work.guide_edge_curves.iter().filter(|(edge, _)| loose.contains(edge)).map(|&(_, curve)| curve).collect();
    curves_let_go.sort_unstable();
    curves_let_go.dedup();
    report.curves_let_go = curves_let_go;
    if map.guides_off_grid {
        let whole = map.loose_guides.len() == work.guide_edges.len();
        report.line_causes = vec![(
            if whole { "the map folds over with them, whole" } else { "the map folds over near part of them" },
            1,
        )];
    }
    shape_let_go
}

/// Why the provisional chain must take over from `tmesh`, if it must. A
/// piece of surface with neither singularity nor border (a torus) has no
/// layout; a layout that went wrong cannot be meshed from, nor can vertices
/// be read off a map that folds over.
fn cannot_mesh(tmesh: &tmesh::TMesh, is_underfed: bool) -> Option<&'static str> {
    let report = &tmesh.report;
    if tmesh.patches.is_empty() || report.uncut_triangles > 0 {
        Some("nothing to cut the surface from (no singularity, border or hard edge)")
    } else if report.map_inversions > 0 {
        Some("the map folds over")
    } else if report.off_grid_edges > 0 {
        Some("a border or hard edge is off the grid lines of the map")
    } else if report.lost_traces > 0 || report.overlaps > 0 {
        Some("a trace got lost")
    } else if !report.is_valid() {
        Some("the layout is not made of rectangles")
    } else if is_underfed {
        Some(UNDERFED)
    } else {
        None
    }
}

/// A mesh settled on the input, with the edges of it along the lines of
/// the work mesh and what it was held to.
struct Settled {
    mesh: PolyMesh,
    lines: Lines,
    guide: Option<Features>,
}

impl Settled {
    /// Quads turned over beside a curve, whatever the lengths, put back.
    fn unfold_beside_curves(&mut self, input: &TriMesh, work: &WorkMesh, config: &RemeshConfig) {
        if work.guide_lines.is_empty() {
            return;
        }
        let surface = Bvh::build(input);
        if unfold(&mut self.mesh, input, &surface, self.guide.as_ref()) {
            let subdivided = fitted_subdivided(config.volume_fit, config.fitter);
            let lines = lines_of(&mut self.mesh, input, work, &surface, self.guide.as_ref(), subdivided);
            self.lines = if subdivided { lines.with_creases_of(&self.lines) } else { lines };
        }
    }
}

/// What the lengths of a layout are meshed and settled on the input with.
struct Meshing<'a> {
    input: &'a TriMesh,
    work: &'a WorkMesh,
    layout: &'a tmesh::Layout,
    edge_length: f64,
    relaxer: &'a dyn Relaxer,
    config: &'a RemeshConfig,
}

/// What the quantization of a layout tells, passed on to the recorder: its
/// steps, and each better grid it would keep, meshed as it comes (not yet
/// settled on the surface), for whoever watches the run.
struct Live<'a> {
    recorder: &'a mut dyn Recorder,
    meshing: &'a Meshing<'a>,
}

impl quantization::Progress for Live<'_> {
    fn step(&mut self, step: &str) -> Result<()> {
        self.recorder.begin(step)
    }

    fn count(&mut self, what: &str, value: usize) {
        self.recorder.count(what, value);
    }

    fn better(&mut self, best: &quantization::Quantization) {
        if !self.recorder.wants(recorder::BEST_GRID_STAGE) || !best.report.is_valid() || best.report.quads == 0 {
            return;
        }
        if let Ok((mesh, _)) = self.meshing.mesh(best) {
            self.recorder.record(recorder::BEST_GRID, Shape::Polygons(&mesh));
        }
    }

    fn watches(&self) -> bool {
        self.recorder.wants(recorder::BEST_GRID_STAGE)
    }

    fn trying(&mut self, lengths: &quantization::Quantization) {
        // Lengths with arcs closed up mesh into nothing worth seeing.
        if lengths.report.quads == 0 {
            return;
        }
        if let Ok((mesh, _)) = self.meshing.mesh(lengths)
            && !mesh.faces.is_empty()
        {
            self.recorder.record(recorder::TRYING_GRID, Shape::Polygons(&mesh));
        }
    }
}

impl Meshing<'_> {
    fn mesh(&self, lengths: &quantization::Quantization) -> Result<(PolyMesh, meshing::Report)> {
        meshing::create(meshing::Kind::PatchGrid).mesh(self.work, self.layout, lengths)
    }

    /// `mesh` settled on the input. The layout knows which of its vertices
    /// lie on a border or a hard edge.
    fn settle(&self, mut mesh: PolyMesh, meshed: meshing::Report, recorder: &mut dyn Recorder) -> Result<Settled> {
        let held = Some((meshed.on_feature, meshed.on_corner));
        let (lines, guide) = settle(
            &mut mesh,
            self.input,
            self.work,
            self.edge_length,
            held,
            self.relaxer,
            self.config.volume_fit,
            self.config.fitter,
            recorder,
        )?;
        Ok(Settled { mesh, lines, guide })
    }

    /// Closing the loops round a part may ask a strip for a row of quads it
    /// has no room for, which folds over. Where `settled` has a fold, the
    /// other lengths the quantization could have kept are meshed in turn,
    /// the plain lengths last, until one does not fold; of those meshed, the
    /// one with the fewest folds is kept, then the fewest spirals.
    fn fewest_folds(
        &self,
        settled: Settled,
        quantized: &quantization::Quantization,
        recorder: &mut dyn Recorder,
    ) -> Result<Settled> {
        let surface = Bvh::build(self.input);
        let spirals = |quantized: &quantization::Quantization| quantized.report.spirals.unwrap_or(f64::INFINITY);
        let folds = |mesh: &PolyMesh| crate::metrics::folded_faces(self.input, &surface, mesh);
        let mut score = (folds(&settled.mesh), spirals(quantized));
        let mut best = settled;
        for candidate in &quantized.candidates {
            if score.0 == 0 {
                break;
            }
            if !candidate.report.is_valid() || candidate.report.quads == 0 {
                continue;
            }
            let (mesh, meshed) = self.mesh(candidate)?;
            let other = self.settle(mesh, meshed, recorder)?;
            let other_score = (folds(&other.mesh), spirals(candidate));
            if other_score < score {
                let note = if candidate.report.turns_held == 0 {
                    format!("loops left as they were: closing them folded {} quads over", score.0)
                } else {
                    format!("other loops closed: the first ones folded {} quads over", score.0)
                };
                recorder.record("notes/loops", Shape::Note(&note));
                (score, best) = (other_score, other);
            }
        }
        Ok(best)
    }
}

impl QuadLayout {
    /// The chain on one connected piece. `least` is the fewest triangles its
    /// work mesh is given. Lines let go round acute tips before anything is
    /// laid out are let go as much as those the map lets go of, and told so.
    pub(super) fn remesh_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let began = Instant::now();
        let _busy = Busy::new();
        let (mesh, mut report) = self.remesh_piece_on_some(Piece { input, guides, config, least }, recorder)?;
        // The stages are those of the run kept: the time of the runs thrown
        // away (done again without the lines, or on another work mesh) and
        // of the work between the stages is told apart, so that the stages
        // add up to the time the piece took. (Those of a layout made ahead
        // were gone through beside others: they may add up to more.)
        let staged: std::time::Duration = report.timings.iter().map(|(_, time)| *time).sum();
        report.timings.push((OTHER_TIME, began.elapsed().saturating_sub(staged)));
        if report.tip_edges_let_go > 0 {
            let note = format!("{} edges of lines let go round acute tips", report.tip_edges_let_go);
            recorder.record("notes/lines", Shape::Note(&note));
            report.guides_let_go = report.guides_let_go.max(1);
            if !report.line_causes.iter().any(|(cause, _)| *cause == TIPS_LET_GO) {
                report.line_causes.push((TIPS_LET_GO, 1));
            }
        }
        Ok((mesh, report))
    }

    /// [`Self::remesh_piece_once`], done again while it lets go of a line
    /// that must be kept: a locked curve drawn, or a line asked for.
    ///
    /// Where a locked curve is let go, the hard edges found by their angle
    /// give way to it first: they are kept where the quads can follow them,
    /// a curve drawn is kept whatever it takes (#389). Then other work
    /// meshes are tried, on which a run is only finished if the map holds
    /// its lines: the first run that lets go of nothing is kept, or the
    /// least bad of them all. A locked curve still let go after all that is
    /// an error that names it ([`Error::CurveLetGo`]), not a mesh without it.
    /// Curves free to be let go are tried once, on the first work mesh.
    ///
    /// The runs after the first make only the last of the tries of
    /// [`Self::remesh_piece_once`] that the first run made (see [`Tries`]):
    /// on a low-poly head, where each costs seconds, they were most of the
    /// time (#389).
    fn remesh_piece_on_some(&self, piece: Piece, recorder: &mut dyn Recorder) -> Run {
        let locked = Locked::of(piece.guides);
        let retried = !locked.is_empty() || !piece.guides.lines.is_empty();
        let mut kept = None;
        for (clearance, config) in &phases(&locked, piece.config) {
            if kept.as_ref().is_some_and(|kept| locked.let_go(kept).is_empty()) {
                break;
            }
            let base = Self { locked_clearance: *clearance, ..self.clone() };
            let piece = Piece { config, ..piece };
            let ahead = LayoutsAhead::new(piece.drawn() && !config.drafting(), threads::count());
            // Within a limit of threads, those of the tries made ahead are
            // taken from the pool.
            let _beside = threads::Beside::new(ahead.beside());
            let mut room = OnceLock::new();
            let ended = std::thread::scope(|scope| {
                let _until = ahead.until_dropped();
                let side =
                    Side { ahead: &ahead, room: &room, scope, mesh: 0, others: retried.then_some((&base, piece)) };
                base.on_all_work_meshes(piece, &locked, &mut kept, side, recorder)
            });
            if room.take().is_some() {
                preprocess::shrink_prepared();
                shrink_looked_at();
            }
            if let ControlFlow::Break(end) = ended {
                return end;
            }
        }
        locked.held(kept.expect("there is a phase at least"))
    }

    /// The runs of one of the [`phases`]: on the first work mesh, then on the
    /// others while what is `kept` is worth it. The first of all, with
    /// nothing kept yet, is the only one where no line must be held, and for
    /// a draft.
    fn on_all_work_meshes<'scope>(
        &self,
        piece: Piece<'scope>,
        locked: &Locked,
        kept: &mut Option<Run>,
        side: Side<'scope, '_>,
        recorder: &mut dyn Recorder,
    ) -> ControlFlow<Run> {
        let retried = if locked.is_empty() { Hold::All } else { Hold::Locked };
        let kept = match kept {
            None => {
                // With a locked curve, a run that lets it go is not worth finishing.
                // A draft, which does not try again, is finished whatever it lets
                // go of: a locked curve let go is told by its report, not by an
                // error that the tries of a run might have spared.
                let first = if locked.is_empty() || piece.config.drafting() { Hold::Any } else { Hold::Locked };
                let mut run = self.remesh_piece_once(piece, first, Tries::All, side, recorder);
                count_lost(&mut run);
                if side.others.is_none() || piece.config.drafting() {
                    return ControlFlow::Break(run);
                }
                kept.insert(run)
            }
            Some(kept) => {
                if let Err(stop) = again(recorder, &phase_note(piece.config, self.locked_clearance)) {
                    return ControlFlow::Break(Err(stop));
                }
                locked.weigh(kept, self.remesh_piece_once(piece, retried, Tries::LastOnly, side, recorder))?;
                kept
            }
        };
        self.on_other_work_meshes(piece, locked, retried, kept, side, recorder)
    }

    /// This chain and `piece` on a work mesh of `times` the triangles.
    fn on_work_mesh<'a>(&self, piece: Piece<'a>, times: f64) -> (Self, Piece<'a>) {
        let scaled = |triangles: usize| (triangles as f64 * times) as usize;
        let chain = Self {
            triangles_per_quad: self.triangles_per_quad * times,
            max_triangles: scaled(self.max_triangles),
            ..self.clone()
        };
        (chain, Piece { least: scaled(piece.least), ..piece })
    }

    /// `kept` done again on other work meshes while it is worth it, each run
    /// only finished if its map holds the lines that must be kept: the
    /// locked curves, or once they are held, every line.
    fn on_other_work_meshes<'scope>(
        &self,
        piece: Piece<'scope>,
        locked: &Locked,
        retried: Hold,
        kept: &mut Run,
        side: Side<'scope, '_>,
        recorder: &mut dyn Recorder,
    ) -> ControlFlow<Run> {
        for (k, times) in OTHER_WORK_MESHES.into_iter().enumerate() {
            if !worth_another_work_mesh(kept) {
                break;
            }
            side.begin_other_work_meshes(recorder);
            let note = format!(
                "done again on another work mesh, of {times} times the triangles: lines were let go, or quads turned over"
            );
            if let Err(stop) = again(recorder, &note) {
                return ControlFlow::Break(Err(stop));
            }
            let (chain, piece) = self.on_work_mesh(piece, times);
            let hold = if locked.let_go(kept).is_empty() { Hold::All } else { retried };
            let side = Side { mesh: k + 1, others: None, ..side };
            locked.weigh(kept, chain.remesh_piece_once(piece, hold, Tries::LastOnly, side, recorder))?;
        }
        ControlFlow::Continue(())
    }

    /// [`Self::remesh_piece`], before what was let go round the tips is told,
    /// on one work mesh. `hold` says which of its runs are finished (see
    /// [`Hold`]); unless it is [`Hold::Any`], a piece whose map lets go of
    /// what must be held is not done again without its lines, and comes out
    /// as an error, cheaply.
    ///
    /// A run that lets go of a line is tried again in ways that may hold it,
    /// all of them or the last alone as `tries` says (see [`Tries`]); only a
    /// map that lets go of nothing more is taken from those tries.
    ///
    /// The layouts of those tries, and of the other work meshes the piece may
    /// come to, are begun ahead (see [`LayoutsAhead`]) as soon as the run is
    /// known to need them, or likely to.
    fn remesh_piece_once<'scope>(
        &self,
        piece: Piece<'scope>,
        hold: Hold,
        tries: Tries,
        side: Side<'scope, '_>,
        recorder: &mut dyn Recorder,
    ) -> Run {
        let outcome = self.tried(
            OnWorkMesh { piece, side, tries, laid: Vec::new(), missed: Vec::new(), origin: None },
            hold,
            recorder,
        );
        side.ahead.forget(|&(mesh, _)| mesh == side.mesh);
        let outcome = outcome?;
        // A piece that must hold its lines is not done again without them;
        // without retries, no piece is.
        let finishing = hold == Hold::Any;
        match outcome {
            LayoutOutcome::Done(mesh, report, 0) => Ok((mesh, report)),
            LayoutOutcome::LetGo(..) => Err(Error::Numerical("the map lets go of a line that must be held".into())),
            LayoutOutcome::FallBack { cause, .. } if !finishing => Err(Error::Numerical(cause.into())),
            LayoutOutcome::Done(mesh, report, _) => {
                self.with_hard_edges_let_go(piece, (mesh, report), finishing, recorder)
            }
            LayoutOutcome::FallBack { cause, underfed } => self.with_less(piece, cause, underfed, recorder),
        }
    }

    /// The first layout of a run that can be made, finished, and the tries
    /// after it as long as a line is let go of.
    fn tried(&self, mut run: OnWorkMesh, hold: Hold, recorder: &mut dyn Recorder) -> Result<LayoutOutcome> {
        let OnWorkMesh { piece, side, tries, .. } = run;
        let mut outcome = self.first_layout(&mut run, hold, recorder)?;
        if piece.drawn() && !piece.config.drafting() {
            if outcome.misses() {
                let missing = Missing {
                    held_corners: outcome.held_corners(),
                    near_acute_corners: outcome.near_acute_corners(),
                    released_alike: run.laid.last().is_some_and(|&(_, alike)| alike),
                };
                side.begin_tries(self, piece, tries, missing, recorder);
                if !matches!(outcome, LayoutOutcome::LetGo(..)) {
                    side.begin_rest(self, piece, tries, missing, recorder);
                }
            }
            if tries == Tries::All {
                outcome = self.without_held_corners(&mut run, outcome, recorder)?;
                outcome = self.without_cancelling_across_lines(&mut run, outcome, recorder)?;
            }
            outcome = self.with_corners_released(&mut run, outcome, recorder)?;
        }
        Ok(outcome)
    }

    /// The acute corners between a curve drawn and a hard edge are given a
    /// quarter turn, to hold both (see [`singularity::lock_acute_corners`]).
    /// Where the map cannot be made so, the chain is run again without: the
    /// field then matches the two lines as it will. Where that cannot be
    /// made either, it is the lines at the tips that cannot all be followed,
    /// whatever the field does between them: they are let go there.
    ///
    /// [`singularity::lock_acute_corners`]: crate::singularity::lock_acute_corners
    fn first_layout(&self, run: &mut OnWorkMesh, hold: Hold, recorder: &mut dyn Recorder) -> Result<LayoutOutcome> {
        let OnWorkMesh { piece, side, tries, .. } = *run;
        let mut layout = |corners, recorder: &mut dyn Recorder| {
            let laid = self.laid_out(run, Attempt::new(true, corners), recorder)?;
            if laid.misses() {
                side.begin_tries(self, piece, tries, laid.missing(), recorder);
                // In the long part of the run there is time for the rest.
                if !hold.lets_go(&laid.report, piece.guides, laid.shape_let_go) {
                    side.begin_rest(self, piece, tries, laid.missing(), recorder);
                }
            }
            self.finished(run, laid, hold, recorder)
        };
        match layout(Corners::Held, recorder) {
            Err(Error::Numerical(cause)) if piece.drawn() && !piece.config.drafting() => {
                again(recorder, &format!("done again without its acute corners held: {cause}"))?;
                match layout(Corners::Free, recorder) {
                    Err(Error::Numerical(cause)) => {
                        again(recorder, &format!("done again with its curves let go round acute corners: {cause}"))?;
                        layout(Corners::Released, recorder)
                    }
                    again => again,
                }
            }
            outcome => outcome,
        }
    }

    /// Where the map of `outcome` lets go of a line with its acute corners
    /// held, the chain is run without: of the two, the one that lets go of
    /// less is kept. Without, the map may not be made either: the first is
    /// kept then.
    fn without_held_corners(
        &self,
        run: &mut OnWorkMesh,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.misses() && outcome.held_corners()) {
            return Ok(outcome);
        }
        again(recorder, "done again without its acute corners held: the map let go")?;
        self.if_it_holds_more(run, outcome, Attempt::new(true, Corners::Free), recorder)
    }

    /// The piece laid out as `attempt` says, if that can be done and lets go
    /// of no line; else `outcome`, what there was before.
    fn if_it_holds_more(
        &self,
        run: &mut OnWorkMesh,
        outcome: LayoutOutcome,
        attempt: Attempt,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        Ok(self.holding_every_line(run, attempt, recorder)?.unwrap_or(outcome))
    }

    /// The piece laid out as `attempt` says and finished, if that can be done
    /// and lets go of no line. A layout made from the same field on the same
    /// work mesh as that of a try before, which let go of one, is not
    /// finished: it would come out the same.
    fn holding_every_line(
        &self,
        run: &mut OnWorkMesh,
        attempt: Attempt,
        recorder: &mut dyn Recorder,
    ) -> Result<Option<LayoutOutcome>> {
        let tried = self.laid_out(run, attempt, recorder).and_then(|laid| {
            if run.missed.iter().any(|(work, field)| *work == laid.work && *field == laid.field) {
                recorder.record("notes/lines", Shape::Note(SAME_LAYOUT));
                return Ok(None);
            }
            self.finished(run, laid, Hold::All, recorder).map(Some)
        });
        match tried {
            Err(Error::Cancelled) => Err(Error::Cancelled),
            Ok(tried) => Ok(tried.filter(|outcome| !outcome.misses())),
            Err(_) => Ok(None),
        }
    }

    /// The piece laid out as `attempt` says: made ahead, by the draft before
    /// this run, or now.
    fn laid_out(&self, run: &mut OnWorkMesh, attempt: Attempt, recorder: &mut dyn Recorder) -> Result<LaidOut> {
        let laid = match run.side.ahead.take((run.side.mesh, attempt), recorder) {
            Some(laid) => laid?,
            None if run.piece.config.draft => {
                let lay_out = |recorder: &mut dyn Recorder| self.lay_out(run.piece, attempt, recorder);
                drafted::laid_by_draft(self, &run.piece, attempt, recorder, lay_out).map(|(origin, laid)| {
                    run.origin = Some(origin);
                    laid
                })
            }
            None => drafted::take(self, &run.piece, attempt, recorder)
                .unwrap_or_else(|| self.lay_out(run.piece, attempt, recorder)),
        }?;
        run.laid.push((attempt, laid.released_alike));
        Ok(laid)
    }

    /// [`Self::finish`], and what tells a layout like this one kept if it
    /// lets go of a line: unless the map told so, which costs nothing to
    /// find again. That of a draft, which makes no other try, is kept for the
    /// run after it.
    fn finished(
        &self,
        run: &mut OnWorkMesh,
        laid: LaidOut,
        hold: Hold,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        let outcome = self.finish(run.piece, &laid, hold, recorder);
        if let Some(origin) = run.origin.take() {
            if outcome.is_ok() {
                drafted::keep(origin, laid);
            }
            return outcome;
        }
        if outcome.as_ref().map_or(true, |outcome| outcome.misses() && !matches!(outcome, LayoutOutcome::LetGo(..))) {
            run.missed.push((laid.work, laid.field));
        }
        outcome
    }

    /// Cancelling singularities across a line drawn changes how the field
    /// turns inside it, and the map may then fold with the line: a loop
    /// drawn on the flat face of a box, between singularities half a quad on
    /// either side of it (#195). Before any line is let go, the chain is run
    /// again with no cancellation across the lines.
    fn without_cancelling_across_lines(
        &self,
        run: &mut OnWorkMesh,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.misses() && run.piece.config.singularity_reach > 0.0) {
            return Ok(outcome);
        }
        again(recorder, "done again with no singularities cancelled across its lines")?;
        self.if_it_holds_more(run, outcome, Attempt::new(false, Corners::Held), recorder)
    }

    /// Last, the curves are let go round the acute corners, and that is
    /// told: better than letting go of all of them. With singularities
    /// cancelled across the lines, then without. What was let go round the
    /// tips is told with the rest (see [`Self::remesh_piece`]).
    fn with_corners_released(
        &self,
        run: &mut OnWorkMesh,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.near_acute_corners() && outcome.misses()) {
            return Ok(outcome);
        }
        for across_lines in [true, false] {
            if !across_lines && run.piece.config.singularity_reach <= 0.0 {
                break;
            }
            // Where there is none, it would be laid out as it was: it is not a
            // try to tell of.
            if run.laid.iter().any(|&(laid, alike)| alike && laid.across_lines == across_lines) {
                recorder.record("notes/lines", Shape::Note(NOTHING_TO_RELEASE));
                continue;
            }
            again(recorder, if across_lines { RELEASED } else { RELEASED_NOT_CANCELLED })?;
            let again = self.holding_every_line(run, Attempt::new(across_lines, Corners::Released), recorder)?;
            if let Some(again @ LayoutOutcome::Done(..)) = again {
                return Ok(again);
            }
        }
        Ok(outcome)
    }

    /// A mesh whose map let go of hard edges of the shape with the lines
    /// drawn. The field was made for those lines, and without them it may
    /// not fold the map with the hard edges: a box with its edges and no
    /// line drawn on it is better than a box rounded where the line was let
    /// go (#195). Only a piece `finishing` is done again without them.
    fn with_hard_edges_let_go(
        &self,
        piece: Piece,
        (mesh, mut report): (PolyMesh, Report),
        finishing: bool,
        recorder: &mut dyn Recorder,
    ) -> Run {
        let held = piece.held_lines();
        if finishing
            && !piece.config.drafting()
            && (!piece.guides.curves.is_empty() || held.len() < piece.guides.lines.len())
        {
            let free = Guides { curves: &[], lines: &held, ..*piece.guides };
            let note = "done again without its lines: letting go of them took hard edges with them";
            if let Some((mesh, mut report, 0)) =
                self.again_with_less(Piece { guides: &free, ..piece }, note, recorder)?
            {
                piece.let_go_of_all(&mut report, LINES_DROPPED);
                return Ok((mesh, report));
            }
        }
        if piece.drawn() {
            report.guides_let_go = 1;
            report.line_causes.push((EDGE_LET_GO, 1));
        }
        Ok((mesh, report))
    }

    /// A piece the layout could not be meshed from, for `cause`, done again
    /// with less: lines that must be kept alone, without the others, the
    /// curves and the hard edges; then, with guide curves, without them,
    /// since the layout without the lines drawn is still better than the
    /// other chain, the hard edges of the shape kept the first time (a curve
    /// that cannot be held should not cost a box its edges, #195); then
    /// without any line. Last, the integer-grid chain takes over.
    fn with_less(&self, piece: Piece, cause: &'static str, underfed: bool, recorder: &mut dyn Recorder) -> Run {
        let config = piece.config;
        let tries = !config.drafting() && !underfed;
        let held = piece.held_lines();
        let more =
            held.len() < piece.guides.lines.len() || !piece.guides.curves.is_empty() || config.edge_angle.is_some();
        if tries && !held.is_empty() && more {
            let kept = Guides { curves: &[], lines: &held, ..*piece.guides };
            let kept_config = RemeshConfig { edge_angle: None, ..config.clone() };
            let note = format!("done again with its held lines only: {cause}");
            let fewer = Piece { guides: &kept, config: &kept_config, ..piece };
            if let Some((mesh, mut report, _)) = self.again_with_less(fewer, &note, recorder)? {
                piece.let_go_of_all(&mut report, cause);
                return Ok((mesh, report));
            }
        }
        if tries && piece.drawn() && config.edge_angle.is_some() {
            let free = Guides { curves: &[], lines: &held, ..*piece.guides };
            let note = format!("done again without its lines, with its hard edges: {cause}");
            if let Some((mesh, mut report, _)) =
                self.again_with_less(Piece { guides: &free, ..piece }, &note, recorder)?
            {
                piece.let_go_of_all(&mut report, cause);
                return Ok((mesh, report));
            }
        }
        if tries && (piece.drawn() || config.edge_angle.is_some()) {
            let free = Guides { curves: &[], lines: &[], ..*piece.guides };
            let free_config = RemeshConfig { edge_angle: None, ..config.clone() };
            let note = format!("done again without its lines: {cause}");
            let fewer = Piece { guides: &free, config: &free_config, ..piece };
            if let Some((mesh, mut report, _)) = self.again_with_less(fewer, &note, recorder)? {
                piece.let_go_of_all(&mut report, cause);
                if piece.drawn() && config.edge_angle.is_some() {
                    report.line_causes.push((EDGE_LET_GO, 1));
                }
                return Ok((mesh, report));
            }
        }
        fall_back(piece.input, config, piece.least, cause, recorder)
    }

    /// `piece` laid out again, with less than was asked of it, as `note`
    /// tells: the mesh of a run finished, its report, and how many edges of
    /// the shape it let go of.
    fn again_with_less(
        &self,
        piece: Piece,
        note: &str,
        recorder: &mut dyn Recorder,
    ) -> Result<Option<(PolyMesh, Report, usize)>> {
        again(recorder, note)?;
        let laid = self.lay_out(piece, Attempt::PLAIN, recorder)?;
        match self.finish(piece, &laid, Hold::Any, recorder)? {
            LayoutOutcome::Done(mesh, report, shape) => Ok(Some((mesh, report, shape))),
            _ => Ok(None),
        }
    }

    /// The first part of the chain on one connected piece, down to its cut
    /// into rectangles.
    fn lay_out(&self, piece: Piece, attempt: Attempt, recorder: &mut dyn Recorder) -> Result<LaidOut> {
        let Piece { input, guides, config, least } = piece;
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let size =
            WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles, stop: self.stop.clone() };
        let Fields { work, field, edge_length, quads, released_alike } = fields(
            input,
            config,
            &size,
            Some(guides),
            attempt.across_lines,
            attempt.corners,
            self.locked_clearance,
            &mut report,
            &mut clock,
            recorder,
        )?;

        recorder.begin("layout")?;
        let request = tmesh::Request { edge_length, stop: self.stop.clone() };
        let layout = tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &request)?;
        let shape_let_go = read_map(&work, &layout, &mut report);
        clock.lap(&mut report, "layout");
        recorder.count(recorder::RECTANGLES, layout.tmesh.patches.len());
        recorder::show_map(recorder, &work, &layout.map);
        recorder::show_tracing(recorder, &work, &layout);
        recorder::show_layout(recorder, &work, &layout);
        let first_lengths = quantization::FirstLengths::default();
        Ok(LaidOut { work, field, layout, edge_length, quads, report, shape_let_go, released_alike, first_lengths })
    }

    /// The rest of the chain on a piece laid out, the whole lengths and the
    /// mesh, or why the provisional chain must take over. `hold` says whether
    /// a map that lets go of lines is worth it.
    fn finish(&self, piece: Piece, laid: &LaidOut, hold: Hold, recorder: &mut dyn Recorder) -> Result<LayoutOutcome> {
        let Piece { input, guides, config, .. } = piece;
        let &LaidOut { ref work, ref layout, edge_length, quads, mut shape_let_go, .. } = laid;
        let mut report = laid.report.clone();
        // A run that lets go of what must be held is not quantized: that is
        // where the time goes, and its mesh would not be kept.
        if hold.lets_go(&report, guides, shape_let_go) {
            return Ok(LayoutOutcome::LetGo(report, shape_let_go));
        }
        let is_underfed = laid.is_underfed();
        if let Some(cause) = cannot_mesh(&layout.tmesh, is_underfed) {
            return Ok(LayoutOutcome::FallBack { cause, underfed: is_underfed });
        }

        let mut clock = Stopwatch::start();
        recorder.begin("quantization")?;
        let first = Some(laid.first_lengths.clone());
        let request = quantization::Request { first, ..self.quantization_request(config, quads)? };
        let relaxer = relax::create(self.relaxer);
        let meshing = Meshing { input, work, layout, edge_length, relaxer: relaxer.as_ref(), config };
        let quantized = quantization::create(quantization::Kind::WalkCancelling).quantize_told(
            &layout.tmesh,
            &request,
            &mut Live { recorder: &mut *recorder, meshing: &meshing },
        )?;
        clock.lap(&mut report, "quantization");
        recorder.count(recorder::LENGTHS, layout.tmesh.arcs.len());
        recorder::show_lengths(recorder, work, &layout.tmesh, &quantized);
        if !quantized.report.is_valid() || quantized.report.quads == 0 {
            return Ok(LayoutOutcome::FallBack { cause: "no sound whole lengths for the layout", underfed: false });
        }

        recorder.begin("meshing")?;
        let (mesh, meshed) = meshing.mesh(&quantized)?;
        clock.lap(&mut report, "meshing");
        recorder.record("meshing/quads", Shape::Polygons(&mesh));
        let mut settled = meshing.settle(mesh, meshed, recorder)?;
        clock.lap(&mut report, "relaxation");
        // Hurried, the run keeps what it has.
        if quantized.report.turns_held > 0 && !config.drafting() {
            settled = meshing.fewest_folds(settled, &quantized, recorder)?;
            clock.lap(&mut report, "folds");
        }
        settled.unfold_beside_curves(input, work, config);

        // A hard edge may be broken without the map knowing of it. Where an
        // acute corner was held, that is what broke it; elsewhere it is let
        // go of like those the map knows of.
        if breaks_a_hard_edge(&settled.mesh, work, edge_length) {
            // With a locked curve, the hard edge gives way to it: the mesh
            // that holds the curve is kept, and tells of the edge.
            let locked = matches!(hold, Hold::Locked);
            if report.corners_held > 0 && !locked {
                let cause = "a hard edge is broken round an acute corner held";
                recorder.record("notes/lines", Shape::Note(cause));
                return Ok(LayoutOutcome::FallBack { cause, underfed: false });
            }
            if shape_let_go == 0 {
                recorder.record("notes/lines", Shape::Note("a hard edge is broken"));
            }
            shape_let_go = shape_let_go.max(1);
        }
        let Settled { mesh, lines, .. } = settled;
        lines.into_report(&mut report);
        let lost = lost_curves(&mesh, work, edge_length);
        if !lost.is_empty() {
            report.line_causes.push((CURVE_LOST, 1));
            report.curves_let_go.extend(lost);
            report.curves_let_go.sort_unstable();
            report.curves_let_go.dedup();
        }
        report.turned_over = turned_over(&mesh, input, work, edge_length);
        report.stats = mesh.stats();
        recorder.count(recorder::QUADS, mesh.faces.len());
        Ok(LayoutOutcome::Done(mesh, report, shape_let_go))
    }

    /// What the quantization of a layout is asked for `quads` under `config`.
    fn quantization_request(&self, config: &RemeshConfig, quads: f64) -> Result<quantization::Request> {
        Ok(quantization::Request {
            quads: Some((quads.round() as usize).max(1)),
            tolerance: self.budget_tolerance,
            close_turns: config.close_loops,
            merge_singularities: config.merge_singularities,
            closing_work: (config.closing_work > 0).then_some(config.closing_work),
            hurry: config.hurry.clone(),
            slow: (config.quality == crate::config::Quality::Slow).then(|| quantization::Slow {
                selector: config.ring_selector.clone(),
                time_limit: std::time::Duration::from_secs_f64(config.slow_time_limit),
                work_limit: (config.slow_work_limit > 0.0).then_some(config.slow_work_limit),
            }),
            experiment: quantization::Experiment::from_env()?.seeded(config.seed),
            first: None,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_large_layout_of_more_rectangles_than_quads_is_given_up() {
        // The watermill of DT-155, with and without its railings sized.
        assert!(underfed(5514, 2969.0));
        assert!(!underfed(2256, 2969.0));
        // Small layouts are quantized whatever the number: a sphere asked
        // for four quads, a small piece of a few hundred rectangles.
        assert!(!underfed(12, 4.0));
        assert!(!underfed(360, 83.0));
        assert!(!underfed(UNDERFED_LAYOUT, 10.0));
        assert!(underfed(UNDERFED_LAYOUT + 1, 10.0));
    }
}
