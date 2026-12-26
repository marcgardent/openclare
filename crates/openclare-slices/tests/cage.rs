//! Shapes whose cage is known: a closed quad mesh of the right genus, its
//! limit surface on the input, its loops across the tubes and its creases
//! on the corners of the rings.

use std::f64::consts::{PI, TAU};

use openclare::config::RemeshConfig;
use openclare::math::Vec3;
use openclare::mesh::{PolyMesh, TriMesh, primitives};
use openclare::pipeline::Target;
use openclare::preprocess::GuideCurve;
use openclare::remesher::{Chain, Guides};
use openclare::spatial::Bvh;
use openclare::subdivision;
use openclare_slices::{Cage, Slices};

/// A capsule along z: a cylinder of `radius` and `length` closed by two
/// half spheres, `around` segments around and triangles of about the same
/// size all along.
fn capsule(radius: f64, length: f64, around: u32) -> TriMesh {
    let step = TAU * radius / around as f64;
    let quarter = (PI / 2.0 * radius / step).round().max(1.0) as u32;
    let along = (length / step).round().max(1.0) as u32;
    // The profile from the top pole down: (height, distance to the axis).
    let mut profile = Vec::new();
    for i in 1..=quarter {
        let theta = PI / 2.0 * i as f64 / quarter as f64;
        profile.push((length / 2.0 + radius * theta.cos(), radius * theta.sin()));
    }
    for i in 1..along {
        profile.push((length / 2.0 - length * i as f64 / along as f64, radius));
    }
    for i in 0..quarter {
        let theta = PI / 2.0 * i as f64 / quarter as f64;
        profile.push((-length / 2.0 - radius * theta.sin(), radius * theta.cos()));
    }
    let mut mesh = TriMesh::default();
    mesh.positions.push(Vec3::new(0.0, 0.0, length / 2.0 + radius));
    for &(z, r) in &profile {
        for j in 0..around {
            let phi = TAU * j as f64 / around as f64;
            mesh.positions.push(Vec3::new(r * phi.cos(), r * phi.sin(), z));
        }
    }
    mesh.positions.push(Vec3::new(0.0, 0.0, -length / 2.0 - radius));
    let bottom = mesh.positions.len() as u32 - 1;
    let rings = profile.len() as u32;
    let ring = |i: u32, j: u32| 1 + i * around + j % around;
    for j in 0..around {
        mesh.triangles.push([0, ring(0, j), ring(0, j + 1)]);
    }
    for i in 0..rings - 1 {
        for j in 0..around {
            mesh.triangles.push([ring(i, j), ring(i + 1, j), ring(i + 1, j + 1)]);
            mesh.triangles.push([ring(i, j), ring(i + 1, j + 1), ring(i, j + 1)]);
        }
    }
    for j in 0..around {
        mesh.triangles.push([bottom, ring(rings - 1, j + 1), ring(rings - 1, j)]);
    }
    mesh
}

/// The spacing of the rings for about `quads` faces on `input`.
fn spacing(input: &TriMesh, quads: usize) -> f64 {
    (input.surface_area() / quads as f64).sqrt()
}

/// The cage of `input` with about `quads` faces.
fn cage(input: &TriMesh, quads: usize) -> Cage {
    Slices::default().build(input, spacing(input, quads)).cage
}

/// The cage is closed, made of quads only, and of Euler characteristic
/// `euler`.
fn assert_closed_quads(mesh: &PolyMesh, euler: i64) {
    let stats = mesh.stats();
    println!("{} quads, valences {:?}", stats.quads, stats.valences);
    assert!(stats.faces > 0, "no cage");
    assert_eq!(stats.quads, stats.faces, "faces that are not quads");
    assert_eq!(stats.boundary_edges, 0, "border edges");
    assert_eq!(stats.non_manifold_edges, 0, "non-manifold edges");
    assert_eq!(stats.euler_characteristic(), euler, "Euler characteristic");
}

/// The mean and the largest distance from the limit surface of `mesh` (the
/// limit of its vertices once refined) to `input`, as shares of `spacing`.
fn limit_gap(mesh: &PolyMesh, input: &TriMesh, spacing: f64) -> (f64, f64) {
    let once = subdivision::refine(&mesh.faces, mesh.positions.len());
    let positions: Vec<Vec3> = once.rows.iter().map(|row| subdivision::apply(row, &mesh.positions)).collect();
    let faces: Vec<Vec<u32>> = once.faces.clone();
    let limits = subdivision::limit(&faces, positions.len());
    let surface = Bvh::build(input);
    let gaps: Vec<f64> = limits
        .iter()
        .map(|row| {
            let p = subdivision::apply(row, &positions);
            (surface.closest_point(p).unwrap().point - p).length() / spacing
        })
        .collect();
    let mean = gaps.iter().sum::<f64>() / gaps.len() as f64;
    let largest = gaps.iter().copied().fold(0.0, f64::max);
    println!("limit surface: mean {:.1} %, largest {:.1} % of the spacing", 100.0 * mean, 100.0 * largest);
    (mean, largest)
}

/// A capsule is the ideal tube: rings across its axis, a grid on each end
/// with its four poles of valence 3 on the last ring, and nothing else.
#[test]
fn capsule_cage_has_eight_poles() {
    let input = capsule(1.0, 4.0, 64);
    let cage = cage(&input, 300);
    assert_closed_quads(&cage.mesh, 2);
    let valences = cage.mesh.stats().valences;
    assert_eq!(valences.get(&3), Some(&8), "poles of valence 3: {valences:?}");
    assert_eq!(valences.keys().filter(|&&k| k != 3 && k != 4).count(), 0, "other poles: {valences:?}");
    assert_eq!(cage.caps, 2);
    let (mean, largest) = limit_gap(&cage.mesh, &input, spacing(&input, 300));
    assert!(mean < 0.02 && largest < 0.1, "limit surface too far from the capsule");
}

/// The rings across a long capsule lie in the planes across its axis.
#[test]
fn capsule_rings_are_flat() {
    let input = capsule(1.0, 4.0, 64);
    let cage = cage(&input, 300);
    let mut across = 0;
    for curve in &cage.curves {
        let centre = curve.iter().sum::<Vec3>() / curve.len() as f64;
        if centre.z.abs() > 1.0 {
            continue;
        }
        across += 1;
        let spread = curve.iter().map(|p| (p.z - centre.z).abs()).fold(0.0, f64::max);
        assert!(spread < 0.05, "ring at z = {:.2} spreads {spread:.3} along the axis", centre.z);
    }
    assert!(across >= 3, "only {across} rings across the tube");
}

/// A ring is a closed tube: its cage has the genus of a torus. A height
/// cannot rise all the way round, so the loops of the cage meet where it
/// tops out and starts again: there the cage has poles and its limit
/// surface strays further, at a third of the spacing.
#[test]
fn torus_cage_is_a_torus() {
    let input = primitives::torus(3.0, 1.0, 128, 48);
    let cage = cage(&input, 400);
    assert_closed_quads(&cage.mesh, 0);
    let (mean, largest) = limit_gap(&cage.mesh, &input, spacing(&input, 400));
    assert!(mean < 0.02 && largest < 0.5, "limit surface too far from the torus");
}

/// A long box: its rings are squares, their corners on the four long
/// edges, so the creases run along those edges and nowhere else.
#[test]
fn long_box_creases_its_long_edges() {
    let input = primitives::blocks_quads(&[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3]], 8).triangulated();
    let cage = cage(&input, 200);
    assert_closed_quads(&cage.mesh, 2);
    assert!(!cage.creases.is_empty(), "no crease");
    let on_edge = |p: Vec3| {
        let near = |x: f64| x.abs() < 0.05 || (x - 1.0).abs() < 0.05;
        near(p.x) && near(p.y)
    };
    let along = cage
        .creases
        .iter()
        .filter(|([a, b], _)| {
            let (p, q) = (cage.mesh.positions[*a as usize], cage.mesh.positions[*b as usize]);
            on_edge(p) && on_edge(q)
        })
        .count();
    println!("{along} of {} creases on the long edges", cage.creases.len());
    assert!(along * 10 >= cage.creases.len() * 9, "{along} of {} creases on the long edges", cage.creases.len());
    assert!(along >= 8, "only {along} creases on the long edges");
}

/// A T: the arm meets the bar, so one side of a piece has two rings,
/// merged into one loop by a bridge.
#[test]
fn t_shape_cage_bridges_its_junction() {
    let mut cells = vec![[0, 0, 0], [0, 0, 1], [0, 0, 2]];
    cells.extend([[-2, 0, 3], [-1, 0, 3], [0, 0, 3], [1, 0, 3], [2, 0, 3]]);
    let input = primitives::blocks_quads(&cells, 6).triangulated();
    let cage = cage(&input, 600);
    assert_closed_quads(&cage.mesh, 2);
    println!("{} junctions, {} bridges, {} caps", cage.junctions, cage.bridges, cage.caps);
    assert!(cage.junctions >= 1, "no junction");
    assert!(cage.bridges >= 1, "no bridge");
}

/// The chain injected into the engine's configuration gives the cage, its
/// creases in the report.
#[test]
fn injected_chain_gives_the_cage() {
    let input = primitives::blocks_quads(&[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3]], 8).triangulated();
    let config = RemeshConfig {
        target: Target::QuadCount(200),
        chain: Some(Chain::new(Slices::default())),
        ..RemeshConfig::default()
    };
    let (mesh, report) = config.remesh(&input).expect("remeshed");
    assert_closed_quads(&mesh, 2);
    assert!(!report.creases.is_empty(), "no crease in the report");
    assert_eq!(report.poles.len(), mesh.stats().irregular_vertices);
    assert_eq!(report.stats.quads, mesh.faces.len());
}

/// The curves given to the chain are told let go: it follows none.
#[test]
fn curves_given_to_the_chain_are_told_let_go() {
    let input = primitives::blocks_quads(&[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3]], 8).triangulated();
    let config = RemeshConfig {
        target: Target::QuadCount(200),
        chain: Some(Chain::new(Slices::default())),
        ..RemeshConfig::default()
    };
    let curve = GuideCurve { points: input.positions[..2].to_vec(), ..Default::default() };
    let guides = Guides { curves: &[curve], ..Default::default() };
    let (_, report) = config.remesh_guided(&input, &guides).expect("remeshed");
    assert_eq!((report.guides_let_go, report.line_causes.len()), (1, 1));
    let (_, report) = config.remesh(&input).expect("remeshed");
    assert_eq!((report.guides_let_go, report.line_causes.len()), (0, 0));
}

#[test]
fn each_face_of_the_cage_has_the_group_under_it() {
    let source = capsule(0.5, 2.0, 32);
    let groups: Vec<u32> =
        (0..source.triangles.len()).map(|f| (source.corners(f).iter().sum::<Vec3>().z > 0.0) as u32).collect();
    let guides = Guides { groups: Some(&groups), ..Default::default() };
    let config = RemeshConfig {
        chain: Some(Chain::new(Slices::default())),
        group_lines: false,
        ..RemeshConfig::for_organic(Target::QuadCount(300))
    };
    let (mesh, report) = config.remesh_guided(&source, &guides).unwrap();
    assert_eq!((report.face_groups.len(), report.guides_let_go), (mesh.faces.len(), 0));
    for (face, &group) in mesh.faces.iter().zip(&report.face_groups) {
        let z = face.iter().map(|&v| mesh.positions[v as usize].z).sum::<f64>() / face.len() as f64;
        if z.abs() > 0.1 {
            assert_eq!(group, (z > 0.0) as u32, "a face at z = {z:.2}");
        }
    }
    // Lines asked for along the borders are said to be let go.
    let (_, lines) = RemeshConfig { group_lines: true, ..config }.remesh_guided(&source, &guides).unwrap();
    assert_eq!(lines.guides_let_go, 1);
}
