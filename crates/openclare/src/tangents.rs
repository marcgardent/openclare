//! Tangents of a surface with texture coordinates, by MikkTSpace (Morten S.
//! Mikkelsen, *Simulation of Wrinkled Surfaces Revisited*, 2008): the frame
//! a tangent-space normal map is written in, and read back in by Blender,
//! Unreal and Unity. A map only shows what it should where both are the
//! same.
//!
//! Each triangle has the direction in which u grows on it. The corners at
//! one place of the surface and of the texture, with one normal, that
//! triangles joined by their edges bring together, share a tangent: the mean
//! of the directions of these triangles laid in the plane of the normal,
//! each weighed by its angle there. Triangles laid mirrored in the texture
//! never share one with the others.
//!
//! Written from the paper and the reference implementation (© 2011 Morten S.
//! Mikkelsen, Apache-2.0 as Blender's `intern/mikktspace` has it), for
//! triangles only: that is what renderers draw, and a quad split another way
//! has slightly other tangents. The angle beyond which the reference can part
//! two triangles is not here either, nobody setting it.

use std::collections::HashMap;

use crate::math::{INVALID, Vec3};

/// The direction in which u grows at a corner, square to the normal there
/// and of length 1, and which way v goes: along `sign * normal × along`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Tangent {
    pub along: Vec3,
    /// 1, or -1 where the texture is laid mirrored.
    pub sign: f64,
}

/// What the reference gives where nothing says which way u grows.
const NOWHERE: Tangent = Tangent { along: Vec3::X, sign: -1.0 };

/// The tangents of the three corners of each triangle, from the normal and
/// the texture coordinates of each corner.
pub fn tangents(
    positions: &[Vec3],
    triangles: &[[u32; 3]],
    normals: &[[Vec3; 3]],
    uvs: &[[[f64; 2]; 3]],
) -> Vec<[Tangent; 3]> {
    let corners: Vec<Corners> = triangles
        .iter()
        .zip(normals.iter().zip(uvs))
        .map(|(tri, (normals, uvs))| Corners { places: tri.map(|v| positions[v as usize]), normals, uvs })
        .collect();
    let places = welded(&corners);
    let mut faces: Vec<Face> = corners.iter().map(Face::of).collect();
    let neighbours = neighbours(&places, &faces);
    let (group_of, groups) = groups(&places, &neighbours, &mut faces);

    let mut sums = vec![Vec3::ZERO; groups.len()];
    for ((corners, face), of) in corners.iter().zip(&faces).zip(&group_of) {
        let Some(along) = face.along else { continue };
        for k in (0..3).filter(|&k| of[k] != INVALID) {
            sums[of[k] as usize] += corners.share(k, along);
        }
    }
    let shared: Vec<Tangent> =
        sums.iter().zip(&groups).map(|(sum, &sign)| Tangent { along: sum.normalize_or(Vec3::X), sign }).collect();
    let mut found: Vec<[Tangent; 3]> =
        group_of.iter().map(|of| of.map(|g| if g == INVALID { NOWHERE } else { shared[g as usize] })).collect();
    fill_flattened(&places, &faces, &mut found);
    found
}

/// A triangle as its three corners have it.
struct Corners<'a> {
    places: [Vec3; 3],
    normals: &'a [Vec3; 3],
    uvs: &'a [[f64; 2]; 3],
}

impl Corners<'_> {
    /// What the triangle, on which u grows `along`, brings to the tangent of
    /// its corner `k`.
    fn share(&self, k: usize, along: Vec3) -> Vec3 {
        let normal = self.normals[k];
        let laid = |v: Vec3| (v - normal * normal.dot(v)).normalize_or_zero();
        let [to_next, to_last] = [1, 2].map(|step| laid(self.places[(k + step) % 3] - self.places[k]));
        laid(along) * to_next.dot(to_last).clamp(-1.0, 1.0).acos()
    }
}

struct Face {
    /// The direction in which u grows; `None` where the texture says
    /// nothing: the triangle then takes the tangents of those round it.
    along: Option<Vec3>,
    /// 1, or -1 for a triangle laid mirrored.
    sign: f64,
    /// Two of its corners are at the same place: it joins no triangles.
    flattened: bool,
}

impl Face {
    fn of(corners: &Corners) -> Self {
        let ([p, q, r], [a, b, c]) = (corners.places, *corners.uvs);
        let (d1, d2) = (q - p, r - p);
        let (s1, t1, s2, t2) = (b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]);
        let area = s1 * t2 - t1 * s2;
        let (along_u, along_v) = (d1 * t2 - d2 * t1, d2 * s1 - d1 * s2);
        let sign = if area > 0.0 { 1.0 } else { -1.0 };
        // As small as the reference, in single precision, takes for nothing.
        let nothing = f32::MIN_POSITIVE as f64;
        let laid = area.abs() > nothing && along_u.length_squared() > nothing && along_v.length_squared() > nothing;
        Self { along: laid.then(|| along_u.normalize() * sign), sign, flattened: p == q || q == r || r == p }
    }
}

/// A number for each corner, the same for those with one place, one normal
/// and one place in the texture.
fn welded(corners: &[Corners]) -> Vec<[u32; 3]> {
    let mut numbers: HashMap<[u64; 8], u32> = HashMap::with_capacity(corners.len());
    corners
        .iter()
        .map(|corners| {
            [0, 1, 2].map(|k| {
                let ([x, y, z], [i, j, l]) = (corners.places[k].to_array(), corners.normals[k].to_array());
                let [u, v] = corners.uvs[k];
                // Zero added, for the two zeros to be the same.
                let key = [x, y, z, i, j, l, u, v].map(|number| (number + 0.0).to_bits());
                let next = numbers.len() as u32;
                *numbers.entry(key).or_insert(next)
            })
        })
        .collect()
}

/// For each triangle, the one across each edge, from its corner `k` to the
/// next: that which has the same edge the other way round.
fn neighbours(places: &[[u32; 3]], faces: &[Face]) -> Vec<[u32; 3]> {
    let mut found = vec![[INVALID; 3]; places.len()];
    let mut open: HashMap<[u32; 2], Vec<(u32, u8)>> = HashMap::with_capacity(places.len() * 2);
    for (f, tri) in places.iter().enumerate().filter(|&(f, _)| !faces[f].flattened) {
        for k in 0..3 {
            let (from, to) = (tri[k], tri[(k + 1) % 3]);
            // The first to have come, where more than two meet.
            if let Some(waiting) = open.get_mut(&[to, from])
                && !waiting.is_empty()
            {
                let (other, edge) = waiting.remove(0);
                found[f][k] = other;
                found[other as usize][edge as usize] = f as u32;
            } else {
                open.entry([from, to]).or_default().push((f as u32, k as u8));
            }
        }
    }
    found
}

/// The group of each corner of each triangle, `INVALID` for none, and the
/// sign of each group.
fn groups(places: &[[u32; 3]], neighbours: &[[u32; 3]], faces: &mut [Face]) -> (Vec<[u32; 3]>, Vec<f64>) {
    let mut group_of = vec![[INVALID; 3]; places.len()];
    let mut signs = Vec::new();
    let mut waiting = Vec::new();
    for f in 0..places.len() {
        if faces[f].along.is_none() || faces[f].flattened {
            continue;
        }
        for k in 0..3 {
            if group_of[f][k] != INVALID {
                continue;
            }
            let (group, sign, place) = (signs.len() as u32, faces[f].sign, places[f][k]);
            signs.push(sign);
            waiting.push(f as u32);
            // From triangle to triangle round the place.
            while let Some(t) = waiting.pop() {
                let t = t as usize;
                let Some(at) = places[t].iter().position(|&p| p == place) else { continue };
                if group_of[t][at] != INVALID {
                    continue;
                }
                // One the texture says nothing of goes with the first.
                if faces[t].along.is_none() && group_of[t] == [INVALID; 3] {
                    faces[t].sign = sign;
                }
                if faces[t].sign != sign {
                    continue;
                }
                group_of[t][at] = group;
                waiting.extend([(at + 2) % 3, at].map(|edge| neighbours[t][edge]).iter().filter(|&&n| n != INVALID));
            }
        }
    }
    (group_of, signs)
}

/// A triangle with two corners at the same place takes the tangents of the
/// others at its corners.
fn fill_flattened(places: &[[u32; 3]], faces: &[Face], found: &mut [[Tangent; 3]]) {
    if faces.iter().all(|face| !face.flattened) {
        return;
    }
    let mut known: HashMap<u32, Tangent> = HashMap::new();
    for f in (0..faces.len()).filter(|&f| !faces[f].flattened) {
        for k in 0..3 {
            known.entry(places[f][k]).or_insert(found[f][k]);
        }
    }
    for f in (0..faces.len()).filter(|&f| faces[f].flattened) {
        found[f] = places[f].map(|place| known.get(&place).copied().unwrap_or(NOWHERE));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The tangents of triangles in the plane z = 0, normals up, the texture
    /// laid by `uv`.
    fn in_the_plane(places: &[[f64; 2]], triangles: &[[u32; 3]], uvs: &[[[f64; 2]; 3]]) -> Vec<[Tangent; 3]> {
        let positions: Vec<Vec3> = places.iter().map(|&[x, y]| Vec3::new(x, y, 0.0)).collect();
        tangents(&positions, triangles, &vec![[Vec3::Z; 3]; triangles.len()], uvs)
    }

    fn near(found: Tangent, along: Vec3, sign: f64) {
        assert!((found.along - along).length() < 1e-12 && found.sign == sign, "{found:?} for {along}, {sign}");
    }

    const SQUARE: [[f64; 2]; 4] = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]];
    const HALVES: [[u32; 3]; 2] = [[0, 1, 2], [0, 2, 3]];

    /// The texture of each corner of `triangles`, by `uv` of its place.
    fn laid(places: &[[f64; 2]], triangles: &[[u32; 3]], uv: impl Fn([f64; 2]) -> [f64; 2]) -> Vec<[[f64; 2]; 3]> {
        triangles.iter().map(|tri| tri.map(|v| uv(places[v as usize]))).collect()
    }

    #[test]
    fn the_tangent_is_the_way_u_grows_and_its_sign_says_whether_the_texture_is_mirrored() {
        type Laid = fn([f64; 2]) -> [f64; 2];
        let lays: [(Laid, Vec3, f64); 5] = [
            (|[x, y]| [x, y], Vec3::X, 1.0),
            (|[x, y]| [-x, y], -Vec3::X, -1.0),
            (|[x, y]| [x, -y], Vec3::X, -1.0),
            (|[x, y]| [y, -x], Vec3::Y, 1.0),
            // However far it is stretched.
            (|[x, y]| [0.01 * x, 5.0 * y], Vec3::X, 1.0),
        ];
        for (uv, along, sign) in lays {
            for found in in_the_plane(&SQUARE, &HALVES, &laid(&SQUARE, &HALVES, uv)).into_iter().flatten() {
                near(found, along, sign);
            }
        }
    }

    /// Two triangles that share the edge from 0 to 2, on the axis y: with a
    /// right angle at the corner 0 on the right, half of one on the left.
    const PLACES: [[f64; 2]; 4] = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [-1.0, 1.0]];
    /// The texture on them: u grows along x on the first, along x and y both
    /// on the second.
    const BENT: [[[f64; 2]; 3]; 2] = [[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], [[0.0, 0.0], [0.0, 1.0], [-1.0, 2.0]]];

    fn slanting() -> Vec3 {
        Vec3::new(1.0, 1.0, 0.0).normalize()
    }

    #[test]
    fn at_a_corner_they_share_it_is_the_mean_of_the_triangles_weighed_by_their_angles() {
        let [first, second] = in_the_plane(&PLACES, &HALVES, &BENT)[..] else { unreachable!() };
        let mean = |of_first: f64, of_second: f64| (Vec3::X * of_first + slanting() * of_second).normalize();
        let at_0 = mean(90.0, 45.0);
        near(first[0], at_0, 1.0);
        near(second[0], at_0, 1.0);
        let at_2 = mean(45.0, 90.0);
        near(first[2], at_2, 1.0);
        near(second[1], at_2, 1.0);
        // Alone at the other two.
        near(first[1], Vec3::X, 1.0);
        near(second[2], slanting(), 1.0);
    }

    #[test]
    fn nothing_is_shared_across_a_seam_a_hard_edge_or_a_mirror() {
        let apart = |found: Vec<[Tangent; 3]>, second: Vec3, sign: f64| {
            for k in 0..3 {
                near(found[0][k], Vec3::X, 1.0);
                near(found[1][k], second, sign);
            }
        };
        // A seam: the second elsewhere in the texture.
        let moved = BENT[1].map(|[u, v]| [u + 5.0, v]);
        apart(in_the_plane(&PLACES, &HALVES, &[BENT[0], moved]), slanting(), 1.0);
        // A mirror: the texture folded over the shared edge.
        let folded = [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]];
        apart(in_the_plane(&PLACES, &HALVES, &[BENT[0], folded]), -Vec3::X, -1.0);
        // A hard edge: other normals on the second, square to y - x still.
        let positions: Vec<Vec3> = PLACES.iter().map(|&[x, y]| Vec3::new(x, y, 0.0)).collect();
        let leaning = Vec3::new(1.0, -1.0, 1.0).normalize();
        apart(tangents(&positions, &HALVES, &[[Vec3::Z; 3], [leaning; 3]], &BENT), slanting(), 1.0);
    }

    #[test]
    fn the_tangent_is_laid_square_to_the_normal() {
        let positions: Vec<Vec3> = SQUARE.iter().map(|&[x, y]| Vec3::new(x, y, 0.0)).collect();
        let leaning = Vec3::new(0.6, 0.0, 0.8);
        let found = tangents(&positions, &HALVES, &[[leaning; 3]; 2], &laid(&SQUARE, &HALVES, |p| p));
        for corner in found.into_iter().flatten() {
            near(corner, Vec3::new(0.8, 0.0, -0.6), 1.0);
        }
    }

    #[test]
    fn a_triangle_with_no_area_in_the_texture_takes_the_tangents_round_it_and_adds_nothing() {
        // The second along the shared edge only.
        let found = in_the_plane(&PLACES, &HALVES, &[BENT[0], [[0.0, 0.0], [0.0, 1.0], [0.0, 2.0]]]);
        for corner in [found[0][0], found[0][1], found[0][2], found[1][0], found[1][1]] {
            near(corner, Vec3::X, 1.0);
        }
        assert_eq!(found[1][2], NOWHERE);
    }

    #[test]
    fn a_triangle_with_two_corners_at_one_place_takes_those_of_the_others() {
        let mut places = PLACES.to_vec();
        places.push(PLACES[2]);
        let triangles = [HALVES[0], [0, 2, 4]];
        let uvs = [BENT[0], [[0.0, 0.0], [0.0, 1.0], [0.0, 1.0]]];
        for corner in in_the_plane(&places, &triangles, &uvs).into_iter().flatten() {
            near(corner, Vec3::X, 1.0);
        }
        // With none beside it, the tangent of the reference.
        let alone = in_the_plane(&places, &triangles[1..], &uvs[1..]);
        assert_eq!(alone, [[NOWHERE; 3]]);
        assert!(in_the_plane(&places, &[], &[]).is_empty());
    }
}
