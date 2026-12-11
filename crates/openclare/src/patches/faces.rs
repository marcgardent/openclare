//! The faces of the drawing, by the order in which the edges leave each
//! node round the normal of the surface there: from an edge that arrives
//! at a node, the face goes on along the next edge clockwise, so that it
//! lies on the left of every edge it walks.
//!
//! An edge has two half-edges: `2e` runs from its first node to its last,
//! `2e + 1` back.

use super::graph::{Graph, turn};
use super::{CLOSING, CORNER, Patcher};
use crate::math::{Vec3, tangent_frame};

/// How far along an edge its direction at a node is read, as a part of the
/// size: past the jitter of the first points.
const REACH: f64 = 0.3;

#[derive(Clone, Debug)]
pub(super) struct Face {
    pub half_edges: Vec<u32>,
    /// The places in `half_edges` whose first node is a corner.
    pub corners: Vec<usize>,
    /// Whether it closes a small region of one piece: a patch.
    pub patch: bool,
}

impl Face {
    /// Its half-edges side by side, from its first corner; one side of them
    /// all without a corner.
    pub fn sides(&self) -> Vec<Vec<u32>> {
        let count = self.half_edges.len();
        if self.corners.is_empty() {
            return vec![self.half_edges.clone()];
        }
        let mut sides = Vec::new();
        for (n, &corner) in self.corners.iter().enumerate() {
            let next = self.corners[(n + 1) % self.corners.len()];
            let length = (next + count - corner - 1) % count + 1;
            sides.push((0..length).map(|k| self.half_edges[(corner + k) % count]).collect());
        }
        sides
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct Faces {
    pub faces: Vec<Face>,
    /// The face on the left of each half-edge.
    pub face_of: Vec<u32>,
}

/// The node a half-edge leaves.
pub(super) fn tail(graph: &Graph, half: u32) -> u32 {
    graph.edges[(half / 2) as usize].ends[(half % 2) as usize]
}

/// The points of a half-edge, the way it runs.
pub(super) fn points_of(graph: &Graph, half: u32) -> Vec<Vec3> {
    let mut points = graph.edges[(half / 2) as usize].points.clone();
    if half % 2 == 1 {
        points.reverse();
    }
    points
}

/// The direction in which `points` leave their first point: towards the
/// first point at least `reach` along, or the middle of a shorter run.
fn departure(points: &[Vec3], reach: f64) -> Vec3 {
    let total: f64 = points.windows(2).map(|pair| pair[0].distance(pair[1])).sum();
    let reach = reach.min(0.5 * total);
    let mut walked = 0.0;
    for pair in points.windows(2) {
        walked += pair[0].distance(pair[1]);
        if walked >= reach {
            return pair[1] - points[0];
        }
    }
    points[points.len() - 1] - points[0]
}

impl Faces {
    pub fn find(graph: &Graph, surface: &Patcher, size: f64) -> Self {
        let halves = 2 * graph.edges.len() as u32;
        let departures: Vec<Vec3> = (0..halves).map(|h| departure(&points_of(graph, h), REACH * size)).collect();
        let normals: Vec<Vec3> = graph.nodes.iter().map(|&node| surface.normal_at(node)).collect();
        let (around, place) = rotations(graph, &departures, &normals);
        let next = |half: u32| {
            let node = tail(graph, half ^ 1) as usize;
            let list = &around[node];
            list[(place[(half ^ 1) as usize] + list.len() - 1) % list.len()]
        };
        let mut found = Faces { faces: Vec::new(), face_of: vec![u32::MAX; halves as usize] };
        for start in 0..halves {
            if found.face_of[start as usize] != u32::MAX {
                continue;
            }
            let mut half_edges = Vec::new();
            let mut half = start;
            while found.face_of[half as usize] == u32::MAX {
                found.face_of[half as usize] = found.faces.len() as u32;
                half_edges.push(half);
                half = next(half);
            }
            let corners = corners_of(graph, &half_edges, &departures, &normals);
            let patch = simple(graph, &half_edges) && turning(graph, &half_edges, surface) > CLOSING;
            found.faces.push(Face { half_edges, corners, patch });
        }
        found
    }
}

/// The half-edges leaving each node, counterclockwise round its normal, and
/// the place of each half-edge in the list of its node.
fn rotations(graph: &Graph, departures: &[Vec3], normals: &[Vec3]) -> (Vec<Vec<u32>>, Vec<usize>) {
    let mut around: Vec<Vec<u32>> = vec![Vec::new(); graph.nodes.len()];
    for half in 0..departures.len() as u32 {
        around[tail(graph, half) as usize].push(half);
    }
    let mut place = vec![0; departures.len()];
    for (node, list) in around.iter_mut().enumerate() {
        let (s, t) = tangent_frame(normals[node]);
        let angle = |half: &u32| {
            let d = departures[*half as usize];
            d.dot(t).atan2(d.dot(s))
        };
        list.sort_by(|a, b| angle(a).total_cmp(&angle(b)));
        for (k, &half) in list.iter().enumerate() {
            place[half as usize] = k;
        }
    }
    (around, place)
}

/// The places in `half_edges` where the border turns left by more than a
/// corner at the first node.
fn corners_of(graph: &Graph, half_edges: &[u32], departures: &[Vec3], normals: &[Vec3]) -> Vec<usize> {
    let count = half_edges.len();
    (0..count)
        .filter(|&k| {
            let (before, half) = (half_edges[(k + count - 1) % count], half_edges[k]);
            let into = -departures[(before ^ 1) as usize];
            let out = departures[half as usize];
            turn(into, out, normals[tail(graph, half) as usize]) > CORNER
        })
        .collect()
}

/// Whether the border meets each of its nodes once.
fn simple(graph: &Graph, half_edges: &[u32]) -> bool {
    let mut nodes: Vec<u32> = half_edges.iter().map(|&half| tail(graph, half)).collect();
    nodes.sort_unstable();
    nodes.windows(2).all(|pair| pair[0] != pair[1])
}

/// The closed polyline of a border.
pub(super) fn ring_of(graph: &Graph, half_edges: &[u32]) -> Vec<Vec3> {
    let mut ring = Vec::new();
    for &half in half_edges {
        let points = points_of(graph, half);
        ring.extend_from_slice(&points[..points.len() - 1]);
    }
    ring
}

/// How much a border turns on the surface the way it goes, to the left
/// positive: a full turn round a small flat region.
fn turning(graph: &Graph, half_edges: &[u32], surface: &Patcher) -> f64 {
    let ring = ring_of(graph, half_edges);
    let count = ring.len();
    if count < 2 {
        return 0.0;
    }
    let normals: Vec<Vec3> = (0..count).map(|i| surface.normal_at(0.5 * (ring[i] + ring[(i + 1) % count]))).collect();
    (0..count)
        .map(|i| {
            let before = (i + count - 1) % count;
            let (into, out) = (ring[i] - ring[before], ring[(i + 1) % count] - ring[i]);
            if into.length_squared() == 0.0 || out.length_squared() == 0.0 {
                return 0.0;
            }
            turn(into, out, (normals[before] + normals[i]).normalize_or_zero())
        })
        .sum()
}
