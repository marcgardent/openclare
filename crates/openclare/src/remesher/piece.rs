use crate::clock::Instant;
use std::collections::HashSet;

use crate::config::RemeshConfig;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::meshing;
use crate::pipeline::Report;
use crate::quantization;
use crate::recorder::{self, Recorder, Shape};
use crate::spatial::Bvh;
use crate::tmesh;

use super::integer_grid::fall_back;
use super::quad_layout::QuadLayout;
use super::settle::{breaks_a_hard_edge, lines_of, lost_curves, settle, turned_over, unfold};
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
    /// As [`Self::Locked`], a run made once, without the tries that follow
    /// a map that lets go: done again on another work mesh, or with hard
    /// edges let go, after a first run that made them.
    LockedOnce,
    /// Runs whose map holds every line, curves drawn and hard edges alike:
    /// a run tried in case it does better than one already finished.
    All,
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

/// Whether acute corners were held in the field `outcome` was made from.
fn outcome_held_corners(outcome: &LayoutOutcome) -> bool {
    matches!(outcome, LayoutOutcome::Done(_, report, _) | LayoutOutcome::LetGo(report, _) if report.corners_held > 0)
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
        let (mesh, mut report) = self.remesh_piece_on_some(input, guides, config, least, recorder)?;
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
    fn remesh_piece_on_some(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        // A curve lost is counted as let go once a run is over: within it, it
        // would have the curves let go round their corners, or all of them,
        // for one that is lost.
        let count_lost = |run: &mut Result<(PolyMesh, Report)>| {
            if let Ok((_, report)) = run
                && report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST)
            {
                report.guides_let_go = report.guides_let_go.max(1);
            }
        };
        let locked: Vec<usize> = (0..guides.curves.len()).filter(|&k| !guides.curves[k].free).collect();
        // With a locked curve, a run that lets it go is not worth finishing.
        // A draft, which does not try again, is finished whatever it lets
        // go of: a locked curve let go is told by its report, not by an
        // error that the tries of a run might have spared.
        let first = if locked.is_empty() || config.draft { Hold::Any } else { Hold::Locked };
        let mut kept = self.remesh_piece_once(input, guides, config, least, first, recorder);
        count_lost(&mut kept);
        if (locked.is_empty() && guides.lines.is_empty()) || config.draft {
            return kept;
        }
        let retried = if locked.is_empty() { Hold::All } else { Hold::LockedOnce };
        // The locked curves a run let go of.
        let locked_let_go = |run: &Result<(PolyMesh, Report)>| -> Vec<usize> {
            match run {
                Ok((_, report)) => {
                    let all = report.fell_back
                        || report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST || *cause == LINES_DROPPED);
                    let let_go: HashSet<usize> = report.curves_let_go.iter().map(|&k| k as usize).collect();
                    locked.iter().copied().filter(|k| all || let_go.contains(k)).collect()
                }
                Err(Error::Numerical(_)) => locked.clone(),
                Err(_) => Vec::new(),
            }
        };
        // Which of two runs is better: the one that holds its locked curves,
        // then the least bad.
        let better = |run: &Result<(PolyMesh, Report)>, than: &Result<(PolyMesh, Report)>| {
            (locked_let_go(run).len(), badness(run)) < (locked_let_go(than).len(), badness(than))
        };
        // Then the run is done again on other work meshes; with a locked
        // curve let go, the hard edges found by their angle give way to it,
        // near it first, then all of them, and the work meshes are tried
        // again with each. Those runs are made once each, without the tries
        // of [`Self::remesh_piece_once`] that the first run made: on a
        // low-poly head, where each costs seconds, they were most of the
        // time (#389).
        let mut phases = vec![(0.0, config.clone())];
        if !locked.is_empty() && config.edge_angle.is_some() {
            phases.push((LOCKED_CLEARANCE, config.clone()));
            phases.push((0.0, RemeshConfig { edge_angle: None, ..config.clone() }));
        }
        for (phase, (clearance, phase_config)) in phases.iter().enumerate() {
            let base = Self { locked_clearance: *clearance, ..self.clone() };
            if phase > 0 {
                if locked_let_go(&kept).is_empty() {
                    break;
                }
                let note = if phase_config.edge_angle.is_some() {
                    format!(
                        "done again with the hard edges found by their angle let go within {clearance} quads of a locked curve"
                    )
                } else {
                    "done again without the hard edges found by their angle: they give way to a locked curve"
                        .to_string()
                };
                recorder.record("notes/lines", Shape::Note(&note));
                let mut other = base.remesh_piece_once(input, guides, phase_config, least, retried, recorder);
                count_lost(&mut other);
                match &other {
                    Err(Error::Numerical(_)) | Ok(_) => {}
                    Err(_) => return other,
                }
                if better(&other, &kept) {
                    kept = other;
                }
            }
            for times in OTHER_WORK_MESHES {
                let again = match &kept {
                    Err(Error::Numerical(_)) => true,
                    Err(_) => false,
                    // More triangles do not make for more quads.
                    Ok((_, report)) => {
                        badness(&kept).0 > 0 && !report.fallback_causes.iter().any(|(cause, _)| *cause == UNDERFED)
                    }
                };
                if !again {
                    break;
                }
                let note = format!(
                    "done again on another work mesh, of {times} times the triangles: lines were let go, or quads turned over"
                );
                recorder.record("notes/lines", Shape::Note(&note));
                let scaled = |triangles: usize| (triangles as f64 * times) as usize;
                let chain = Self {
                    triangles_per_quad: self.triangles_per_quad * times,
                    max_triangles: scaled(self.max_triangles),
                    ..base.clone()
                };
                // Only finished if its map holds the lines that must be kept:
                // the locked curves, or once they are held, every line.
                let hold = if locked_let_go(&kept).is_empty() { Hold::All } else { retried };
                let mut other = chain.remesh_piece_once(input, guides, phase_config, scaled(least), hold, recorder);
                count_lost(&mut other);
                match &other {
                    Err(Error::Numerical(_)) | Ok(_) => {}
                    Err(_) => return other,
                }
                if better(&other, &kept) {
                    kept = other;
                }
            }
        }
        let let_go = locked_let_go(&kept);
        if !let_go.is_empty() {
            let cause = match &kept {
                Ok((_, report)) => report.line_causes.first().map_or("the map folds over with it", |(cause, _)| cause),
                Err(_) => "no mesh could be made with it",
            };
            return Err(Error::CurveLetGo { curves: let_go, cause: cause.to_string() });
        }
        kept
    }

    /// [`Self::remesh_piece`], before what was let go round the tips is told,
    /// on one work mesh. `hold` says which of its runs are finished (see
    /// [`Hold`]); unless it is [`Hold::Any`], a piece whose map lets go of
    /// what must be held is not done again without its lines, and comes out
    /// as an error, cheaply.
    fn remesh_piece_once(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        hold: Hold,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let drawn = !guides.curves.is_empty() || !guides.lines.is_empty();
        // The tries below, on a run that is not made once.
        let tries = drawn && hold != Hold::LockedOnce && !config.draft;
        // The acute corners between a curve drawn and a hard edge are given
        // a quarter turn, to hold both (see
        // [`singularity::lock_acute_corners`]). Where the map cannot be made
        // so, or folds, the chain is run again without: the field then
        // matches the two lines as it will, and the one of the two that
        // lets go of less is kept.
        let mut outcome = match self.layout_piece(input, guides, config, least, true, Corners::Held, hold, recorder) {
            Ok(outcome) => outcome,
            Err(Error::Numerical(cause)) if drawn && !config.draft => {
                recorder
                    .record("notes/lines", Shape::Note(&format!("done again without its acute corners held: {cause}")));
                // Where that cannot be made either, it is the lines at the
                // tips that cannot all be followed, whatever the field does
                // between them: they are let go there.
                match self.layout_piece(input, guides, config, least, true, Corners::Free, hold, recorder) {
                    Err(Error::Numerical(cause)) => {
                        recorder.record(
                            "notes/lines",
                            Shape::Note(&format!("done again with its curves let go round acute corners: {cause}")),
                        );
                        self.layout_piece(input, guides, config, least, true, Corners::Released, hold, recorder)?
                    }
                    again => again?,
                }
            }
            Err(error) => return Err(error),
        };
        // Whether a map lets go of any line, curves drawn and hard edges
        // alike. The runs below are tried for a map that does not, and only
        // finished if it does not: those that let go are cut short.
        let strict = Hold::All;
        let misses = |outcome: &LayoutOutcome| match outcome {
            LayoutOutcome::Done(_, report, shape) => report.guides_let_go > 0 || *shape > 0,
            LayoutOutcome::LetGo(..) => true,
            LayoutOutcome::FallBack { underfed, .. } => !underfed,
        };
        if tries && misses(&outcome) && outcome_held_corners(&outcome) {
            recorder.record("notes/lines", Shape::Note("done again without its acute corners held: the map let go"));
            // Without, the map may not be made either: the first is kept.
            if let Ok(again) = self.layout_piece(input, guides, config, least, true, Corners::Free, strict, recorder)
                && !misses(&again)
            {
                outcome = again;
            }
        }
        // Cancelling singularities across a line drawn changes how the field
        // turns inside it, and the map may then fold with the line: a loop
        // drawn on the flat face of a box, between singularities half a
        // quad on either side of it (#195). Before any line is let go, the
        // chain is run again with no cancellation across the lines.
        if tries && misses(&outcome) && config.singularity_reach > 0.0 {
            recorder.record("notes/lines", Shape::Note("done again with no singularities cancelled across its lines"));
            let again = match self.layout_piece(input, guides, config, least, false, Corners::Held, strict, recorder) {
                Err(Error::Numerical(_)) => None,
                again => Some(again?),
            };
            if let Some(again) = again
                && !misses(&again)
            {
                outcome = again;
            }
        }
        // Last, the curves are let go round those corners, and that is
        // told: better than letting go of all of them.
        let acute = match &outcome {
            LayoutOutcome::Done(_, report, shape) | LayoutOutcome::LetGo(report, shape) => {
                report.acute_corners > 0 || *shape > 0
            }
            LayoutOutcome::FallBack { .. } => true,
        };
        if tries && acute && misses(&outcome) {
            recorder.record("notes/lines", Shape::Note("done again with its curves let go round acute corners"));
            // With singularities cancelled across the lines, then without;
            // as above, only a map that lets go of nothing more is taken.
            for across_lines in [true, false] {
                if !across_lines && config.singularity_reach <= 0.0 {
                    break;
                }
                if let Ok(again) =
                    self.layout_piece(input, guides, config, least, across_lines, Corners::Released, strict, recorder)
                    && matches!(again, LayoutOutcome::Done(..))
                    && !misses(&again)
                {
                    // What was let go round the tips is told with the rest
                    // (see [`Self::remesh_piece`]).
                    outcome = again;
                    break;
                }
            }
        }
        // A piece that must hold its lines is not done again without them;
        // without retries, no piece is.
        let finishing = hold == Hold::Any;
        let again = finishing && !config.draft;
        let every_curve = (0..guides.curves.len() as u32).collect::<Vec<u32>>();
        match outcome {
            LayoutOutcome::Done(mesh, report, 0) => Ok((mesh, report)),
            LayoutOutcome::LetGo(..) => Err(Error::Numerical("the map lets go of a line that must be held".into())),
            LayoutOutcome::FallBack { cause, .. } if !finishing => Err(Error::Numerical(cause.into())),
            LayoutOutcome::Done(mesh, mut report, _) => {
                // The map let go of hard edges of the shape with the lines
                // drawn: the field was made for those lines, and without
                // them it may not fold the map with the hard edges. A box
                // with its edges and no line drawn on it is better than a
                // box rounded where the line was let go (#195).
                let held: Vec<[Vec3; 2]> =
                    guides.lines.iter().copied().filter(|line| guides.held.contains(line)).collect();
                if again && (!guides.curves.is_empty() || held.len() < guides.lines.len()) {
                    let free = Guides { curves: &[], lines: &held, ..*guides };
                    recorder.record(
                        "notes/lines",
                        Shape::Note("done again without its lines: letting go of them took hard edges with them"),
                    );
                    if let LayoutOutcome::Done(mesh, mut report, 0) =
                        self.try_layout_piece(input, &free, config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(LINES_DROPPED, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                if drawn {
                    report.guides_let_go = 1;
                    report.line_causes.push((EDGE_LET_GO, 1));
                }
                Ok((mesh, report))
            }
            LayoutOutcome::FallBack { cause, underfed } => {
                // Lines that must be kept are tried alone first, without the
                // others, the curves and the hard edges.
                let held: Vec<[Vec3; 2]> =
                    guides.lines.iter().copied().filter(|line| guides.held.contains(line)).collect();
                let more = held.len() < guides.lines.len() || !guides.curves.is_empty() || config.edge_angle.is_some();
                if !config.draft && !underfed && !held.is_empty() && more {
                    let kept = Guides { curves: &[], lines: &held, ..*guides };
                    let kept_config = RemeshConfig { edge_angle: None, ..config.clone() };
                    recorder
                        .record("notes/lines", Shape::Note(&format!("done again with its held lines only: {cause}")));
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &kept, &kept_config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                // With guide curves, the first thing to try is to do without
                // them: the layout without the lines drawn is still better
                // than the other chain. The hard edges of the shape are kept
                // the first time: a curve that cannot be held should not cost
                // a box its edges (#195).
                let drawn = !guides.curves.is_empty() || !guides.lines.is_empty();
                if !config.draft && !underfed && drawn && config.edge_angle.is_some() {
                    let free = Guides { curves: &[], lines: &held, ..*guides };
                    recorder.record(
                        "notes/lines",
                        Shape::Note(&format!("done again without its lines, with its hard edges: {cause}")),
                    );
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &free, config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                if !config.draft && !underfed && (drawn || config.edge_angle.is_some()) {
                    let free = Guides { curves: &[], lines: &[], ..*guides };
                    let free_config = RemeshConfig { edge_angle: None, ..config.clone() };
                    recorder.record("notes/lines", Shape::Note(&format!("done again without its lines: {cause}")));
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &free, &free_config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        if drawn && config.edge_angle.is_some() {
                            report.line_causes.push((EDGE_LET_GO, 1));
                        }
                        return Ok((mesh, report));
                    }
                }
                fall_back(input, config, least, cause, recorder)
            }
        }
    }

    /// Runs the layout and quantization chain on one connected piece, or
    /// tells why the provisional chain must take over.
    fn try_layout_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        across_lines: bool,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        self.layout_piece(input, guides, config, least, across_lines, Corners::Held, Hold::Any, recorder)
    }

    /// [`Self::try_layout_piece`], with the acute corners of the curves
    /// drawn held or not.
    #[allow(clippy::too_many_arguments)]
    fn layout_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        across_lines: bool,
        corners: Corners,
        hold: Hold,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let size = WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles };
        let Fields { work, field, edge_length, quads } = fields(
            input,
            config,
            &size,
            Some(guides),
            across_lines,
            corners,
            self.locked_clearance,
            &mut report,
            &mut clock,
            recorder,
        )?;

        recorder.begin("layout")?;
        let layout = tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &tmesh::Request { edge_length })?;
        report.map_inversions = layout.tmesh.report.map_inversions;
        report.guides_let_go = layout.map.report.guides_off_grid as usize;
        let shape_let_go = if work.shape_guide_edges.is_empty() {
            0
        } else {
            let shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
            layout.map.report.loose_guides.iter().filter(|edge| shape.contains(*edge)).count()
        };
        let loose: HashSet<[u32; 2]> = layout.map.report.loose_guides.iter().copied().collect();
        let mut curves_let_go: Vec<u32> =
            work.guide_edge_curves.iter().filter(|(edge, _)| loose.contains(edge)).map(|&(_, curve)| curve).collect();
        curves_let_go.sort_unstable();
        curves_let_go.dedup();
        report.curves_let_go = curves_let_go;
        if layout.map.report.guides_off_grid {
            let whole = layout.map.report.loose_guides.len() == work.guide_edges.len();
            report.line_causes = vec![(
                if whole { "the map folds over with them, whole" } else { "the map folds over near part of them" },
                1,
            )];
        }
        clock.lap(&mut report, "layout");
        recorder::show_map(recorder, &work, &layout.map);
        recorder::show_layout(recorder, &work, &layout.tmesh);
        // A run that lets go of what must be held is not quantized: that is
        // where the time goes, and its mesh would not be kept.
        let lets_go = match hold {
            Hold::Any => false,
            Hold::Locked | Hold::LockedOnce => {
                report.curves_let_go.iter().any(|&k| guides.curves.get(k as usize).is_some_and(|c| !c.free))
            }
            Hold::All => layout.map.report.guides_off_grid || shape_let_go > 0,
        };
        if lets_go {
            return Ok(LayoutOutcome::LetGo(report, shape_let_go));
        }
        // A piece of surface with neither singularity nor border (a torus)
        // has no layout; a layout that went wrong cannot be meshed from, nor
        // can vertices be read off a map that folds over. In all those
        // cases the provisional chain takes over.
        let layout_report = &layout.tmesh.report;
        let is_underfed = underfed(layout.tmesh.patches.len(), quads);
        let cause = if layout.tmesh.patches.is_empty() || layout_report.uncut_triangles > 0 {
            Some("nothing to cut the surface from (no singularity, border or hard edge)")
        } else if layout_report.map_inversions > 0 {
            Some("the map folds over")
        } else if layout_report.off_grid_edges > 0 {
            Some("a border or hard edge is off the grid lines of the map")
        } else if layout_report.lost_traces > 0 || layout_report.overlaps > 0 {
            Some("a trace got lost")
        } else if !layout_report.is_valid() {
            Some("the layout is not made of rectangles")
        } else if is_underfed {
            Some(UNDERFED)
        } else {
            None
        };
        if let Some(cause) = cause {
            return Ok(LayoutOutcome::FallBack { cause, underfed: is_underfed });
        }

        recorder.begin("quantization")?;
        let request = quantization::Request {
            quads: Some((quads.round() as usize).max(1)),
            tolerance: self.budget_tolerance,
            close_turns: config.close_loops,
            merge_singularities: config.merge_singularities,
            closing_work: (config.closing_work > 0).then_some(config.closing_work),
            slow: (config.quality == crate::config::Quality::Slow).then(|| quantization::Slow {
                selector: config.ring_selector.clone(),
                time_limit: std::time::Duration::from_secs_f64(config.slow_time_limit),
                work_limit: (config.slow_work_limit > 0.0).then_some(config.slow_work_limit),
            }),
            experiment: quantization::Experiment::from_env()?,
        };
        let quantized = quantization::create(quantization::Kind::WalkCancelling).quantize_told(
            &layout.tmesh,
            &request,
            &mut |step| recorder.begin(step),
        )?;
        clock.lap(&mut report, "quantization");
        recorder::show_lengths(recorder, &work, &layout.tmesh, &quantized);
        if !quantized.report.is_valid() || quantized.report.quads == 0 {
            return Ok(LayoutOutcome::FallBack { cause: "no sound whole lengths for the layout", underfed: false });
        }

        recorder.begin("meshing")?;
        let (mut mesh, meshed) = meshing::create(meshing::Kind::PatchGrid).mesh(&work, &layout, &quantized)?;
        clock.lap(&mut report, "meshing");
        recorder.record("meshing/quads", Shape::Polygons(&mesh));

        // The layout knows which vertices lie on a border or a hard edge.
        let held = Some((meshed.on_feature, meshed.on_corner));
        let (mut lines, mut guide) = settle(
            &mut mesh,
            input,
            &work,
            edge_length,
            held,
            &self.relaxer,
            config.volume_fit,
            config.fitter,
            recorder,
        )?;
        clock.lap(&mut report, "relaxation");

        // Closing the loops round a part may ask a strip for a row of quads
        // it has no room for, which folds over. Where the mesh has a fold,
        // the other lengths the quantization could have kept are meshed in
        // turn, the plain lengths last, until one does not fold; of those
        // meshed, the one with the fewest folds is kept, then the fewest
        // spirals.
        if quantized.report.turns_held > 0 {
            let surface = Bvh::build(input);
            let spirals = |quantized: &quantization::Quantization| quantized.report.spirals.unwrap_or(f64::INFINITY);
            let mut kept = (crate::metrics::folded_faces(input, &surface, &mesh), spirals(&quantized));
            for candidate in &quantized.candidates {
                if kept.0 == 0 {
                    break;
                }
                if !candidate.report.is_valid() || candidate.report.quads == 0 {
                    continue;
                }
                let (mut other, meshed) = meshing::create(meshing::Kind::PatchGrid).mesh(&work, &layout, candidate)?;
                let held = Some((meshed.on_feature, meshed.on_corner));
                let (other_lines, other_guide) = settle(
                    &mut other,
                    input,
                    &work,
                    edge_length,
                    held,
                    &self.relaxer,
                    config.volume_fit,
                    config.fitter,
                    recorder,
                )?;
                let other_kept = (crate::metrics::folded_faces(input, &surface, &other), spirals(candidate));
                if other_kept < kept {
                    let note = if candidate.report.turns_held == 0 {
                        format!("loops left as they were: closing them folded {} quads over", kept.0)
                    } else {
                        format!("other loops closed: the first ones folded {} quads over", kept.0)
                    };
                    recorder.record("notes/loops", Shape::Note(&note));
                    (mesh, lines, guide, kept) = (other, other_lines, other_guide, other_kept);
                }
            }
            clock.lap(&mut report, "folds");
        }
        // Quads turned over beside a curve, whatever the lengths: put back.
        if !work.guide_lines.is_empty() {
            let surface = Bvh::build(input);
            if unfold(&mut mesh, input, &surface, guide.as_ref()) {
                lines = lines_of(&mut mesh, input, &work, &surface, guide.as_ref());
            }
        }
        // A hard edge may be broken without the map knowing of it. Where an
        // acute corner was held, that is what broke it; elsewhere it is let
        // go of like those the map knows of.
        let mut shape_let_go = shape_let_go;
        if breaks_a_hard_edge(&mesh, &work, edge_length) {
            // With a locked curve, the hard edge gives way to it: the mesh
            // that holds the curve is kept, and tells of the edge.
            let locked = matches!(hold, Hold::Locked | Hold::LockedOnce);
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
        Ok(LayoutOutcome::Done(mesh, report, shape_let_go))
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
