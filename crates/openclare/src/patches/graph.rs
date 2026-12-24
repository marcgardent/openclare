//! The curves cut into a graph: nodes where they cross, where an end stops
//! on a curve and where a curve turns sharply on the surface; edges, the
//! runs of curve between two nodes. Runs that lead nowhere (an end left
//! free) are taken away, as they close nothing.

use std::collections::HashMap;

use super::{CORNER, Curve, Patcher, too_many};
use crate::error::Result;
use crate::math::Vec3;

/// Nodes nearer than this, as a part of the size, are one.
const MERGE: f64 = 0.1;
/// An end of a curve within this of another curve, as a part of the size,
/// stops on it.
const STOP: f64 = 0.15;
/// Two segments meeting at an angle whose sine is under this run alongside
/// each other and do not cross.
const GRAZING: f64 = 0.1;
/// Slack on the share of a segment where a crossing may fall: one at a
/// point both curves pass through is found on two segments, not on none,
/// and the two are made one node.
const SLACK: f64 = 1e-3;
/// The most pairs of segments looked at for a crossing: some seconds.
const MOST_PAIRS: usize = 200_000_000;
/// The most places the curves are cut at.
const MOST_PLACES: usize = 100_000;

/// A run of curve between two nodes, as laid on the surface, its first and
/// last points at its nodes.
#[derive(Clone, Debug)]
pub(super) struct Edge {
    pub ends: [u32; 2],
    pub points: Vec<Vec3>,
}

impl Edge {
    pub fn length(&self) -> f64 {
        self.points.windows(2).map(|pair| pair[0].distance(pair[1])).sum()
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct Graph {
    pub nodes: Vec<Vec3>,
    pub edges: Vec<Edge>,
}

/// A curve read as a polyline, with the normal of the surface under the
/// middle of each segment.
struct Line<'a> {
    points: &'a [Vec3],
    closed: bool,
    normals: Vec<Vec3>,
}

impl Line<'_> {
    fn segments(&self) -> usize {
        if self.closed { self.points.len() } else { self.points.len() - 1 }
    }

    fn point(&self, index: usize) -> Vec3 {
        self.points[index % self.points.len()]
    }

    /// Whether segments `i` and `j` follow each other.
    fn adjacent(&self, i: usize, j: usize) -> bool {
        let gap = i.abs_diff(j);
        gap <= 1 || (self.closed && gap == self.segments() - 1)
    }
}

/// The signed turn from `before` to `after`, in the plane across `normal`,
/// to the left positive.
pub(super) fn turn(before: Vec3, after: Vec3, normal: Vec3) -> f64 {
    let (a, b) = (before - normal * before.dot(normal), after - normal * after.dot(normal));
    normal.dot(a.cross(b)).atan2(a.dot(b))
}

/// Places where curves are cut, before the places near each other are made
/// one node: the place, and on each curve the share where it falls.
#[derive(Default)]
struct Cuts {
    places: Vec<Vec3>,
    on: Vec<Vec<(f64, u32)>>,
}

impl Cuts {
    fn add(&mut self, place: Vec3, on: &[(usize, f64)]) {
        let index = self.places.len() as u32;
        self.places.push(place);
        for &(line, at) in on {
            self.on[line].push((at, index));
        }
    }
}

/// Segments in the cells of a grid, to find those near each other.
struct Cells {
    size: f64,
    /// How far round a segment its cells go.
    reach: f64,
    held: HashMap<[i64; 3], Vec<(u32, u32)>>,
}

impl Cells {
    fn key(&self, point: Vec3) -> [i64; 3] {
        let cell = point / self.size;
        [cell.x.floor() as i64, cell.y.floor() as i64, cell.z.floor() as i64]
    }

    /// The lowest and the highest of the cells segment `i` of `line` is in.
    fn cells_of(&self, line: &Line<'_>, i: usize) -> ([i64; 3], [i64; 3]) {
        let (a, b, reach) = (line.point(i), line.point(i + 1), Vec3::splat(self.reach));
        (self.key(a.min(b) - reach), self.key(a.max(b) + reach))
    }

    fn new(lines: &[Line<'_>], size: f64, reach: f64) -> Self {
        let mut cells = Self { size, reach, held: HashMap::new() };
        for (k, line) in lines.iter().enumerate() {
            for i in 0..line.segments() {
                let (low, high) = cells.cells_of(line, i);
                for x in low[0]..=high[0] {
                    for y in low[1]..=high[1] {
                        for z in low[2]..=high[2] {
                            cells.held.entry([x, y, z]).or_default().push((k as u32, i as u32));
                        }
                    }
                }
            }
        }
        cells
    }

    /// Calls `found` with every pair of segments that share a cell, once:
    /// in the lowest of the cells they share.
    fn each_pair(&self, lines: &[Line<'_>], mut found: impl FnMut((u32, u32), (u32, u32)) -> Result<()>) -> Result<()> {
        let looked: usize = self.held.values().map(|held| held.len() * (held.len() - 1) / 2).sum();
        if looked > MOST_PAIRS {
            return Err(too_many("pieces of curves in one place"));
        }
        for (cell, held) in &self.held {
            let lows: Vec<[i64; 3]> =
                held.iter().map(|&(k, i)| self.cells_of(&lines[k as usize], i as usize).0).collect();
            for (n, &first) in held.iter().enumerate() {
                for (m, &second) in held.iter().enumerate().skip(n + 1) {
                    if (0..3).all(|axis| lows[n][axis].max(lows[m][axis]) == cell[axis]) {
                        found(first.min(second), first.max(second))?;
                    }
                }
            }
        }
        Ok(())
    }

    /// The segments in the cells round `point`.
    fn near(&self, point: Vec3) -> Vec<(u32, u32)> {
        self.held.get(&self.key(point)).cloned().unwrap_or_default()
    }
}

/// Where segments `p0 p1` and `q0 q1` cross, seen along the normal of
/// the surface there: the share of each, and the place; none where they
/// run alongside, meet past an end, or pass further from each other than
/// the longer is long (on two sheets of the surface).
fn crossing(p0: Vec3, p1: Vec3, q0: Vec3, q1: Vec3, normal: Vec3) -> Option<(f64, f64, Vec3)> {
    let normal = if normal.length_squared() > 0.0 { normal } else { (p1 - p0).cross(q1 - q0).normalize_or_zero() };
    let flat = |v: Vec3| v - normal * v.dot(normal);
    let (d1, d2, w) = (flat(p1 - p0), flat(q1 - q0), flat(q0 - p0));
    let across = normal.dot(d1.cross(d2));
    if across.abs() <= GRAZING * d1.length() * d2.length() || across == 0.0 {
        return None;
    }
    let (t, s) = (normal.dot(w.cross(d2)) / across, normal.dot(w.cross(d1)) / across);
    let inside = |share: f64| (-SLACK..=1.0 + SLACK).contains(&share);
    if !inside(t) || !inside(s) {
        return None;
    }
    let (t, s) = (t.clamp(0.0, 1.0), s.clamp(0.0, 1.0));
    let (on_p, on_q) = (p0.lerp(p1, t), q0.lerp(q1, s));
    let reach = p0.distance(p1).max(q0.distance(q1));
    (on_p.distance(on_q) <= reach).then(|| (t, s, 0.5 * (on_p + on_q)))
}

/// The nearest point to `point` on segment `a b`, and its share of it.
fn nearest_on(point: Vec3, a: Vec3, b: Vec3) -> (f64, Vec3) {
    let along = b - a;
    let share = if along.length_squared() > 0.0 {
        ((point - a).dot(along) / along.length_squared()).clamp(0.0, 1.0)
    } else {
        0.0
    };
    (share, a + along * share)
}

/// Union-find, to make places near each other one node.
fn root(parent: &mut [u32], mut i: u32) -> u32 {
    while parent[i as usize] != i {
        parent[i as usize] = parent[parent[i as usize] as usize];
        i = parent[i as usize];
    }
    i
}

impl Graph {
    pub fn build(curves: &[Curve], size: f64, surface: &Patcher) -> Result<Self> {
        let lines: Vec<Line<'_>> = curves
            .iter()
            .filter(|curve| curve.points.len() >= 2 + curve.closed as usize)
            .map(|curve| {
                let mut line = Line { points: &curve.points, closed: curve.closed, normals: Vec::new() };
                line.normals = (0..line.segments())
                    .map(|i| surface.normal_at(0.5 * (line.point(i) + line.point(i + 1))))
                    .collect();
                line
            })
            .collect();
        let mut cuts = Cuts { places: Vec::new(), on: vec![Vec::new(); lines.len()] };
        let cells = Cells::new(&lines, (STOP * size).max(longest(&lines)), STOP * size);
        crossings(&lines, &cells, &mut cuts)?;
        stops(&lines, &cells, STOP * size, &mut cuts);
        corners(&lines, &mut cuts);
        if cuts.places.len() > MOST_PLACES {
            return Err(too_many("crossings and corners of the curves"));
        }
        let (nodes, node_of) = merged(&cuts.places, MERGE * size);
        let mut graph = Graph { nodes, edges: Vec::new() };
        for (k, line) in lines.iter().enumerate() {
            let mut on: Vec<(f64, u32)> = cuts.on[k].iter().map(|&(at, place)| (at, node_of[place as usize])).collect();
            if on.is_empty() && line.closed {
                graph.nodes.push(line.point(0));
                on.push((0.0, graph.nodes.len() as u32 - 1));
            }
            graph.add_runs(line, on, MERGE * size);
        }
        graph.prune();
        Ok(graph)
    }

    /// The runs of `line` between its cuts, as edges.
    fn add_runs(&mut self, line: &Line<'_>, mut on: Vec<(f64, u32)>, near: f64) {
        on.sort_by(|a, b| a.0.total_cmp(&b.0));
        on.dedup_by(|b, a| a.1 == b.1 && (b.0 - a.0).abs() < 1e-6);
        let mut runs: Vec<((f64, u32), (f64, u32))> = on.windows(2).map(|pair| (pair[0], pair[1])).collect();
        if line.closed && !on.is_empty() {
            let (first, last) = (on[0], on[on.len() - 1]);
            runs.push((last, (first.0 + line.segments() as f64, first.1)));
        }
        for ((from, a), (to, b)) in runs {
            let mut points = vec![self.nodes[a as usize]];
            let first = from.floor() as usize + 1;
            let last = (to.ceil() as usize).saturating_sub(1);
            points.extend((first..=last).filter(|&i| (i as f64) > from && (i as f64) < to).map(|i| line.point(i)));
            points.push(self.nodes[b as usize]);
            points.dedup_by(|q, p| q.distance(*p) < 1e-12);
            let edge = Edge { ends: [a, b], points };
            if edge.points.len() >= 2 && !(a == b && edge.length() < 2.0 * near) {
                self.edges.push(edge);
            }
        }
    }

    /// Takes away, again and again, the edges with an end no other edge
    /// meets.
    fn prune(&mut self) {
        loop {
            let mut degree = vec![0u32; self.nodes.len()];
            for edge in &self.edges {
                degree[edge.ends[0] as usize] += 1;
                degree[edge.ends[1] as usize] += 1;
            }
            let before = self.edges.len();
            self.edges.retain(|edge| edge.ends.iter().all(|&node| degree[node as usize] > 1));
            if self.edges.len() == before {
                return;
            }
        }
    }
}

/// The longest segment of the lines.
fn longest(lines: &[Line<'_>]) -> f64 {
    lines
        .iter()
        .flat_map(|line| (0..line.segments()).map(|i| line.point(i).distance(line.point(i + 1))))
        .fold(0.0, f64::max)
}

/// Cuts where two segments cross, not two that follow each other on one
/// curve.
fn crossings(lines: &[Line<'_>], cells: &Cells, cuts: &mut Cuts) -> Result<()> {
    cells.each_pair(lines, |(k, i), (l, j)| {
        let (first, second) = (&lines[k as usize], &lines[l as usize]);
        if k == l && first.adjacent(i as usize, j as usize) {
            return Ok(());
        }
        let (p0, p1) = (first.point(i as usize), first.point(i as usize + 1));
        let (q0, q1) = (second.point(j as usize), second.point(j as usize + 1));
        let normal = (first.normals[i as usize] + second.normals[j as usize]).normalize_or_zero();
        if let Some((t, s, place)) = crossing(p0, p1, q0, q1, normal) {
            if cuts.places.len() >= MOST_PLACES {
                return Err(too_many("crossings of the curves"));
            }
            cuts.add(place, &[(k as usize, i as f64 + t), (l as usize, j as f64 + s)]);
        }
        Ok(())
    })
}

/// Cuts where an end of an open curve stops on a curve, the nearest within
/// `reach`; on its own curve, only past twice that along it.
fn stops(lines: &[Line<'_>], cells: &Cells, reach: f64, cuts: &mut Cuts) {
    for (k, line) in lines.iter().enumerate().filter(|(_, line)| !line.closed) {
        let lengths = along(line);
        for (end, at) in [(line.point(0), 0.0), (line.points[line.points.len() - 1], line.segments() as f64)] {
            let mut best: Option<(f64, usize, f64, Vec3)> = None;
            for (l, j) in cells.near(end) {
                let (l, j) = (l as usize, j as usize);
                if l == k
                    && (lengths[j + 1] - lengths[at as usize]).abs().min((lengths[j] - lengths[at as usize]).abs())
                        < 2.0 * reach
                {
                    continue;
                }
                let other = &lines[l];
                let (share, place) = nearest_on(end, other.point(j), other.point(j + 1));
                let distance = place.distance(end);
                if distance <= reach && best.is_none_or(|(d, ..)| distance < d) {
                    best = Some((distance, l, j as f64 + share, place));
                }
            }
            if let Some((_, l, share, place)) = best {
                cuts.add(place, &[(k, at), (l, share)]);
            }
        }
    }
}

/// The length along `line` to each of its points.
fn along(line: &Line<'_>) -> Vec<f64> {
    let mut lengths = vec![0.0];
    for i in 0..line.segments() {
        lengths.push(lengths[i] + line.point(i).distance(line.point(i + 1)));
    }
    lengths
}

/// Cuts where a curve turns on the surface by more than a corner.
fn corners(lines: &[Line<'_>], cuts: &mut Cuts) {
    for (k, line) in lines.iter().enumerate() {
        let count = line.segments();
        let inner = if line.closed { 0..count } else { 1..count };
        for v in inner {
            let before = (v + count - 1) % count;
            let normal = (line.normals[before] + line.normals[v % count]).normalize_or_zero();
            let (into, out) = (line.point(v) - line.point(before), line.point(v + 1) - line.point(v));
            if into.length_squared() > 0.0 && out.length_squared() > 0.0 && turn(into, out, normal).abs() > CORNER {
                cuts.add(line.point(v), &[(k, v as f64)]);
            }
        }
    }
}

/// The places within `near` of each other made one node, at their middle:
/// the nodes, and the node of each place.
fn merged(places: &[Vec3], near: f64) -> (Vec<Vec3>, Vec<u32>) {
    let mut parent: Vec<u32> = (0..places.len() as u32).collect();
    let mut cells: HashMap<[i64; 3], Vec<u32>> = HashMap::new();
    let key = |p: Vec3| [(p.x / near).floor() as i64, (p.y / near).floor() as i64, (p.z / near).floor() as i64];
    for (i, &place) in places.iter().enumerate() {
        let [x, y, z] = key(place);
        for dx in -1..=1 {
            for dy in -1..=1 {
                for dz in -1..=1 {
                    for &j in cells.get(&[x + dx, y + dy, z + dz]).into_iter().flatten() {
                        if places[j as usize].distance(place) <= near {
                            let (a, b) = (root(&mut parent, i as u32), root(&mut parent, j));
                            parent[a.max(b) as usize] = a.min(b);
                        }
                    }
                }
            }
        }
        cells.entry([x, y, z]).or_default().push(i as u32);
    }
    let mut node_of = vec![0u32; places.len()];
    let mut sums: Vec<(Vec3, f64)> = Vec::new();
    let mut index: HashMap<u32, u32> = HashMap::new();
    for i in 0..places.len() {
        let r = root(&mut parent, i as u32);
        let node = *index.entry(r).or_insert_with(|| {
            sums.push((Vec3::ZERO, 0.0));
            sums.len() as u32 - 1
        });
        node_of[i] = node;
        sums[node as usize].0 += places[i];
        sums[node as usize].1 += 1.0;
    }
    (sums.into_iter().map(|(sum, count)| sum / count).collect(), node_of)
}
