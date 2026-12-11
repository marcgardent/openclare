//! Probes with answers known in advance (docs/DRAW_ON_MESH.md, section 4).

use std::collections::HashMap;

use super::{Curve, Patcher, Patches, Unfilled};
use crate::math::Vec3;
use crate::mesh::primitives::{cube, icosphere, plane};

/// The points from `a` to `b`, `a` included and `b` not, every `step`.
fn run(a: Vec3, b: Vec3, step: f64) -> Vec<Vec3> {
    let count = (a.distance(b) / step).round().max(1.0) as usize;
    (0..count).map(|k| a.lerp(b, k as f64 / count as f64)).collect()
}

fn open(a: Vec3, b: Vec3) -> Curve {
    let mut points = run(a, b, 0.05);
    points.push(b);
    Curve { points, closed: false }
}

/// A closed curve through `corners`, straight between them.
fn polygon(corners: &[Vec3]) -> Curve {
    let points = (0..corners.len()).flat_map(|k| run(corners[k], corners[(k + 1) % corners.len()], 0.05)).collect();
    Curve { points, closed: true }
}

fn v(x: f64, y: f64, z: f64) -> Vec3 {
    Vec3::new(x, y, z)
}

/// How many quads use each edge.
fn uses(patches: &Patches) -> HashMap<(u32, u32), usize> {
    let mut uses = HashMap::new();
    for quad in &patches.quads {
        for k in 0..4 {
            let (a, b) = (quad[k], quad[(k + 1) % 4]);
            *uses.entry((a.min(b), a.max(b))).or_insert(0) += 1;
        }
    }
    uses
}

/// Each edge used by one quad or two, and by two the same way round never.
fn assert_one_mesh(patches: &Patches) {
    let mut directed: HashMap<(u32, u32), usize> = HashMap::new();
    for quad in &patches.quads {
        assert!(quad.iter().all(|&v| (v as usize) < patches.positions.len()));
        for k in 0..4 {
            *directed.entry((quad[k], quad[(k + 1) % 4])).or_insert(0) += 1;
        }
    }
    assert!(directed.values().all(|&n| n == 1), "an edge is walked twice the same way: the quads fold");
    assert!(uses(patches).values().all(|&n| n <= 2));
}

#[test]
fn a_hash_drawn_on_a_plane_closes_one_square_filled_by_a_grid() {
    let patcher = Patcher::new(&plane(8));
    let curves = [
        open(v(-0.9, -0.4, 0.0), v(0.9, -0.4, 0.0)),
        open(v(-0.9, 0.4, 0.0), v(0.9, 0.4, 0.0)),
        open(v(-0.4, -0.9, 0.0), v(-0.4, 0.9, 0.0)),
        open(v(0.4, -0.9, 0.0), v(0.4, 0.9, 0.0)),
    ];
    let patches = patcher.fill(&curves, 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!(patches.patches[0].sides, 4);
    assert_eq!(patches.patches[0].unfilled, None);
    assert_eq!(patches.quads.len(), 64);
    assert_eq!(patches.positions.len(), 81);
    assert_one_mesh(&patches);
    // Flat: every vertex stays in the plane, inside the square.
    assert!(patches.positions.iter().all(|p| p.z.abs() < 1e-9 && p.x.abs() <= 0.4 + 1e-9 && p.y.abs() <= 0.4 + 1e-9));
}

#[test]
fn a_circle_is_one_patch_without_corner_filled_by_an_even_grid() {
    let patcher = Patcher::new(&plane(8));
    let points = (0..64).map(|k| {
        let angle = std::f64::consts::TAU * k as f64 / 64.0;
        v(0.5 * angle.cos(), 0.5 * angle.sin(), 0.0)
    });
    let patches = patcher.fill(&[Curve { points: points.collect(), closed: true }], 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!((patches.patches[0].sides, patches.patches[0].unfilled), (0, None));
    // 31 steps round it, made even: 32, a grid of 8 by 8.
    assert_eq!(patches.quads.len(), 64);
    assert_one_mesh(&patches);
}

#[test]
fn a_triangle_is_filled_round_one_pole() {
    let patcher = Patcher::new(&plane(8));
    let corners = [v(-0.6, -0.5, 0.0), v(0.6, -0.5, 0.0), v(0.0, 0.55, 0.0)];
    let past = |a: Vec3, b: Vec3| open(a + (a - b) * 0.2, b + (b - a) * 0.2);
    let curves = [past(corners[0], corners[1]), past(corners[1], corners[2]), past(corners[2], corners[0])];
    let patches = patcher.fill(&curves, 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!((patches.patches[0].sides, patches.patches[0].unfilled), (3, None));
    assert_one_mesh(&patches);
    // One vertex inside has three quads round it: the pole.
    let poles = (0..patches.positions.len() as u32)
        .filter(|&vertex| patches.quads.iter().filter(|quad| quad.contains(&vertex)).count() == 3)
        .count();
    assert!(poles >= 1);
}

#[test]
fn two_squares_side_by_side_share_the_vertices_of_their_border() {
    let patcher = Patcher::new(&plane(8));
    let curves = [
        polygon(&[v(-0.6, -0.3, 0.0), v(0.6, -0.3, 0.0), v(0.6, 0.3, 0.0), v(-0.6, 0.3, 0.0)]),
        open(v(0.0, -0.3, 0.0), v(0.0, 0.3, 0.0)),
    ];
    let patches = patcher.fill(&curves, 0.1);
    assert_eq!(patches.patches.len(), 2);
    assert!(patches.patches.iter().all(|patch| patch.sides == 4 && patch.unfilled.is_none()));
    assert_eq!(patches.quads.len(), 2 * 36);
    assert_one_mesh(&patches);
    // The middle line, 6 quads long, is used from both sides.
    assert_eq!(uses(&patches).values().filter(|&&n| n == 2).count(), 2 * 60 + 6);
}

#[test]
fn the_three_mid_rings_of_a_cube_close_its_eight_corners_into_one_closed_mesh() {
    let patcher = Patcher::new(&cube(8));
    let ring = |axis: usize| {
        let square = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
        let corners: Vec<Vec3> = square
            .iter()
            .map(|&(a, b)| {
                let mut p = [0.0; 3];
                p[(axis + 1) % 3] = a;
                p[(axis + 2) % 3] = b;
                Vec3::from_array(p)
            })
            .collect();
        polygon(&corners)
    };
    let patches = patcher.fill(&[ring(0), ring(1), ring(2)], 0.5);
    assert_eq!(patches.patches.len(), 8);
    assert!(patches.patches.iter().all(|patch| patch.sides == 3 && patch.unfilled.is_none()));
    // Sides of 4 quads, spokes of 2: 12 quads a corner.
    assert_eq!(patches.quads.len(), 96);
    assert_eq!(patches.positions.len(), 98);
    assert_one_mesh(&patches);
    assert!(uses(&patches).values().all(|&n| n == 2), "the eight patches close the cube");
}

#[test]
fn three_great_circles_on_a_sphere_make_eight_three_sided_patches() {
    let patcher = Patcher::new(&icosphere(4));
    let circle = |axis: usize| {
        let points = (0..160)
            .map(|k| {
                let angle = std::f64::consts::TAU * k as f64 / 160.0;
                let mut p = [0.0; 3];
                p[(axis + 1) % 3] = angle.cos();
                p[(axis + 2) % 3] = angle.sin();
                patcher.onto(Vec3::from_array(p))
            })
            .collect();
        Curve { points, closed: true }
    };
    let patches = patcher.fill(&[circle(0), circle(1), circle(2)], 0.2);
    assert_eq!(patches.patches.len(), 8);
    assert!(patches.patches.iter().all(|patch| patch.sides == 3 && patch.unfilled.is_none()));
    assert_one_mesh(&patches);
    assert!(uses(&patches).values().all(|&n| n == 2));
}

#[test]
fn a_seven_sided_patch_is_named_and_left_empty() {
    let patcher = Patcher::new(&plane(8));
    let corners: Vec<Vec3> = (0..7)
        .map(|k| {
            let angle = std::f64::consts::TAU * k as f64 / 7.0;
            v(0.7 * angle.cos(), 0.7 * angle.sin(), 0.0)
        })
        .collect();
    let patches = patcher.fill(&[polygon(&corners)], 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!(patches.patches[0].unfilled, Some(Unfilled::Sides(7)));
    assert!(patches.quads.is_empty() && patches.positions.is_empty());
}

#[test]
fn a_curve_left_open_closes_nothing() {
    let patcher = Patcher::new(&plane(8));
    let patches = patcher.fill(&[open(v(-0.5, 0.0, 0.0), v(0.5, 0.2, 0.0))], 0.1);
    assert!(patches.patches.is_empty() && patches.quads.is_empty());
}

#[test]
fn a_trapezoid_gets_as_many_quads_on_its_short_side_as_on_its_long_one() {
    let patcher = Patcher::new(&plane(8));
    let curves = [polygon(&[v(-0.6, -0.4, 0.0), v(0.6, -0.4, 0.0), v(0.3, 0.4, 0.0), v(-0.3, 0.4, 0.0)])];
    let patches = patcher.fill(&curves, 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!((patches.patches[0].sides, patches.patches[0].unfilled), (4, None));
    assert_eq!(patches.quads.len(), 12 * 9);
    assert_one_mesh(&patches);
}

#[test]
fn curves_that_cross_at_a_point_both_pass_through_still_meet() {
    // Every point on a tenth of the grid: each crossing is a point of both
    // curves, the end of one segment and the start of the next.
    let patcher = Patcher::new(&plane(8));
    let stroke = |across: bool, at: i32| Curve {
        points: (-9..=9)
            .map(|k| {
                let (a, b) = (k as f64 / 10.0, at as f64 / 10.0);
                if across { v(a, b, 0.0) } else { v(b, a, 0.0) }
            })
            .collect(),
        closed: false,
    };
    let curves = [stroke(true, -3), stroke(true, 3), stroke(false, -3), stroke(false, 3)];
    let patches = patcher.fill(&curves, 0.1);
    assert_eq!(patches.patches.len(), 1);
    assert_eq!((patches.patches[0].sides, patches.patches[0].unfilled), (4, None));
    assert_eq!(patches.quads.len(), 36);
}
