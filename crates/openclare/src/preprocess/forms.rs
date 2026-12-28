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
//! A crease the triangles do not run along comes out of the filter as a
//! band one triangle wide, two folds of half its angle: the creases are
//! then read and cut into the mesh as lines, and it is remeshed once more
//! on its shape with the creases sharp (see `sharpened`).
//!
//! Last, the forms are brought back into an envelope round the source: no
//! vertex farther from it than the grain is thick where it was taken from
//! (see `envelope`). Where the source has no grain, a form larger than the
//! detail, flat or curved, a hard edge, a corner, the envelope is nought
//! and the forms are the source; with no grain anywhere, the forms are the
//! source as it is, its own triangles. Brought back after each pass of the
//! vertices instead, the vertices round a corner came together on it and
//! their triangles turned over.
//!
//! Heat, tried first, rounded every edge over the detail: on edges a third
//! of the detail long, each edge of the forms then turned some 19°, under
//! the angle of a hard edge whatever the scale, and a cube kept none.

use crate::threads::pooled;
use std::collections::HashSet;

use rayon::prelude::*;

use super::dynamic_mesh::DynamicMesh;
use super::envelope;
use super::imprint::{GuideCurve, imprint};
use super::{Isotropic, MOST_TRIANGLES, cleaned, decimate, isotropic};
use crate::error::Result;
use crate::math::{INVALID, Vec3};
use crate::mesh::{TriMesh, topology::twins};
use crate::spatial::Bvh;
use crate::stop::Stop;

/// A grain thinner than this share of the detail is none: a source with no
/// thicker grain anywhere is its own forms, as it is.
const NO_GRAIN: f64 = 1e-3;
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
    forms_until(source, detail, held, &Stop::default())
}

/// As [`forms`], given up soon after `stop` is set, by any thread:
/// [`crate::Error::Cancelled`].
pub fn forms_until(source: &TriMesh, detail: f64, held: &[bool], stop: &Stop) -> Result<Forms> {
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
    stop.check()?;
    let borders = borders_of(&source);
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
    stop.check()?;
    let surface = Bvh::build(&source);
    stop.check()?;
    let face_normals: Vec<Vec3> =
        (0..source.triangles.len()).map(|f| source.area_vector(f).normalize_or_zero()).collect();
    let border_segments: Vec<[Vec3; 3]> = borders
        .iter()
        .map(|&[a, b]| {
            let (a, b) = (source.positions[a as usize], source.positions[b as usize]);
            [a, b, b]
        })
        .collect();
    let border_lines = (!borders.is_empty()).then(|| Bvh::from_triangles(border_segments.clone()));
    // As the work mesh is made (`Isotropic::preprocess`): decimated to
    // twice the triangles asked for, then remeshed evenly on the source,
    // its open borders kept as lines.
    let mut mesh = DynamicMesh::new(&source, &lines);
    stop.check()?;
    for (v, &h) in held.iter().enumerate() {
        if h {
            mesh.pin(v as u32);
        }
    }
    if mesh.triangle_count() > 2 * triangles {
        decimate::decimate(&mut mesh, 2 * triangles, stop);
    }
    let target = isotropic::Target { surface: &surface, face_normals: &face_normals, features: border_lines.as_ref() };
    let most = MOST_TRIANGLES * triangles.max(mesh.triangle_count());
    isotropic::remesh(&mut mesh, &target, edge, Isotropic::default().iterations, most, None, stop);
    stop.check()?;
    let (mut mesh, pinned) = mesh.finish_pinned();
    // Each vertex lies on the source yet: the room it has is the thickness
    // of the grain there.
    let room = envelope::thickness(&surface, &mesh.positions, detail, stop);
    stop.check()?;
    if room.iter().all(|&room| room <= NO_GRAIN * detail) {
        let on_source = source.positions.clone();
        return Ok(Forms { mesh: source, on_source });
    }
    let start = Bvh::from_triangles(mesh.positions.iter().map(|&p| [p, p, p]).collect());
    smooth(&mut mesh, detail, &pinned, stop)?;
    let mut mesh = sharpened(mesh, &pinned, detail, &border_segments, stop)?;
    // The forms brought back into the envelope, each vertex with the room
    // of the point it was nearest to before the smoothing.
    pooled(|| {
        mesh.positions.par_iter_mut().for_each(|p| {
            let room = start.closest_point(*p).map_or(0.0, |hit| room[hit.triangle as usize]);
            *p = within(&surface, *p, room);
        })
    });
    stop.check()?;
    let on_source =
        pooled(|| mesh.positions.par_iter().map(|&p| surface.closest_point(p).map_or(p, |hit| hit.point)).collect());
    Ok(Forms { mesh, on_source })
}

/// The edges of `mesh` on its open borders.
fn borders_of(mesh: &TriMesh) -> Vec<[u32; 2]> {
    let (opposite, _) = twins(mesh);
    (0..opposite.len())
        .filter(|&h| opposite[h] == INVALID)
        .map(|h| {
            let tri = mesh.triangles[h / 3];
            [tri[h % 3], tri[(h + 1) % 3]]
        })
        .collect()
}

/// The faces of a mesh, and those that share an edge with each.
struct Faces {
    centres: Vec<Vec3>,
    areas: Vec<f64>,
    normals: Vec<Vec3>,
    /// The face across each edge, or [`INVALID`].
    beside: Vec<[u32; 3]>,
}

/// The faces found round one, in the order they were, kept from one search
/// to the next for the room they take.
#[derive(Default)]
struct Found {
    faces: Vec<u32>,
    /// Those faces again, each in the first free slot from the one its
    /// number says, no more than half of them taken: whether a face is
    /// found already is asked for each edge met. A slot is taken if it is
    /// of this search.
    slots: Vec<(u32, u32)>,
    search: u32,
}

impl Found {
    fn clear(&mut self) {
        self.faces.clear();
        if self.slots.is_empty() || self.search == u32::MAX {
            self.slots = vec![(0, 0); self.slots.len().max(256)];
            self.search = 0;
        }
        self.search += 1;
    }

    /// The slot `face` is in, or the free one it would go in; whether it is
    /// there.
    fn slot(&self, face: u32) -> (usize, bool) {
        let last = self.slots.len() - 1;
        let mut at = (face.wrapping_mul(0x9E37_79B9) >> 7) as usize & last;
        loop {
            match self.slots[at] {
                (search, _) if search != self.search => return (at, false),
                (_, there) if there == face => return (at, true),
                _ => at = (at + 1) & last,
            }
        }
    }

    fn push(&mut self, slot: usize, face: u32) {
        self.slots[slot] = (self.search, face);
        self.faces.push(face);
        if 2 * self.faces.len() > self.slots.len() {
            self.slots = vec![(0, 0); 2 * self.slots.len()];
            self.search = 1;
            for k in 0..self.faces.len() {
                let (slot, _) = self.slot(self.faces[k]);
                self.slots[slot] = (1, self.faces[k]);
            }
        }
    }
}

impl Faces {
    fn of(mesh: &TriMesh) -> Self {
        let (opposite, _) = twins(mesh);
        let beside = (0..mesh.triangles.len())
            .map(|f| [0, 1, 2].map(|k| opposite[3 * f + k]).map(|h| if h == INVALID { h } else { h / 3 }))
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
    fn around<'a>(&self, f: usize, radius: f64, found: &'a mut Found) -> &'a [u32] {
        found.clear();
        let (slot, _) = found.slot(f as u32);
        found.push(slot, f as u32);
        let centre = self.centres[f];
        let mut next = 0;
        while next < found.faces.len() {
            let at = found.faces[next] as usize;
            next += 1;
            for &g in &self.beside[at] {
                if g == INVALID || (self.centres[g as usize] - centre).length_squared() > radius * radius {
                    continue;
                }
                let (slot, there) = found.slot(g);
                if !there {
                    found.push(slot, g);
                }
            }
        }
        &found.faces
    }
}

fn centre_of(mesh: &TriMesh, f: usize) -> Vec3 {
    let [a, b, c] = mesh.corners(f);
    (a + b + c) / 3.0
}

/// `p` brought back to within `room` of `surface`, towards its nearest point
/// there.
fn within(surface: &Bvh, p: Vec3, room: f64) -> Vec3 {
    let Some(hit) = surface.closest_point(p) else { return p };
    let distance = hit.distance_squared.sqrt();
    if distance <= room { p } else { hit.point + (p - hit.point) * (room / distance) }
}

/// Smooths `mesh` in place at `detail`: a guided filter of its normals,
/// then its vertices fitted to them (see the module), those `held` left
/// where they are.
fn smooth(mesh: &mut TriMesh, detail: f64, held: &[bool], stop: &Stop) -> Result<()> {
    if mesh.triangles.is_empty() {
        return Ok(());
    }
    let mut faces = Faces::of(mesh);
    let patch = 0.5 * detail;
    let reach = detail;
    let space_width = 0.5 * detail;
    let count = mesh.triangles.len();
    for _ in 0..NORMAL_PASSES {
        // The mean normal of the patch of half the detail around each face,
        // and how uneven it is: the farthest its normals turn from it.
        let patches: Vec<(Vec3, f64)> = pooled(|| {
            (0..count)
                .into_par_iter()
                .map_init(Found::default, |found, f| {
                    if stop.is_set() {
                        return (Vec3::ZERO, 0.0);
                    }
                    let found = faces.around(f, patch, found);
                    let mean = found
                        .iter()
                        .fold(Vec3::ZERO, |sum, &g| sum + faces.normals[g as usize] * faces.areas[g as usize])
                        .normalize_or_zero();
                    let uneven = found.iter().map(|&g| (faces.normals[g as usize] - mean).length()).fold(0.0, f64::max);
                    (mean, uneven)
                })
                .collect()
        });
        // The guide of each face: the mean of the evenest patch it is in,
        // that is of the patches centred within half the detail of it.
        let guides: Vec<Vec3> = pooled(|| {
            (0..count)
                .into_par_iter()
                .map_init(Found::default, |found, f| {
                    if stop.is_set() {
                        return Vec3::ZERO;
                    }
                    let found = faces.around(f, patch, found);
                    let best = found
                        .iter()
                        .min_by(|&&a, &&b| patches[a as usize].1.total_cmp(&patches[b as usize].1))
                        .copied()
                        .unwrap_or(f as u32);
                    patches[best as usize].0
                })
                .collect()
        });
        let normals: Vec<Vec3> = pooled(|| {
            (0..count)
                .into_par_iter()
                .map_init(Found::default, |found, f| {
                    if stop.is_set() {
                        return Vec3::ZERO;
                    }
                    let found = faces.around(f, reach, found);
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
                .collect()
        });
        stop.check()?;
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
        stop.check()?;
        let centres: Vec<Vec3> = pooled(|| (0..count).into_par_iter().map(|f| centre_of(mesh, f)).collect());
        let moved: Vec<Vec3> = pooled(|| {
            mesh.positions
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
                .collect()
        });
        mesh.positions = moved;
    }
    Ok(())
}

/// The least angle, in degrees, between the two sides of a crease: that of
/// a hard edge.
const CREASE_ANGLE: f64 = 30.0;
/// How far a face may turn from a side, in degrees, and count as on it.
const ON_SIDE_ANGLE: f64 = 15.0;

/// How many vertices before and after a point of a crease its way is read
/// over.
const WAY: usize = 3;

/// A vertex beside a crease of the smoothed forms.
#[derive(Clone, Copy)]
struct Beside {
    /// The point of the crease nearest to the vertex: where the planes of
    /// the two sides meet, or the three of a corner.
    on_crease: Vec3,
    /// How far the vertex is from it.
    reach: f64,
    /// Whether that point is a corner, where three sides meet.
    corner: bool,
}

/// The forms with their creases sharp. The filter leaves a crease the
/// triangles do not run along as a band one triangle wide turned halfway:
/// two folds of half the angle side by side, each read as a hard edge, or
/// a fold that zigzags. Moving vertices onto the crease cannot mend that:
/// the edges still cross it. So the creases are read, each as the line
/// where the planes of its two sides meet; they are cut into the forms as
/// lines of edges, as a guide curve is into the work mesh; and the forms
/// are remeshed once more, on their shape with the bands folded sharp, the
/// lines held on the creases.
fn sharpened(mesh: TriMesh, held: &[bool], detail: f64, borders: &[[Vec3; 3]], stop: &Stop) -> Result<TriMesh> {
    let beside = creases_of(&mesh, held, detail, stop);
    stop.check()?;
    let (curves, corners) = crease_curves(&mesh, &beside, detail, stop)?;
    if curves.is_empty() {
        return Ok(mesh);
    }
    // The shape with its bands folded sharp: each vertex beside a crease on
    // it. Its triangles across a band are flat, and only stand for where
    // the surface is.
    let mut sharp = mesh.clone();
    for (v, beside) in beside.iter().enumerate() {
        if let Some(beside) = beside {
            sharp.positions[v] = beside.on_crease;
        }
    }
    let normals_of = |mesh: &TriMesh| -> Vec<Vec3> {
        (0..mesh.triangles.len()).map(|f| mesh.area_vector(f).normalize_or_zero()).collect()
    };
    let (smooth_surface, smooth_normals) = (Bvh::build(&mesh), normals_of(&mesh));
    let (sharp_surface, sharp_normals) = (Bvh::build(&sharp), normals_of(&sharp));
    // The lines of the first remesh: its borders, and the edges of the
    // large faces held.
    stop.check()?;
    let mut lines = borders_of(&mesh);
    for tri in &mesh.triangles {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            if a < b && held[a as usize] && held[b as usize] {
                lines.push([a, b]);
            }
        }
    }
    let mut dynamic = DynamicMesh::new(&mesh, &lines);
    for (v, &h) in held.iter().enumerate() {
        if h {
            dynamic.pin(v as u32);
        }
    }
    stop.check()?;
    imprint(&mut dynamic, &smooth_surface, &smooth_normals, &curves, stop);
    stop.check()?;
    meet_at_corners(&mut dynamic, &corners, detail, stop)?;
    let edge = detail / 3.0;
    weld_ends(&mut dynamic, edge);
    let mut segments = borders.to_vec();
    for curve in &curves {
        segments.extend(curve.points.windows(2).map(|pair| [pair[0], pair[1], pair[1]]));
    }
    let features = Bvh::from_triangles(segments);
    let target = isotropic::Target { surface: &sharp_surface, face_normals: &sharp_normals, features: Some(&features) };
    let most = MOST_TRIANGLES * mesh.triangles.len();
    isotropic::remesh(&mut dynamic, &target, edge, Isotropic::default().iterations, most, None, stop);
    stop.check()?;
    // The lines relaxed onto the creases: a line that runs on past the end
    // of its crease has its vertices there all brought onto that end.
    weld_ends(&mut dynamic, edge);
    Ok(dynamic.finish_pinned().0)
}

/// For each vertex beside a crease of `mesh`, where the crease is: one
/// whose faces round it lie on two planes, apart by a hard edge at least,
/// or three at a corner, some of its own faces off its side. A vertex
/// whose faces all lie on one side is a row away from the crease.
fn creases_of(mesh: &TriMesh, held: &[bool], detail: f64, stop: &Stop) -> Vec<Option<Beside>> {
    let count = mesh.triangles.len();
    let normals: Vec<Vec3> = (0..count).map(|f| mesh.area_vector(f).normalize_or_zero()).collect();
    let centres: Vec<Vec3> = (0..count).map(|f| centre_of(mesh, f)).collect();
    let mut around_vertex: Vec<Vec<u32>> = vec![Vec::new(); mesh.positions.len()];
    for (f, triangle) in mesh.triangles.iter().enumerate() {
        for &v in triangle {
            around_vertex[v as usize].push(f as u32);
        }
    }
    let crease = CREASE_ANGLE.to_radians().cos();
    let on_side = ON_SIDE_ANGLE.to_radians().cos();
    pooled(|| {
        (0..mesh.positions.len())
            .into_par_iter()
            .map(|v| {
                let p = mesh.positions[v];
                if stop.is_set() || held[v] || around_vertex[v].is_empty() {
                    return None;
                }
                // The faces of the two rings round the vertex.
                let mut faces: Vec<u32> = Vec::new();
                for &f in &around_vertex[v] {
                    for &w in &mesh.triangles[f as usize] {
                        for &g in &around_vertex[w as usize] {
                            if !faces.contains(&g) {
                                faces.push(g);
                            }
                        }
                    }
                }
                let mean = faces.iter().fold(Vec3::ZERO, |sum, &f| sum + normals[f as usize]).normalize_or_zero();
                let farthest = |from: &dyn Fn(Vec3) -> f64| {
                    faces.iter().map(|&f| normals[f as usize]).min_by(|a, b| from(*a).total_cmp(&from(*b)))
                };
                // Seeds of the sides: the face that turns most from the mean,
                // then the one that turns most from it.
                let first = farthest(&|n| n.dot(mean))?;
                let second = farthest(&|n| n.dot(first))?;
                if first.dot(second) > crease {
                    return None;
                }
                let mut seeds = vec![first, second];
                // A third side, out of the plane of the first two: a corner.
                let across = first.cross(second).normalize_or_zero();
                if let Some(third) = farthest(&|n| n.dot(first).max(n.dot(second)))
                    && third.dot(first).max(third.dot(second)) < crease
                    && third.dot(across).abs() > 0.35
                {
                    seeds.push(third);
                }
                // Each side as a plane: the mean normal and offset of its faces.
                let mut planes = Vec::new();
                for seed in &seeds {
                    let side: Vec<usize> =
                        faces.iter().map(|&f| f as usize).filter(|&f| normals[f].dot(*seed) > on_side).collect();
                    if side.len() < 2 {
                        return None;
                    }
                    let normal = side.iter().fold(Vec3::ZERO, |sum, &f| sum + normals[f]).normalize_or_zero();
                    let offset = side.iter().map(|&f| normal.dot(centres[f])).sum::<f64>() / side.len() as f64;
                    planes.push((normal, offset));
                }
                let on_crease = match planes[..] {
                    [(n1, d1), (n2, d2)] => {
                        // The point of the line where the planes meet nearest to p.
                        let direction = n1.cross(n2);
                        let squared = direction.length_squared();
                        if squared < 1e-12 {
                            return None;
                        }
                        let on_line = (n2.cross(direction) * d1 + direction.cross(n1) * d2) / squared;
                        on_line + direction * (direction.dot(p - on_line) / squared)
                    }
                    [(n1, d1), (n2, d2), (n3, d3)] => {
                        let det = n1.dot(n2.cross(n3));
                        if det.abs() < 1e-6 {
                            return None;
                        }
                        (n2.cross(n3) * d1 + n3.cross(n1) * d2 + n1.cross(n2) * d3) / det
                    }
                    _ => return None,
                };
                let reach = on_crease.distance(p);
                if reach > 0.5 * detail {
                    return None;
                }
                let side =
                    planes.iter().min_by(|a, b| (a.0.dot(p) - a.1).abs().total_cmp(&(b.0.dot(p) - b.1).abs()))?.0;
                if around_vertex[v].iter().all(|&f| normals[f as usize].dot(side) > on_side) {
                    return None;
                }
                Some(Beside { on_crease, reach, corner: planes.len() == 3 })
            })
            .collect()
    })
}

/// The creases of `mesh` as curves, from the vertices beside them: the
/// edges between two such vertices, the tree of those that keeps the
/// nearest to the creases (a minimum spanning forest, an edge costing its
/// length and how far its ends are from the crease), its branches shorter
/// than `detail` cut off; each run of it between two ends or forks is a
/// curve, along the points of the creases its vertices are beside.
fn crease_curves(
    mesh: &TriMesh,
    beside: &[Option<Beside>],
    detail: f64,
    stop: &Stop,
) -> Result<(Vec<GuideCurve>, Vec<Vec3>)> {
    let n = mesh.positions.len();
    let mut edges: Vec<(f64, u32, u32)> = Vec::new();
    let mut seen: HashSet<(u32, u32)> = HashSet::new();
    for tri in &mesh.triangles {
        for k in 0..3 {
            let (a, b) = (tri[k].min(tri[(k + 1) % 3]), tri[k].max(tri[(k + 1) % 3]));
            if let (Some(x), Some(y)) = (beside[a as usize], beside[b as usize])
                && seen.insert((a, b))
            {
                let length = mesh.positions[a as usize].distance(mesh.positions[b as usize]);
                edges.push((length + x.reach + y.reach, a, b));
            }
        }
    }
    edges.sort_by(|x, y| x.0.total_cmp(&y.0));
    // Kruskal, with the sets as a forest of parents.
    let mut parent: Vec<u32> = (0..n as u32).collect();
    fn root(parent: &mut [u32], mut v: u32) -> u32 {
        while parent[v as usize] != v {
            parent[v as usize] = parent[parent[v as usize] as usize];
            v = parent[v as usize];
        }
        v
    }
    let mut tree: Vec<Vec<u32>> = vec![Vec::new(); n];
    for &(_, a, b) in &edges {
        let (ra, rb) = (root(&mut parent, a), root(&mut parent, b));
        if ra != rb {
            parent[ra as usize] = rb;
            tree[a as usize].push(b);
            tree[b as usize].push(a);
        }
    }
    let length = |a: u32, b: u32| mesh.positions[a as usize].distance(mesh.positions[b as usize]);
    // From `from`, its first step `next`, the run up to the first vertex
    // that is not on the way through: an end or a fork.
    let run = |tree: &[Vec<u32>], from: u32, next: u32| -> Vec<u32> {
        let mut path = vec![from, next];
        while tree[*path.last().unwrap() as usize].len() == 2 {
            let (last, before) = (path[path.len() - 1], path[path.len() - 2]);
            let ahead = tree[last as usize].iter().copied().find(|&w| w != before).unwrap();
            if ahead == from {
                break;
            }
            path.push(ahead);
        }
        path
    };
    let cut = |tree: &mut [Vec<u32>], path: &[u32]| {
        for pair in path.windows(2) {
            tree[pair[0] as usize].retain(|&w| w != pair[1]);
            tree[pair[1] as usize].retain(|&w| w != pair[0]);
        }
    };
    // The branches shorter than the detail cut off, ends of the tree first.
    loop {
        stop.check()?;
        let mut changed = false;
        for leaf in 0..n as u32 {
            if tree[leaf as usize].len() != 1 {
                continue;
            }
            let path = run(&tree, leaf, tree[leaf as usize][0]);
            let long: f64 = path.windows(2).map(|pair| length(pair[0], pair[1])).sum();
            let end = *path.last().unwrap();
            let to_fork = tree[end as usize].len() >= 3;
            if long < detail && (to_fork || tree[end as usize].len() <= 1) {
                cut(&mut tree, &path);
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }
    // The corners: the points where three sides meet, those beside one
    // vertex and another a hair apart made one.
    let mut corners: Vec<(Vec3, usize)> = Vec::new();
    for beside in beside.iter().flatten().filter(|beside| beside.corner) {
        stop.check()?;
        match corners.iter_mut().find(|(at, _)| at.distance(beside.on_crease) < 0.5 * detail) {
            Some((at, count)) => {
                *at = (*at * *count as f64 + beside.on_crease) / (*count + 1) as f64;
                *count += 1;
            }
            None => corners.push((beside.on_crease, 1)),
        }
    }
    let corners: Vec<Vec3> = corners.into_iter().map(|(at, _)| at).collect();
    // Each run between two ends or forks, a curve.
    let mut curves = Vec::new();
    let mut done: HashSet<(u32, u32)> = HashSet::new();
    for start in 0..n as u32 {
        stop.check()?;
        if tree[start as usize].is_empty() || tree[start as usize].len() == 2 {
            continue;
        }
        for &next in &tree[start as usize] {
            if done.contains(&(start.min(next), start.max(next))) {
                continue;
            }
            let path = run(&tree, start, next);
            for pair in path.windows(2) {
                done.insert((pair[0].min(pair[1]), pair[0].max(pair[1])));
            }
            // The points of the crease, those that would go back on the way
            // left out: two vertices across a band are beside the same
            // stretch of it. The way is read a few vertices before and
            // after, over the zigzag of the path across the band.
            let on: Vec<Vec3> = path.iter().map(|&v| beside[v as usize].unwrap().on_crease).collect();
            let mut points: Vec<Vec3> = vec![on[0]];
            for i in 1..on.len() {
                let way = on[(i + WAY).min(on.len() - 1)] - on[i.saturating_sub(WAY)];
                let last = *points.last().unwrap();
                if (on[i] - last).dot(way) > 0.0 || i == on.len() - 1 {
                    points.push(on[i]);
                }
            }
            // A crease reads badly by a corner, its faces round it on three
            // sides: its end there, within the detail, taken on to it.
            for end in [0, points.len() - 1] {
                if let Some(&corner) = corners
                    .iter()
                    .filter(|corner| corner.distance(points[end]) < detail)
                    .min_by(|a, b| a.distance(points[end]).total_cmp(&b.distance(points[end])))
                    && corner.distance(points[end]) > 1e-9
                {
                    if end == 0 {
                        points.insert(0, corner);
                    } else {
                        points.push(corner);
                    }
                }
            }
            if points.len() >= 2 {
                curves.push(GuideCurve { points, closed: false, sharp: true, free: true });
            }
        }
    }
    Ok((curves, corners))
}

/// Joins the creases that end at a corner. A curve is cut into the mesh
/// where it crosses edges, its end at the last edge it crosses: three
/// creases cut up to a corner stop each at a vertex of its own, a small
/// triangle of folds between them. The ends by each corner are joined, by
/// the shortest way along edges, to the one nearest the corner, which goes
/// onto it.
fn meet_at_corners(mesh: &mut DynamicMesh, corners: &[Vec3], detail: f64, stop: &Stop) -> Result<()> {
    let ends: Vec<u32> = (0..mesh.vertex_count() as u32)
        .filter(|&v| mesh.is_live_vertex(v) && !mesh.is_pinned(v) && mesh.feature_degree(v) != 2)
        .filter(|&v| mesh.feature_degree(v) > 0)
        .collect();
    for &corner in corners {
        stop.check()?;
        let mut near: Vec<u32> =
            ends.iter().copied().filter(|&v| mesh.positions[v as usize].distance(corner) < detail).collect();
        if near.is_empty() {
            continue;
        }
        near.sort_by(|&a, &b| {
            mesh.positions[a as usize].distance(corner).total_cmp(&mesh.positions[b as usize].distance(corner))
        });
        let hub = near[0];
        let mut touched = vec![hub];
        for &end in &near[1..] {
            if mesh.feature_degree(end) != 1 {
                continue;
            }
            let Some(path) = shortest_way(mesh, end, hub, 2.0 * detail) else { continue };
            for pair in path.windows(2) {
                mesh.mark_feature(pair[0], pair[1]);
            }
            touched.extend(path);
        }
        if mesh.move_keeps_orientation(hub, corner, u32::MAX) {
            mesh.positions[hub as usize] = corner;
        }
        for v in touched {
            mesh.refresh_corner(v);
        }
    }
    Ok(())
}

/// The shortest way from `from` to `to` along edges of `mesh`, through
/// vertices no farther than `reach` from `to`; `None` if there is none.
fn shortest_way(mesh: &DynamicMesh, from: u32, to: u32, reach: f64) -> Option<Vec<u32>> {
    use std::cmp::Reverse;
    use std::collections::{BinaryHeap, HashMap};
    let goal = mesh.positions[to as usize];
    let mut best: HashMap<u32, (f64, u32)> = HashMap::from([(from, (0.0, from))]);
    let mut queue = BinaryHeap::from([(Reverse(0u64), from)]);
    while let Some((Reverse(_), v)) = queue.pop() {
        if v == to {
            let mut path = vec![to];
            while *path.last().unwrap() != from {
                path.push(best[path.last().unwrap()].1);
            }
            path.reverse();
            return Some(path);
        }
        let here = best[&v].0;
        for w in mesh.neighbors(v) {
            let p = mesh.positions[w as usize];
            if p.distance(goal) > reach {
                continue;
            }
            let cost = here + p.distance(mesh.positions[v as usize]);
            if best.get(&w).is_none_or(|&(known, _)| cost < known) {
                best.insert(w, (cost, v));
                queue.push((Reverse(cost.to_bits()), w));
            }
        }
    }
    None
}

/// Makes one of the ends of lines a hair apart. Creases cut in one after
/// the other can stop each at a vertex of its own next to the other's,
/// both held as corners: the sliver between them can then neither be
/// collapsed nor flipped, and folds; or at the very same point, a
/// triangle with no area. Each end or fork of a line goes into a vertex of
/// a line next to it, nearer than half of `edge`. And any other vertex goes
/// into one next to it nearer than a tenth of `edge`, of a line if it is on
/// one: a line run on past the end of its crease has its vertices all
/// brought onto that end, and the shape the forms are remeshed on has its
/// bands folded into flat triangles, whose corners several vertices can be
/// brought onto.
fn weld_ends(mesh: &mut DynamicMesh, edge: f64) {
    loop {
        let mut welded = 0;
        for v in 0..mesh.vertex_count() as u32 {
            let degree = mesh.feature_degree(v);
            if !mesh.is_live_vertex(v) {
                continue;
            }
            let reach = if degree == 1 || degree > 2 { 0.5 * edge } else { 0.1 * edge };
            let p = mesh.positions[v as usize];
            let Some(to) = mesh
                .neighbors(v)
                .into_iter()
                .filter(|&w| {
                    (degree == 0 || mesh.feature_degree(w) > 0) && mesh.positions[w as usize].distance(p) < reach
                })
                .find(|&w| mesh.can_weld(v, w))
            else {
                continue;
            };
            let at = mesh.positions[to as usize];
            mesh.collapse(v, to, at);
            mesh.refresh_corner(to);
            for w in mesh.feature_neighbors(to) {
                mesh.refresh_corner(w);
            }
            welded += 1;
        }
        if welded == 0 {
            break;
        }
    }
}
