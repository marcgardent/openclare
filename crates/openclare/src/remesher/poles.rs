use std::collections::HashMap;

use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::Pole;
use crate::preprocess::WorkMesh;
use crate::spatial::Bvh;

use super::ImposedPole;
use super::sizes::barycentric_of;

/// The vertex of `work` each pole is at: the nearest, if it is within
/// `reach` of it (else the pole is on another piece of the input), not on
/// a border, and not taken by an earlier one.
pub(super) fn imposed_on(work: &WorkMesh, poles: &[ImposedPole], reach: f64) -> Vec<(u32, i8)> {
    let mut sides: HashMap<(u32, u32), usize> = HashMap::new();
    for tri in &work.mesh.triangles {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            *sides.entry((a.min(b), a.max(b))).or_default() += 1;
        }
    }
    let mut on_border = vec![false; work.mesh.positions.len()];
    for (&(a, b), _) in sides.iter().filter(|&(_, &count)| count == 1) {
        (on_border[a as usize], on_border[b as usize]) = (true, true);
    }
    let mut imposed: Vec<(u32, i8)> = Vec::new();
    for pole in poles {
        let positions = &work.mesh.positions;
        let nearest = (0..positions.len()).min_by(|&a, &b| {
            positions[a].distance_squared(pole.position).total_cmp(&positions[b].distance_squared(pole.position))
        });
        let Some(v) = nearest else { continue };
        if positions[v].distance(pole.position) > reach || on_border[v] || imposed.iter().any(|&(u, _)| u == v as u32) {
            continue;
        }
        imposed.push((v as u32, pole.index()));
    }
    imposed
}

/// The irregular vertices of `mesh` away from its borders, each found on
/// `input`, and matched to the pole placed by the user of its valence
/// within `reach` of it, the nearest.
pub(super) fn poles_of(mesh: &PolyMesh, input: &TriMesh, placed: &[ImposedPole], reach: f64) -> Vec<Pole> {
    let mut valence = vec![0u8; mesh.positions.len()];
    let mut sides: HashMap<(u32, u32), usize> = HashMap::new();
    for face in &mesh.faces {
        for k in 0..face.len() {
            let (a, b) = (face[k], face[(k + 1) % face.len()]);
            *sides.entry((a.min(b), a.max(b))).or_default() += 1;
        }
    }
    let mut on_border = vec![false; mesh.positions.len()];
    for (&(a, b), &count) in &sides {
        valence[a as usize] += 1;
        valence[b as usize] += 1;
        if count == 1 {
            (on_border[a as usize], on_border[b as usize]) = (true, true);
        }
    }
    let surface = Bvh::build(input);
    (0..mesh.positions.len())
        .filter(|&v| valence[v] != 4 && valence[v] > 0 && !on_border[v])
        .filter_map(|v| {
            let position = mesh.positions[v];
            let hit = surface.closest_point(position)?;
            let imposed = placed
                .iter()
                .enumerate()
                .filter(|(_, pole)| pole.valence == valence[v] && pole.position.distance(position) <= reach)
                .min_by(|a, b| a.1.position.distance(position).total_cmp(&b.1.position.distance(position)))
                .map(|(k, _)| k as u32);
            Some(Pole {
                triangle: hit.triangle,
                barycentric: barycentric_of(input.corners(hit.triangle as usize), hit.point),
                position: hit.point,
                valence: valence[v],
                imposed,
            })
        })
        .collect()
}

/// A piece with less than this share of the area of the model is left out.
pub(super) const NEGLIGIBLE_AREA: f64 = 1e-12;

/// The edges of `mesh` between two triangles of different `groups`, each by
/// where its two ends are.
pub(super) fn group_borders(mesh: &TriMesh, groups: &[u32]) -> Vec<[Vec3; 2]> {
    let mut sides: HashMap<(u32, u32), (u32, u32)> = HashMap::new();
    for (tri, &group) in mesh.triangles.iter().zip(groups) {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            let seen = sides.entry((a.min(b), a.max(b))).or_insert((0, group));
            // Two faces of different groups: a border. A third face, or two
            // of the same group, and it is none.
            seen.0 += if seen.0 == 0 || (seen.0 == 1 && seen.1 != group) { 1 } else { 2 };
            if seen.0 == 1 {
                seen.1 = group;
            }
        }
    }
    let mut borders: Vec<(u32, u32)> =
        sides.into_iter().filter(|&(_, (count, _))| count == 2).map(|(edge, _)| edge).collect();
    borders.sort_unstable();
    borders.into_iter().map(|(a, b)| [mesh.positions[a as usize], mesh.positions[b as usize]]).collect()
}
