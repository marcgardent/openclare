//! Stitching a triangle mesh where it was torn apart: borders that
//! coincide welded, and the faces round an edge with more than two taken
//! apart into sheets. See [`TriMesh::stitched`].

use std::collections::{HashMap, HashSet};

use super::TriMesh;
use crate::math::{INVALID, Vec3};

/// Two faces round an edge that has more than two go on from one another,
/// and stay joined, when they leave it in directions opposed to within the
/// angle this is the cosine of (45 degrees).
const STRAIGHT_ON: f64 = 0.7;

/// A mesh mended by [`TriMesh::stitched`], and what was done to it.
#[derive(Clone, Debug)]
pub struct Mended {
    pub mesh: TriMesh,
    /// The vertex of the mesh as it was each vertex of this one comes from.
    pub vertex_was: Vec<u32>,
    /// The same for the triangles.
    pub triangle_was: Vec<u32>,
    /// Vertices of torn borders welded into another at the same place.
    pub welded: usize,
    /// Edges with more than two faces, whose faces were taken apart there.
    pub taken_apart: usize,
}

/// An edge by its two vertices, the smaller first.
type Edge = (u32, u32);
/// A side of a triangle kept, by its two corners, numbered three a
/// triangle.
type Side = (u32, u32);
/// A triangle kept: the one of the mesh it was, and its vertices once
/// welded.
type Kept = (u32, [u32; 3]);

fn key(a: u32, b: u32) -> Edge {
    (a.min(b), a.max(b))
}

impl TriMesh {
    /// The mesh with its open borders stitched where they coincide: what a
    /// modifier that splits edges for shading, or a format that writes each
    /// face with vertices of its own, tore apart. With it come the vertex
    /// of this mesh each of its vertices was, and the triangle of this mesh
    /// each of its triangles was. `None` if there was nothing to mend: a mesh
    /// is only touched for a defect it is found to have, borders that
    /// coincide or an edge with more than two faces.
    ///
    /// Only vertices on an open border are welded: inside a closed shell
    /// there is nothing to stitch. And a weld that would leave an edge with
    /// more than two faces is not made: three sheets that meet along a line
    /// are better left as three.
    ///
    /// Where the mesh itself has an edge with more than two faces, the
    /// faces that go straight on from one another across it stay joined, as
    /// the one sheet they are, and the others are taken apart along it,
    /// each keeping the edge as a border of its own: what comes out is a
    /// surface everywhere, in more pieces if need be, where the mesh as it
    /// was could not be worked on at all. Two faces that go straight on are
    /// still kept apart where joining them would join the sheets they come
    /// back to round the ends of the edge, and so leave all their faces on
    /// it: a flap folded over another, which is two sheets.
    pub fn stitched(&self) -> Option<Mended> {
        if self.is_closed_surface() {
            return None;
        }
        let own: Vec<u32> = (0..self.positions.len() as u32).collect();
        let remap = self.border_welds(&edge_uses(&self.triangles, &own));

        // The triangles kept, and their corners joined into vertices across
        // the edges that have two faces, and across those only: an edge with
        // more is left as a border of each of its faces.
        let kept: Vec<Kept> = (self.triangles.iter().enumerate())
            .map(|(f, tri)| (f as u32, tri.map(|v| remap[v as usize])))
            .filter(|&(_, [a, b, c])| a != b && b != c && c != a)
            .collect();
        let sides = sides_of(&kept);
        let mut corners =
            Corners { positions: &self.positions, kept: &kept, parent: (0..3 * kept.len() as u32).collect() };
        corners.join_across_pairs(&sides);
        corners.join_across_crowded(&sides);
        let (stitched, vertex_was, triangle_was) = corners.into_mesh();

        // Nothing welded, nothing dropped, nothing taken apart: the mesh is
        // whole as it is, and is better left with its own numbering.
        let whole =
            remap == own && kept.len() == self.triangles.len() && stitched.positions.len() == self.positions.len();
        let welded = remap.iter().zip(&own).filter(|(to, own)| to != own).count();
        let taken_apart = sides.values().filter(|faces| faces.len() > 2).count();
        (!whole).then_some(Mended { mesh: stitched, vertex_was, triangle_was, welded, taken_apart })
    }

    /// Whether every edge has its two faces and every vertex is in use: a
    /// closed surface, the common case and the largest meshes, told at once.
    fn is_closed_surface(&self) -> bool {
        let mut edges: Vec<Edge> =
            self.triangles.iter().flat_map(|&[a, b, c]| [key(a, b), key(b, c), key(c, a)]).collect();
        edges.sort_unstable();
        let in_pairs = edges.chunks(2).all(|pair| pair.len() == 2 && pair[0] == pair[1] && pair[0].0 != pair[0].1);
        let no_third = edges.chunks(2).zip(edges.chunks(2).skip(1)).all(|(pair, next)| pair[0] != next[0]);
        let mut used = vec![false; self.positions.len()];
        for &(a, b) in &edges {
            used[a as usize] = true;
            used[b as usize] = true;
        }
        in_pairs && no_third && used.iter().all(|&used| used)
    }

    /// Where each vertex goes once the vertices on an open border of
    /// `before` are welded into the first at the same place. A weld that
    /// gives an edge more faces than two, which it did not have, is undone,
    /// and the welds made again, up to four times.
    fn border_welds(&self, before: &HashMap<Edge, u32>) -> Vec<u32> {
        let mut welds = vec![false; self.positions.len()];
        for (&(a, b), _) in before.iter().filter(|&(_, &count)| count == 1) {
            welds[a as usize] = true;
            welds[b as usize] = true;
        }
        let mut remap: Vec<u32> = (0..self.positions.len() as u32).collect();
        for _ in 0..4 {
            remap = self.welded(&welds);
            let spoilt = spoilt(&self.triangles, &remap, before);
            if spoilt.is_empty() {
                break;
            }
            for v in 0..self.positions.len() {
                welds[v] &= !spoilt.contains(&remap[v]);
            }
        }
        remap
    }

    /// Where each vertex goes when those flagged in `welds` go to the first
    /// of them in the same cell of a grid far finer than the mesh.
    fn welded(&self, welds: &[bool]) -> Vec<u32> {
        let (min, max) =
            self.positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(lo, hi), &p| (lo.min(p), hi.max(p)));
        let cell = ((max - min).length() * 1e-9).max(f64::MIN_POSITIVE);
        let mut first_at: HashMap<[i64; 3], u32> = HashMap::new();
        (0..self.positions.len())
            .map(|v| {
                if !welds[v] {
                    return v as u32;
                }
                let at = ((self.positions[v] - min) / cell).round().to_array().map(|c| c as i64);
                *first_at.entry(at).or_insert(v as u32)
            })
            .collect()
    }
}

/// How many faces each edge has once the vertices go where `remap` sends
/// them; the triangles that this collapses count for none.
fn edge_uses(triangles: &[[u32; 3]], remap: &[u32]) -> HashMap<Edge, u32> {
    let mut uses: HashMap<Edge, u32> = HashMap::new();
    for tri in triangles {
        let [a, b, c] = tri.map(|v| remap[v as usize]);
        if a != b && b != c && c != a {
            for (a, b) in [(a, b), (b, c), (c, a)] {
                *uses.entry(key(a, b)).or_default() += 1;
            }
        }
    }
    uses
}

/// The vertices of the edges that have more faces than two once the
/// vertices go where `remap` sends them, and did not before.
fn spoilt(triangles: &[[u32; 3]], remap: &[u32], before: &HashMap<Edge, u32>) -> HashSet<u32> {
    let mut spoilt: HashSet<u32> = HashSet::new();
    for (&(a, b), _) in
        edge_uses(triangles, remap).iter().filter(|&(edge, &count)| count > 2 && !before.contains_key(edge))
    {
        spoilt.extend([a, b]);
    }
    spoilt
}

/// The sides of the triangles kept round each edge.
fn sides_of(kept: &[Kept]) -> HashMap<Edge, Vec<Side>> {
    let mut sides: HashMap<Edge, Vec<Side>> = HashMap::new();
    for (t, &(_, tri)) in kept.iter().enumerate() {
        for k in 0..3 {
            let corners = (3 * t as u32 + k, 3 * t as u32 + (k + 1) % 3);
            sides.entry(key(tri[k as usize], tri[(k as usize + 1) % 3])).or_default().push(corners);
        }
    }
    sides
}

/// The corners of the triangles kept, in disjoint sets: each set is to be
/// one vertex of the mesh stitched.
struct Corners<'a> {
    positions: &'a [Vec3],
    kept: &'a [Kept],
    parent: Vec<u32>,
}

impl Corners<'_> {
    fn find(&mut self, mut x: u32) -> u32 {
        let parent = &mut self.parent;
        while parent[x as usize] != x {
            parent[x as usize] = parent[parent[x as usize] as usize];
            x = parent[x as usize];
        }
        x
    }

    fn vertex_at(&self, corner: u32) -> u32 {
        self.kept[corner as usize / 3].1[corner as usize % 3]
    }

    /// Which way a face leaves its side `(a, b)`: towards its third
    /// corner, square to the side.
    fn leaves(&self, (a, b): Side) -> Vec3 {
        let third = 3 * (a / 3) + (3 - a % 3 - b % 3);
        let [from, to, apex] = [a, b, third].map(|corner| self.positions[self.vertex_at(corner) as usize]);
        let along = (to - from).normalize_or_zero();
        let across = apex - from;
        (across - along * across.dot(along)).normalize_or_zero()
    }

    /// Joins two faces across an edge: their corners at each end become
    /// one vertex, whichever way round each face has them.
    fn join(&mut self, (a, b): Side, (c, d): Side) {
        let (c, d) = if self.vertex_at(a) == self.vertex_at(c) { (c, d) } else { (d, c) };
        for (one, other) in [(a, c), (b, d)] {
            let (one, other) = (self.find(one), self.find(other));
            self.parent[one.max(other) as usize] = one.min(other);
        }
    }

    fn join_across_pairs(&mut self, sides: &HashMap<Edge, Vec<Side>>) {
        for faces in sides.values().filter(|faces| faces.len() == 2) {
            self.join(faces[0], faces[1]);
        }
    }

    /// More faces than two: those that go straight on from one another
    /// across the edge, and run round it the same way, are one sheet and
    /// stay joined, the straightest pair first. What is left over is taken
    /// apart there. Each edge in turn, in an order of their own: a join at
    /// one may decide one at another that shares a vertex.
    fn join_across_crowded(&mut self, sides: &HashMap<Edge, Vec<Side>>) {
        let mut crowded: Vec<(&Edge, &Vec<Side>)> = sides.iter().filter(|(_, faces)| faces.len() > 2).collect();
        crowded.sort_unstable_by_key(|&(edge, _)| *edge);
        for (&(low, _), faces) in crowded {
            let mut taken = vec![false; faces.len()];
            for (_, i, j) in self.straight_pairs(faces) {
                if !taken[i] && !taken[j] && self.joins_into_a_surface(low, faces, i, j) {
                    (taken[i], taken[j]) = (true, true);
                    self.join(faces[i], faces[j]);
                }
            }
        }
    }

    /// The pairs of the faces round one edge that run round it opposite
    /// ways and go straight on from one another, the straightest first.
    fn straight_pairs(&self, faces: &[Side]) -> Vec<(f64, usize, usize)> {
        let mut pairs: Vec<(f64, usize, usize)> = Vec::new();
        for i in 0..faces.len() {
            for j in i + 1..faces.len() {
                let opposed = self.vertex_at(faces[i].0) != self.vertex_at(faces[j].0);
                let straight = -self.leaves(faces[i]).dot(self.leaves(faces[j]));
                if opposed && straight >= STRAIGHT_ON {
                    pairs.push((straight, i, j));
                }
            }
        }
        pairs.sort_by(|a, b| b.0.total_cmp(&a.0).then((a.1, a.2).cmp(&(b.1, b.2))));
        pairs
    }

    /// The vertex a face has at either end of the edge whose lower vertex
    /// is `low`, the lower first, as the faces joined so far make them.
    fn ends(&mut self, low: u32, (a, b): Side) -> (u32, u32) {
        let (a, b) = (self.find(a), self.find(b));
        if self.vertex_at(a) == low { (a, b) } else { (b, a) }
    }

    /// Whether joining the faces `i` and `j` of an edge leaves a surface
    /// there. A pair is not joined where it would bring other faces of the
    /// edge onto the same two vertices: the faces round an end that come
    /// back to the edge are one fan, and joining two fans at both ends would
    /// leave the edge with all their faces, as many as before.
    fn joins_into_a_surface(&mut self, low: u32, faces: &[Side], i: usize, j: usize) -> bool {
        let (one, other) = (self.ends(low, faces[i]), self.ends(low, faces[j]));
        let merged = |(a, b): (u32, u32)| (if a == other.0 { one.0 } else { a }, if b == other.1 { one.1 } else { b });
        let mut on: HashMap<(u32, u32), Vec<usize>> = HashMap::new();
        for (k, &side) in faces.iter().enumerate() {
            let ends = self.ends(low, side);
            on.entry(merged(ends)).or_default().push(k);
        }
        on.values().all(|faces_on| match faces_on[..] {
            [_] => true,
            [k, l] => self.vertex_at(faces[k].0) != self.vertex_at(faces[l].0),
            _ => false,
        })
    }

    /// The mesh stitched, one vertex per set of corners, with the vertex
    /// and the triangle of the mesh given each of its vertices and
    /// triangles was.
    fn into_mesh(mut self) -> (TriMesh, Vec<u32>, Vec<u32>) {
        let mut compact = vec![INVALID; self.parent.len()];
        let (mut stitched, mut vertex_was, mut triangle_was) = (TriMesh::default(), Vec::new(), Vec::new());
        for (t, &(f, tri)) in self.kept.iter().enumerate() {
            stitched.triangles.push([0, 1, 2].map(|k| {
                let root = self.find(3 * t as u32 + k) as usize;
                if compact[root] == INVALID {
                    compact[root] = stitched.positions.len() as u32;
                    stitched.positions.push(self.positions[tri[k as usize] as usize]);
                    vertex_was.push(tri[k as usize]);
                }
                compact[root]
            }));
            triangle_was.push(f);
        }
        (stitched, vertex_was, triangle_was)
    }
}
