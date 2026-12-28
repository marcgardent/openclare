//! The run after a draft of the same goes on from what the draft laid out:
//! nothing of what comes out, or of what a host is told, may show it, and
//! nothing asked otherwise may be made from it. In a test of its own, as what
//! a draft leaves is for the next run of the process, and as the number of
//! threads is set for the whole of it.

use openclare::math::Vec3;
use openclare::mesh::primitives;
use openclare::recorder::{OwnedShape, Recorder, Shape};
use openclare::remesher::{Chain, QuadLayout};
use openclare::{Error, GuideCurve, Guides, PolyMesh, RemeshConfig, Report, Result, Target, TriMesh};

/// Keeps all that is told, but for what the quantization shows as it goes,
/// and says once to stop, at the stage of number `stop_at`.
#[derive(Default)]
struct Told {
    stages: Vec<String>,
    /// By piece, which are meshed side by side.
    shown: Vec<(String, String)>,
    stop_at: Option<usize>,
}

impl Told {
    /// All that is told, in an order that does not depend on which of the
    /// pieces is ahead.
    fn sorted(&self) -> (Vec<String>, Vec<(String, String)>) {
        let (mut stages, mut shown) = (self.stages.clone(), self.shown.clone());
        stages.sort();
        shown.sort();
        (stages, shown)
    }
}

impl Recorder for Told {
    fn wants(&self, stage: &str) -> bool {
        stage != "quantization"
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        self.shown.push((path.to_string(), format!("{:?}", OwnedShape::of(shape))));
    }

    fn begin(&mut self, stage: &str) -> Result<()> {
        self.stages.push(stage.to_string());
        if self.stop_at == Some(self.stages.len()) { Err(Error::Cancelled) } else { Ok(()) }
    }

    fn count(&mut self, what: &str, value: usize) {
        self.shown.push((what.to_string(), value.to_string()));
    }
}

/// The quad-layout chain on small work meshes, for the test to be quick.
fn chain() -> Option<Chain> {
    Some(Chain::new(QuadLayout { min_triangles: 3000, ..Default::default() }))
}

/// What is asked of a run.
#[derive(Clone)]
struct Given {
    source: TriMesh,
    curves: Vec<GuideCurve>,
    density: Option<Vec<f64>>,
    config: RemeshConfig,
}

impl Given {
    fn new(source: TriMesh, quads: usize) -> Self {
        let config = RemeshConfig { chain: chain(), ..RemeshConfig::for_organic(Target::QuadCount(quads)) };
        Self { source, curves: Vec::new(), density: None, config }
    }

    fn with(&self, change: impl FnOnce(&mut Self)) -> Self {
        let mut other = self.clone();
        change(&mut other);
        other
    }

    fn run(&self, told: &mut Told) -> Result<(PolyMesh, Report)> {
        let guides = Guides { curves: &self.curves, density: self.density.as_deref(), ..Default::default() };
        self.config.remesh_recorded(&self.source, &guides, told)
    }

    /// The draft of a click, as the add-on asks for it.
    fn draft(&self, told: &mut Told) -> Result<(PolyMesh, Report)> {
        self.with(|given| (given.config.draft, given.config.close_loops) = (true, false)).run(told)
    }
}

/// Whether the run laid its pieces out itself.
fn laid_out(report: &Report) -> bool {
    report.timings.iter().any(|(stage, _)| *stage == "layout")
}

fn untimed(report: &Report) -> String {
    format!("{:?}", Report { timings: Vec::new(), ..report.clone() })
}

/// `given` run after what came before is the same as `alone`, what was told
/// included; `kept` says whether it went on from the layouts of a draft.
fn same(given: &Given, (mesh, report, told): &(PolyMesh, Report, Told), kept: bool, what: &str) {
    let mut again = Told::default();
    let (other, other_report) = given.run(&mut again).unwrap();
    assert_eq!(laid_out(&other_report), !kept, "{what}: {:?}", other_report.timings);
    assert!(mesh.faces == other.faces && mesh.positions == other.positions, "{what}: another mesh");
    assert_eq!(untimed(report), untimed(&other_report), "{what}");
    assert!(told.sorted() == again.sorted(), "{what}: told otherwise");
}

/// `given` run with nothing before it.
fn alone(given: &Given) -> (PolyMesh, Report, Told) {
    let mut told = Told::default();
    // A run drops what is kept as it ends.
    given.run(&mut Told::default()).unwrap();
    let (mesh, report) = given.run(&mut told).unwrap();
    assert!(laid_out(&report));
    (mesh, report, told)
}

fn two_pieces() -> TriMesh {
    let (mut both, other) = (primitives::torus(1.0, 0.4, 48, 24), primitives::cube(4));
    let first = both.positions.len() as u32;
    both.positions.extend(other.positions.iter().map(|&point| point + Vec3::new(4.0, 0.0, 0.0)));
    both.triangles.extend(other.triangles.iter().map(|triangle| triangle.map(|v| v + first)));
    both
}

fn loop_round_a_cube() -> GuideCurve {
    let points = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)].map(|(x, y)| Vec3::new(x, y, 0.3)).to_vec();
    GuideCurve { points, closed: true, sharp: false, free: false }
}

#[test]
fn the_run_after_a_draft_goes_on_from_it_and_shows_it_nowhere() {
    let cube = Given::new(primitives::cube(8), 300);
    let hard = cube.with(|given| {
        given.config = RemeshConfig { chain: chain(), ..RemeshConfig::for_hard_surface(Target::QuadCount(300)) };
    });
    let curved = hard.with(|given| given.curves = vec![loop_round_a_cube()]);
    let sized = cube.with(|given| given.config.target = Target::SizeRange { largest: 0.3, smallest: 0.1 });
    let pieces = Given::new(two_pieces(), 600);
    for (name, given) in [("cube", &cube), ("curve", &curved), ("sizes", &sized), ("pieces", &pieces)] {
        let expected = alone(given);
        for threads in ["1", "2", "8"] {
            // SAFETY: the one test of this process, between two runs.
            unsafe { std::env::set_var("OPENCLARE_THREADS", threads) };
            given.draft(&mut Told::default()).unwrap();
            same(given, &expected, true, &format!("{name}, {threads} threads"));
            // Kept for one run.
            same(given, &expected, false, &format!("{name} once more, {threads} threads"));
        }
    }

    // Asked for otherwise after the draft: laid out afresh.
    let painted = curved.with(|given| given.density = Some(vec![0.0; given.source.positions.len()]));
    let changes: [(&str, fn(&mut Given)); 8] = [
        ("source", |given| given.source.positions[0] *= 1.01),
        ("curve", |given| given.curves[0].points[0].z += 0.01),
        ("no curve", |given| given.curves.clear()),
        ("density", |given| given.density.as_mut().unwrap()[0] = 1.0),
        ("quads", |given| given.config.target = Target::QuadCount(301)),
        ("alignment", |given| given.config.alignment *= 1.5),
        ("seed", |given| given.config.seed += 1),
        // Not read by a layout: any setting counts.
        ("volume", |given| given.config.volume_fit = 0.5),
    ];
    for (what, change) in changes {
        let changed = painted.with(change);
        let expected = alone(&changed);
        painted.draft(&mut Told::default()).unwrap();
        same(&changed, &expected, false, what);
    }

    // Stopped at any stage, a draft leaves nothing, and the run after it ends
    // where it is told to, at the stages the draft went through as at the
    // others; the next is as if nothing was.
    let expected = alone(&curved);
    let mut drafted = Told::default();
    curved.draft(&mut drafted).unwrap();
    for at in 1..=drafted.stages.len() {
        assert!(matches!(curved.draft(&mut Told { stop_at: Some(at), ..Default::default() }), Err(Error::Cancelled)));
    }
    same(&curved, &expected, false, "a draft stopped");
    for at in 1..=drafted.stages.len() {
        curved.draft(&mut Told::default()).unwrap();
        let mut stopped = Told { stop_at: Some(at), ..Default::default() };
        assert!(matches!(curved.run(&mut stopped), Err(Error::Cancelled)), "went on after {:?}", stopped.stages.last());
        assert_eq!(stopped.stages, expected.2.stages[..at]);
    }
    same(&curved, &expected, false, "a run stopped");
}
