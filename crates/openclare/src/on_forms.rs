//! A remesh decided on the forms of its source, and laid on the source.
//!
//! The forms ([`crate::forms`]) are the source with every detail smaller
//! than a size smoothed out: the steps of a voxel remesh, the grain of a
//! sculpt. Read on the source, those steps make the quads small all over
//! and turn their rows along the steps. So the chain runs on the forms:
//! the sizes from the shape and the directions of the rows are read there.
//! No edge of the forms is read: the hard edges reach the remesh only as
//! the curves drawn on the source, the hard edges found on the forms once
//! converted. What was painted or drawn on the source is carried over to
//! the forms: the density at the point of the source nearest to each vertex
//! of the forms, the group of the triangle of the source nearest to each of
//! its triangles; the curves and the poles are points, laid on the forms as
//! on any surface. The quads made are then laid on the source, each vertex
//! at the point of the source nearest to it that faces the same way: a bake
//! of normals or of displacement reads the sculpt, not its forms. Under
//! Symmetry one half is laid, and the other is its mirror image.

use std::collections::{HashMap, VecDeque};

use crate::config::RemeshConfig;
use crate::error::Result;
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::Report;
use crate::recorder::Recorder;
use crate::remesher::{Guides, groups_under};
use crate::spatial::Bvh;
use crate::symmetry::Axis;

impl RemeshConfig {
    /// Remeshes `source` as decided on `forms`, its forms (see the module):
    /// the chain runs on `forms` with no angle for hard edges, `guides`
    /// carried over from `source`, and the quads are laid on `source`.
    pub fn remesh_on_forms(
        &self,
        source: &TriMesh,
        forms: &TriMesh,
        guides: &Guides,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let surface = Bvh::build(source);
        let density = guides.density.map(|painted| carried_density(source, &surface, painted, forms));
        let groups = guides.groups.map(|groups| {
            (0..forms.triangles.len())
                .map(|t| {
                    let centre = forms.triangles[t].iter().map(|&v| forms.positions[v as usize]).sum::<Vec3>() / 3.0;
                    surface.closest_point(centre).map_or(0, |hit| groups[hit.triangle as usize])
                })
                .collect::<Vec<u32>>()
        });
        let on_forms = Guides { density: density.as_deref(), groups: groups.as_deref(), ..*guides };
        let config = Self { crease_angle: None, edge_angle: None, ..self.clone() };
        let (mut mesh, mut report) = config.remesh_recorded(forms, &on_forms, recorder)?;
        // The poles are said where their vertices lie on the source, and on
        // which of its triangles, as on a remesh of the source.
        let vertices = Bvh::from_triangles(mesh.positions.iter().map(|&p| [p, p, p]).collect());
        let vertex_of: Vec<Option<u32>> =
            report.poles.iter().map(|pole| vertices.closest_point(pole.position).map(|hit| hit.triangle)).collect();
        laid_on(&mut mesh, source, &surface, self.symmetry);
        if let Some(groups) = guides.groups {
            report.face_groups = groups_under(&mesh, &surface, groups);
        }
        for (pole, vertex) in report.poles.iter_mut().zip(vertex_of) {
            if let Some(hit) = vertex.and_then(|v| surface.closest_point(mesh.positions[v as usize])) {
                let [a, b, c] = source.triangles[hit.triangle as usize];
                pole.barycentric = barycentric([a, b, c].map(|v| source.positions[v as usize]), hit.point);
                (pole.position, pole.triangle) = (hit.point, hit.triangle);
            }
        }
        Ok((mesh, report))
    }
}

/// The density painted on the vertices of `source`, at each vertex of
/// `forms`: as it is at the point of `surface`, the source, nearest to it.
fn carried_density(source: &TriMesh, surface: &Bvh, painted: &[f64], forms: &TriMesh) -> Vec<f64> {
    forms
        .positions
        .iter()
        .map(|&p| {
            let Some(hit) = surface.closest_point(p) else { return 0.0 };
            let [a, b, c] = source.triangles[hit.triangle as usize];
            let corners = [a, b, c].map(|v| source.positions[v as usize]);
            let weights = barycentric(corners, hit.point);
            weights[0] * painted[a as usize] + weights[1] * painted[b as usize] + weights[2] * painted[c as usize]
        })
        .collect()
}

/// The barycentric coordinates of `p`, on the triangle `[a, b, c]`; the
/// first corner's alone for a triangle with no area.
fn barycentric([a, b, c]: [Vec3; 3], p: Vec3) -> [f64; 3] {
    let (ab, ac, ap) = (b - a, c - a, p - a);
    let (d00, d01, d11) = (ab.dot(ab), ab.dot(ac), ac.dot(ac));
    let (d20, d21) = (ap.dot(ab), ap.dot(ac));
    let denominator = d00 * d11 - d01 * d01;
    if denominator.abs() < f64::MIN_POSITIVE {
        return [1.0, 0.0, 0.0];
    }
    let v = (d11 * d20 - d01 * d21) / denominator;
    let w = (d00 * d21 - d01 * d20) / denominator;
    [1.0 - v - w, v, w]
}

/// Lays each vertex of `mesh` at the point of `source`, whose triangles
/// `surface` holds, nearest to it among those facing the same way as the
/// mesh there, within the longest edge of the mesh; at the nearest of all
/// if none does. A vertex is not pulled through a thin wall to its other
/// side. A mesh its own mirror image across the plane of `symmetry` stays
/// so: a vertex on the plane is laid where the source crosses it, one on the
/// negative side at the image of its own image.
fn laid_on(mesh: &mut PolyMesh, source: &TriMesh, surface: &Bvh, symmetry: Option<Axis>) {
    let facing: Vec<Vec3> = (0..source.triangles.len()).map(|t| source.area_vector(t)).collect();
    let mut normals = vec![Vec3::ZERO; mesh.positions.len()];
    let mut reach: f64 = 0.0;
    for face in &mesh.faces {
        // Newell's normal, as long as the face is large.
        let normal = (0..face.len()).fold(Vec3::ZERO, |sum, k| {
            let (p, q) = (mesh.positions[face[k] as usize], mesh.positions[face[(k + 1) % face.len()] as usize]);
            reach = reach.max(p.distance(q));
            sum + p.cross(q)
        });
        for &v in face {
            normals[v as usize] += normal;
        }
    }
    let laid = |p: Vec3, normal: Vec3| {
        let same_side = |t: u32| facing[t as usize].dot(normal) > 0.0;
        let hit = surface.closest_point_where(p, reach, same_side).or_else(|| surface.closest_point(p));
        hit.map_or(p, |hit| hit.point)
    };
    let image = symmetry.map(|axis| (axis, images(&mesh.positions, axis)));
    let before = mesh.positions.clone();
    for ((p, normal), v) in mesh.positions.iter_mut().zip(&normals).zip(0..) {
        let normal = normal.normalize_or_zero();
        *p = match &image {
            // Onto the source and onto the plane in turn, to where they
            // cross.
            Some((axis, _)) if axis.side(*p) == 0.0 => (0..ONTO_BOTH).fold(*p, |p, _| axis.onto(laid(p, normal))),
            Some((axis, image)) if axis.side(*p) < 0.0 && image[v] != NONE => {
                let of = image[v] as usize;
                axis.mirror(laid(before[of], normals[of].normalize_or_zero()))
            }
            _ => laid(*p, normal),
        };
    }
}

/// How many times a vertex on the plane of symmetry is put on the source and
/// back on the plane.
const ONTO_BOTH: usize = 16;

/// No vertex.
const NONE: u32 = u32::MAX;

/// For each of `positions` on the negative side of the plane, the one it is
/// the exact mirror image of; of several at one place, the first is the
/// image of the first. [`NONE`] for the others.
fn images(positions: &[Vec3], axis: Axis) -> Vec<u32> {
    let place = |p: Vec3| p.to_array().map(|x| (x + 0.0).to_bits());
    let mut at: HashMap<[u64; 3], VecDeque<u32>> = HashMap::new();
    for (v, &p) in positions.iter().enumerate().filter(|&(_, &p)| axis.side(p) > 0.0) {
        at.entry(place(p)).or_default().push_back(v as u32);
    }
    let of = |&p: &Vec3| at.get_mut(&place(axis.mirror(p))).filter(|_| axis.side(p) < 0.0)?.pop_front();
    positions.iter().map(of).map(|image| image.unwrap_or(NONE)).collect()
}
