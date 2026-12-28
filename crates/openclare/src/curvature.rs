//! Principal curvatures of a triangle mesh.
//!
//! Follows Rusinkiewicz, "Estimating Curvatures and Their Derivatives on
//! Triangle Meshes" (2004): the second fundamental form is fitted per face
//! from how the vertex normals change along its edges, then averaged onto the
//! vertices. Tensors are kept as 3x3 matrices in world space, so averaging
//! them (onto vertices, or over a neighbourhood) needs no frame alignment.

use crate::threads::pooled;
use glam::{DMat3, DQuat};
use rayon::prelude::*;

use crate::diffusion::{Heat, time_for};
use crate::math::{Vec3, tangent_frame};
use crate::mesh::TriMesh;

/// Second fundamental form per vertex, as a symmetric matrix acting on
/// tangent vectors. Convex regions are positive when normals point outward.
#[derive(Clone, Debug)]
pub struct TensorField {
    pub tensors: Vec<DMat3>,
}

/// Principal curvatures and directions per vertex, ordered so that
/// `|k1| >= |k2|`. `dir1`, `dir2` and the normal form a right-handed frame.
#[derive(Clone, Debug, PartialEq)]
pub struct Curvature {
    pub k1: Vec<f64>,
    pub k2: Vec<f64>,
    pub dir1: Vec<Vec3>,
    pub dir2: Vec<Vec3>,
}

impl Curvature {
    /// How strongly the surface prefers one direction: 0 where it is locally
    /// a sphere or a plane (principal directions are then meaningless).
    pub fn anisotropy(&self, v: usize) -> f64 {
        (self.k1[v] - self.k2[v]).abs()
    }
}

#[inline]
fn outer(a: Vec3, b: Vec3) -> DMat3 {
    DMat3::from_cols(a * b.x, a * b.y, a * b.z)
}

impl TensorField {
    /// `normals` and `areas` are per vertex (see [`crate::geometry`]).
    pub fn estimate(mesh: &TriMesh, normals: &[Vec3], areas: &[f64]) -> Self {
        let mut tensors = vec![DMat3::ZERO; mesh.positions.len()];
        for (f, tri) in mesh.triangles.iter().enumerate() {
            let p = mesh.corners(f);
            // Edge k is opposite corner k.
            let edges = [p[2] - p[1], p[0] - p[2], p[1] - p[0]];
            let face_normal = edges[0].cross(edges[1]);
            let (Some(t), Some(n)) = (edges[0].try_normalize(), face_normal.try_normalize()) else { continue };
            let b = n.cross(t);

            // Least squares for II = [[a, b], [b, c]] in the frame (t, b):
            // II * edge = change of normal along the edge, for the 3 edges.
            let mut lhs = DMat3::ZERO;
            let mut rhs = Vec3::ZERO;
            for k in 0..3 {
                let (u, v) = (edges[k].dot(t), edges[k].dot(b));
                let dn = normals[tri[(k + 2) % 3] as usize] - normals[tri[(k + 1) % 3] as usize];
                let (dnu, dnv) = (dn.dot(t), dn.dot(b));
                lhs += DMat3::from_cols(
                    Vec3::new(u * u, u * v, 0.0),
                    Vec3::new(u * v, u * u + v * v, u * v),
                    Vec3::new(0.0, u * v, v * v),
                );
                rhs += Vec3::new(dnu * u, dnu * v + dnv * u, dnv * v);
            }
            if lhs.determinant().abs() < 1e-300 {
                continue;
            }
            let fit = lhs.inverse() * rhs;
            let tensor = outer(t, t) * fit.x + (outer(t, b) + outer(b, t)) * fit.y + outer(b, b) * fit.z;

            let third = mesh.area_vector(f).length() / 3.0;
            for &v in tri {
                if areas[v as usize] > 0.0 {
                    tensors[v as usize] += tensor * (third / areas[v as usize]);
                }
            }
        }
        Self { tensors }
    }

    /// Area-weighted averaging with the one-ring, `iterations` times. Curvature
    /// only means something at a scale: `n` passes look at roughly `sqrt(n)`
    /// edge lengths around each vertex.
    ///
    /// A neighbour's tensor lives in the neighbour's tangent plane, so it is
    /// rotated into the plane of the vertex before being added; otherwise the
    /// bending of the surface itself would leak into the average.
    pub fn smoothed(&self, neighbors: &[Vec<u32>], normals: &[Vec3], areas: &[f64], iterations: usize) -> Self {
        // The rotations only depend on the normals: compute them once.
        let transports: Vec<Vec<DMat3>> = pooled(|| {
            (0..self.tensors.len())
                .into_par_iter()
                .map(|v| {
                    let rotate =
                        |nb: &u32| DMat3::from_quat(DQuat::from_rotation_arc(normals[*nb as usize], normals[v]));
                    let usable =
                        normals[v] != Vec3::ZERO && neighbors[v].iter().all(|&nb| normals[nb as usize] != Vec3::ZERO);
                    if usable {
                        neighbors[v].iter().map(rotate).collect()
                    } else {
                        vec![DMat3::IDENTITY; neighbors[v].len()]
                    }
                })
                .collect()
        });

        // Each vertex from the tensors of the pass before: the vertices of
        // a pass are independent and done side by side.
        let mut tensors = self.tensors.clone();
        for _ in 0..iterations {
            let previous = tensors.clone();
            pooled(|| {
                tensors.par_iter_mut().enumerate().for_each(|(v, tensor)| {
                    let mut sum = previous[v] * areas[v];
                    let mut weight = areas[v];
                    for (&nb, rotation) in neighbors[v].iter().zip(&transports[v]) {
                        sum += *rotation * previous[nb as usize] * rotation.transpose() * areas[nb as usize];
                        weight += areas[nb as usize];
                    }
                    if weight > 0.0 {
                        *tensor = sum * (1.0 / weight);
                    }
                })
            });
        }
        Self { tensors }
    }

    /// Heat diffusion of the tensors as far as `length` (see
    /// [`crate::diffusion`]): the same on any triangles of the surface,
    /// where [`Self::smoothed`] spreads as the graph of the mesh reaches.
    /// A tensor flowing along an edge is turned into the tangent plane of
    /// the vertex it flows into.
    pub fn diffused(&self, mesh: &TriMesh, normals: &[Vec3], areas: &[f64], length: f64) -> Self {
        let heat = Heat::new(mesh, areas);
        let turn = |from: usize, to: usize| {
            if normals[from] != Vec3::ZERO && normals[to] != Vec3::ZERO {
                DMat3::from_quat(DQuat::from_rotation_arc(normals[from], normals[to]))
            } else {
                DMat3::IDENTITY
            }
        };
        // Into a from b, into b from a.
        let turns: Vec<(DMat3, DMat3)> = heat
            .edges
            .iter()
            .map(|&([a, b], _)| (turn(b as usize, a as usize), turn(a as usize, b as usize)))
            .collect();
        let (steps, each) = heat.steps(time_for(length));
        let mut tensors = self.tensors.clone();
        let mut flow = vec![DMat3::ZERO; tensors.len()];
        for _ in 0..steps {
            flow.iter_mut().for_each(|f| *f = DMat3::ZERO);
            for (&([a, b], weight), (into_a, into_b)) in heat.edges.iter().zip(&turns) {
                let (a, b) = (a as usize, b as usize);
                flow[a] += (*into_a * tensors[b] * into_a.transpose() - tensors[a]) * weight;
                flow[b] += (*into_b * tensors[a] * into_b.transpose() - tensors[b]) * weight;
            }
            for ((tensor, flow), &each) in tensors.iter_mut().zip(&flow).zip(&each) {
                *tensor += *flow * each;
            }
        }
        Self { tensors }
    }

    /// Estimates and smooths the curvature tensor field without differentiating
    /// or averaging normals across `feature_edges`: a sharp crease is a jump in
    /// the normal, not a tight smooth bend of the surface on either side.
    pub fn on_smooth_patches(
        mesh: &TriMesh,
        normals: &[Vec3],
        areas: &[f64],
        neighbors: &[Vec<u32>],
        feature_edges: &[[u32; 2]],
        iterations: usize,
    ) -> Self {
        if feature_edges.is_empty() || mesh.triangles.is_empty() {
            return Self::estimate(mesh, normals, areas).smoothed(neighbors, normals, areas, iterations);
        }
        Self::on_patches(mesh, normals, feature_edges, |mesh, normals, areas| {
            let neighbors = crate::mesh::Topology::build(mesh).neighbors;
            Self::estimate(mesh, normals, areas).smoothed(&neighbors, normals, areas, iterations)
        })
    }

    /// As [`Self::on_smooth_patches`], the field diffused as far as `length`
    /// (see [`Self::diffused`]) instead of averaged with the one-ring so many
    /// times: the same on any triangles of the surface.
    pub fn diffused_on_smooth_patches(
        mesh: &TriMesh,
        normals: &[Vec3],
        areas: &[f64],
        feature_edges: &[[u32; 2]],
        length: f64,
    ) -> Self {
        if feature_edges.is_empty() || mesh.triangles.is_empty() {
            return Self::estimate(mesh, normals, areas).diffused(mesh, normals, areas, length);
        }
        Self::on_patches(mesh, normals, feature_edges, |mesh, normals, areas| {
            Self::estimate(mesh, normals, areas).diffused(mesh, normals, areas, length)
        })
    }

    /// The field of each patch between `feature_edges`, as `field` makes it
    /// on the mesh cut along them, brought back to the vertices of `mesh`.
    fn on_patches(
        mesh: &TriMesh,
        normals: &[Vec3],
        feature_edges: &[[u32; 2]],
        field: impl Fn(&TriMesh, &[Vec3], &[f64]) -> Self,
    ) -> Self {
        let features: std::collections::HashSet<(u32, u32)> =
            feature_edges.iter().map(|&[a, b]| (a.min(b), a.max(b))).collect();
        let topology = crate::mesh::Topology::build(mesh);
        let corners = 3 * mesh.triangles.len();
        let mut parent: Vec<u32> = (0..corners as u32).collect();
        fn find(parent: &mut [u32], mut x: u32) -> u32 {
            while parent[x as usize] != x {
                let p = parent[x as usize];
                parent[x as usize] = parent[p as usize];
                x = p;
            }
            x
        }
        let mut union = |a: usize, b: usize| {
            let (ra, rb) = (find(&mut parent, a as u32), find(&mut parent, b as u32));
            if ra != rb {
                parent[ra.max(rb) as usize] = ra.min(rb);
            }
        };
        for (h, &twin) in topology.opposite.iter().enumerate() {
            if twin == crate::math::INVALID || (h as u32) > twin {
                continue;
            }
            let (f, k) = (h / 3, h % 3);
            let (a, b) = (mesh.triangles[f][k], mesh.triangles[f][(k + 1) % 3]);
            if features.contains(&(a.min(b), a.max(b))) {
                continue;
            }
            let (tf, tk) = (twin as usize / 3, twin as usize % 3);
            union(3 * f + k, 3 * tf + (tk + 1) % 3);
            union(3 * f + (k + 1) % 3, 3 * tf + tk);
        }
        let mut sector_of = vec![u32::MAX; corners];
        let mut cut_positions = Vec::with_capacity(mesh.positions.len());
        let mut origin_of = Vec::with_capacity(mesh.positions.len());
        for c in 0..corners {
            let root = find(&mut parent, c as u32) as usize;
            if sector_of[root] == u32::MAX {
                sector_of[root] = cut_positions.len() as u32;
                let v = mesh.triangles[c / 3][c % 3];
                cut_positions.push(mesh.positions[v as usize]);
                origin_of.push(v as usize);
            }
            sector_of[c] = sector_of[root];
        }
        let cut_triangles: Vec<[u32; 3]> =
            (0..mesh.triangles.len()).map(|f| [sector_of[3 * f], sector_of[3 * f + 1], sector_of[3 * f + 2]]).collect();
        let cut_mesh = TriMesh { positions: cut_positions, triangles: cut_triangles };
        let cut_normals = crate::geometry::vertex_normals(&cut_mesh);
        let cut_areas = crate::geometry::vertex_areas(&cut_mesh);
        let cut_field = field(&cut_mesh, &cut_normals, &cut_areas);

        let mut tensors = vec![DMat3::ZERO; mesh.positions.len()];
        let mut weights = vec![0.0; mesh.positions.len()];
        for (s, &v) in origin_of.iter().enumerate() {
            let area = cut_areas[s];
            if area <= 0.0 {
                continue;
            }
            let rotation = if cut_normals[s] != Vec3::ZERO && normals[v] != Vec3::ZERO {
                DMat3::from_quat(DQuat::from_rotation_arc(cut_normals[s], normals[v]))
            } else {
                DMat3::IDENTITY
            };
            tensors[v] += rotation * cut_field.tensors[s] * rotation.transpose() * area;
            weights[v] += area;
        }
        for (tensor, weight) in tensors.iter_mut().zip(weights) {
            if weight > 0.0 {
                *tensor *= 1.0 / weight;
            }
        }
        Self { tensors }
    }

    /// Diagonalises each tensor in the tangent plane of its vertex.
    pub fn principal(&self, normals: &[Vec3]) -> Curvature {
        let n = self.tensors.len();
        let each: Vec<(f64, f64, Vec3, Vec3)> = pooled(|| {
            (0..n)
                .into_par_iter()
                .map(|v| {
                    let normal = normals[v];
                    if normal == Vec3::ZERO {
                        return (0.0, 0.0, Vec3::ZERO, Vec3::ZERO);
                    }
                    let (s, t) = tangent_frame(normal);
                    let tensor = self.tensors[v];
                    let (ku, kuv, kv) = (s.dot(tensor * s), s.dot(tensor * t), t.dot(tensor * t));
                    let angle = 0.5 * (2.0 * kuv).atan2(ku - kv);
                    let (sin, cos) = angle.sin_cos();
                    let dir = s * cos + t * sin;
                    let ka = ku * cos * cos + 2.0 * kuv * sin * cos + kv * sin * sin;
                    let kb = ku + kv - ka;
                    let (k1, k2, dir1) = if ka.abs() >= kb.abs() { (ka, kb, dir) } else { (kb, ka, normal.cross(dir)) };
                    (k1, k2, dir1, normal.cross(dir1))
                })
                .collect()
        });
        let mut out =
            Curvature { k1: vec![0.0; n], k2: vec![0.0; n], dir1: vec![Vec3::ZERO; n], dir2: vec![Vec3::ZERO; n] };
        for (v, (k1, k2, dir1, dir2)) in each.into_iter().enumerate() {
            out.k1[v] = k1;
            out.k2[v] = k2;
            out.dir1[v] = dir1;
            out.dir2[v] = dir2;
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::geometry::{vertex_areas, vertex_normals};
    use crate::mesh::primitives;

    fn curvature_of(mesh: &TriMesh) -> (Curvature, Vec<Vec3>) {
        let normals = vertex_normals(mesh);
        let field = TensorField::estimate(mesh, &normals, &vertex_areas(mesh));
        (field.principal(&normals), normals)
    }

    #[test]
    fn unit_sphere_has_curvature_one_everywhere() {
        let (curvature, _) = curvature_of(&primitives::icosphere(4));
        for v in 0..curvature.k1.len() {
            assert!((curvature.k1[v] - 1.0).abs() < 0.03, "k1 = {}", curvature.k1[v]);
            assert!((curvature.k2[v] - 1.0).abs() < 0.03, "k2 = {}", curvature.k2[v]);
        }
    }

    #[test]
    fn torus_matches_the_analytic_curvatures_and_directions() {
        let (major, minor) = (1.0, 0.4);
        let mesh = primitives::torus(major, minor, 128, 64);
        let (curvature, _) = curvature_of(&mesh);
        for (v, p) in mesh.positions.iter().enumerate() {
            // Around the tube the curvature is 1/minor; along the ring it is
            // cos(angle) / distance to the axis, smaller in magnitude.
            let radial = Vec3::new(p.x, p.y, 0.0).normalize();
            let ring_tangent = Vec3::Z.cross(radial);
            let cos = (radial.dot(*p) - major) / minor;
            let along_ring = cos / radial.dot(*p);

            assert!((curvature.k1[v] - 1.0 / minor).abs() < 0.05 / minor, "k1 = {}", curvature.k1[v]);
            assert!((curvature.k2[v] - along_ring).abs() < 0.05, "k2 = {} vs {along_ring}", curvature.k2[v]);
            assert!(curvature.dir1[v].dot(ring_tangent).abs() < 0.03, "dir1 not around the tube");
        }
    }

    #[test]
    fn smoothing_leaves_a_uniform_field_unchanged() {
        let mesh = primitives::icosphere(3);
        let normals = vertex_normals(&mesh);
        let areas = vertex_areas(&mesh);
        let neighbors = crate::mesh::Topology::build(&mesh).neighbors;
        let field = TensorField::estimate(&mesh, &normals, &areas).smoothed(&neighbors, &normals, &areas, 25);
        let curvature = field.principal(&normals);
        assert!(curvature.k1.iter().all(|k| (k - 1.0).abs() < 0.03));
        assert!(curvature.k2.iter().all(|k| (k - 1.0).abs() < 0.03));
    }
}
