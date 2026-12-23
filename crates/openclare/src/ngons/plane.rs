//! The plane of a flat part, and whether a face in it subdivides without
//! folding.

use std::collections::{HashMap, HashSet};

use crate::math::{Vec3, tangent_frame};

/// A flat part: its plane, as a point, and two directions that turn the
/// way its faces do.
#[derive(Clone, Debug)]
pub(super) struct Plane {
    origin: Vec3,
    normal: Vec3,
    across: (Vec3, Vec3),
}

impl Plane {
    pub(super) fn new(origin: Vec3, normal: Vec3) -> Self {
        Self { origin, normal, across: tangent_frame(normal) }
    }

    /// Whether the outline, a face with a full crease all round it, would
    /// subdivide without folding (see [`subdivides`]), three levels deep.
    pub(super) fn subdivides(&self, positions: &[Vec3], outline: &[u32], corner: &[bool]) -> bool {
        let points: Vec<(f64, f64)> = outline.iter().map(|&v| self.flat(positions[v as usize])).collect();
        subdivides(&points, corner, 3)
    }

    pub(super) fn off(&self, p: Vec3) -> f64 {
        (p - self.origin).dot(self.normal).abs()
    }

    pub(super) fn flat(&self, p: Vec3) -> (f64, f64) {
        ((p - self.origin).dot(self.across.0), (p - self.origin).dot(self.across.1))
    }

    /// Whether the outline is convex, to within `slack` radians at each
    /// corner and twice that over all of them, turns once, and is seen
    /// whole from its middle (see [`seen_whole`]).
    pub(super) fn convex(&self, positions: &[Vec3], outline: &[u32], slack: f64) -> bool {
        let points: Vec<(f64, f64)> = outline.iter().map(|&v| self.flat(positions[v as usize])).collect();
        let n = points.len();
        let (mut turned, mut inwards) = (0.0, 0.0);
        for k in 0..n {
            let (p, q, r) = (points[k], points[(k + 1) % n], points[(k + 2) % n]);
            let (u, v) = ((q.0 - p.0, q.1 - p.1), (r.0 - q.0, r.1 - q.1));
            let turn = (u.0 * v.1 - u.1 * v.0).atan2(u.0 * v.0 + u.1 * v.1);
            if turn < -slack {
                return false;
            }
            turned += turn;
            inwards -= turn.min(0.0);
        }
        inwards <= 2.0 * slack && (turned - std::f64::consts::TAU).abs() < 0.5 && seen_whole(&points)
    }
}

/// Whether the outline is seen whole from the mean of its vertices, where
/// the subdivision puts the point of the face, with room to spare: no
/// triangle of that point and an edge under a twentieth of the mean one. An
/// edge seen from behind folds the quads next to it.
fn seen_whole(points: &[Point]) -> bool {
    let centre = mean(points.iter().copied());
    let seen: Vec<f64> = (0..points.len())
        .map(|k| {
            let (p, q) = (points[k], points[(k + 1) % points.len()]);
            (p.0 - centre.0) * (q.1 - centre.1) - (p.1 - centre.1) * (q.0 - centre.0)
        })
        .collect();
    let least = 0.05 * seen.iter().sum::<f64>() / seen.len() as f64;
    least > 0.0 && seen.iter().all(|&area| area > least)
}

/// Whether a flat face with a full crease all round it subdivides without
/// folding: it is seen whole from its middle (see [`seen_whole`]), and its
/// Catmull-Clark subdivision is made, `levels` times over, in its plane,
/// where no quad may turn the other way. That alone would let a quad fold
/// on itself, its area still the right way round. `points` are its
/// corners, turning counter-clockwise, and `corner` says which of them do
/// not move: those three creases or more meet at, and those with no other
/// edge than the two of the outline, which Blender's subdivision holds
/// where they are (found by comparing with it). The others slide along
/// the outline. A face cut off by creases is subdivided on its own,
/// whatever lies round it, so this is the whole of what happens to it.
pub(super) fn subdivides(points: &[(f64, f64)], corner: &[bool], levels: usize) -> bool {
    let n = points.len();
    let mut face = FlatSubdivision {
        points: points.to_vec(),
        corner: corner.to_vec(),
        faces: vec![(0..n).collect()],
        sharp: (0..n).map(|k| (k.min((k + 1) % n), k.max((k + 1) % n))).collect(),
    };
    let whole = area(&face.points, &face.faces[0]);
    if !seen_whole(points) {
        return false;
    }
    let least = 1e-12 * whole;
    (0..levels).all(|_| {
        face = face.subdivided();
        let limit = face.limit();
        !face.faces.iter().any(|quad| area(&face.points, quad) <= least || area(&limit, quad) <= least)
    })
}

type Point = (f64, f64);

fn mean(points: impl Iterator<Item = Point>) -> Point {
    let (mut sum, mut count) = ((0.0, 0.0), 0.0);
    for p in points {
        sum = (sum.0 + p.0, sum.1 + p.1);
        count += 1.0;
    }
    (sum.0 / count, sum.1 / count)
}

/// The signed area of `face`, a loop of `points`.
fn area(points: &[Point], face: &[usize]) -> f64 {
    (0..face.len())
        .map(|k| {
            let (p, q) = (points[face[k]], points[face[(k + 1) % face.len()]]);
            0.5 * (p.0 * q.1 - p.1 * q.0)
        })
        .sum()
}

/// A flat face being subdivided in its plane: its points, which of them do
/// not move, its faces, and its sharp edges, the smaller end first.
struct FlatSubdivision {
    points: Vec<Point>,
    corner: Vec<bool>,
    faces: Vec<Vec<usize>>,
    sharp: HashSet<(usize, usize)>,
}

/// The edges of the faces of a subdivision, in the order the faces meet
/// them, with the faces of each; and round each vertex, its edges and its
/// faces.
struct FlatEdges {
    index: HashMap<(usize, usize), usize>,
    edges: Vec<((usize, usize), Vec<usize>)>,
    at: Vec<Vec<usize>>,
    round: Vec<Vec<usize>>,
}

impl FlatEdges {
    fn of(faces: &[Vec<usize>], vertices: usize) -> Self {
        let mut found = Self {
            index: HashMap::new(),
            edges: Vec::new(),
            at: vec![Vec::new(); vertices],
            round: vec![Vec::new(); vertices],
        };
        for (f, face) in faces.iter().enumerate() {
            for k in 0..face.len() {
                let (a, b) = (face[k], face[(k + 1) % face.len()]);
                let edge = (a.min(b), a.max(b));
                let e = *found.index.entry(edge).or_insert_with(|| {
                    found.edges.push((edge, Vec::new()));
                    found.at[a].push(found.edges.len() - 1);
                    found.at[b].push(found.edges.len() - 1);
                    found.edges.len() - 1
                });
                found.edges[e].1.push(f);
                found.round[a].push(f);
            }
        }
        found
    }

    /// The other end of edge `e` from `v`.
    fn far(&self, e: usize, v: usize) -> usize {
        if self.edges[e].0.0 == v { self.edges[e].0.1 } else { self.edges[e].0.0 }
    }
}

impl FlatSubdivision {
    /// One level of the Catmull-Clark subdivision: the points of the
    /// vertices, then of the faces, then of the edges, and four quads round
    /// each face.
    fn subdivided(&self) -> Self {
        let vertices = self.points.len();
        let middles: Vec<Point> = self.faces.iter().map(|face| mean(face.iter().map(|&v| self.points[v]))).collect();
        let edges = FlatEdges::of(&self.faces, vertices);
        let mut next: Vec<Point> = Vec::with_capacity(vertices + self.faces.len() + edges.edges.len());
        next.extend((0..vertices).map(|v| self.vertex_point(v, &edges, &middles)));
        next.extend(&middles);
        next.extend(edges.edges.iter().map(|(edge, beside)| self.edge_point(*edge, beside, &middles)));
        let on = |a: usize, b: usize| vertices + self.faces.len() + edges.index[&(a.min(b), a.max(b))];
        let mut quads = Vec::with_capacity(4 * self.faces.len());
        for (f, face) in self.faces.iter().enumerate() {
            for k in 0..face.len() {
                let (before, v, after) = (face[(k + face.len() - 1) % face.len()], face[k], face[(k + 1) % face.len()]);
                quads.push(vec![v, on(v, after), vertices + f, on(before, v)]);
            }
        }
        let sharp = self
            .sharp
            .iter()
            .flat_map(|&(a, b)| {
                let e = on(a, b);
                [(a, e), (b, e)]
            })
            .collect();
        let mut corner = self.corner.clone();
        corner.resize(next.len(), false);
        Self { points: next, corner, faces: quads, sharp }
    }

    /// Where vertex `v` goes: nowhere at a corner or where more than two
    /// creases meet, along the outline between two, by the mask of the
    /// smooth surface otherwise.
    fn vertex_point(&self, v: usize, edges: &FlatEdges, middles: &[Point]) -> Point {
        let p = self.points[v];
        let creases: Vec<usize> =
            edges.at[v].iter().copied().filter(|&e| self.sharp.contains(&edges.edges[e].0)).collect();
        if self.corner[v] || creases.len() > 2 {
            p
        } else if let &[a, b] = creases.as_slice() {
            let (a, b) = (self.points[edges.far(a, v)], self.points[edges.far(b, v)]);
            ((a.0 + 6.0 * p.0 + b.0) / 8.0, (a.1 + 6.0 * p.1 + b.1) / 8.0)
        } else {
            let valence = edges.at[v].len() as f64;
            let f = mean(edges.round[v].iter().map(|&f| middles[f]));
            let r = mean(edges.at[v].iter().map(|&e| {
                let q = self.points[edges.far(e, v)];
                (0.5 * (p.0 + q.0), 0.5 * (p.1 + q.1))
            }));
            ((f.0 + 2.0 * r.0 + (valence - 3.0) * p.0) / valence, (f.1 + 2.0 * r.1 + (valence - 3.0) * p.1) / valence)
        }
    }

    /// The point of the edge `(a, b)` between the faces `beside`: its
    /// middle where it is sharp or on one face only.
    fn edge_point(&self, (a, b): (usize, usize), beside: &[usize], middles: &[Point]) -> Point {
        let (p, q) = (self.points[a], self.points[b]);
        match *beside {
            [f, g] if !self.sharp.contains(&(a, b)) => {
                let (f, g) = (middles[f], middles[g]);
                ((p.0 + q.0 + f.0 + g.0) / 4.0, (p.1 + q.1 + f.1 + g.1) / 4.0)
            }
            _ => (0.5 * (p.0 + q.0), 0.5 * (p.1 + q.1)),
        }
    }

    /// Where the vertices end up if the subdivision went on for ever: what
    /// Blender shows by default (Use Limit Surface). The faces are all
    /// quads now; a vertex inside them goes to the mask of Halstead, Kass
    /// and DeRose, one on the outline to the cubic B-spline of the outline,
    /// and a corner stays.
    fn limit(&self) -> Vec<Point> {
        let points = &self.points;
        let mut ends: Vec<Vec<usize>> = vec![Vec::new(); points.len()];
        for &(a, b) in &self.sharp {
            ends[a].push(b);
            ends[b].push(a);
        }
        let mut beside = vec![((0.0, 0.0), (0.0, 0.0), 0.0); points.len()];
        for face in &self.faces {
            for k in 0..4 {
                let (edge, facing, count) = &mut beside[face[k]];
                for neighbour in [face[(k + 1) % 4], face[(k + 3) % 4]] {
                    *edge = (edge.0 + 0.5 * points[neighbour].0, edge.1 + 0.5 * points[neighbour].1);
                }
                *facing = (facing.0 + points[face[(k + 2) % 4]].0, facing.1 + points[face[(k + 2) % 4]].1);
                *count += 1.0;
            }
        }
        (0..points.len())
            .map(|v| {
                let p = points[v];
                match *ends[v].as_slice() {
                    _ if self.corner[v] => p,
                    [a, b] => {
                        let (a, b) = (points[a], points[b]);
                        ((a.0 + 4.0 * p.0 + b.0) / 6.0, (a.1 + 4.0 * p.1 + b.1) / 6.0)
                    }
                    [] => {
                        let (edge, facing, n) = beside[v];
                        let all = n * (n + 5.0);
                        ((n * n * p.0 + 4.0 * edge.0 + facing.0) / all, (n * n * p.1 + 4.0 * edge.1 + facing.1) / all)
                    }
                    _ => p,
                }
            })
            .collect()
    }
}
