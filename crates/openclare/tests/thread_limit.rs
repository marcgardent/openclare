//! With a limit of threads set (ALG-166), none of the work of the engine
//! goes to the shared pool of rayon, and nothing of what comes out changes.
//! In a test of its own, as the limit and the shared pool are those of the
//! whole process.

use std::sync::mpsc;
use std::time::Duration;

use openclare::math::Vec3;
use openclare::mesh::primitives;
use openclare::recorder::{Recorder, Shape};
use openclare::{GuideCurve, Guides, HardEdgeFinder, PolyMesh, RemeshConfig, Target, TriMesh, bake, threads};

/// Wants all that is shown, so that the searches of the quantization are
/// looked at as they go.
struct Watching;

impl Recorder for Watching {
    fn wants(&self, _: &str) -> bool {
        true
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}
}

/// Two shapes apart, so that pieces are meshed at a time.
fn two_pieces() -> TriMesh {
    let mut mesh = primitives::cube(8);
    let ball = primitives::icosphere(3);
    let first = mesh.positions.len() as u32;
    mesh.positions.extend(ball.positions.iter().map(|&p| p + Vec3::new(4.0, 0.0, 0.0)));
    mesh.triangles.extend(ball.triangles.iter().map(|tri| tri.map(|v| v + first)));
    mesh
}

/// A plane baked from a ball above it: texels measured several at a time.
fn baked() {
    let plane = primitives::plane(4);
    let normals = vec![Vec3::new(0.0, 0.0, 1.0); plane.positions.len()];
    let uvs: Vec<[[f64; 2]; 3]> = plane
        .triangles
        .iter()
        .map(|tri| tri.map(|v| [0.5 + 0.4 * plane.positions[v as usize].x, 0.5 + 0.4 * plane.positions[v as usize].y]))
        .collect();
    let target =
        bake::Target { positions: &plane.positions, normals: &normals, triangles: &plane.triangles, uvs: &uvs };
    bake::height_map(&target, &primitives::icosphere(2), 128, 128, 2.0, 2).expect("a height map");
}

/// Every stage there is a host can ask for, watched or not: what came out.
fn all_work() -> Vec<PolyMesh> {
    let curve = GuideCurve {
        points: vec![Vec3::new(-0.3, 1.0, 0.2), Vec3::new(-0.1, 1.0, 1.0), Vec3::new(0.5, 0.4, 1.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    let drawn = Guides { curves: std::slice::from_ref(&curve), ..Default::default() };
    let hard = RemeshConfig::for_hard_surface(Target::QuadCount(150));
    let organic = RemeshConfig::for_organic(Target::QuadCount(300));
    let drawn_on = hard.remesh_recorded(&primitives::cube(1), &drawn, &mut Watching).expect("a drawn cube");
    let pieces = organic.remesh_recorded(&two_pieces(), &Guides::default(), &mut Watching).expect("two pieces");
    let quiet = organic.remesh(&primitives::torus(1.0, 0.35, 64, 24)).expect("a torus");
    openclare::forms(&primitives::cube(12), 0.2, &[]).expect("the forms of a cube");
    HardEdgeFinder::new(primitives::l_block(8)).find(&Guides::default(), &hard).expect("the hard edges");
    baked();
    let layers = openclare::uv::unfold(&pieces.0);
    assert!(!layers.seams.is_empty());
    vec![drawn_on.0, pieces.0, quiet.0]
}

#[test]
fn a_limit_keeps_the_work_off_the_shared_pool_and_changes_no_mesh() {
    // A shared pool of one thread, made before anything else makes it.
    rayon::ThreadPoolBuilder::new().num_threads(1).build_global().expect("no shared pool yet");
    let automatic = all_work();
    // That thread is then held: whatever would still go to the shared pool
    // waits for ever.
    let (release, held) = mpsc::channel::<()>();
    rayon::spawn(move || {
        let _ = held.recv();
    });
    for limit in [1, 2, 4] {
        threads::set_limit(limit);
        let (done, waited) = mpsc::channel();
        std::thread::spawn(move || done.send(all_work()));
        let limited = waited
            .recv_timeout(Duration::from_secs(600))
            .unwrap_or_else(|_| panic!("limit {limit}: work went to the shared pool, or failed"));
        for (one, other) in automatic.iter().zip(&limited) {
            assert_eq!(one.faces, other.faces, "limit {limit}");
            assert_eq!(one.positions, other.positions, "limit {limit}");
        }
    }
    threads::set_limit(0);
    drop(release);
}
