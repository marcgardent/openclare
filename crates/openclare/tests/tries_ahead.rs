//! The tries of a piece whose lines are let go of are laid out ahead, on the
//! cores there are: nothing of what comes out, or of what a host is told,
//! may show it. In a test of its own, as the number of threads is set for the
//! whole process.

use openclare::math::Vec3;
use openclare::mesh::primitives;
use openclare::recorder::{AGAIN, Recorder, Shape};
use openclare::{Error, GuideCurve, Guides, PolyMesh, RemeshConfig, Report, Result, Target};

/// Keeps all that is told, but for what the quantization shows as it goes,
/// and says once to stop, at the stage of number `stop_at`.
#[derive(Default)]
struct Told {
    stages: Vec<String>,
    shown: Vec<String>,
    stop_at: Option<usize>,
}

impl Recorder for Told {
    fn wants(&self, stage: &str) -> bool {
        stage != "quantization"
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        self.shown.push(match shape {
            Shape::Note(note) => format!("{path}: {note}"),
            _ => path.to_string(),
        });
    }

    fn begin(&mut self, stage: &str) -> Result<()> {
        self.stages.push(stage.to_string());
        if self.stop_at == Some(self.stages.len()) { Err(Error::Cancelled) } else { Ok(()) }
    }

    fn count(&mut self, what: &str, value: usize) {
        self.shown.push(format!("{what} {value}"));
    }
}

fn run(curve: &GuideCurve, quads: usize, threads: usize, told: &mut Told) -> Result<(PolyMesh, Report)> {
    // SAFETY: the one test of this process, between two runs.
    unsafe { std::env::set_var("OPENCLARE_THREADS", threads.to_string()) };
    let guides = Guides { curves: std::slice::from_ref(curve), ..Default::default() };
    RemeshConfig::for_hard_surface(Target::QuadCount(quads)).remesh_recorded(&primitives::cube(1), &guides, told)
}

#[test]
fn tries_laid_out_ahead_show_nowhere_but_in_the_time() {
    // Across an edge of the cube, at an acute angle with it: tried in every
    // way there is on the first work mesh, then on another. A loop smaller
    // than a quad: on other work meshes alone.
    let over_an_edge = vec![Vec3::new(-0.3, 1.0, 0.2), Vec3::new(-0.1, 1.0, 1.0), Vec3::new(0.5, 0.4, 1.0)];
    let twelfth = std::f64::consts::TAU / 12.0;
    let small_loop = (0..12)
        .map(|k| f64::from(k) * twelfth)
        .map(|angle| Vec3::new(0.5 + 0.12 * angle.cos(), 0.5 + 0.12 * angle.sin(), 1.0));
    let curve = |points, closed| GuideCurve { points, closed, sharp: false, free: false };
    for (curve, quads, least) in [(curve(over_an_edge, false), 150, 4), (curve(small_loop.collect(), true), 60, 2)] {
        let (mut alone, mut beside) = (Told::default(), Told::default());
        let one = run(&curve, quads, 1, &mut alone);
        let tries = alone.stages.iter().filter(|stage| stage.starts_with(AGAIN)).count();
        assert!(tries >= least, "{:?}", alone.stages);
        for threads in [2, 8] {
            beside = Told::default();
            let many = run(&curve, quads, threads, &mut beside);
            assert_eq!(alone.stages, beside.stages, "{threads} threads");
            assert_eq!(alone.shown, beside.shown, "{threads} threads");
            match (&one, &many) {
                (Ok((one, _)), Ok((many, _))) => {
                    assert_eq!(one.faces, many.faces);
                    assert_eq!(one.positions, many.positions);
                }
                (one, many) => assert_eq!(
                    one.as_ref().err().map(Error::to_string),
                    many.as_ref().err().map(Error::to_string),
                    "{threads} threads"
                ),
            }
        }
        // Told once to stop, whoever was working on what it was told of, the
        // run ends there: at the first stage of every other try, laid out
        // ahead, and while the others are, in the long part of the first.
        let stages = &beside.stages;
        let long = stages.iter().position(|stage| stage == "quantization").into_iter();
        let begun = (0..stages.len()).filter(|&k| stages[k].starts_with(AGAIN)).step_by(2);
        for at in long.map(|k| k + 1).chain(begun.map(|k| k + 2)) {
            let mut stopped = Told { stop_at: Some(at), ..Default::default() };
            let end = run(&curve, quads, 8, &mut stopped);
            assert!(matches!(end, Err(Error::Cancelled)), "went on after {:?}", stopped.stages.last());
            assert_eq!(stopped.stages, stages[..at]);
        }
    }
}
