use crate::clock::Instant;
use std::collections::HashSet;
use std::ops::ControlFlow;

use crate::config::RemeshConfig;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::meshing;
use crate::pipeline::Report;
use crate::preprocess::WorkMesh;
use crate::quantization;
use crate::recorder::{self, Recorder, Shape};
use crate::relax::{Features, Squaring};
use crate::spatial::Bvh;
use crate::tmesh;

use super::integer_grid::fall_back;
use super::quad_layout::QuadLayout;
use super::settle::{Lines, breaks_a_hard_edge, lines_of, lost_curves, settle, turned_over, unfold};
use super::sizes::{Fields, WorkSize, fields};
use super::{Guides, OTHER_TIME, Stopwatch};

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
struct Piece<'a> {
    input: &'a TriMesh,
    guides: &'a Guides<'a>,
    config: &'a RemeshConfig,
    least: usize,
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
/// lines or not, what is done at its acute corners, and which of its runs
/// are finished.
#[derive(Clone, Copy)]
struct Attempt {
    across_lines: bool,
    corners: Corners,
    hold: Hold,
}

impl Attempt {
    /// The run as asked: singularities cancelled across the lines, acute
    /// corners held, finished whatever it lets go of.
    const PLAIN: Self = Self { across_lines: true, corners: Corners::Held, hold: Hold::Any };

    /// A run tried in case it does better, finished only if its map holds
    /// every line.
    fn strict(across_lines: bool, corners: Corners) -> Self {
        Self { across_lines, corners, hold: Hold::All }
    }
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
    fn unfold_beside_curves(&mut self, input: &TriMesh, work: &WorkMesh) {
        if work.guide_lines.is_empty() {
            return;
        }
        let surface = Bvh::build(input);
        if unfold(&mut self.mesh, input, &surface, self.guide.as_ref()) {
            self.lines = lines_of(&mut self.mesh, input, work, &surface, self.guide.as_ref());
        }
    }
}

/// What the lengths of a layout are meshed and settled on the input with.
struct Meshing<'a> {
    input: &'a TriMesh,
    work: &'a WorkMesh,
    layout: &'a tmesh::Layout,
    edge_length: f64,
    relaxer: &'a Squaring,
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
        let (mesh, mut report) = self.remesh_piece_on_some(Piece { input, guides, config, least }, recorder)?;
        // The stages are those of the run kept: the time of the runs thrown
        // away (done again without the lines, or on another work mesh) and
        // of the work between the stages is told apart, so that the stages
        // add up to the time the piece took.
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
        // With a locked curve, a run that lets it go is not worth finishing.
        // A draft, which does not try again, is finished whatever it lets
        // go of: a locked curve let go is told by its report, not by an
        // error that the tries of a run might have spared.
        let first = if locked.is_empty() || piece.config.drafting() { Hold::Any } else { Hold::Locked };
        let mut kept = self.remesh_piece_once(piece, first, Tries::All, recorder);
        count_lost(&mut kept);
        if (locked.is_empty() && piece.guides.lines.is_empty()) || piece.config.drafting() {
            return kept;
        }
        let retried = if locked.is_empty() { Hold::All } else { Hold::Locked };
        for (phase, (clearance, config)) in phases(&locked, piece.config).iter().enumerate() {
            let base = Self { locked_clearance: *clearance, ..self.clone() };
            let piece = Piece { config, ..piece };
            if phase > 0 {
                if locked.let_go(&kept).is_empty() {
                    break;
                }
                again(recorder, &phase_note(config, *clearance))?;
                let other = base.remesh_piece_once(piece, retried, Tries::LastOnly, recorder);
                if let ControlFlow::Break(end) = locked.weigh(&mut kept, other) {
                    return end;
                }
            }
            if let ControlFlow::Break(end) = base.on_other_work_meshes(piece, &locked, retried, &mut kept, recorder) {
                return end;
            }
        }
        locked.held(kept)
    }

    /// `kept` done again on other work meshes while it is worth it, each run
    /// only finished if its map holds the lines that must be kept: the
    /// locked curves, or once they are held, every line.
    fn on_other_work_meshes(
        &self,
        piece: Piece,
        locked: &Locked,
        retried: Hold,
        kept: &mut Run,
        recorder: &mut dyn Recorder,
    ) -> ControlFlow<Run> {
        for times in OTHER_WORK_MESHES {
            if !worth_another_work_mesh(kept) {
                break;
            }
            let note = format!(
                "done again on another work mesh, of {times} times the triangles: lines were let go, or quads turned over"
            );
            if let Err(stop) = again(recorder, &note) {
                return ControlFlow::Break(Err(stop));
            }
            let scaled = |triangles: usize| (triangles as f64 * times) as usize;
            let chain = Self {
                triangles_per_quad: self.triangles_per_quad * times,
                max_triangles: scaled(self.max_triangles),
                ..self.clone()
            };
            let hold = if locked.let_go(kept).is_empty() { Hold::All } else { retried };
            let other =
                chain.remesh_piece_once(Piece { least: scaled(piece.least), ..piece }, hold, Tries::LastOnly, recorder);
            locked.weigh(kept, other)?;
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
    fn remesh_piece_once(&self, piece: Piece, hold: Hold, tries: Tries, recorder: &mut dyn Recorder) -> Run {
        let mut outcome = self.first_layout(piece, hold, recorder)?;
        if piece.drawn() && !piece.config.drafting() {
            if tries == Tries::All {
                outcome = self.without_held_corners(piece, outcome, recorder)?;
                outcome = self.without_cancelling_across_lines(piece, outcome, recorder)?;
            }
            outcome = self.with_corners_released(piece, outcome, recorder)?;
        }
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

    /// The acute corners between a curve drawn and a hard edge are given a
    /// quarter turn, to hold both (see [`singularity::lock_acute_corners`]).
    /// Where the map cannot be made so, the chain is run again without: the
    /// field then matches the two lines as it will. Where that cannot be
    /// made either, it is the lines at the tips that cannot all be followed,
    /// whatever the field does between them: they are let go there.
    ///
    /// [`singularity::lock_acute_corners`]: crate::singularity::lock_acute_corners
    fn first_layout(&self, piece: Piece, hold: Hold, recorder: &mut dyn Recorder) -> Result<LayoutOutcome> {
        let attempt = |corners| Attempt { across_lines: true, corners, hold };
        match self.layout_piece(piece, attempt(Corners::Held), recorder) {
            Err(Error::Numerical(cause)) if piece.drawn() && !piece.config.drafting() => {
                again(recorder, &format!("done again without its acute corners held: {cause}"))?;
                match self.layout_piece(piece, attempt(Corners::Free), recorder) {
                    Err(Error::Numerical(cause)) => {
                        again(recorder, &format!("done again with its curves let go round acute corners: {cause}"))?;
                        self.layout_piece(piece, attempt(Corners::Released), recorder)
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
        piece: Piece,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.misses() && outcome.held_corners()) {
            return Ok(outcome);
        }
        again(recorder, "done again without its acute corners held: the map let go")?;
        self.if_it_holds_more(piece, outcome, Attempt::strict(true, Corners::Free), recorder)
    }

    /// `piece` laid out as `attempt` says, if that can be done and lets go
    /// of no line; else `outcome`, what there was before.
    fn if_it_holds_more(
        &self,
        piece: Piece,
        outcome: LayoutOutcome,
        attempt: Attempt,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        match self.layout_piece(piece, attempt, recorder) {
            Err(Error::Cancelled) => Err(Error::Cancelled),
            Ok(again) if !again.misses() => Ok(again),
            _ => Ok(outcome),
        }
    }

    /// Cancelling singularities across a line drawn changes how the field
    /// turns inside it, and the map may then fold with the line: a loop
    /// drawn on the flat face of a box, between singularities half a quad on
    /// either side of it (#195). Before any line is let go, the chain is run
    /// again with no cancellation across the lines.
    fn without_cancelling_across_lines(
        &self,
        piece: Piece,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.misses() && piece.config.singularity_reach > 0.0) {
            return Ok(outcome);
        }
        again(recorder, "done again with no singularities cancelled across its lines")?;
        self.if_it_holds_more(piece, outcome, Attempt::strict(false, Corners::Held), recorder)
    }

    /// Last, the curves are let go round the acute corners, and that is
    /// told: better than letting go of all of them. With singularities
    /// cancelled across the lines, then without. What was let go round the
    /// tips is told with the rest (see [`Self::remesh_piece`]).
    fn with_corners_released(
        &self,
        piece: Piece,
        outcome: LayoutOutcome,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        if !(outcome.near_acute_corners() && outcome.misses()) {
            return Ok(outcome);
        }
        for across_lines in [true, false] {
            if !across_lines && piece.config.singularity_reach <= 0.0 {
                break;
            }
            again(recorder, if across_lines { RELEASED } else { RELEASED_NOT_CANCELLED })?;
            match self.layout_piece(piece, Attempt::strict(across_lines, Corners::Released), recorder) {
                Err(Error::Cancelled) => return Err(Error::Cancelled),
                Ok(again) if matches!(again, LayoutOutcome::Done(..)) && !again.misses() => return Ok(again),
                _ => {}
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
        match self.layout_piece(piece, Attempt::PLAIN, recorder)? {
            LayoutOutcome::Done(mesh, report, shape) => Ok(Some((mesh, report, shape))),
            _ => Ok(None),
        }
    }

    /// Runs the layout and quantization chain on one connected piece, or
    /// tells why the provisional chain must take over.
    fn layout_piece(&self, piece: Piece, attempt: Attempt, recorder: &mut dyn Recorder) -> Result<LayoutOutcome> {
        let Piece { input, guides, config, least } = piece;
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let size = WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles };
        let Fields { work, field, edge_length, quads } = fields(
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
        let layout = tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &tmesh::Request { edge_length })?;
        let mut shape_let_go = read_map(&work, &layout, &mut report);
        clock.lap(&mut report, "layout");
        recorder.count(recorder::RECTANGLES, layout.tmesh.patches.len());
        recorder::show_map(recorder, &work, &layout.map);
        recorder::show_tracing(recorder, &work, &layout);
        recorder::show_layout(recorder, &work, &layout);
        // A run that lets go of what must be held is not quantized: that is
        // where the time goes, and its mesh would not be kept.
        if attempt.hold.lets_go(&report, guides, shape_let_go) {
            return Ok(LayoutOutcome::LetGo(report, shape_let_go));
        }
        let is_underfed = underfed(layout.tmesh.patches.len(), quads);
        if let Some(cause) = cannot_mesh(&layout.tmesh, is_underfed) {
            return Ok(LayoutOutcome::FallBack { cause, underfed: is_underfed });
        }

        recorder.begin("quantization")?;
        let request = self.quantization_request(config, quads)?;
        let meshing = Meshing { input, work: &work, layout: &layout, edge_length, relaxer: &self.relaxer, config };
        let quantized = quantization::create(quantization::Kind::WalkCancelling).quantize_told(
            &layout.tmesh,
            &request,
            &mut Live { recorder: &mut *recorder, meshing: &meshing },
        )?;
        clock.lap(&mut report, "quantization");
        recorder.count(recorder::LENGTHS, layout.tmesh.arcs.len());
        recorder::show_lengths(recorder, &work, &layout.tmesh, &quantized);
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
        settled.unfold_beside_curves(input, &work);

        // A hard edge may be broken without the map knowing of it. Where an
        // acute corner was held, that is what broke it; elsewhere it is let
        // go of like those the map knows of.
        if breaks_a_hard_edge(&settled.mesh, &work, edge_length) {
            // With a locked curve, the hard edge gives way to it: the mesh
            // that holds the curve is kept, and tells of the edge.
            let locked = matches!(attempt.hold, Hold::Locked);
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
        let lost = lost_curves(&mesh, &work, edge_length);
        if !lost.is_empty() {
            report.line_causes.push((CURVE_LOST, 1));
            report.curves_let_go.extend(lost);
            report.curves_let_go.sort_unstable();
            report.curves_let_go.dedup();
        }
        report.turned_over = turned_over(&mesh, input, &work, edge_length);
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
