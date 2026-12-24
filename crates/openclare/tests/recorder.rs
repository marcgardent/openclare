//! Showing the stages of a chain to a recorder: what is shown, and that
//! being watched changes nothing to the result.

use openclare::math::Vec3;
use openclare::mesh::primitives;
use openclare::recorder::{Recorder, Shape};
use openclare::{Guides, RemeshConfig, Target, TriMesh};

/// Keeps the path of everything it is shown, and counts what is in it.
#[derive(Default)]
struct Paths {
    seen: Vec<String>,
    elements: usize,
}

impl Recorder for Paths {
    fn record(&mut self, path: &str, shape: Shape<'_>) {
        self.seen.push(path.to_string());
        self.elements += match shape {
            Shape::Surface { mesh, values } => {
                assert!(values.is_none_or(|values| values.len() == mesh.positions.len()), "{path}");
                mesh.triangles.len()
            }
            Shape::Polygons(mesh) => mesh.faces.len(),
            Shape::Lines { strips, .. } => {
                assert!(strips.iter().all(|strip| strip.len() > 1), "{path}");
                strips.len()
            }
            Shape::Points { positions, labels, .. } => {
                assert!(labels.is_none_or(|labels| labels.len() == positions.len()), "{path}");
                positions.len()
            }
            Shape::Note(text) => text.len(),
        };
    }
}

fn config(quads: usize) -> RemeshConfig {
    RemeshConfig { adaptivity: 0.0, ..RemeshConfig::for_organic(Target::QuadCount(quads)) }
}

#[test]
fn a_chain_shows_its_stages_in_the_order_they_run() {
    let mesh = primitives::icosphere(4);
    let mut paths = Paths::default();
    let (quads, _) = config(600).remesh_recorded(&mesh, &Guides::default(), &mut paths).unwrap();
    // What is under `notes` belongs to no stage.
    let stages: Vec<&str> =
        paths.seen.iter().map(|path| path.split('/').next().unwrap()).filter(|&stage| stage != "notes").collect();
    let mut order = stages.clone();
    order.dedup();
    assert_eq!(
        order,
        [
            "input",
            "work",
            "curvature",
            "sizing",
            "cross-field",
            "singularities",
            "map",
            "tracing",
            "layout",
            "quantization",
            "meshing",
            "relaxation",
            "result"
        ]
    );
    for layer in [
        "work/surface",
        "cross-field/crosses",
        "singularities/valence-3",
        "tracing/grown-01",
        "tracing/grown-12",
        "layout/cuts",
        "layout/patches",
        "quantization/best-grid",
        "result/quads",
    ] {
        assert!(paths.seen.iter().any(|path| path == layer), "{layer} is missing from {:?}", paths.seen);
    }
    // A viewer may show one stage at a time: what a stage draws on the
    // surface comes with that surface.
    for stage in ["cross-field", "singularities", "tracing", "layout", "quantization"] {
        let surface = format!("{stage}/surface");
        assert!(paths.seen.contains(&surface), "{surface} is missing from {:?}", paths.seen);
    }
    assert!(paths.elements > quads.faces.len());
}

/// Keeps the names of the stages as they begin, and stops the chain when
/// one of them is `stop_at`.
#[derive(Default)]
struct Stages {
    begun: Vec<String>,
    stop_at: Option<&'static str>,
}

impl Recorder for Stages {
    fn is_listening(&self) -> bool {
        false
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}

    fn begin(&mut self, stage: &str) -> openclare::Result<()> {
        self.begun.push(stage.to_string());
        if self.stop_at.is_some_and(|stop| stage.ends_with(stop)) { Err(openclare::Error::Cancelled) } else { Ok(()) }
    }
}

#[test]
fn a_host_is_told_each_stage_as_it_begins() {
    let mesh = primitives::icosphere(4);
    let mut stages = Stages::default();
    config(600).remesh_recorded(&mesh, &Guides::default(), &mut stages).unwrap();
    assert_eq!(
        stages.begun,
        [
            "preprocessing",
            "sizing",
            "cross field",
            "singularities",
            "layout",
            "quantization",
            "quantization 1/13",
            "meshing",
            "relaxation",
            "fitting"
        ]
    );
}

#[test]
fn a_host_can_stop_a_run_between_two_stages() {
    let mesh = primitives::icosphere(4);
    let mut stages = Stages { stop_at: Some("layout"), ..Default::default() };
    let stopped = config(600).remesh_recorded(&mesh, &Guides::default(), &mut stages);
    assert!(matches!(stopped, Err(openclare::Error::Cancelled)));
    assert_eq!(stages.begun.last().map(String::as_str), Some("layout"));
}

/// Says once that the run is to stop, at the stage of that number, and never
/// again: what a key pressed once does.
struct StopOnce {
    begun: Vec<String>,
    at: usize,
}

impl Recorder for StopOnce {
    fn is_listening(&self) -> bool {
        false
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}

    fn begin(&mut self, stage: &str) -> openclare::Result<()> {
        self.begun.push(stage.to_string());
        if self.begun.len() == self.at { Err(openclare::Error::Cancelled) } else { Ok(()) }
    }
}

/// Checks that `run` ends at the stage it is told to stop at once, for each
/// stage `chosen` out of all of them by its number and its name.
fn stops_when_told_once(
    run: impl Fn(&mut StopOnce) -> openclare::Result<(openclare::PolyMesh, openclare::Report)>,
    chosen: impl Fn(&[String]) -> Vec<usize>,
) {
    let mut whole = StopOnce { begun: Vec::new(), at: 0 };
    run(&mut whole).unwrap();
    let chosen = chosen(&whole.begun);
    assert!(!chosen.is_empty(), "nowhere to stop in {:?}", whole.begun);
    for k in chosen {
        let mut stopped = StopOnce { begun: Vec::new(), at: k + 1 };
        let end = run(&mut stopped);
        assert!(matches!(end, Err(openclare::Error::Cancelled)), "stopped at {:?}, and it went on", whole.begun[k]);
        assert_eq!(stopped.begun.len(), k + 1, "stopped at {:?}, then {:?}", whole.begun[k], stopped.begun.last());
    }
}

#[test]
fn a_run_told_once_to_stop_stops_in_whatever_try_it_is() {
    // A line drawn from a corner of the cube, at an acute angle with its
    // edges: the map lets go of it, and it is tried in every way there is.
    let source = primitives::cube(1);
    let curves = [openclare::GuideCurve {
        points: vec![Vec3::new(-1.0, -1.0, 1.0), Vec3::new(1.0, -0.6, 1.0)],
        closed: false,
        sharp: false,
        free: true,
    }];
    let guides = Guides { curves: &curves, ..Default::default() };
    let config = RemeshConfig::for_hard_surface(Target::QuadCount(300));
    stops_when_told_once(
        |recorder| config.remesh_recorded(&source, &guides, recorder),
        // As a try begins, and at its first stage.
        |begun| {
            let tries: Vec<usize> =
                (0..begun.len()).filter(|&k| begun[k].starts_with(openclare::recorder::AGAIN)).collect();
            assert!(tries.len() >= 3, "{begun:?}");
            tries.into_iter().flat_map(|k| [k, k + 1]).collect()
        },
    );
}

#[test]
fn a_run_that_leaves_flat_parts_out_stops_when_told_once() {
    // The caps of the cylinder are not meshed: a stop is no reason to begin
    // again with them.
    let source = primitives::cylinder(32);
    let faces = openclare::config::Faces::Ngons;
    let config = RemeshConfig { faces, ..RemeshConfig::for_hard_surface(Target::QuadCount(300)) };
    stops_when_told_once(
        |recorder| config.remesh_recorded(&source, &Guides::default(), recorder),
        |begun| vec![0, begun.len() - 1],
    );
}

#[test]
fn pieces_meshed_one_after_the_other_stop_when_told_once() {
    // As the first piece is done, when its own mesh is safe.
    let mut mesh = TriMesh::default();
    for offset in [Vec3::ZERO, Vec3::new(10.0, 0.0, 0.0)] {
        let (piece, first) = (primitives::icosphere(3), mesh.positions.len() as u32);
        mesh.positions.extend(piece.positions.iter().map(|&p| p + offset));
        mesh.triangles.extend(piece.triangles.iter().map(|tri| tri.map(|v| v + first)));
    }
    let mut stopped = StopAtDone(false);
    let end = config(600).remesh_recorded(&mesh, &Guides::default(), &mut stopped);
    assert!(matches!(end, Err(openclare::Error::Cancelled)));
}

/// Says once that the run is to stop, as the first piece is done.
struct StopAtDone(bool);

impl Recorder for StopAtDone {
    fn is_listening(&self) -> bool {
        false
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}

    fn begin(&mut self, stage: &str) -> openclare::Result<()> {
        if !self.0 && stage.ends_with(openclare::recorder::PIECE_DONE) {
            self.0 = true;
            return Err(openclare::Error::Cancelled);
        }
        Ok(())
    }
}

#[test]
fn the_stages_of_a_piece_say_which_piece() {
    let mut mesh = TriMesh::default();
    for offset in [Vec3::ZERO, Vec3::new(10.0, 0.0, 0.0)] {
        let (piece, first) = (primitives::icosphere(3), mesh.positions.len() as u32);
        mesh.positions.extend(piece.positions.iter().map(|&p| p + offset));
        mesh.triangles.extend(piece.triangles.iter().map(|tri| tri.map(|v| v + first)));
    }
    let mut stages = Stages::default();
    config(600).remesh_recorded(&mesh, &Guides::default(), &mut stages).unwrap();
    // The pieces run side by side: either may begin first.
    assert!(stages.begun.contains(&"piece 1 of 2: preprocessing".to_string()), "{:?}", stages.begun);
    assert!(stages.begun.contains(&"piece 2 of 2: fitting".to_string()), "{:?}", stages.begun);
    // Each piece says when it is done, after its last stage.
    for piece in ["piece 1 of 2", "piece 2 of 2"] {
        let of_it: Vec<&String> = stages.begun.iter().filter(|stage| stage.starts_with(piece)).collect();
        assert_eq!(of_it.last().map(|stage| stage.as_str()), Some(format!("{piece}: done").as_str()), "{of_it:?}");
    }
}

#[test]
fn being_watched_changes_nothing_to_the_result() {
    let mesh = primitives::icosphere(4);
    let (silent, _) = config(600).remesh(&mesh).unwrap();
    let (watched, _) = config(600).remesh_recorded(&mesh, &Guides::default(), &mut Paths::default()).unwrap();
    assert_eq!(silent.faces, watched.faces);
    assert_eq!(silent.positions, watched.positions);
}

#[test]
fn each_piece_shows_its_stages_under_its_own_name() {
    let mut mesh = TriMesh::default();
    for offset in [Vec3::ZERO, Vec3::new(10.0, 0.0, 0.0)] {
        let (piece, first) = (primitives::icosphere(3), mesh.positions.len() as u32);
        mesh.positions.extend(piece.positions.iter().map(|&p| p + offset));
        mesh.triangles.extend(piece.triangles.iter().map(|tri| tri.map(|v| v + first)));
    }
    let mut paths = Paths::default();
    config(600).remesh_recorded(&mesh, &Guides::default(), &mut paths).unwrap();
    for layer in ["layout/cuts/piece-000", "layout/cuts/piece-001", "input/surface", "result/quads"] {
        assert!(paths.seen.iter().any(|path| path == layer), "{layer} is missing from {:?}", paths.seen);
    }
}
