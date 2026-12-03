//! The surface Bezier (docs/SURFACE_BEZIER.md) against answers known
//! exactly: on the faces of a cube, which unfold flat, a segment is the
//! Bezier drawn on the unfolded sheet; on a sphere, every point is on the
//! mesh, every segment ends on its control point and leaves and arrives
//! along its handles.

use glam::DVec2;
use openclare::math::{Rng, Vec3};
use openclare::mesh::primitives::{cube, icosphere};
use openclare::surface::{Control, Surface, SurfacePoint};

const STEP: f64 = 0.01;

fn uniform(rng: &mut Rng, low: f64, high: f64) -> f64 {
    low + (high - low) * rng.next_f64()
}

fn control(surface: &Surface, at: Vec3, left: Vec3, right: Vec3) -> Control {
    let point = surface.nearest(at, None).unwrap();
    Control { point, left, right, corner: true }
}

fn cubic(p: [DVec2; 4], t: f64) -> DVec2 {
    let s = 1.0 - t;
    s * s * s * p[0] + 3.0 * s * s * t * p[1] + 3.0 * s * t * t * p[2] + t * t * t * p[3]
}

/// The farthest a point of `points` is from the planar curve, and the
/// farthest a point of the curve is from `points`: both ways, so that a line
/// that stops short is caught.
fn apart(points: &[DVec2], curve: [DVec2; 4]) -> f64 {
    let dense: Vec<DVec2> = (0..=4000).map(|k| cubic(curve, k as f64 / 4000.0)).collect();
    let to_polyline = |p: DVec2, line: &[DVec2]| {
        line.windows(2)
            .map(|w| {
                let along = w[1] - w[0];
                let t = ((p - w[0]).dot(along) / along.length_squared().max(1e-300)).clamp(0.0, 1.0);
                p.distance(w[0] + t * along)
            })
            .fold(f64::INFINITY, f64::min)
    };
    let one = points.iter().map(|&p| to_polyline(p, &dense)).fold(0.0, f64::max);
    let other = dense.iter().step_by(40).map(|&p| to_polyline(p, points)).fold(0.0, f64::max);
    one.max(other)
}

/// The faces x = -1, z = 1 and x = 1 of the cube [-1, 1]³ unfolded into the
/// plane of the top: (X, y), X running from -3 to 3.
fn unfold(p: Vec3) -> DVec2 {
    if (p.z - 1.0).abs() < 1e-9 && p.x.abs() < 1.0 - 1e-12 {
        DVec2::new(p.x, p.y)
    } else if p.x > 0.0 {
        DVec2::new(1.0 + (1.0 - p.z), p.y)
    } else {
        DVec2::new(-1.0 - (1.0 - p.z), p.y)
    }
}

/// A tangent vector of the face x = ±1 at height z read on the unfolded sheet.
fn unfold_side(v: Vec3, side: f64) -> DVec2 {
    DVec2::new(-side * v.z, v.y)
}

fn on_mesh(surface: &Surface, point: &SurfacePoint) {
    assert!(surface.position(point).distance(point.position) < 1e-9, "{point:?}");
    let [v, w] = point.barycentric;
    assert!(v > -1e-9 && w > -1e-9 && v + w < 1.0 + 1e-9, "{point:?}");
}

#[test]
fn over_an_edge_of_a_cube_a_segment_is_the_bezier_of_the_unfolded_faces() {
    let surface = Surface::new(&cube(4));
    let mut rng = Rng::new(7);
    let mut worst: f64 = 0.0;
    for _ in 0..50 {
        let p0 = Vec3::new(uniform(&mut rng, -0.6, 0.6), uniform(&mut rng, -0.4, 0.4), 1.0);
        let right = Vec3::new(uniform(&mut rng, 0.1, 0.4), uniform(&mut rng, -0.2, 0.2), 0.0);
        let p3 = Vec3::new(1.0, uniform(&mut rng, -0.4, 0.4), uniform(&mut rng, -0.6, 0.6));
        let left = Vec3::new(0.0, uniform(&mut rng, -0.2, 0.2), uniform(&mut rng, 0.1, 0.4));
        let a = control(&surface, p0, -right, right);
        let b = control(&surface, p3, left, -left);
        let segment = surface.segment(&a, &b, STEP);
        assert!(!segment.torn, "miss {}", segment.miss);
        segment.points.iter().for_each(|p| on_mesh(&surface, p));
        let net =
            [unfold(p0), unfold(p0) + DVec2::new(right.x, right.y), unfold(p3) + unfold_side(left, 1.0), unfold(p3)];
        let flat: Vec<DVec2> = segment.points.iter().map(|p| unfold(p.position)).collect();
        worst = worst.max(apart(&flat, net));
    }
    // The laid points are on the exact curve; the curve between two of them
    // is within the chord of a step.
    assert!(worst < 1e-6 + STEP * STEP, "{worst}");
}

#[test]
fn over_the_top_of_a_cube_from_one_side_to_the_other() {
    let surface = Surface::new(&cube(3));
    let mut rng = Rng::new(11);
    for _ in 0..20 {
        let p0 = Vec3::new(1.0, uniform(&mut rng, -0.4, 0.4), uniform(&mut rng, 0.0, 0.6));
        let p3 = Vec3::new(-1.0, uniform(&mut rng, -0.4, 0.4), uniform(&mut rng, 0.0, 0.6));
        let up = Vec3::new(0.0, uniform(&mut rng, -0.2, 0.2), uniform(&mut rng, 0.3, 0.6));
        let down = Vec3::new(0.0, uniform(&mut rng, -0.2, 0.2), uniform(&mut rng, 0.3, 0.6));
        let a = control(&surface, p0, -up, up);
        let b = control(&surface, p3, down, -down);
        let segment = surface.segment(&a, &b, STEP);
        assert!(!segment.torn, "miss {}", segment.miss);
        assert!(segment.points.iter().any(|p| (p.position.z - 1.0).abs() < 1e-9), "goes over the top");
        let net = [unfold(p0), unfold(p0) + unfold_side(up, 1.0), unfold(p3) + unfold_side(down, -1.0), unfold(p3)];
        let flat: Vec<DVec2> = segment.points.iter().map(|p| unfold(p.position)).collect();
        let off = apart(&flat, net);
        assert!(off < 1e-6 + STEP * STEP, "{off}");
    }
}

#[test]
fn on_a_sphere_segments_end_on_their_points_along_their_handles() {
    let surface = Surface::new(&icosphere(5));
    let mut rng = Rng::new(3);
    let random_unit = |rng: &mut Rng| {
        Vec3::new(uniform(rng, -1.0, 1.0), uniform(rng, -1.0, 1.0), uniform(rng, -1.0, 1.0)).normalize()
    };
    let mut worst_angle: f64 = 0.0;
    for _ in 0..60 {
        let p0 = random_unit(&mut rng);
        let p3 = (p0 + uniform(&mut rng, 0.3, 1.2) * random_unit(&mut rng)).normalize();
        let a = surface.nearest(p0, None).unwrap();
        let b = surface.nearest(p3, None).unwrap();
        let tangent_at = |point: &SurfacePoint, rng: &mut Rng| {
            let normal = surface.normal(point.face);
            let v = random_unit(rng);
            (v - normal * v.dot(normal)).normalize() * uniform(rng, 0.15, 0.35)
        };
        let right = tangent_at(&a, &mut rng);
        let left = tangent_at(&b, &mut rng);
        let a = Control { point: a, left: -right, right, corner: false };
        let b = Control { point: b, left, right: -left, corner: false };
        let segment = surface.segment(&a, &b, 0.005);
        assert!(!segment.torn, "miss {}", segment.miss);
        // The walk ends within a little of its point (the vertices of the
        // mesh, whose angles do not sum to a turn, keep it from closing
        // exactly), and is put there.
        assert!(segment.miss < 1e-3, "{}", segment.miss);
        assert_eq!(*segment.points.last().unwrap(), b.point);
        assert_eq!(segment.points[0], a.point);
        segment.points.iter().for_each(|p| on_mesh(&surface, p));
        let gaps = segment.points.windows(2).map(|w| w[0].position.distance(w[1].position));
        assert!(gaps.fold(0.0, f64::max) < 0.0055);
        // Leaves along its handle, arrives along the other: the chord of the
        // first and last two thousandths, within the angle between two
        // triangles of the mesh.
        let points = &segment.points;
        let first = points.iter().find(|p| p.position.distance(points[0].position) > 0.002).unwrap();
        let last =
            points.iter().rev().find(|p| p.position.distance(points[points.len() - 1].position) > 0.002).unwrap();
        let leave = (first.position - points[0].position).normalize();
        let arrive = (last.position - points[points.len() - 1].position).normalize();
        let angle = |u: Vec3, v: Vec3| u.dot(v.normalize()).clamp(-1.0, 1.0).acos().to_degrees();
        worst_angle = worst_angle.max(angle(leave, right)).max(angle(arrive, left));
    }
    assert!(worst_angle < 3.0, "{worst_angle}");
}

#[test]
fn a_closed_curve_round_a_sphere_is_whole() {
    let surface = Surface::new(&icosphere(4));
    let count = 5;
    let curve: Vec<Control> = (0..count)
        .map(|k| {
            let angle = std::f64::consts::TAU * k as f64 / count as f64;
            let at = Vec3::new(angle.cos(), angle.sin(), 0.3 * (2.0 * angle).sin()).normalize();
            let point = surface.nearest(at, None).unwrap();
            let normal = surface.normal(point.face);
            let along = Vec3::new(-angle.sin(), angle.cos(), 0.0);
            let along = (along - normal * along.dot(normal)).normalize() * 0.4;
            Control { point, left: -along, right: along, corner: false }
        })
        .collect();
    let laid = surface.lay(&curve, true, 0.01);
    assert!(laid.torn.is_empty(), "{:?}", laid.torn);
    assert_eq!(laid.segment_starts.len(), count);
    let points = &laid.points;
    for (a, b) in points.iter().zip(points.iter().cycle().skip(1)) {
        assert!(a.position.distance(b.position) < 0.011);
    }
    for (k, start) in laid.segment_starts.iter().enumerate() {
        assert_eq!(points[*start], curve[k].point);
    }
}

#[test]
fn a_handle_ends_on_the_surface_and_a_point_is_anchored_again() {
    let surface = Surface::new(&cube(2));
    let point = surface.nearest(Vec3::new(0.7, 0.2, 1.3), None).unwrap();
    assert!(point.position.distance(Vec3::new(0.7, 0.2, 1.0)) < 1e-12);
    // Half a unit along x from 0.7 on the top: 0.3 to the edge, 0.2 down the side.
    let end = surface.exp(&point, Vec3::new(0.5, 0.0, 0.0));
    assert!(end.position.distance(Vec3::new(1.0, 0.2, 0.8)) < 1e-12, "{:?}", end.position);
    let hit = surface.ray(Vec3::new(0.3, -0.1, 5.0), Vec3::new(0.0, 0.0, -1.0)).unwrap();
    assert!(hit.position.distance(Vec3::new(0.3, -0.1, 1.0)) < 1e-12);
    let moved = SurfacePoint { face: u32::MAX, ..point };
    assert!(surface.reanchor(&moved).unwrap().position.distance(point.position) < 1e-12);
    assert_eq!(surface.reanchor(&point).unwrap().face, point.face);
}

#[test]
fn the_way_to_a_handle_end_is_the_tangent_that_reaches_it() {
    let surface = Surface::new(&cube(2));
    let point = surface.nearest(Vec3::new(0.7, 0.2, 1.0), None).unwrap();
    let target = surface.nearest(Vec3::new(1.0, 0.4, 0.7), None).unwrap();
    let tangent = surface.log(&point, &target);
    // On the unfolded faces: 0.3 to the edge and 0.3 down, 0.2 across.
    assert!(tangent.distance(Vec3::new(0.6, 0.2, 0.0)) < 1e-9, "{tangent:?}");
    assert!(surface.exp(&point, tangent).position.distance(target.position) < 1e-9);
    let sphere = Surface::new(&icosphere(4));
    let point = sphere.nearest(Vec3::new(1.0, 0.1, 0.2), None).unwrap();
    let target = sphere.nearest(Vec3::new(0.7, 0.6, -0.1), None).unwrap();
    let tangent = sphere.log(&point, &target);
    assert!(sphere.exp(&point, tangent).position.distance(target.position) < 1e-6);
}
