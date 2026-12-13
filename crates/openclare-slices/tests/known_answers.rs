//! Shapes whose answer is known: the vote must follow the tube.

use openclare::math::Vec3;
use openclare::mesh::{TriMesh, primitives};
use openclare_slices::{VoteSettings, vote};

/// Share of the triangles (among those that voted) whose direction is within
/// `degrees` of `expected` at their centre.
fn share_along(mesh: &TriMesh, settings: &VoteSettings, degrees: f64, expected: impl Fn(Vec3) -> Vec3) -> f64 {
    let found = vote(mesh, settings);
    let close = degrees.to_radians().cos();
    let (mut voted, mut along) = (0, 0);
    for (f, w) in found.winner.iter().enumerate() {
        let Some(w) = w else { continue };
        voted += 1;
        let [a, b, c] = mesh.corners(f);
        if found.directions[*w as usize].dot(expected((a + b + c) / 3.0)).abs() >= close {
            along += 1;
        }
    }
    assert!(voted * 10 >= mesh.triangles.len() * 9, "only {voted} of {} triangles voted", mesh.triangles.len());
    along as f64 / voted as f64
}

/// A bent tube: the planes across the tube win, so the direction is the
/// tangent of the circle at the core of the torus.
#[test]
fn torus_votes_along_its_core() {
    let mesh = primitives::torus(4.0, 1.0, 192, 48);
    let share = share_along(&mesh, &VoteSettings::default(), 20.0, |p| Vec3::new(-p.y, p.x, 0.0).normalize());
    println!("torus: {:.1} % of the triangles within 20° of the core", 100.0 * share);
    assert!(share > 0.9, "{:.1} % along the core", 100.0 * share);
}

/// A straight tube, four times as long as it is wide: along its axis, away
/// from the flat caps (where every direction across the cap ties).
#[test]
fn long_cylinder_votes_along_its_axis() {
    let mut mesh = primitives::cylinder(16);
    for p in &mut mesh.positions {
        p.z *= 4.0;
    }
    let found = vote(&mesh, &VoteSettings::default());
    let close = 20f64.to_radians().cos();
    let (mut side, mut along) = (0, 0);
    for (f, w) in found.winner.iter().enumerate() {
        let [a, b, c] = mesh.corners(f);
        let centre = (a + b + c) / 3.0;
        if centre.z.abs() > 3.0 {
            continue;
        }
        side += 1;
        if w.is_some_and(|w| found.directions[w as usize].z.abs() >= close) {
            along += 1;
        }
    }
    println!("cylinder: {along} of {side} side triangles within 20° of the axis");
    assert!(along * 10 >= side * 9, "{along} of {side} side triangles along the axis");
}
