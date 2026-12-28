//! The height whose levels are the rings of the cage.
//!
//! Where the vote is settled on one direction, the planes across it cut the
//! shape in rings: the level sets of the height along that direction. The
//! direction changes from one region to the next (the forearm hangs, the
//! shoulder runs side to side), and the rings of two regions must meet. One
//! function on the whole surface does both: its gradient is asked to follow
//! the voted direction, in the least-squares sense, so that within a region
//! its levels are the planar cuts of that region, and between two regions
//! they bend from one family to the other.
//!
//! A direction has no sign; a gradient has. The sign is read from the way
//! heat flows from a root, diffusing over the surface (the first step of
//! the heat method of Crane, Weischedel and Wardetzky, 2013): from the top
//! of the head, the direction points down the trunk and out along each limb.
//! Where the vote is not settled, or crosses that flow at a right angle
//! (which makes its sign a toss-up), the flow itself leads.

use openclare::threads::pooled;
use std::cmp::Ordering;
use std::collections::BinaryHeap;

use rayon::prelude::*;

use openclare::linalg::SymmetricBuilder;
use openclare::math::Vec3;
use openclare::mesh::TriMesh;

use crate::contours::Edges;
use crate::vote::Vote;

/// Tuning of the height.
#[derive(Clone, Debug)]
pub struct FieldSettings {
    /// Margin of the vote (best over best rival, 1 = a tie) from which the
    /// voted direction leads alone.
    pub settled: f32,
    /// Rounds of averaging with the neighbours, of the directions asked of
    /// the gradient, before the solve.
    pub smoothing: usize,
    /// Planes in the stack that refines each voted direction into the axis
    /// of its contours (see [`crate::contours::axes`]), and how far, in
    /// degrees, the axis may be from the direction voted; 0 planes to keep
    /// the votes as they are.
    pub refining_planes: usize,
    pub refining_reach: f64,
}

impl Default for FieldSettings {
    fn default() -> Self {
        Self { settled: 1.2, smoothing: 4, refining_planes: 200, refining_reach: 25.0 }
    }
}

/// A value on each vertex, and the root each piece of the mesh grows from.
pub struct Height {
    pub value: Vec<f64>,
    pub roots: Vec<u32>,
}

/// The height of every vertex of `mesh`: see the module.
pub fn height(mesh: &TriMesh, edges: &Edges, found: &Vote, settings: &FieldSettings) -> Height {
    let vertices = mesh.positions.len();
    let (_, roots) = roots(mesh, found);
    let voted = refined(mesh, edges, found, settings);
    let stiffness = stiffness(mesh);
    let flow = flow(mesh, edges, &stiffness, &roots);

    // What the gradient is asked to be, on each triangle.
    let mut wanted: Vec<Vec3> = (0..mesh.triangles.len())
        .map(|f| {
            let [a, b, c] = mesh.corners(f);
            let normal = (b - a).cross(c - a).normalize_or_zero();
            let along_walk = flow[f];
            let Some(d) = voted[f] else { return along_walk };
            let d = (d - normal * d.dot(normal)).normalize_or_zero();
            let agree = d.dot(along_walk);
            let settled = ((found.margin[f] - 1.0) / (settings.settled - 1.0)).clamp(0.0, 1.0) as f64;
            // A direction crossing the walk at a right angle has a sign
            // left to chance.
            let sure = ((agree.abs() - 0.2) / 0.3).clamp(0.0, 1.0);
            let weight = settled * sure;
            (d * agree.signum() * weight + along_walk * (1.0 - weight)).normalize_or_zero()
        })
        .collect();
    for _ in 0..settings.smoothing {
        wanted = (0..mesh.triangles.len())
            .map(|f| {
                let around: Vec3 = edges.neighbors[f].iter().map(|&g| wanted[g as usize]).sum();
                (wanted[f] + around).normalize_or_zero()
            })
            .collect();
    }

    // Least squares: the gradient as close as it can be to what is wanted,
    // weighted by area; each piece held at 0 at its root.
    let mut system = SymmetricBuilder::new(vertices);
    let mut rhs = vec![0.0; vertices];
    for &(i, j, value) in &stiffness.entries {
        system.add(i as usize, j as usize, value);
    }
    for (f, tri) in mesh.triangles.iter().enumerate() {
        let Some((gradients, area)) = stiffness.hats[f] else { continue };
        for i in 0..3 {
            rhs[tri[i] as usize] += area * gradients[i].dot(wanted[f]);
        }
    }
    let total_area = mesh.surface_area().max(f64::MIN_POSITIVE);
    for &root in &roots {
        system.add(root as usize, root as usize, total_area);
    }
    for (v, &on) in stiffness.used.iter().enumerate() {
        if !on {
            system.add(v, v, 1.0);
        }
    }
    let value = match system.factorize() {
        Ok(factor) => factor.solve(&rhs),
        // Should the solve fail, the distance walked from the roots is a
        // height of its own.
        Err(_) => walked(mesh, edges, &roots),
    };
    Height { value, roots }
}

/// The direction each triangle voted for, made the axis of the contour
/// through it where the contour goes round a tube: the 64 directions of
/// the vote are up to 14° from any other (7° at the median), the axis is
/// read off the surface.
fn refined(mesh: &TriMesh, edges: &Edges, found: &Vote, settings: &FieldSettings) -> Vec<Option<Vec3>> {
    let mut out: Vec<Option<Vec3>> = found.winner.iter().map(|w| w.map(|w| found.directions[w as usize])).collect();
    if settings.refining_planes == 0 {
        return out;
    }
    let mut won: Vec<u32> = found.winner.iter().flatten().copied().collect();
    won.sort_unstable();
    won.dedup();
    let reach = settings.refining_reach.to_radians();
    let found_axes: Vec<Vec<(u32, Vec3)>> = pooled(|| {
        won.par_iter()
            .map(|&w| {
                let wanted = |f: usize| found.winner[f] == Some(w);
                crate::contours::axes(
                    mesh,
                    edges,
                    found.directions[w as usize],
                    settings.refining_planes,
                    reach,
                    &wanted,
                )
            })
            .collect()
    });
    for list in found_axes {
        for (f, axis) in list {
            out[f as usize] = Some(axis);
        }
    }
    out
}

/// The stiffness matrix of the mesh (the integral of the products of the
/// gradients of its hat functions, the cotangent Laplacian), with the
/// gradients and area of each triangle and the vertices on a triangle.
struct Stiffness {
    entries: Vec<(u32, u32, f64)>,
    hats: Vec<Option<([Vec3; 3], f64)>>,
    mass: Vec<f64>,
    used: Vec<bool>,
}

fn stiffness(mesh: &TriMesh) -> Stiffness {
    let vertices = mesh.positions.len();
    let mut entries = Vec::with_capacity(9 * mesh.triangles.len());
    let mut hats = Vec::with_capacity(mesh.triangles.len());
    let mut mass = vec![0.0; vertices];
    let mut used = vec![false; vertices];
    for (f, tri) in mesh.triangles.iter().enumerate() {
        for &v in tri {
            used[v as usize] = true;
        }
        let corners = mesh.corners(f);
        let area_vector = (corners[1] - corners[0]).cross(corners[2] - corners[0]);
        let twice_area = area_vector.length();
        if twice_area <= 0.0 {
            hats.push(None);
            continue;
        }
        let gradients = hat_gradients(corners, area_vector);
        let area = 0.5 * twice_area;
        for i in 0..3 {
            mass[tri[i] as usize] += area / 3.0;
            for j in 0..3 {
                entries.push((tri[i], tri[j], area * gradients[i].dot(gradients[j])));
            }
        }
        hats.push(Some((gradients, area)));
    }
    Stiffness { entries, hats, mass, used }
}

/// The way heat flows from the roots on each triangle, as a unit vector:
/// heat put at the roots, let diffuse for a time long enough to reach the
/// whole shape (a tenth of its size, squared), then followed down its
/// gradient. Where the solve fails or the heat does not reach, the
/// distance walked along the edges from the roots leads instead.
fn flow(mesh: &TriMesh, edges: &Edges, stiffness: &Stiffness, roots: &[u32]) -> Vec<Vec3> {
    let vertices = mesh.positions.len();
    let (low, high) = mesh
        .positions
        .iter()
        .fold((Vec3::splat(f64::INFINITY), Vec3::splat(f64::NEG_INFINITY)), |(l, h), &p| (l.min(p), h.max(p)));
    let time = (0.1 * (high - low).length()).powi(2);
    let mut system = SymmetricBuilder::new(vertices);
    for &(i, j, value) in &stiffness.entries {
        system.add(i as usize, j as usize, time * value);
    }
    for v in 0..vertices {
        system.add(v, v, if stiffness.used[v] { stiffness.mass[v] } else { 1.0 });
    }
    let mut heat = vec![0.0; vertices];
    for &root in roots {
        heat[root as usize] = 1.0;
    }
    let walk = walked(mesh, edges, roots);
    let heat = system.factorize().ok().map(|factor| factor.solve(&heat));
    (0..mesh.triangles.len())
        .map(|f| {
            let away = heat.as_ref().map_or(Vec3::ZERO, |heat| -gradient(mesh, f, heat)).normalize_or_zero();
            if away != Vec3::ZERO { away } else { gradient(mesh, f, &walk).normalize_or_zero() }
        })
        .collect()
}

/// The gradients of the three hat functions of a triangle, given its corners
/// and its area vector.
fn hat_gradients(c: [Vec3; 3], area_vector: Vec3) -> [Vec3; 3] {
    let scale = 1.0 / area_vector.length_squared();
    [
        area_vector.cross(c[2] - c[1]) * scale,
        area_vector.cross(c[0] - c[2]) * scale,
        area_vector.cross(c[1] - c[0]) * scale,
    ]
}

/// The gradient on triangle `f` of a value given on the vertices.
fn gradient(mesh: &TriMesh, f: usize, value: &[f64]) -> Vec3 {
    let corners = mesh.corners(f);
    let area_vector = (corners[1] - corners[0]).cross(corners[2] - corners[0]);
    if area_vector.length_squared() <= 0.0 {
        return Vec3::ZERO;
    }
    let g = hat_gradients(corners, area_vector);
    let tri = mesh.triangles[f];
    let v = |k: usize| value[tri[k] as usize];
    if !(v(0).is_finite() && v(1).is_finite() && v(2).is_finite()) {
        return Vec3::ZERO;
    }
    g[0] * v(0) + g[1] * v(1) + g[2] * v(2)
}

/// The piece of the mesh each vertex is on, and a root for each piece: its
/// highest vertex along the direction most of its surface voted for (the
/// top of the head of a figure standing up).
fn roots(mesh: &TriMesh, found: &Vote) -> (Vec<u32>, Vec<u32>) {
    let vertices = mesh.positions.len();
    let mut parent: Vec<u32> = (0..vertices as u32).collect();
    fn find(parent: &mut [u32], mut x: u32) -> u32 {
        while parent[x as usize] != x {
            parent[x as usize] = parent[parent[x as usize] as usize];
            x = parent[x as usize];
        }
        x
    }
    for tri in &mesh.triangles {
        for k in 1..3 {
            let (a, b) = (find(&mut parent, tri[0]), find(&mut parent, tri[k]));
            if a != b {
                parent[a.max(b) as usize] = a.min(b);
            }
        }
    }
    let component: Vec<u32> = (0..vertices as u32).map(|v| find(&mut parent, v)).collect();

    // The direction of each piece: the main axis of the votes, by area.
    let mut moment: std::collections::BTreeMap<u32, [[f64; 3]; 3]> = Default::default();
    for (f, w) in found.winner.iter().enumerate() {
        let Some(w) = w else { continue };
        let [a, b, c] = mesh.corners(f);
        let area = 0.5 * (b - a).cross(c - a).length();
        let d = found.directions[*w as usize].to_array();
        let m = moment.entry(component[mesh.triangles[f][0] as usize]).or_default();
        for i in 0..3 {
            for j in 0..3 {
                m[i][j] += area * d[i] * d[j];
            }
        }
    }
    // Its highest vertex along that axis; on a flat top, the one nearest
    // the middle of the top: the vertices within a small share of the
    // height of the piece below the highest.
    let axis_of = |piece: u32| {
        let axis = moment.get(&piece).map_or(Vec3::Z, main_axis);
        if axis.z < 0.0 || (axis.z == 0.0 && axis.y < 0.0) { -axis } else { axis }
    };
    let mut range: std::collections::BTreeMap<u32, (f64, f64)> = Default::default();
    for (v, p) in mesh.positions.iter().enumerate() {
        let h = p.dot(axis_of(component[v]));
        let slot = range.entry(component[v]).or_insert((f64::INFINITY, f64::NEG_INFINITY));
        *slot = (slot.0.min(h), slot.1.max(h));
    }
    let near_top = |v: usize| {
        let (low, high) = range[&component[v]];
        mesh.positions[v].dot(axis_of(component[v])) >= high - 0.02 * (high - low)
    };
    let mut middle: std::collections::BTreeMap<u32, (Vec3, f64)> = Default::default();
    for v in (0..vertices).filter(|&v| near_top(v)) {
        let slot = middle.entry(component[v]).or_insert((Vec3::ZERO, 0.0));
        *slot = (slot.0 + mesh.positions[v], slot.1 + 1.0);
    }
    let mut best: std::collections::BTreeMap<u32, (f64, u32)> = Default::default();
    for v in (0..vertices).filter(|&v| near_top(v)) {
        let (sum, count) = middle[&component[v]];
        let distance = (mesh.positions[v] - sum / count).length();
        let slot = best.entry(component[v]).or_insert((f64::INFINITY, v as u32));
        if distance < slot.0 {
            *slot = (distance, v as u32);
        }
    }
    (component, best.values().map(|&(_, v)| v).collect())
}

/// The eigenvector of the largest eigenvalue of a symmetric 3×3 matrix, by
/// power iteration.
fn main_axis(m: &[[f64; 3]; 3]) -> Vec3 {
    let mut v = Vec3::new(0.3, 0.5, 0.8).normalize();
    for _ in 0..64 {
        let next = Vec3::new(
            m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z,
            m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z,
            m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z,
        );
        if next.length_squared() <= 0.0 {
            return Vec3::Z;
        }
        v = next.normalize();
    }
    v
}

/// How far each vertex is from the nearest root, walking along the edges.
fn walked(mesh: &TriMesh, edges: &Edges, roots: &[u32]) -> Vec<f64> {
    let vertices = mesh.positions.len();
    let mut around = vec![Vec::new(); vertices];
    for &[a, b] in &edges.ends {
        let length = (mesh.positions[a as usize] - mesh.positions[b as usize]).length();
        around[a as usize].push((b, length));
        around[b as usize].push((a, length));
    }
    #[derive(PartialEq)]
    struct Next(f64, u32);
    impl Eq for Next {}
    impl PartialOrd for Next {
        fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
            Some(self.cmp(other))
        }
    }
    impl Ord for Next {
        fn cmp(&self, other: &Self) -> Ordering {
            other.0.total_cmp(&self.0).then(other.1.cmp(&self.1))
        }
    }
    let mut distance = vec![f64::INFINITY; vertices];
    let mut queue = BinaryHeap::new();
    for &root in roots {
        distance[root as usize] = 0.0;
        queue.push(Next(0.0, root));
    }
    while let Some(Next(d, v)) = queue.pop() {
        if d > distance[v as usize] {
            continue;
        }
        for &(w, length) in &around[v as usize] {
            let through = d + length;
            if through < distance[w as usize] {
                distance[w as usize] = through;
                queue.push(Next(through, w));
            }
        }
    }
    distance
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vote::{VoteSettings, vote};
    use openclare::mesh::primitives;

    /// On a long cylinder standing up, the height runs along the axis: its
    /// levels are the rings across it.
    #[test]
    fn cylinder_height_follows_the_axis() {
        let mut mesh = primitives::cylinder(16);
        for p in &mut mesh.positions {
            p.z *= 4.0;
        }
        let edges = Edges::build(&mesh);
        let found = vote(&mesh, &VoteSettings::default());
        let h = height(&mesh, &edges, &found, &FieldSettings::default());
        // Along the side, the height is a function of z alone.
        let side: Vec<(f64, f64)> =
            mesh.positions.iter().zip(&h.value).filter(|(p, _)| p.z.abs() < 3.0).map(|(p, &v)| (p.z, v)).collect();
        let mut worst: f64 = 0.0;
        for &(z1, v1) in &side {
            for &(z2, v2) in &side {
                if (z1 - z2).abs() < 1e-9 {
                    worst = worst.max((v1 - v2).abs());
                }
            }
        }
        assert!(worst < 0.05, "the height varies by {worst} round a ring");
    }
}
