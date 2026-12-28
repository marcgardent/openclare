//! The envelope the forms stay in: around each point of the source, how
//! thick its grain is.
//!
//! The faces of the source whose centres lie within half the detail of the
//! point are split by their normals into one, two or three sides, as at a
//! face, an edge or a corner; each side is fitted by a quadric, a height of
//! second order over the plane of its mean normal; the thickness is the
//! farthest a corner of those faces lies off the fit of its side, no more
//! than half the detail. A form larger than the detail, flat or curved,
//! a hard edge, a corner, fits its quadrics: its thickness is nought, and
//! the forms keep to it. A grain does not: its thickness is its own.
//!
//! Two or three sides count only when their mean normals turn apart as far
//! as a hard edge does: the facets of a grain never split a face into sides.

use crate::threads::pooled;
use rayon::prelude::*;

use crate::linalg::solve_dense;
use crate::math::{Vec3, tangent_frame};
use crate::spatial::Bvh;
use crate::stop::Stop;

/// The least angle, in degrees, between two sides: that of a hard edge.
const SIDE_ANGLE: f64 = 30.0;
/// The most faces a disc is read from: more are taken evenly among those
/// found.
const MOST_FACES: usize = 256;
/// The fewest corners a quadric is fitted to; fewer are fitted by a plane.
const QUADRIC_CORNERS: usize = 12;
/// How many rounds the sides are sought in.
const SIDE_ROUNDS: usize = 8;

/// How thick the grain of `source` is at each of `points`, within half of
/// `detail` (see the module); 0 for the points left once `stop` is set.
pub fn thickness(source: &Bvh, points: &[Vec3], detail: f64, stop: &Stop) -> Vec<f64> {
    let radius = 0.5 * detail;
    pooled(|| {
        points
            .par_iter()
            .map_init(Vec::new, |found, &p| {
                if stop.is_set() {
                    return 0.0;
                }
                found.clear();
                source.centred_within(p, radius, |t| found.push(t));
                if found.len() < 2 {
                    return 0.0;
                }
                let step = found.len().div_ceil(MOST_FACES);
                let faces: Vec<([Vec3; 3], Vec3)> = found
                    .iter()
                    .step_by(step)
                    .map(|&t| (source.corners(t), source.area_vector(t).normalize_or_zero()))
                    .filter(|(_, n)| *n != Vec3::ZERO)
                    .collect();
                thickness_of(&faces, radius).min(radius)
            })
            .collect()
    })
}

/// The thickness of the faces of one disc of `radius`: the least, over one,
/// two or three sides, of how thick the thickest side is about its fit.
fn thickness_of(faces: &[([Vec3; 3], Vec3)], radius: f64) -> f64 {
    if faces.is_empty() {
        return 0.0;
    }
    let all: Vec<usize> = (0..faces.len()).collect();
    let mut best = off_fit(faces, &all, radius);
    let apart = SIDE_ANGLE.to_radians().cos();
    for count in 2..=3 {
        if best == 0.0 {
            break;
        }
        let Some(sides) = sides(faces, count) else { continue };
        let means: Vec<Vec3> = sides
            .iter()
            .map(|side| side.iter().fold(Vec3::ZERO, |sum, &f| sum + faces[f].1).normalize_or_zero())
            .collect();
        let distinct = (0..count).all(|i| (i + 1..count).all(|j| means[i].dot(means[j]) <= apart));
        if !distinct {
            continue;
        }
        let gap = sides.iter().map(|side| off_fit(faces, side, radius)).fold(0.0, f64::max);
        best = best.min(gap);
    }
    best
}

/// The faces split into `count` sides by their normals (k-means seeded far
/// apart); `None` if a side gets no face. A side of one face, the tip of
/// a corner the disc only touches, is fitted by its plane.
fn sides(faces: &[([Vec3; 3], Vec3)], count: usize) -> Option<Vec<Vec<usize>>> {
    let mut seeds = vec![faces[0].1];
    while seeds.len() < count {
        let farthest = faces
            .iter()
            .map(|(_, n)| (n, seeds.iter().map(|s| 1.0 - n.dot(*s)).fold(f64::INFINITY, f64::min)))
            .max_by(|a, b| a.1.total_cmp(&b.1))?;
        seeds.push(*farthest.0);
    }
    let mut sides = vec![Vec::new(); count];
    for _ in 0..SIDE_ROUNDS {
        sides.iter_mut().for_each(Vec::clear);
        for (f, (_, n)) in faces.iter().enumerate() {
            let nearest = (0..count).max_by(|&a, &b| n.dot(seeds[a]).total_cmp(&n.dot(seeds[b]))).unwrap_or(0);
            sides[nearest].push(f);
        }
        for (seed, side) in seeds.iter_mut().zip(&sides) {
            let mean = side.iter().fold(Vec3::ZERO, |sum, &f| sum + faces[f].1).normalize_or_zero();
            if mean != Vec3::ZERO {
                *seed = mean;
            }
        }
    }
    sides.iter().all(|side| !side.is_empty()).then_some(sides)
}

/// How thick the faces `side` are about the quadric fitted to them: how far
/// their highest corner lies above it and their lowest below, together. The
/// quadric is a height over the plane of their mean normal, second order in
/// the two ways along it, the lengths along it measured in `radius`. The fit
/// lies between the two, and may be as far as both from the surface of the
/// faces where it runs along one of them.
fn off_fit(faces: &[([Vec3; 3], Vec3)], side: &[usize], radius: f64) -> f64 {
    let normal = side.iter().fold(Vec3::ZERO, |sum, &f| sum + faces[f].1).normalize_or_zero();
    if normal == Vec3::ZERO {
        return 0.0;
    }
    let corners: Vec<Vec3> = side.iter().flat_map(|&f| faces[f].0).collect();
    let centre = corners.iter().fold(Vec3::ZERO, |sum, &p| sum + p) / corners.len() as f64;
    let (s, t) = tangent_frame(normal);
    let local: Vec<(f64, f64, f64)> = corners
        .iter()
        .map(|&p| {
            let d = p - centre;
            (d.dot(s) / radius, d.dot(t) / radius, d.dot(normal))
        })
        .collect();
    let terms = if corners.len() >= QUADRIC_CORNERS { 6 } else { 3 };
    let basis = |x: f64, y: f64| -> [f64; 6] {
        if terms == 6 { [1.0, x, y, x * x, x * y, y * y] } else { [1.0, x, y, 0.0, 0.0, 0.0] }
    };
    let mut matrix = vec![0.0; terms * terms];
    let mut rhs = vec![0.0; terms];
    for &(x, y, z) in &local {
        let b = basis(x, y);
        for i in 0..terms {
            rhs[i] += b[i] * z;
            for j in 0..terms {
                matrix[i * terms + j] += b[i] * b[j];
            }
        }
    }
    // A little ridge: corners on a line leave the system short of a rank.
    let ridge = 1e-9 * (0..terms).map(|i| matrix[i * terms + i]).sum::<f64>().max(1e-300);
    for i in 0..terms {
        matrix[i * terms + i] += ridge;
    }
    let Ok(fit) = solve_dense(terms, &matrix, &rhs) else { return 0.0 };
    let (mut above, mut below) = (0.0f64, 0.0f64);
    for &(x, y, z) in &local {
        let b = basis(x, y);
        let off = z - (0..terms).map(|i| fit[i] * b[i]).sum::<f64>();
        above = above.max(off);
        below = below.max(-off);
    }
    above + below
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::Rng;
    use crate::mesh::primitives;

    fn measured(mesh: &crate::mesh::TriMesh, detail: f64) -> Vec<f64> {
        thickness(&Bvh::build(mesh), &mesh.positions, detail, &Stop::default())
    }

    #[test]
    fn a_clean_cube_and_a_clean_sphere_have_none() {
        for mesh in [primitives::cube(24), primitives::icosphere(5)] {
            let most = measured(&mesh, 0.2).into_iter().fold(0.0, f64::max);
            assert!(most < 1e-3 * 0.1, "{most}");
        }
    }

    #[test]
    fn a_grain_has_its_own() {
        let mut sphere = primitives::icosphere(5);
        let mut random = Rng::new(7);
        for p in &mut sphere.positions {
            *p *= 1.0 + 0.04 * (random.next_f64() - 0.5);
        }
        let mut found = measured(&sphere, 0.2);
        found.sort_by(f64::total_cmp);
        let middle = found[found.len() / 2];
        // Points within ±0.02 of the sphere: some 0.04 between the highest
        // and the lowest.
        assert!((0.025..0.05).contains(&middle), "{middle}");
    }
}
