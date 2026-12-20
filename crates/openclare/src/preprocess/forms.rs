//! Forms: a mesh with every detail smaller than a size smoothed out, its
//! edges larger than that kept (the model Forms of the add-on).
//!
//! The mesh is first remeshed evenly on itself to edges of a third of the
//! detail, as the work mesh is: no detail finer than that survives it. It
//! is then smoothed by a guided filter of its normals, as mesh denoising
//! does (Zhang, Deng, Zhang, Bouaziz, Liu, "Guided mesh normal filtering",
//! Pacific Graphics 2015; the vertices fitted to the normals as in Sun,
//! Rosin, Martin, Langbein, "Fast and effective feature-preserving mesh
//! denoising", IEEE TVCG 2007):
//!
//! - each face takes as its guide the mean normal of the evenest patch of
//!   half the detail across among those it is in: on the steps of a voxel
//!   remesh or the grain of a sculpt every patch is as uneven, and the
//!   guide is the mean of the surface; beside the edge of a cube, a patch
//!   lies all on one side, and the guide is the normal of that side;
//! - each normal becomes the mean of the normals within the detail, weighed
//!   by their distance and by how far their guide turns from its own: the
//!   two sides of an edge do not mix;
//! - the vertices are moved to fit the planes of their faces.
//!
//! Heat, tried first, rounded every edge over the detail: on edges a third
//! of the detail long, each edge of the forms then turned some 19°, under
//! the angle of a hard edge whatever the scale, and a cube kept none.

use rayon::prelude::*;

use super::dynamic_mesh::DynamicMesh;
use super::{Isotropic, MOST_TRIANGLES, cleaned, decimate, isotropic};
use crate::error::Result;
use crate::math::{INVALID, Vec3};
use crate::mesh::{Topology, TriMesh};
use crate::spatial::Bvh;

/// How many times the normals are filtered, each time with guides read
/// again from the normals filtered.
const NORMAL_PASSES: usize = 4;
/// How many times the vertices are moved to fit their faces.
const VERTEX_PASSES: usize = 20;
/// The width of the weight of how far two guides turn apart, as the length
/// of the difference of the two unit vectors: 0.35 is some 20°.
const TURN_WIDTH: f64 = 0.35;

/// The forms of a mesh at a size of detail (see [`forms`]): a triangle mesh
/// of its own, and where each of its vertices lands on the mesh it was made
/// from, to lay back on it what is found on the forms.
#[derive(Clone, Debug, Default)]
pub struct Forms {
    pub mesh: TriMesh,
    /// The point of the source nearest to each vertex of `mesh`.
    pub on_source: Vec<Vec3>,
}

/// The forms of `source` at `detail`: the shape a detail smaller than
/// `detail` is gone from, the steps of a voxel remesh, a pore, a scratch,
/// and a form or an edge larger than it stays in (see the module). With a
/// `detail` of 0 or less, the source cleaned, as it is.
///
/// `held` says, for each vertex of `source`, whether it is one of a face
/// too large to carry a detail smaller than `detail`: its shortest edge as
/// long as `detail` or longer, measured on the faces of the mesh before it
/// was cut into triangles. Those vertices stay where they are, and the
/// edges between two of them; only the rest is remeshed and smoothed. Empty
/// for none: every face is small.
pub fn forms(source: &TriMesh, detail: f64, held: &[bool]) -> Result<Forms> {
    let (source, origin) = cleaned(source)?;
    let held: Vec<bool> = origin.iter().map(|&v| held.get(v as usize).copied().unwrap_or(false)).collect();
    if !(detail.is_finite() && detail > 0.0) || held.iter().all(|&h| h) {
        let on_source = source.positions.clone();
        return Ok(Forms { mesh: source, on_source });
    }
    // Edges of a third of the detail where a face is small; the triangles
    // of the large faces as they are.
    let (mut small_area, mut kept) = (0.0, 0);
    for (f, tri) in source.triangles.iter().enumerate() {
        if tri.iter().all(|&v| held[v as usize]) {
            kept += 1;
        } else {
            small_area += source.area_vector(f).length();
        }
    }
    let edge = detail / 3.0;
    let triangles = kept + ((4.0 * small_area / (3.0f64.sqrt() * edge * edge)).ceil() as usize).max(4);
    let topology = Topology::build(&source);
    let borders: Vec<[u32; 2]> = (0..topology.opposite.len())
        .filter(|&h| topology.opposite[h] == INVALID)
        .map(|h| {
            let tri = source.triangles[h / 3];
            [tri[h % 3], tri[(h + 1) % 3]]
        })
        .collect();
    // The edges between two held vertices are lines that stay.
    let mut lines = borders.clone();
    for tri in &source.triangles {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            if a < b && held[a as usize] && held[b as usize] {
                lines.push([a, b]);
            }
        }
    }
    let surface = Bvh::build(&source);
    let face_normals: Vec<Vec3> =
        (0..source.triangles.len()).map(|f| source.area_vector(f).normalize_or_zero()).collect();
    let border_lines = (!borders.is_empty()).then(|| {
        Bvh::from_triangles(
            borders
                .iter()
                .map(|&[a, b]| {
                    let (a, b) = (source.positions[a as usize], source.positions[b as usize]);
                    [a, b, b]
                })
                .collect(),
        )
    });
    // As the work mesh is made (`Isotropic::preprocess`): decimated to
    // twice the triangles asked for, then remeshed evenly on the source,
    // its open borders kept as lines.
    let mut mesh = DynamicMesh::new(&source, &lines);
    for (v, &h) in held.iter().enumerate() {
        if h {
            mesh.pin(v as u32);
        }
    }
    if mesh.triangle_count() > 2 * triangles {
        decimate::decimate(&mut mesh, 2 * triangles);
    }
    let target = isotropic::Target { surface: &surface, face_normals: &face_normals, features: border_lines.as_ref() };
    let most = MOST_TRIANGLES * triangles.max(mesh.triangle_count());
    isotropic::remesh(&mut mesh, &target, edge, Isotropic::default().iterations, most, None);
    let (mut mesh, pinned) = mesh.finish_pinned();
    smooth(&mut mesh, detail, &pinned);
    let on_source = mesh.positions.iter().map(|&p| surface.closest_point(p).map_or(p, |hit| hit.point)).collect();
    Ok(Forms { mesh, on_source })
}

/// The faces of a mesh, and those that share an edge with each.
struct Faces {
    centres: Vec<Vec3>,
    areas: Vec<f64>,
    normals: Vec<Vec3>,
    beside: Vec<Vec<u32>>,
}

impl Faces {
    fn of(mesh: &TriMesh, topology: &Topology) -> Self {
        let beside = (0..mesh.triangles.len())
            .map(|f| (0..3).map(|k| topology.opposite[3 * f + k]).filter(|&h| h != INVALID).map(|h| h / 3).collect())
            .collect();
        let mut faces = Faces { centres: Vec::new(), areas: Vec::new(), normals: Vec::new(), beside };
        faces.measure(mesh);
        faces
    }

    fn measure(&mut self, mesh: &TriMesh) {
        let count = mesh.triangles.len();
        self.centres = (0..count).map(|f| centre_of(mesh, f)).collect();
        self.areas = (0..count).map(|f| mesh.area_vector(f).length()).collect();
        self.normals = (0..count).map(|f| mesh.area_vector(f).normalize_or_zero()).collect();
    }

    /// The faces whose centres are within `radius` of that of `f`, reached
    /// from it across edges: `f` first.
    fn around(&self, f: usize, radius: f64, found: &mut Vec<u32>) {
        found.clear();
        found.push(f as u32);
        let centre = self.centres[f];
        let mut next = 0;
        while next < found.len() {
            let at = found[next] as usize;
            next += 1;
            for &g in &self.beside[at] {
                if !found.contains(&g) && (self.centres[g as usize] - centre).length_squared() <= radius * radius {
                    found.push(g);
                }
            }
        }
    }
}

fn centre_of(mesh: &TriMesh, f: usize) -> Vec3 {
    let [a, b, c] = mesh.corners(f);
    (a + b + c) / 3.0
}

/// Smooths `mesh` in place at `detail`: a guided filter of its normals,
/// then its vertices fitted to them (see the module), those `held` left
/// where they are.
fn smooth(mesh: &mut TriMesh, detail: f64, held: &[bool]) {
    if mesh.triangles.is_empty() {
        return;
    }
    let topology = Topology::build(mesh);
    let mut faces = Faces::of(mesh, &topology);
    let patch = 0.5 * detail;
    let reach = detail;
    let space_width = 0.5 * detail;
    let count = mesh.triangles.len();
    for _ in 0..NORMAL_PASSES {
        // The mean normal of the patch of half the detail around each face,
        // and how uneven it is: the farthest its normals turn from it.
        let patches: Vec<(Vec3, f64)> = (0..count)
            .into_par_iter()
            .map_init(Vec::new, |found, f| {
                faces.around(f, patch, found);
                let mean = found
                    .iter()
                    .fold(Vec3::ZERO, |sum, &g| sum + faces.normals[g as usize] * faces.areas[g as usize])
                    .normalize_or_zero();
                let uneven = found.iter().map(|&g| (faces.normals[g as usize] - mean).length()).fold(0.0, f64::max);
                (mean, uneven)
            })
            .collect();
        // The guide of each face: the mean of the evenest patch it is in,
        // that is of the patches centred within half the detail of it.
        let guides: Vec<Vec3> = (0..count)
            .into_par_iter()
            .map_init(Vec::new, |found, f| {
                faces.around(f, patch, found);
                let best = found
                    .iter()
                    .min_by(|&&a, &&b| patches[a as usize].1.total_cmp(&patches[b as usize].1))
                    .copied()
                    .unwrap_or(f as u32);
                patches[best as usize].0
            })
            .collect();
        let normals: Vec<Vec3> = (0..count)
            .into_par_iter()
            .map_init(Vec::new, |found, f| {
                faces.around(f, reach, found);
                let filtered = found.iter().fold(Vec3::ZERO, |sum, &g| {
                    let g = g as usize;
                    let apart = (faces.centres[g] - faces.centres[f]).length_squared();
                    let turned = (guides[g] - guides[f]).length_squared();
                    let weight = faces.areas[g]
                        * (-apart / (2.0 * space_width * space_width)).exp()
                        * (-turned / (2.0 * TURN_WIDTH * TURN_WIDTH)).exp();
                    sum + faces.normals[g] * weight
                });
                let filtered = filtered.normalize_or_zero();
                if filtered == Vec3::ZERO { faces.normals[f] } else { filtered }
            })
            .collect();
        faces.normals = normals;
    }
    // The vertices fitted to the planes of their faces, the normals filtered
    // held: each moves by the mean of its distances to those planes.
    let normals = faces.normals.clone();
    let mut around_vertex: Vec<Vec<u32>> = vec![Vec::new(); mesh.positions.len()];
    for (f, triangle) in mesh.triangles.iter().enumerate() {
        for &v in triangle {
            around_vertex[v as usize].push(f as u32);
        }
    }
    for _ in 0..VERTEX_PASSES {
        let centres: Vec<Vec3> = (0..count).map(|f| centre_of(mesh, f)).collect();
        let moved: Vec<Vec3> = mesh
            .positions
            .par_iter()
            .zip(&around_vertex)
            .zip(held)
            .map(|((&p, around), &held)| {
                if around.is_empty() || held {
                    return p;
                }
                let shift = around.iter().fold(Vec3::ZERO, |sum, &f| {
                    let (n, c) = (normals[f as usize], centres[f as usize]);
                    sum + n * n.dot(c - p)
                });
                p + shift / around.len() as f64
            })
            .collect();
        mesh.positions = moved;
    }
}
