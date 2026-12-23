//! Guide curves: lines drawn on the surface that the quad mesh has edges
//! along.

use std::collections::HashMap;

use openclare::math::Vec3;
use openclare::mesh::primitives;
use openclare::metrics::measure;
use openclare::preprocess::{self, Kind};
use openclare::{GuideCurve, Guides, PolyMesh, RemeshConfig, Report, Target, TriMesh};

fn remesh(source: &TriMesh, quads: usize, curves: &[GuideCurve]) -> (PolyMesh, Report) {
    let config = RemeshConfig { adaptivity: 0.0, ..RemeshConfig::for_organic(Target::QuadCount(quads)) };
    config.remesh_guided(source, &Guides { curves, ..Default::default() }).unwrap()
}

/// The vertices of `edges`, each with the vertices it is joined to.
fn joined(edges: &[[u32; 2]]) -> HashMap<u32, Vec<u32>> {
    let mut joined: HashMap<u32, Vec<u32>> = HashMap::new();
    for &[a, b] in edges {
        joined.entry(a).or_default().push(b);
        joined.entry(b).or_default().push(a);
    }
    joined
}

/// A circle of latitude on the unit sphere, at height `z`.
fn parallel(z: f64) -> GuideCurve {
    let radius = (1.0 - z * z).sqrt();
    let points = (0..48)
        .map(|k| {
            let turn = std::f64::consts::TAU * k as f64 / 48.0;
            Vec3::new(radius * turn.cos(), radius * turn.sin(), z)
        })
        .collect();
    GuideCurve { points, closed: true, sharp: false, free: false }
}

#[test]
fn a_curve_is_laid_into_the_work_mesh_as_one_unbroken_line() {
    let source = primitives::icosphere(5);
    let curves = [parallel(0.3)];
    let request = preprocess::Request { triangles: 8000, curves: &curves, ..Default::default() };
    let work = preprocess::create(Kind::Isotropic).preprocess(&source, &request).unwrap();
    assert_eq!(work.guide_gaps, 0);
    assert!(!work.guide_lines.is_empty());
    // A closed line: every vertex on it has two neighbours on it, and they
    // all sit on the circle.
    let line = joined(&work.feature_edges);
    assert!(line.len() > 40, "{} vertices on the line", line.len());
    for (&v, neighbours) in &line {
        let p = work.mesh.positions[v as usize];
        assert_eq!(neighbours.len(), 2, "vertex {v} at {p:?}");
        assert!((p.z - 0.3).abs() < 2e-3 && (p.length() - 1.0).abs() < 2e-3, "vertex {v} at {p:?}");
    }
    // And the mesh is still a closed surface.
    assert_eq!(work.mesh.pieces().len(), 1);
    work.mesh.validate().unwrap();
}

#[test]
fn the_quad_mesh_has_an_edge_loop_on_a_closed_curve() {
    let source = primitives::icosphere(5);
    // Not at 0.3: the sphere has the layout of a cube, and one of its rings
    // runs there of itself.
    let height = 0.35;
    let (free, _) = remesh(&source, 600, &[]);
    let (mesh, report) = remesh(&source, 600, &[parallel(height)]);
    assert!(!report.fell_back, "the layout chain gave up: {:?}", report.fallback_causes);
    assert!(measure(&source, &mesh, Some(600)).is_valid());
    assert_eq!(report.guide_gaps, 0);

    // The edges along the curve close into one loop, on the circle.
    let line = joined(&report.guide_edges);
    assert!(line.len() >= 12, "{} vertices on the loop", line.len());
    for (&v, neighbours) in &line {
        let p = mesh.positions[v as usize];
        assert_eq!(neighbours.len(), 2, "vertex {v} at {p:?}");
        assert!((p.z - height).abs() < 5e-3, "vertex {v} at {p:?}");
    }
    // Without the curve nothing of the sort is there.
    let on_the_circle = |mesh: &PolyMesh| mesh.positions.iter().filter(|p| (p.z - height).abs() < 5e-3).count();
    assert!(on_the_circle(&free) < line.len() / 2);
    assert_eq!(on_the_circle(&mesh), line.len());
    // A line drawn is not a hard edge: nothing to mark sharp or to crease.
    assert!(report.hard_edges.is_empty() && report.creases.is_empty());
}

#[test]
fn an_open_curve_gives_a_line_of_edges_from_end_to_end() {
    // A line across a flat sheet, off its own grid.
    let source = primitives::plane(24);
    let curve = GuideCurve {
        points: vec![Vec3::new(-0.61, 0.13, 0.0), Vec3::new(0.57, 0.13, 0.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    let (mesh, report) = remesh(&source, 400, &[curve]);
    assert!(measure(&source, &mesh, Some(400)).is_valid());
    let line = joined(&report.guide_edges);
    let xs: Vec<f64> = line.keys().map(|&v| mesh.positions[v as usize].x).collect();
    for &v in line.keys() {
        assert!((mesh.positions[v as usize].y - 0.13).abs() < 1e-6);
    }
    let (low, high) = (xs.iter().copied().fold(f64::INFINITY, f64::min), xs.iter().copied().fold(-1.0, f64::max));
    assert!(low < -0.5 && high > 0.45, "the line runs from {low} to {high}");
    // One line: two ends, every other vertex with two neighbours.
    assert_eq!(line.values().filter(|n| n.len() == 1).count(), 2);
    assert!(line.values().all(|n| n.len() <= 2));
}

#[test]
fn two_curves_that_cross_share_a_vertex() {
    let source = primitives::plane(24);
    let across = GuideCurve {
        points: vec![Vec3::new(-0.8, 0.13, 0.0), Vec3::new(0.8, 0.13, 0.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    let up = GuideCurve {
        points: vec![Vec3::new(-0.21, -0.8, 0.0), Vec3::new(-0.21, 0.8, 0.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    let (mesh, report) = remesh(&source, 400, &[across, up]);
    assert!(measure(&source, &mesh, Some(400)).is_valid());
    let line = joined(&report.guide_edges);
    let crossings: Vec<Vec3> =
        line.iter().filter(|(_, n)| n.len() == 4).map(|(&v, _)| mesh.positions[v as usize]).collect();
    assert_eq!(report.tip_edges_let_go, 0, "a right angle is no tip");
    assert_eq!(crossings.len(), 1, "{crossings:?}");
    assert!((crossings[0] - Vec3::new(-0.21, 0.13, 0.0)).length() < 1e-6, "{:?}", crossings[0]);
}

#[test]
fn lines_let_go_round_an_acute_tip_are_told() {
    // Two curves that cross at 30 degrees: round the tips there, they are
    // not followed. That was done without a word; it is let go as much as
    // what the map lets go of, and said so.
    let source = primitives::plane(24);
    let (c, s) = (15f64.to_radians().cos(), 15f64.to_radians().sin());
    let line = |sign: f64| GuideCurve {
        points: vec![Vec3::new(-0.8 * c, -0.8 * sign * s, 0.0), Vec3::new(0.8 * c, 0.8 * sign * s, 0.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    let (mesh, report) = remesh(&source, 400, &[line(1.0), line(-1.0)]);
    assert!(measure(&source, &mesh, Some(400)).is_valid());
    assert!(report.tip_edges_let_go > 0);
    assert!(report.guides_let_go >= 1);
    assert!(report.line_causes.iter().any(|(cause, _)| cause.contains("acute")), "{:?}", report.line_causes);
}

#[test]
fn a_curve_on_a_coarse_mesh_gives_a_line_of_edges() {
    // The cube of twelve triangles (DT-164): a face is two triangles, which
    // the line crosses once. A line of points closer together than an edge
    // of the work mesh, as the drawing tools make them.
    let source = primitives::cube(1);
    let points = (0..31).map(|i| Vec3::new(-0.9 + 0.06 * f64::from(i), -1.0, 0.3)).collect();
    let curve = GuideCurve { points, closed: false, sharp: false, free: false };
    let (mesh, report) = remesh(&source, 600, &[curve]);
    assert!(measure(&source, &mesh, Some(600)).is_valid());
    let line = joined(&report.guide_edges);
    for &v in line.keys() {
        let p = mesh.positions[v as usize];
        assert!((p.y + 1.0).abs() < 1e-6 && (p.z - 0.3).abs() < 1e-6, "{p:?}");
    }
    let xs: Vec<f64> = line.keys().map(|&v| mesh.positions[v as usize].x).collect();
    let (low, high) = (xs.iter().copied().fold(f64::INFINITY, f64::min), xs.iter().copied().fold(-1.0, f64::max));
    assert!(low < -0.6 && high > 0.6, "the line runs from {low} to {high}");
    assert_eq!(line.values().filter(|n| n.len() == 1).count(), 2);
}

#[test]
fn a_ring_round_a_coarse_cube_is_one_loop_of_edges() {
    let source = primitives::cube(1);
    let corners =
        [Vec3::new(-1.0, -1.0, 0.3), Vec3::new(1.0, -1.0, 0.3), Vec3::new(1.0, 1.0, 0.3), Vec3::new(-1.0, 1.0, 0.3)];
    let points = (0..40).map(|k| corners[k / 10].lerp(corners[(k / 10 + 1) % 4], (k % 10) as f64 / 10.0)).collect();
    let curve = GuideCurve { points, closed: true, sharp: false, free: false };
    let (mesh, report) = remesh(&source, 600, &[curve]);
    assert!(measure(&source, &mesh, Some(600)).is_valid());
    let line = joined(&report.guide_edges);
    assert!(line.len() > 30, "{} vertices on the ring", line.len());
    for (&v, neighbours) in &line {
        let p = mesh.positions[v as usize];
        assert_eq!(neighbours.len(), 2, "vertex {v} at {p:?}");
        assert!((p.z - 0.3).abs() < 1e-6, "{p:?}");
    }
}

#[test]
fn a_diagonal_across_a_face_is_followed_with_no_singularity_for_it() {
    // At 45 degrees from the sides of the face, the field may turn either
    // way to meet the line: it used to turn one way on one side and the
    // other way on the other, with a pair of singularities at the two ends
    // that folded the map and let the line go (DT-164).
    let source = primitives::cube(1);
    let points = (0..31).map(|i| -0.6 + 0.04 * f64::from(i)).map(|t| Vec3::new(t, t, 1.0)).collect();
    let curve = GuideCurve { points, closed: false, sharp: false, free: false };
    let (mesh, report) = remesh(&source, 1000, &[curve]);
    assert!(measure(&source, &mesh, Some(1000)).is_valid());
    assert_eq!(report.singularities, (8, 0), "the corners of the cube, nothing more");
    let line = joined(&report.guide_edges);
    for &v in line.keys() {
        let p = mesh.positions[v as usize];
        assert!((p.z - 1.0).abs() < 1e-6 && (p.x - p.y).abs() < 1e-6, "{p:?}");
    }
    let xs: Vec<f64> = line.keys().map(|&v| mesh.positions[v as usize].x).collect();
    let (low, high) = (xs.iter().copied().fold(f64::INFINITY, f64::min), xs.iter().copied().fold(-1.0, f64::max));
    assert!(low < -0.55 && high > 0.55, "the line runs from {low} to {high}");
    assert_eq!(line.values().filter(|n| n.len() == 1).count(), 2);
}

/// A closed curve on the top face of the cube of twelve triangles, as the
/// drawing tools make one: an ellipse of half-axes `a` and `b` round
/// `centre`, turned by `turn`, its radius wobbling by up to `wobble` of
/// itself.
fn loop_on_top(a: f64, b: f64, centre: [f64; 2], turn: f64, wobble: f64) -> GuideCurve {
    let points = (0..100)
        .map(|k| {
            let t = std::f64::consts::TAU * f64::from(k) / 100.0;
            let w = 1.0
                + wobble * ((2.0 * t + 1.6).sin() + 0.75 * (3.0 * t + 1.3).sin() + 0.5 * (5.0 * t + 0.2).sin()) / 2.25;
            let (x, y) = (a * w * t.cos(), b * w * t.sin());
            Vec3::new(centre[0] + x * turn.cos() - y * turn.sin(), centre[1] + x * turn.sin() + y * turn.cos(), 1.0)
        })
        .collect();
    GuideCurve { points, closed: true, sharp: false, free: false }
}

/// The edges of `report` along the curve form one closed loop of edges on
/// it, of at least `fewest` vertices.
fn is_one_loop_on(mesh: &PolyMesh, report: &Report, curve: &GuideCurve, fewest: usize) {
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    let line = joined(&report.guide_edges);
    assert!(line.len() >= fewest, "{} vertices on the loop", line.len());
    let points = &curve.points;
    let off = |p: Vec3| {
        (0..points.len())
            .map(|k| {
                let (a, b) = (points[k], points[(k + 1) % points.len()]);
                let t = ((p - a).dot(b - a) / (b - a).length_squared()).clamp(0.0, 1.0);
                p.distance(a.lerp(b, t))
            })
            .fold(f64::INFINITY, f64::min)
    };
    for (&v, neighbours) in &line {
        let p = mesh.positions[v as usize];
        assert_eq!(neighbours.len(), 2, "vertex {v} at {p:?}");
        assert!((p.z - 1.0).abs() < 1e-6 && off(p) < 0.01, "{p:?} is off the loop by {}", off(p));
    }
    // One loop, not several.
    let start = *line.keys().next().unwrap();
    let (mut previous, mut current, mut steps) = (start, line[&start][0], 1);
    while current != start {
        let next = line[&current].iter().copied().find(|&n| n != previous).unwrap();
        (previous, current, steps) = (current, next, steps + 1);
    }
    assert_eq!(steps, line.len());
}

/// How long the edges of `mesh` along each of the twelve edges of the cube
/// of side 2 are, in all: 2 for an edge kept whole.
fn along_the_edges_of_the_cube(mesh: &PolyMesh) -> Vec<f64> {
    let mut lengths = Vec::new();
    for axis in 0..3 {
        let others = [(axis + 1) % 3, (axis + 2) % 3];
        for [s, t] in [[-1.0, -1.0], [-1.0, 1.0], [1.0, -1.0], [1.0, 1.0]] {
            let on = |p: Vec3| (p[others[0]] - s).abs() < 1e-6 && (p[others[1]] - t).abs() < 1e-6;
            let mut seen = std::collections::HashSet::new();
            let mut length = 0.0;
            for face in &mesh.faces {
                for k in 0..face.len() {
                    let (a, b) = (face[k], face[(k + 1) % face.len()]);
                    let (p, q) = (mesh.positions[a as usize], mesh.positions[b as usize]);
                    if on(p) && on(q) && seen.insert((a.min(b), a.max(b))) {
                        length += p.distance(q);
                    }
                }
            }
            lengths.push(length);
        }
    }
    lengths
}

#[test]
fn a_loop_on_a_face_of_a_cube_is_one_loop_of_edges() {
    // The singularities of the field round the loop lie half a quad from
    // it: arcs of no length join them to it, and the vertex they share
    // used to stay at the singularity, off the loop (#195).
    let source = primitives::cube(1);
    let curve = loop_on_top(0.45, 0.35, [0.0, 0.0], 0.0, 0.0);
    let (mesh, report) = remesh(&source, 550, std::slice::from_ref(&curve));
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    is_one_loop_on(&mesh, &report, &curve, 8);
    assert!(along_the_edges_of_the_cube(&mesh).iter().all(|&length| (length - 2.0).abs() < 1e-6));
}

#[test]
fn a_loop_drawn_by_hand_on_a_face_of_a_cube_is_held() {
    // Off the middle, turned and uneven. Cancelling a pair of
    // singularities across the loop left the field inside it a quarter
    // turn instead of a whole one round, which folded the map: the loop
    // was let go (#195).
    let source = primitives::cube(1);
    let curve = loop_on_top(0.51, 0.4, [-0.09, -0.08], 2.6, 0.06);
    let (mesh, report) = remesh(&source, 550, std::slice::from_ref(&curve));
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    is_one_loop_on(&mesh, &report, &curve, 8);
    assert!(along_the_edges_of_the_cube(&mesh).iter().all(|&length| (length - 2.0).abs() < 1e-6));
}

#[test]
fn a_loop_smaller_than_a_quad_is_one_loop_of_edges() {
    // It used to be let go; on another work mesh the map does not fold.
    let source = primitives::cube(1);
    let curve = loop_on_top(0.06, 0.06, [0.0, 0.0], 0.0, 0.0);
    let (mesh, report) = remesh(&source, 550, &[curve]);
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    let on: Vec<u32> = (0..mesh.positions.len() as u32)
        .filter(|&v| {
            mesh.positions[v as usize].z > 0.99 && {
                let p = mesh.positions[v as usize];
                (p.x.hypot(p.y) - 0.06).abs() < 0.02
            }
        })
        .collect();
    let edges = mesh.edge_uses();
    for &v in &on {
        let along = edges.keys().filter(|&&(a, b)| (a == v && on.contains(&b)) || (b == v && on.contains(&a))).count();
        assert_eq!(along, 2, "edges along the loop at vertex {v}");
    }
    assert!(on.len() >= 4, "{} vertices on the loop", on.len());
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_loop_too_small_to_hold_is_let_go_alone_and_told() {
    // So small that its lines are given no length, or none at all: nothing
    // of it came out, and nothing said so. Free to be let go, it is, and
    // told; the edges of the cube are whole.
    let source = primitives::cube(1);
    for r in [0.03, 0.015] {
        let curve = GuideCurve { free: true, ..loop_on_top(r, r, [0.0, 0.0], 0.0, 0.0) };
        let (mesh, report) = remesh(&source, 550, &[curve]);
        assert!(measure(&source, &mesh, Some(550)).is_valid());
        assert_eq!(report.guides_let_go, 1, "radius {r}");
        assert!(!report.line_causes.is_empty());
        let lengths = along_the_edges_of_the_cube(&mesh);
        assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
    }
}

#[test]
fn a_locked_loop_too_small_to_hold_makes_nothing_and_is_named() {
    // Locked, the same loop is not let go: nothing is made, and the error
    // says which curve, among those given, could not be held (#389).
    let source = primitives::cube(1);
    let config = RemeshConfig { adaptivity: 0.0, ..RemeshConfig::for_organic(Target::QuadCount(550)) };
    let free = GuideCurve { free: true, ..loop_on_top(0.45, 0.35, [0.0, 0.0], 0.0, 0.0) };
    let small = loop_on_top(0.015, 0.015, [0.5, 0.5], 0.0, 0.0);
    let curves = [free, small];
    match config.remesh_guided(&source, &Guides { curves: &curves, ..Default::default() }) {
        Err(openclare::Error::CurveLetGo { curves, .. }) => assert_eq!(curves, vec![1]),
        other => panic!("{:?}", other.map(|(_, report)| report.line_causes)),
    }
}

/// The cube of side 2 of #195 as its file has it, each face cut from its
/// first corner, which `primitives::cube(1)` does not do.
fn cube_of_the_file() -> TriMesh {
    let corners = [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]];
    let faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]];
    TriMesh {
        positions: corners.iter().map(|c| Vec3::new(f64::from(c[0]), f64::from(c[1]), f64::from(c[2]))).collect(),
        triangles: faces.iter().flat_map(|&[a, b, c, d]| [[a, b, c], [a, c, d]]).collect(),
    }
}

#[test]
fn loops_let_go_together_leave_the_edges_of_a_cube_whole() {
    // Three loops on the top face, uneven, one of them small: the map folds
    // with them and they are let go. Letting go of them in the map took the
    // hard edges near the folds with them, and the field, made for the
    // loops, still folded the map with the edges of the cube alone: the
    // top came out with an edge broken (#361). The cube of #195 as its file
    // has it, each face cut from its first corner, which is how this was
    // found.
    let source = cube_of_the_file();
    let uneven = |r: f64, flat: f64, centre: [f64; 2], turn: f64, wobble: f64| {
        let points = (0..100)
            .map(|k| {
                let t = std::f64::consts::TAU * f64::from(k) / 100.0;
                let w = 1.0 + wobble * (3.0 * t + 1.0).sin() * (2.0 * t).cos();
                let (x, y) = (r * w * t.cos(), r * flat * w * t.sin());
                // To the hundred-thousandth, as the file it was found with.
                let round = |a: f64| (a * 1e5).round() / 1e5;
                Vec3::new(
                    round(centre[0] + x * turn.cos() - y * turn.sin()),
                    round(centre[1] + x * turn.sin() + y * turn.cos()),
                    1.0,
                )
            })
            .collect();
        GuideCurve { points, closed: true, sharp: false, free: false }
    };
    let curves = [
        uneven(0.118118, 0.873686, [0.157084, -0.457953], 2.449465, 0.148652),
        uneven(0.421832, 0.363392, [-0.299312, -0.361593], 1.521060, 0.191133),
        uneven(0.305153, 0.615787, [0.532974, -0.295032], 1.252165, 0.194882),
    ];
    let (mesh, report) = remesh(&source, 550, &curves);
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    // On another work mesh, all three are held.
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_loop_near_the_edges_of_a_cube_leaves_them_whole() {
    // A quarter of a quad from two edges of the top: an arc of no length
    // joins the loop to them, and the vertex they share used to be put
    // halfway between, off the edge of the cube (#195).
    let source = primitives::cube(1);
    let lengths: Vec<Vec<f64>> =
        [loop_on_top(0.3, 0.3, [0.65, 0.65], 0.0, 0.0), loop_on_top(0.95, 0.95, [0.0, 0.0], 0.0, 0.0)]
            .into_iter()
            .map(|curve| {
                let (mesh, report) = remesh(&source, 550, &[curve]);
                assert!(measure(&source, &mesh, Some(550)).is_valid());
                assert!(!report.guide_edges.is_empty());
                along_the_edges_of_the_cube(&mesh)
            })
            .collect();
    assert!(lengths.iter().flatten().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_loop_that_runs_onto_the_edges_of_a_cube_leaves_them_whole() {
    // Circles on the top face that reach its edges or go past them: what
    // goes past is brought back onto the edge, and the loop runs along it
    // for a while. Three things broke an edge of the cube, with nothing
    // let go (#361). The loop meets the edge at an acute angle, and the
    // lines round such a tip were let go, the edge of the cube with the
    // loop (the first). Where the loop runs along the edge, the edges there
    // were taken for edges of the loop, as the two are as near (the
    // second). And a corner of the loop, a little off the edge, kept the
    // vertex it shares with the edge off it (the third).
    let source = cube_of_the_file();
    let lengths: Vec<Vec<f64>> = [
        // Past one edge, by a tenth.
        loop_on_top(0.3, 0.3, [0.8, 0.0], 0.0, 0.0),
        // Past two edges, round a corner of the cube.
        loop_on_top(0.3, 0.3, [0.8, 0.8], 0.0, 0.0),
        // Past one edge, by a twentieth.
        loop_on_top(0.5, 0.5, [0.55, 0.0], 0.0, 0.0),
    ]
    .into_iter()
    .map(|curve| {
        let (mesh, report) = remesh(&source, 550, &[curve]);
        assert!(measure(&source, &mesh, Some(550)).is_valid());
        // Followed where it can be, or let go.
        assert!(!report.guide_edges.is_empty() || report.guides_let_go > 0);
        along_the_edges_of_the_cube(&mesh)
    })
    .collect();
    assert!(lengths.iter().flatten().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_curve_away_from_the_surface_changes_nothing() {
    let source = primitives::icosphere(4);
    let far = GuideCurve {
        points: vec![Vec3::new(5.0, 0.0, 0.0), Vec3::new(5.0, 1.0, 0.0)],
        closed: false,
        sharp: false,
        free: false,
    };
    // It is brought back onto the surface, where it is one short line.
    let (mesh, report) = remesh(&source, 300, &[far]);
    assert!(measure(&source, &mesh, Some(300)).is_valid());
    assert!(report.guide_edges.len() < 12);
}

#[test]
fn a_curve_drawn_as_sharp_gives_hard_edges_creased_in_full() {
    let source = primitives::icosphere(5);
    // As a guide, the loop is a line of edges and nothing more.
    let (_, soft) = remesh(&source, 600, &[parallel(0.3)]);
    assert!(soft.hard_edges.is_empty() && soft.sharp_curve_edges.is_empty());
    assert!(soft.creases.is_empty(), "{} creases on a sphere", soft.creases.len());

    // Drawn as sharp, the same loop of edges is made of hard edges.
    let (mesh, report) = remesh(&source, 600, &[GuideCurve { sharp: true, ..parallel(0.3) }]);
    assert!(measure(&source, &mesh, Some(600)).is_valid());
    assert!(report.guide_edges.is_empty());
    assert_eq!(report.hard_edges, report.sharp_curve_edges);
    assert_eq!(report.hard_edges.len(), soft.guide_edges.len());
    let line = joined(&report.hard_edges);
    assert!(line.len() >= 12, "{} vertices on the loop", line.len());
    for (&v, neighbours) in &line {
        let p = mesh.positions[v as usize];
        assert_eq!(neighbours.len(), 2, "vertex {v} at {p:?}");
        assert!((p.z - 0.3).abs() < 5e-3, "vertex {v} at {p:?}");
    }
    // And each is creased in full, to stay sharp when the mesh is subdivided.
    for edge in &report.hard_edges {
        let weight = report.creases.iter().find(|(creased, _)| creased == edge).map(|&(_, weight)| weight);
        assert_eq!(weight, Some(1.0), "edge {edge:?}");
    }

    // One of each: the two loops are told apart.
    let curves = [parallel(0.3), GuideCurve { sharp: true, ..parallel(-0.3) }];
    let (mesh, report) = remesh(&source, 600, &curves);
    assert!(!report.guide_edges.is_empty() && !report.hard_edges.is_empty());
    let height = |edges: &[[u32; 2]]| edges.iter().map(|&[a, _]| mesh.positions[a as usize].z).collect::<Vec<_>>();
    assert!(height(&report.guide_edges).iter().all(|z| (z - 0.3).abs() < 5e-3));
    assert!(height(&report.hard_edges).iter().all(|z| (z + 0.3).abs() < 5e-3));
}

#[test]
fn the_edges_of_a_box_are_not_taken_for_a_curve_drawn_as_sharp() {
    // A sharp diagonal across the top of a cube: the edges of the cube are
    // nearer to it than to any other curve, yet they are not along it
    // (DT-164).
    let source = primitives::cube(1);
    let points = (0..31).map(|i| -0.6 + 0.04 * f64::from(i)).map(|t| Vec3::new(t, t, 1.0)).collect();
    let curve = GuideCurve { points, closed: false, sharp: true, free: false };
    let (mesh, report) = remesh(&source, 1000, &[curve]);
    assert!(measure(&source, &mesh, Some(1000)).is_valid());
    let line = joined(&report.sharp_curve_edges);
    assert!(line.len() >= 8, "{} vertices along the curve", line.len());
    for &v in line.keys() {
        let p = mesh.positions[v as usize];
        assert!((p.z - 1.0).abs() < 1e-6 && (p.x - p.y).abs() < 1e-6, "{p:?}");
    }
}

#[test]
fn no_edge_along_a_guide_curve_is_taken_for_a_hard_edge() {
    // Small loops, drawn with few points: the line the mesh follows, on the
    // surface, strays from the polygon that was drawn. The edges along it
    // are still those of a guide curve, none of them a hard edge.
    let source = primitives::icosphere(5);
    for (z, points) in [(0.8, 10), (0.9, 8), (0.93, 6)] {
        let radius = (1.0f64 - z * z).sqrt();
        let loop_ = GuideCurve {
            points: (0..points)
                .map(|k| std::f64::consts::TAU * k as f64 / points as f64)
                .map(|turn| Vec3::new(radius * turn.cos(), radius * turn.sin(), z))
                .collect(),
            closed: true,
            sharp: false,
            free: false,
        };
        let (mesh, report) = remesh(&source, 2400, &[loop_]);
        assert!(measure(&source, &mesh, Some(2400)).is_valid());
        assert!(report.guide_edges.len() >= 6, "at {z}: {} edges along the loop", report.guide_edges.len());
        assert!(report.hard_edges.is_empty(), "at {z}: {} hard edges", report.hard_edges.len());
        assert!(report.creases.is_empty(), "at {z}: {} creases", report.creases.len());
    }
}

#[test]
fn the_map_is_shown_to_whoever_listens() {
    // What a viewer gets of the map: its grid lines over the surface, and
    // the lines it kept.
    struct Paths(Vec<String>);
    impl openclare::recorder::Recorder for Paths {
        fn record(&mut self, path: &str, _: openclare::recorder::Shape<'_>) {
            self.0.push(path.to_string());
        }
    }
    let source = primitives::icosphere(5);
    let config = RemeshConfig { adaptivity: 0.0, ..RemeshConfig::for_organic(Target::QuadCount(600)) };
    let mut paths = Paths(Vec::new());
    config.remesh_recorded(&source, &Guides { curves: &[parallel(0.3)], ..Default::default() }, &mut paths).unwrap();
    for layer in ["map/surface", "map/u-lines", "map/v-lines", "map/lines-kept", "notes/map"] {
        assert!(paths.0.iter().any(|path| path == layer), "{layer} is missing from {:?}", paths.0);
    }
    // The map comes before the layout cut from it.
    let first = |stage: &str| paths.0.iter().position(|path| path.starts_with(stage)).unwrap();
    assert!(first("map/") < first("layout/"));
    assert!(!paths.0.iter().any(|path| path == "map/lines-let-go" || path == "map/folded-with-every-line"));
}

#[test]
fn each_edge_along_a_curve_says_which_curve() {
    // A point alone (no curve, but counted), a loop round the cube and a
    // sharp diagonal across its top: each edge of the result along a curve
    // comes with the index of that curve among those given.
    let source = primitives::cube(1);
    let alone = GuideCurve { points: vec![Vec3::new(0.0, -1.0, 0.0)], closed: false, sharp: false, free: false };
    let corners =
        [Vec3::new(-1.0, -1.0, 0.3), Vec3::new(1.0, -1.0, 0.3), Vec3::new(1.0, 1.0, 0.3), Vec3::new(-1.0, 1.0, 0.3)];
    let points = (0..40).map(|k| corners[k / 10].lerp(corners[(k / 10 + 1) % 4], (k % 10) as f64 / 10.0)).collect();
    let ring = GuideCurve { points, closed: true, sharp: false, free: false };
    let points = (0..31).map(|i| -0.6 + 0.04 * f64::from(i)).map(|t| Vec3::new(t, t, 1.0)).collect();
    let diagonal = GuideCurve { points, closed: false, sharp: true, free: false };
    let (mesh, report) = remesh(&source, 1000, &[alone, ring, diagonal]);
    let of = |curve: u32| -> Vec<[u32; 2]> {
        report.curve_edges.iter().filter(|&&(_, c)| c == curve).map(|&(edge, _)| edge).collect()
    };
    assert!(of(0).is_empty());
    let (ring_edges, diagonal_edges) = (of(1), of(2));
    assert_eq!(report.curve_edges.len(), ring_edges.len() + diagonal_edges.len());
    assert!(ring_edges.len() >= 30, "{} edges along the loop", ring_edges.len());
    for &[a, b] in &ring_edges {
        for v in [a, b] {
            assert!((mesh.positions[v as usize].z - 0.3).abs() < 1e-6, "{:?}", mesh.positions[v as usize]);
        }
    }
    assert!(diagonal_edges.len() >= 8, "{} edges along the diagonal", diagonal_edges.len());
    for &[a, b] in &diagonal_edges {
        for v in [a, b] {
            let p = mesh.positions[v as usize];
            assert!((p.z - 1.0).abs() < 1e-6 && (p.x - p.y).abs() < 1e-6, "{p:?}");
        }
    }
    // The same edges as the report lists by kind.
    let set = |edges: &[[u32; 2]]| edges.iter().copied().collect::<std::collections::HashSet<_>>();
    assert_eq!(set(&ring_edges), set(&report.guide_edges));
    assert_eq!(set(&diagonal_edges), set(&report.sharp_curve_edges));
}

#[test]
fn a_ring_drawn_along_the_edges_of_the_input_is_kept() {
    // A ring round a cube at the height of one of its rows of edges: where it
    // turns the corners it goes through vertices of the input, which must be
    // taken as they are, not doubled by a split next to them.
    let source = primitives::cube(40);
    for z in [0.0, 0.05, 0.5] {
        let points = (0..64)
            .map(|k| {
                let turn = std::f64::consts::TAU * k as f64 / 64.0;
                let (x, y) = (turn.cos(), turn.sin());
                let s = x.abs().max(y.abs());
                Vec3::new(x / s, y / s, z)
            })
            .collect();
        let (mesh, report) = remesh(&source, 2000, &[GuideCurve { points, closed: true, sharp: false, free: false }]);
        assert_eq!(report.guides_let_go, 0, "at {z}: {:?}", report.line_causes);
        let line = joined(&report.guide_edges);
        assert!(line.len() >= 60, "at {z}: {} vertices on the loop", line.len());
        for (&v, neighbours) in &line {
            let p = mesh.positions[v as usize];
            assert_eq!(neighbours.len(), 2, "at {z}: vertex {v} at {p:?}");
            assert!((p.z - z).abs() < 1e-6, "at {z}: vertex {v} at {p:?}");
        }
    }
}

#[test]
fn a_loop_that_touches_an_edge_of_a_cube_keeps_its_corner_there() {
    // A circle on the top face that touches an edge: there it meets the edge
    // at a sharp angle. The field matched the two lines arm to nearest arm,
    // the corner between them got no quarter turn, the map folded, and the
    // loop was let go round the tip, half of it with only six edges along
    // it. The corner is now given a quarter turn: a quad with a sharp
    // corner holds both lines (#361).
    let source = cube_of_the_file();
    let (mesh, report) = remesh(&source, 550, &[loop_on_top(0.3, 0.3, [0.7, 0.0], 0.0, 0.0)]);
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    assert!(report.corners_held > 0);
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    assert!(report.guide_edges.len() >= 10, "{} edges along the loop", report.guide_edges.len());
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

/// The cube two across, each face a grid of `n` by `n` squares cut in two.
fn cube_in_a_grid(n: usize) -> TriMesh {
    let mut index: HashMap<[i64; 3], u32> = HashMap::new();
    let (mut positions, mut triangles) = (Vec::new(), Vec::new());
    for axis in 0..3 {
        for side in [-1.0, 1.0] {
            let mut corner = |i: usize, j: usize| {
                let mut p = [0.0; 3];
                p[axis] = side;
                p[(axis + 1) % 3] = -1.0 + 2.0 * i as f64 / n as f64;
                p[(axis + 2) % 3] = -1.0 + 2.0 * j as f64 / n as f64;
                *index.entry(p.map(|x| (x * 1e6).round() as i64)).or_insert_with(|| {
                    positions.push(Vec3::new(p[0], p[1], p[2]));
                    positions.len() as u32 - 1
                })
            };
            for i in 0..n {
                for j in 0..n {
                    let [a, b, c, d] = [corner(i, j), corner(i + 1, j), corner(i + 1, j + 1), corner(i, j + 1)];
                    let two = if side > 0.0 { [[a, b, c], [a, c, d]] } else { [[a, c, b], [a, d, c]] };
                    triangles.extend(two);
                }
            }
        }
    }
    TriMesh { positions, triangles }
}

#[test]
fn a_loop_past_the_corner_of_a_cube_always_gives_a_mesh() {
    // With its lines held right up to the tips, no field or map can be made
    // at all, and the error was handed on: no mesh. The curve was then let go
    // round the tips. Now that a curve that runs along an edge takes the
    // vertices there, it is followed whole: along the top from one edge of
    // the cube to the other, and on those edges past them.
    let source = cube_in_a_grid(48);
    // To five decimals, as the file it was found on: whether the conditions
    // can be met hangs on little.
    let round = |x: f64| (x * 1e5).round() / 1e5;
    let points = (0..100)
        .map(|k| f64::from(k) * std::f64::consts::TAU / 100.0)
        .map(|t| Vec3::new(round(0.9 + 0.3 * t.cos()), round(0.9 + 0.3 * t.sin()), 1.0))
        .collect();
    let (mesh, report) = remesh(&source, 550, &[GuideCurve { points, closed: true, sharp: false, free: false }]);
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    assert_eq!((report.tip_edges_let_go, report.guides_let_go), (0, 0), "{:?}", report.line_causes);
    let ends: Vec<Vec3> = joined(&report.guide_edges)
        .iter()
        .filter(|(_, neighbours)| neighbours.len() == 1)
        .map(|(&v, _)| mesh.positions[v as usize])
        .collect();
    assert!(ends.len() == 2 && ends.iter().all(|p| (p.x.max(p.y) - 1.0).abs() < 1e-6), "{ends:?}");
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_corner_held_never_breaks_the_edge_it_is_on() {
    // The map held the corner with nothing folded and no line off the grid,
    // and the mesh ran along the edge of the cube twice: such a mesh is not
    // taken.
    let source = cube_in_a_grid(48);
    // Past the edge, and touching it: there a vertex of the loop, a
    // thousandth off the edge, stood for one of the edge.
    for x in [0.75, 0.7] {
        let round = |x: f64| (x * 1e5).round() / 1e5;
        let points = (0..100)
            .map(|k| f64::from(k) * std::f64::consts::TAU / 100.0)
            .map(|t| Vec3::new(round(x + 0.3 * t.cos()), round(0.3 * t.sin()), 1.0))
            .collect();
        let (mesh, _) = remesh(&source, 550, &[GuideCurve { points, closed: true, sharp: false, free: false }]);
        let lengths = along_the_edges_of_the_cube(&mesh);
        assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "at {x}: {lengths:?}");
    }
}

/// The cube of side 2 in two triangles a face, each cut in four from the
/// middles of its sides, twice.
fn cube_cut_in_four_twice() -> TriMesh {
    let mut positions: Vec<Vec3> = [
        [-1.0, -1.0, -1.0],
        [1.0, -1.0, -1.0],
        [1.0, 1.0, -1.0],
        [-1.0, 1.0, -1.0],
        [-1.0, -1.0, 1.0],
        [1.0, -1.0, 1.0],
        [1.0, 1.0, 1.0],
        [-1.0, 1.0, 1.0],
    ]
    .map(|[x, y, z]| Vec3::new(x, y, z))
    .to_vec();
    let mut triangles: Vec<[u32; 3]> = vec![
        [0, 3, 2],
        [0, 2, 1],
        [4, 5, 6],
        [4, 6, 7],
        [0, 1, 5],
        [0, 5, 4],
        [1, 2, 6],
        [1, 6, 5],
        [2, 3, 7],
        [2, 7, 6],
        [3, 0, 4],
        [3, 4, 7],
    ];
    for _ in 0..2 {
        let mut middles = std::collections::HashMap::new();
        let mut cut = Vec::new();
        for &[a, b, c] in &triangles {
            let mut middle = |a: u32, b: u32| {
                *middles.entry((a.min(b), a.max(b))).or_insert_with(|| {
                    positions.push((positions[a as usize] + positions[b as usize]) / 2.0);
                    positions.len() as u32 - 1
                })
            };
            let (x, y, z) = (middle(a, b), middle(b, c), middle(c, a));
            cut.extend([[a, x, z], [x, b, y], [z, y, c], [x, y, z]]);
        }
        triangles = cut;
    }
    TriMesh { positions, triangles }
}

/// A loop on the top face of the cube, its points uneven and to five
/// decimals: those of the files the chain was found to fail on.
fn uneven(r: f64, flat: f64, (cx, cy): (f64, f64), turn: f64, wobble: f64) -> GuideCurve {
    let round = |x: f64| (x * 1e5).round() / 1e5;
    let points = (0..100)
        .map(|k| {
            let t = std::f64::consts::TAU * f64::from(k) / 100.0;
            let w = 1.0 + wobble * (3.0 * t + 1.0).sin() * (2.0 * t).cos();
            let (x, y) = (r * w * t.cos(), r * flat * w * t.sin());
            let (sin, cos) = turn.sin_cos();
            Vec3::new(round(cx + x * cos - y * sin), round(cy + x * sin + y * cos), 1.0)
        })
        .collect();
    GuideCurve { points, closed: true, sharp: false, free: false }
}

#[test]
fn a_curve_let_go_takes_no_hard_edge_with_it() {
    // With its corners held there was no map, and with them free the map
    // folded, let go of part of the loops, and the mesh broke an edge of the
    // cube with no hard edge off the grid.
    let source = cube_cut_in_four_twice();
    let curves = [
        uneven(0.494361675568, 0.411008731403, (-0.660313532869, 0.470071145488), 1.359577841246, 0.152456016491),
        uneven(0.101053026676, 0.639501676136, (0.310156045277, -0.379732890221), 2.969655472806, 0.180285491523),
    ];
    let (mesh, _) = remesh(&source, 550, &curves);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn lines_that_cannot_be_followed_are_tried_on_another_work_mesh() {
    // No map could be made, with the lines let go round the tips or not: an
    // error and no mesh. On another work mesh, all of the loops are kept.
    let source = cube_in_a_grid(48);
    let curves =
        [uneven(0.347763713743, 0.870511729363, (0.582229178642, -0.488220144876), 0.940325210408, 0.192957673753)];
    let (mesh, report) = remesh(&source, 550, &curves);
    assert!(measure(&source, &mesh, Some(550)).is_valid());
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_map_that_folds_with_its_lines_is_tried_on_another_work_mesh() {
    // The map folded, and let go of all of the loops.
    let source = cube_cut_in_four_twice();
    let curves =
        [uneven(0.146726825315, 0.796807046276, (0.473762002162, -0.666114644505), 2.476860979470, 0.189618848454)];
    let (mesh, report) = remesh(&source, 550, &curves);
    assert_eq!(report.guides_let_go, 0, "{:?}", report.line_causes);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_border_is_not_taken_for_a_hard_edge_broken() {
    // A box with no bottom and a loop that touches an edge of its top: every
    // mesh of it was said to break the border, so the loop was let go.
    let mut source = cube_cut_in_four_twice();
    let positions = source.positions.clone();
    source.triangles.retain(|t| t.iter().any(|&v| positions[v as usize].z > -1.0));
    let points = (0..100)
        .map(|k| f64::from(k) * std::f64::consts::TAU / 100.0)
        .map(|t| Vec3::new(0.7 + 0.3 * t.cos(), 0.3 * t.sin(), 1.0))
        .collect();
    let (mesh, report) = remesh(&source, 550, &[GuideCurve { points, closed: true, sharp: false, free: false }]);
    assert!(report.guide_edges.len() >= 6, "{} edges along the loop", report.guide_edges.len());
    assert_eq!(report.line_causes, vec![]);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_quad_beside_a_curve_is_not_left_turned_over() {
    // The row of quads outside the arc was thinner than the bow of the arc
    // over a quad: two quads faced the other way, and nothing said so.
    let source = cube_cut_in_four_twice();
    let (mesh, report) = remesh(&source, 550, &[uneven(0.5, 1.0, (0.55, 0.55), 0.0, 0.0)]);
    let folded = openclare::metrics::folded_faces(&source, &openclare::spatial::Bvh::build(&source), &mesh);
    assert_eq!((folded, report.turned_over, report.guides_let_go), (0, 0, 0), "{:?}", report.line_causes);
    let lengths = along_the_edges_of_the_cube(&mesh);
    assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
}

#[test]
fn a_draft_lays_its_map_out_once_where_it_folds() {
    // The map folds with the loop: a run lays it out again, on other work
    // meshes and without its lines; on a head whose map folds whatever is
    // tried, a draft took minutes of that. A draft lays it out once, and
    // keeps that or hands over to the other chain. Each layout after the
    // first is told beforehand, with why, for a host to count the tries.
    struct Layouts(usize, usize);
    impl openclare::recorder::Recorder for Layouts {
        fn is_listening(&self) -> bool {
            false
        }
        fn record(&mut self, _: &str, _: openclare::recorder::Shape<'_>) {}
        fn begin(&mut self, stage: &str) -> openclare::Result<()> {
            self.0 += usize::from(stage == "layout");
            self.1 += usize::from(stage.starts_with("again: "));
            Ok(())
        }
    }
    let source = cube_cut_in_four_twice();
    let curves =
        [uneven(0.146726825315, 0.796807046276, (0.473762002162, -0.666114644505), 2.476860979470, 0.189618848454)];
    let guides = Guides { curves: &curves, ..Default::default() };
    let run = |draft: bool| {
        let config = RemeshConfig { adaptivity: 0.0, draft, ..RemeshConfig::for_organic(Target::QuadCount(550)) };
        let mut layouts = Layouts(0, 0);
        let (mesh, _) = config.remesh_recorded(&source, &guides, &mut layouts).unwrap();
        (mesh, layouts.0, layouts.1)
    };
    let (_, laid_out, told) = run(false);
    assert!(laid_out > 1, "laid out {laid_out} times: the case no longer tries again");
    assert_eq!(told, laid_out - 1, "every layout after the first is told as a try");
    let (mesh, laid_out, told) = run(true);
    assert_eq!((laid_out, told), (1, 0));
    assert!(measure(&source, &mesh, Some(550)).is_valid());
}

/// `remesh` with the curves alone, no hard edge found by its angle: what
/// the add-on asks for since it reads curves only.
fn remesh_on_curves(source: &TriMesh, quads: usize, curves: &[GuideCurve]) -> (PolyMesh, Report) {
    let organic = RemeshConfig::for_organic(Target::QuadCount(quads));
    let config = RemeshConfig { adaptivity: 0.0, edge_angle: None, ..organic };
    config.remesh_guided(source, &Guides { curves, ..Default::default() }).unwrap()
}

/// The square round the face x = 1 of the cube of side 2, `inside` its edges.
fn square_round_a_face(inside: f64, sharp: bool) -> GuideCurve {
    let c = 1.0 - inside;
    let corners = [Vec3::new(1.0, -c, -c), Vec3::new(1.0, c, -c), Vec3::new(1.0, c, c), Vec3::new(1.0, -c, c)];
    let points = (0..200).map(|k| corners[k / 50].lerp(corners[(k / 50 + 1) % 4], (k % 50) as f64 / 50.0)).collect();
    GuideCurve { points, closed: true, sharp, free: false }
}

#[test]
fn curves_on_the_edges_of_a_cube_hold_them_to_the_corners() {
    // What Convert to Mesh Overlay makes of the hard edges of a cube: a
    // curve of two points on each. The face found nearest was one side of
    // the edge or the other, no edge was seen to cross the curve, and none
    // of the twelve could be followed; then each stopped a triangle short
    // of the corners.
    for source in [primitives::cube(1), cube_of_the_file()] {
        let mut curves = Vec::new();
        for axis in 0..3 {
            for [s, t] in [[-1.0, -1.0], [-1.0, 1.0], [1.0, -1.0], [1.0, 1.0]] {
                let end = |along: f64| {
                    let mut p = [0.0; 3];
                    (p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3]) = (along, s, t);
                    Vec3::new(p[0], p[1], p[2])
                };
                curves.push(GuideCurve { points: vec![end(-1.0), end(1.0)], closed: false, sharp: false, free: false });
            }
        }
        let (mesh, report) = remesh_on_curves(&source, 1000, &curves);
        assert!(measure(&source, &mesh, Some(1000)).is_valid());
        assert_eq!((report.guide_gaps, report.guides_let_go), (0, 0), "{:?}", report.line_causes);
        let lengths = along_the_edges_of_the_cube(&mesh);
        assert!(lengths.iter().all(|&length| (length - 2.0).abs() < 1e-6), "{lengths:?}");
    }
}

#[test]
fn a_sharp_curve_round_a_face_of_a_cube_is_one_line_to_its_corners() {
    // On the edges of the face, and a hair inside them, as a curve drawn by
    // hand along them: sharp all round, with no break, and through the
    // corners rather than across them.
    for inside in [0.0, 0.002] {
        let source = primitives::cube(1);
        let (mesh, report) = remesh_on_curves(&source, 1000, &[square_round_a_face(inside, true)]);
        assert!(measure(&source, &mesh, Some(1000)).is_valid());
        assert_eq!(report.guide_gaps, 0, "{inside} inside");
        let line = joined(&report.sharp_curve_edges);
        assert!(line.values().all(|n| n.len() == 2), "{inside} inside: the line is broken");
        let length: f64 = report
            .sharp_curve_edges
            .iter()
            .map(|&[a, b]| mesh.positions[a as usize].distance(mesh.positions[b as usize]))
            .sum();
        assert!((length - 8.0).abs() < 0.03, "{inside} inside: {length} long");
        for (y, z) in [(-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0)] {
            let near = line.keys().map(|&v| mesh.positions[v as usize].distance(Vec3::new(1.0, y, z)));
            let near = near.fold(f64::INFINITY, f64::min);
            assert!(near < 0.01, "{inside} inside: the line passes {near} from the corner");
        }
    }
}

#[test]
fn curves_on_the_edges_of_the_input_meet_with_no_stray_line() {
    // The cube subdivided once, a curve on each of its 48 edges, in single
    // precision as Blender gives them. By the last digits, the vertices of an
    // edge were on one side of its curve or the other, and the edge was cut
    // anywhere along it: ends a hair from the corners, and slivers there, on
    // which the map folded.
    let (corner, middle, centre) = (0.5_f32, 0.609_375_f32, 0.833_333_3_f32);
    let place = |p: [i32; 3]| {
        let size = [0.0, centre, middle, corner][p.iter().filter(|&&x| x != 0).count()];
        let hair = 1.0 + 6e-8 * (p[0] + 2 * p[1] - p[2]) as f32;
        Vec3::new(f64::from(p[0] as f32 * size * hair), f64::from(p[1] as f32 * size), f64::from(p[2] as f32 * size))
    };
    let mut index: HashMap<[i32; 3], u32> = HashMap::new();
    let mut source = TriMesh { positions: Vec::new(), triangles: Vec::new() };
    let mut edges: std::collections::BTreeSet<[u32; 2]> = std::collections::BTreeSet::new();
    for axis in 0..3 {
        for side in [-1, 1] {
            let mut at = |i: i32, j: i32| {
                let mut p = [0; 3];
                (p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3]) = (side, i, j);
                *index.entry(p).or_insert_with(|| {
                    source.positions.push(place(p));
                    source.positions.len() as u32 - 1
                })
            };
            for (i, j) in [(-1, -1), (0, -1), (0, 0), (-1, 0)] {
                let mut quad = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)];
                if side < 0 {
                    quad.reverse();
                }
                let [a, b, c, d] = quad;
                source.triangles.extend([[a, b, c], [a, c, d]]);
                edges.extend([[a, b], [b, c], [c, d], [d, a]].map(|[a, b]| [a.min(b), a.max(b)]));
            }
        }
    }
    assert_eq!((source.positions.len(), edges.len()), (26, 48));
    let curves: Vec<GuideCurve> = edges
        .iter()
        .map(|edge| GuideCurve {
            points: edge.map(|v| source.positions[v as usize]).to_vec(),
            closed: false,
            sharp: false,
            free: false,
        })
        .collect();
    lines_meet_only_at(&source, &curves, &source.positions, &[4000, 8000, 16000, 29000]);
    let (mesh, report) = remesh_on_curves(&source, 3000, &curves);
    assert!(measure(&source, &mesh, Some(3000)).is_valid());
    assert_eq!((report.guide_gaps, report.guides_let_go), (0, 0), "{:?}", report.line_causes);
}

/// The lines of the work mesh of `source` with `curves`, for each count of
/// `triangles`: whole, and with ends or branches at the `corners` alone.
fn lines_meet_only_at(source: &TriMesh, curves: &[GuideCurve], corners: &[Vec3], triangles: &[usize]) {
    for &triangles in triangles {
        let request = preprocess::Request { triangles, curves, ..Default::default() };
        let work = preprocess::create(Kind::Isotropic).preprocess(source, &request).unwrap();
        let line = joined(&work.feature_edges);
        let meet: Vec<Vec3> =
            line.iter().filter(|(_, n)| n.len() != 2).map(|(&v, _)| work.mesh.positions[v as usize]).collect();
        assert_eq!((work.guide_gaps, meet.len()), (0, corners.len()), "{triangles} triangles");
        for p in corners {
            assert!(meet.iter().any(|q| q.distance(*p) < 1e-6), "{triangles} triangles: no line meets at {p:?}");
        }
    }
}

#[test]
fn a_curve_does_not_cut_off_the_corner_it_ends_at() {
    // The cube of #539, each side cut in sixteen, its places as Blender gives
    // them, in single precision: not all quite 1. The edges across a corner
    // cross the curve that ends there right at its end, just before it by the
    // last digits, and were made a line of its own: no mesh at 500 quads.
    let mut source = primitives::cube(16);
    for p in &mut source.positions {
        let sixteenths = (*p * 8.0).round().to_array().map(|c| c as i64);
        let hair = if sixteenths.iter().sum::<i64>() % 3 == 0 { 0.6e-7 } else { 1.2e-7 };
        *p *= 1.0 + hair;
    }
    let place = |p: Vec3| *source.positions.iter().min_by(|a, b| a.distance(p).total_cmp(&b.distance(p))).unwrap();
    let mut curves = Vec::new();
    for axis in 0..3 {
        for (u, v) in [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0)] {
            let points = (0..=16).map(|k| {
                let mut p = [0.0; 3];
                (p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3]) = (f64::from(k) / 8.0 - 1.0, u, v);
                place(Vec3::from_array(p))
            });
            curves.push(GuideCurve { points: points.collect(), closed: false, sharp: false, free: false });
        }
    }
    let corners: Vec<Vec3> =
        (0..8).map(|c| Vec3::from_array([c & 1, c >> 1 & 1, c >> 2].map(|x| 2.0 * f64::from(x) - 1.0))).collect();
    lines_meet_only_at(&source, &curves, &corners, &[3000, 4000, 5000, 6000, 10000, 20000]);
    for quads in [150, 500, 600] {
        let (mesh, report) = remesh_on_curves(&source, quads, &curves);
        assert!(measure(&source, &mesh, Some(quads)).is_valid());
        assert_eq!((report.guide_gaps, report.guides_let_go), (0, 0), "{quads} quads: {:?}", report.line_causes);
    }
}
