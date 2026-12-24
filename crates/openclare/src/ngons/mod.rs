//! Flat parts as n-gons: an output apart from the quads, for a mesh with
//! fewer faces that subdivides the same.
//!
//! A face of many sides subdivides as the quads it stands for when it is
//! flat, cut off from the rest of the surface by sharp edges, and seen
//! whole from the middle of its corners, where the subdivision puts its
//! point, with room to spare: the subdivision then makes nothing but
//! points of its plane, inside its outline. A convex face always is. So the quads of a flat part of the mesh are merged where all
//! three hold:
//!
//! - the part is everything a walk across the edges reaches without
//!   crossing a full crease or leaving the mesh, and all of it lies in one
//!   plane. A flat that runs into a curve without a fold between them is
//!   left as quads, the whole part;
//! - if one face can stand for the part, it becomes that face: the face
//!   of a cube, an L. Otherwise its quads are merged two faces at a time
//!   as long as a face can stand for the two: the part round a hole comes
//!   out as sectors. A face can when it is convex or, if it is not, when
//!   its subdivision, made here in its plane, does not fold (see
//!   [`plane::subdivides`]);
//! - nothing is merged across an edge the report has something to say of
//!   (a guide curve, a border between two groups).
//!
//! Before that, the flat parts one face can stand for, the cap of a
//! cylinder say, are taken out of the input, so that the chain does not
//! mesh them at all, and the border it leaves there is closed by one face
//! (see [`FlatNgons::open`]).
//!
//! The vertices of the outline are all kept, those on a straight side too:
//! the faces across the crease use them. The vertices left between two
//! merged faces, with nothing but these two faces round them, are removed.
//!
//! Every edge of a merged face that has a face on its other side is a full
//! crease of the result, those between two faces of the same flat part as
//! well: in a plane a crease changes nothing of the shape, and without it
//! the subdivision pulls the line between two large faces towards the
//! middle of each, out of the part where it is not convex.
//!
//! A vertex where three creases meet does not move when the mesh is
//! subdivided, and one on a crease slides along it. So where a part is cut
//! in several faces, a cut must not end on a crease that bends, the rim of
//! a round hole say, or the rim would keep a corner there: the quads that
//! touch such a rim are left as they are.

mod merging;
mod opening;
mod plane;

use std::collections::{BTreeMap, HashMap};

use crate::creases::Crease;
use crate::math::Vec3;
use crate::mesh::PolyMesh;
use merging::Merging;
pub use opening::Opened;
use plane::Plane;

#[derive(Clone, Debug)]
pub struct FlatNgons {
    /// How far from its plane a vertex of a flat part may lie, as a share
    /// of the diagonal of the mesh.
    pub flatness: f64,
    /// Least crease weight that cuts a flat part off from its neighbours.
    pub sharp: f64,
    /// Least turn of a crease at a vertex, in degrees, for it to bend
    /// there; and of an outline for it not to be convex.
    pub bend: f64,
}

impl Default for FlatNgons {
    fn default() -> Self {
        Self { flatness: 1e-4, sharp: 0.999, bend: 0.1 }
    }
}

/// What [`FlatNgons::merge`] made of a mesh.
#[derive(Clone, Debug, Default)]
pub struct Merged {
    pub mesh: PolyMesh,
    /// The vertex of `mesh` each vertex of the mesh merged became,
    /// `u32::MAX` for those removed.
    pub vertices: Vec<u32>,
    /// A face of the mesh merged that each face of `mesh` is, or is made
    /// of.
    pub faces: Vec<u32>,
    /// Whether each face of `mesh` was made by merging others.
    pub made: Vec<bool>,
}

type Edge = (u32, u32);

fn key(a: u32, b: u32) -> Edge {
    (a.min(b), a.max(b))
}

fn steps(face: &[u32]) -> impl Iterator<Item = Edge> + '_ {
    (0..face.len()).map(|k| (face[k], face[(k + 1) % face.len()]))
}

/// The one loop the directed edges make, each vertex met once, if they do.
fn single_loop(edges: &[Edge]) -> Option<Vec<u32>> {
    let mut next = HashMap::with_capacity(edges.len());
    for &(a, b) in edges {
        if next.insert(a, b).is_some() {
            return None;
        }
    }
    let start = edges.first()?.0;
    let mut outline = vec![start];
    let mut at = *next.get(&start)?;
    while at != start {
        if outline.len() > edges.len() {
            return None;
        }
        outline.push(at);
        at = *next.get(&at)?;
    }
    (outline.len() == edges.len() && outline.len() >= 3).then_some(outline)
}

impl FlatNgons {
    /// `mesh` with the quads of its flat parts merged. `creases` are those
    /// of the mesh, and nothing is merged across the edges of `held`, nor
    /// between two faces of different `groups` (one per face, or none).
    pub fn merge(&self, mesh: &PolyMesh, creases: &[Crease], held: &[[u32; 2]], groups: &[u32]) -> Merged {
        let mut merging = Merging::new(self, mesh, creases, held, groups);
        for part in 0..merging.parts.len() {
            merging.merge_part(part);
        }
        merging.send_back_parts_that_fold(mesh);
        merging.into_merged()
    }

    /// The plane of the faces, if they all lie in one and face the same
    /// way.
    fn plane_of(&self, positions: &[Vec3], faces: &[Vec<u32>], members: &[usize], tolerance: f64) -> Option<Plane> {
        let facing = |f: usize| -> Vec3 {
            let face = &faces[f];
            let first = positions[face[0] as usize];
            (1..face.len() - 1)
                .map(|k| (positions[face[k] as usize] - first).cross(positions[face[k + 1] as usize] - first))
                .sum()
        };
        let normal = members.iter().map(|&f| facing(f)).sum::<Vec3>().try_normalize()?;
        let corners = || members.iter().flat_map(|&f| faces[f].iter().map(|&v| positions[v as usize]));
        let origin = corners().sum::<Vec3>() / corners().count() as f64;
        let flat = corners().all(|p| (p - origin).dot(normal).abs() <= tolerance)
            && members.iter().all(|&f| facing(f).dot(normal) > 0.0);
        flat.then(|| Plane::new(origin, normal))
    }
}

/// `mesh` with its flat parts as n-gons, and what `report` says of it said
/// of the result.
pub(crate) fn flat_parts(mesh: &PolyMesh, report: &mut crate::pipeline::Report) -> PolyMesh {
    let mut held = report.hard_edges.clone();
    held.extend(&report.guide_edges);
    held.extend(&report.sharp_curve_edges);
    held.extend(report.curve_edges.iter().map(|&(edge, _)| edge));
    let done = FlatNgons::default().merge(mesh, &report.creases, &held, &report.face_groups);

    // A pole whose vertex is gone is no longer one.
    let nearest = |p: Vec3| {
        (0..mesh.positions.len())
            .min_by(|&a, &b| mesh.positions[a].distance_squared(p).total_cmp(&mesh.positions[b].distance_squared(p)))
    };
    report.poles.retain(|pole| nearest(pole.position).is_none_or(|v| done.vertices[v] != u32::MAX));

    let carried = |[a, b]: [u32; 2]| -> Option<[u32; 2]> {
        let edge = [done.vertices[a as usize], done.vertices[b as usize]];
        (!edge.contains(&u32::MAX)).then_some(edge)
    };
    for edges in [&mut report.hard_edges, &mut report.guide_edges, &mut report.sharp_curve_edges] {
        *edges = edges.iter().filter_map(|&edge| carried(edge)).collect();
    }
    report.curve_edges = report.curve_edges.iter().filter_map(|&(edge, curve)| Some((carried(edge)?, curve))).collect();
    report.creases = report.creases.iter().filter_map(|&(edge, weight)| Some((carried(edge)?, weight))).collect();
    // A full crease all round each face made, but where the mesh ends.
    let uses = done.mesh.edge_uses();
    let mut round: BTreeMap<Edge, ()> = BTreeMap::new();
    for (face, _) in done.mesh.faces.iter().zip(&done.made).filter(|(_, made)| **made) {
        round.extend(steps(face).map(|(a, b)| (key(a, b), ())).filter(|(edge, ())| uses[edge] == 2));
    }
    for ([a, b], weight) in &mut report.creases {
        if round.remove(&key(*a, *b)).is_some() {
            *weight = 1.0;
        }
    }
    report.creases.extend(round.into_keys().map(|(a, b)| ([a, b], 1.0)));
    if !report.face_groups.is_empty() {
        report.face_groups = done.faces.iter().map(|&f| report.face_groups[f as usize]).collect();
    }
    report.merged_faces += done.made.iter().filter(|made| **made).count();
    report.stats = done.mesh.stats();
    done.mesh
}

#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use super::plane::subdivides;
    use super::*;
    use crate::mesh::primitives::{blocks_quads, cube_quads, plane_quads};

    /// A full crease on every edge whose two faces do not face the same
    /// way.
    fn folds(mesh: &PolyMesh) -> Vec<Crease> {
        let facing = |face: &Vec<u32>| {
            let at = |k: usize| mesh.positions[face[k] as usize];
            (1..face.len() - 1).map(|k| (at(k) - at(0)).cross(at(k + 1) - at(0))).sum::<Vec3>().normalize()
        };
        let mut sides: BTreeMap<Edge, Vec<Vec3>> = BTreeMap::new();
        for face in &mesh.faces {
            for (a, b) in steps(face) {
                sides.entry(key(a, b)).or_default().push(facing(face));
            }
        }
        sides
            .into_iter()
            .filter(|(_, n)| n.len() == 2 && n[0].dot(n[1]) < 0.9)
            .map(|((a, b), _)| ([a, b], 1.0))
            .collect()
    }

    #[test]
    fn a_flat_sheet_is_one_face_with_every_vertex_of_its_border() {
        let done = FlatNgons::default().merge(&plane_quads(5), &[], &[], &[]);
        assert_eq!(done.mesh.faces.len(), 1);
        assert_eq!((done.mesh.faces[0].len(), done.mesh.positions.len()), (20, 20));
    }

    #[test]
    fn a_cube_is_six_faces_and_keeps_the_vertices_of_its_edges() {
        let cube = cube_quads(4);
        let done = FlatNgons::default().merge(&cube, &folds(&cube), &[], &[]);
        assert_eq!(done.mesh.faces.len(), 6);
        assert!(done.mesh.faces.iter().all(|face| face.len() == 16));
        // 8 corners and 3 vertices inside each of the 12 edges.
        assert_eq!(done.mesh.positions.len(), 8 + 12 * 3);
        assert_eq!(done.mesh.stats().euler_characteristic(), 2);
    }

    #[test]
    fn without_creases_a_cube_is_left_as_it_is() {
        let cube = cube_quads(4);
        let done = FlatNgons::default().merge(&cube, &[], &[], &[]);
        assert_eq!((done.mesh.faces.len(), done.made.contains(&true)), (cube.faces.len(), false));
    }

    #[test]
    fn a_crease_that_is_not_full_does_not_cut_a_part_off() {
        let cube = cube_quads(4);
        let soft: Vec<Crease> = folds(&cube).into_iter().map(|(edge, _)| (edge, 0.5)).collect();
        let done = FlatNgons::default().merge(&cube, &soft, &[], &[]);
        assert!(!done.made.contains(&true));
    }

    #[test]
    fn an_l_is_one_face_where_that_subdivides_and_two_rectangles_where_not() {
        // Three cubes in an L: the middle of the corners of an L-shaped
        // face is too close to its inward corner, and it is cut in two.
        let block = blocks_quads(&[[0, 0, 0], [1, 0, 0], [0, 1, 0]], 3);
        let done = FlatNgons::default().merge(&block, &folds(&block), &[], &[]);
        assert_eq!(done.mesh.faces.len(), 6 + 2 * 2);
        assert_eq!(done.mesh.stats().euler_characteristic(), 2);
        assert_eq!(done.mesh.stats().non_manifold_edges, 0);
        // No vertex is left away from the creases.
        let creased: HashSet<u32> = folds(&done.mesh).iter().flat_map(|(edge, _)| *edge).collect();
        assert_eq!(done.mesh.positions.len(), creased.len());
    }

    #[test]
    fn the_subdivision_of_a_face_is_followed_in_its_plane() {
        let free = |points: &[(f64, f64)]| subdivides(points, &vec![false; points.len()], 3);
        let held = |points: &[(f64, f64)]| subdivides(points, &vec![true; points.len()], 3);
        // A square, and an L wide enough for the middle of its corners to be
        // well inside it.
        let square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)];
        let l = [(0.0, 0.0), (3.0, 0.0), (3.0, 2.0), (2.0, 2.0), (2.0, 3.0), (0.0, 3.0)];
        assert_eq!([free(&square), held(&square), free(&l)], [true; 3]);
        // With so few corners, and the inward one held where it is, the
        // same L folds.
        assert!(!held(&l));
        // The L of three squares: that middle is its inward corner itself.
        let thin = [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0), (1.0, 2.0), (0.0, 2.0)];
        assert_eq!([free(&thin), held(&thin)], [false; 2]);
        // A U: the middle of its corners is in the gap between its arms.
        let u = [(0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (2.0, 3.0), (2.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0)];
        assert!(!free(&u) && !held(&u));
        // Turning the other way is no face at all.
        let mut back = square;
        back.reverse();
        assert!(!free(&back));
    }

    #[test]
    fn a_face_with_an_edge_seen_from_behind_is_refused() {
        // A face of the bench model `part` (#331), in hundredths: the middle
        // of its corners, below its lower side, sees an edge of that side
        // from behind. Each quad of its subdivision keeps the right way
        // round, and some fold on themselves.
        let face = [
            (49, -2),
            (55, -2),
            (55, 3),
            (-38, 5),
            (-44, 5),
            (-44, 1),
            (-38, 1),
            (-27, 0),
            (-10, -1),
            (-5, -2),
            (1, -2),
            (6, -2),
            (12, -2),
            (28, -2),
        ];
        let face = face.map(|(x, y)| (x as f64, y as f64));
        assert!(!subdivides(&face, &[true; 14], 3));
        assert!(!subdivides(&face, &[false; 14], 3));
    }

    #[test]
    fn nothing_is_merged_across_a_held_edge_or_two_groups() {
        let sheet = plane_quads(4);
        // The line of edges at x = 0, from border to border.
        let held: Vec<[u32; 2]> = (0..4).map(|j| [j * 5 + 2, (j + 1) * 5 + 2]).collect();
        let done = FlatNgons::default().merge(&sheet, &[], &held, &[]);
        assert_eq!(done.mesh.faces.len(), 2);
        let groups: Vec<u32> = (0..16).map(|f| (f % 4 >= 2) as u32).collect();
        let done = FlatNgons::default().merge(&sheet, &[], &[], &groups);
        assert_eq!(done.mesh.faces.len(), 2);
        assert_ne!(groups[done.faces[0] as usize], groups[done.faces[1] as usize]);
    }

    #[test]
    fn the_caps_of_a_cylinder_are_taken_out_and_all_of_a_cube() {
        let cylinder = crate::mesh::primitives::cylinder(12);
        let opened = FlatNgons::default().open(&cylinder, 30.0, None).unwrap();
        assert_eq!(opened.lids.len(), 2);
        // Left: the side, open at both ends, every vertex of it kept.
        assert!(opened.mesh.positions.len() < cylinder.positions.len());
        assert!(
            opened.triangles.iter().all(|&t| { cylinder.corners(t as usize).iter().any(|p| p.z.abs() < 1.0 - 1e-9) })
        );
        assert_eq!(opened.vertices.len(), opened.mesh.positions.len());
        // A cube is nothing but such parts: nothing is left for the chain,
        // and its faces are closed from its corners alone.
        let cube = FlatNgons::default().open(&cube_quads(4).triangulated(), 30.0, None).unwrap();
        assert_eq!((cube.lids.len(), cube.mesh.triangles.len()), (6, 0));
        let mut report = crate::pipeline::Report::default();
        let closed = cube.close(PolyMesh::default(), &mut report).unwrap();
        assert_eq!((closed.positions.len(), closed.faces.len(), report.creases.len()), (8, 6, 12));
        assert!(closed.faces.iter().all(|face| face.len() == 4));
        assert_eq!((closed.stats().euler_characteristic(), closed.stats().boundary_edges), (2, 0));
        // Two groups on a cap: it is left in.
        let groups: Vec<u32> = (0..cylinder.triangles.len() as u32).map(|t| t % 2).collect();
        assert!(FlatNgons::default().open(&cylinder, 30.0, Some(&groups)).is_none());
    }

    #[test]
    fn a_bent_sheet_is_left_as_quads() {
        let mut sheet = plane_quads(4);
        for p in &mut sheet.positions {
            p.z = 0.2 * p.x * p.x;
        }
        let done = FlatNgons::default().merge(&sheet, &[], &[], &[]);
        assert!(!done.made.contains(&true));
    }
}
