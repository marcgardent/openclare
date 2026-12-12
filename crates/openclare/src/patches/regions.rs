//! The regions the curves cut the surface into, read on the mesh of the
//! surface (docs/PATCHES.md, step 3): two border walks bound the same
//! region when one can go from one to the other on the surface without
//! crossing a curve.
//!
//! Each edge of the drawing is followed across the triangles of the mesh,
//! from the triangle of its first node, and each edge of the mesh it
//! crosses is cut there. Two vertices joined by an edge no curve crosses
//! are in the same region; the piece of an edge between two cuts counts as
//! one more vertex. Inside a triangle, the curves part its border into
//! arcs: two arcs no run of curve inside the triangle comes between are in
//! the same region. A walk then takes the region of what lies on its left
//! where it crosses an edge.
//!
//! A curve is followed one triangle at a time: it leaves each triangle by
//! one of its edges into the next, so that the runs of curve in the
//! triangles join with no gap whatever the rounding. Whether a stretch
//! crosses an edge, and where, is read in the plane of the edge, the same
//! whichever triangle asks, so that the cuts of one edge keep their order.
//! An edge of the drawing that ends in another triangle than its node is
//! joined to it across the edges between them. The points of the curves,
//! nodes included, are moved by a hair, each in a direction of its own, so
//! that no curve passes exactly through a vertex and two cuts of one edge
//! never fall at the same place.

use std::collections::{HashMap, VecDeque};

use super::faces::Faces;
use super::graph::Graph;
use crate::math::{Vec3, tangent_frame};
use crate::mesh::TriMesh;
use crate::spatial::Bvh;

/// Triangles crossed at most by one stretch of curve.
const STEPS: usize = 100_000;
/// Triangles crossed at most to join the end of an edge of the drawing to
/// its node.
const BRIDGE: usize = 8;
/// How far the points of the curves are moved, as a part of the mean edge
/// of the mesh: far above the rounding of the sums, far below anything
/// drawn.
const HAIR: f64 = 1e-7;

/// The mesh of the surface as the regions read it.
pub(super) struct Mesh {
    positions: Vec<Vec3>,
    triangles: Vec<[u32; 3]>,
    /// The edges of each triangle, edge `k` from corner `k` to corner `k + 1`.
    triangle_edges: Vec<[u32; 3]>,
    /// The two ends of each edge, the lower first.
    edges: Vec<[u32; 2]>,
    /// The triangles of edge `e` are `edge_triangles[edge_start[e]..edge_start[e + 1]]`.
    edge_start: Vec<u32>,
    edge_triangles: Vec<u32>,
    /// Whether each vertex lies on an edge of one triangle: the border of
    /// the mesh.
    border: Vec<bool>,
    /// How far the points of the curves are moved.
    hair: f64,
}

/// Where a curve crosses an edge of the mesh.
#[derive(Clone, Copy, Debug)]
struct Cut {
    /// The edge of the mesh.
    edge: u32,
    /// The share of the edge from its first end, as the line of the edge
    /// meets the curve: past its ends where the curve leaves by a corner,
    /// so that cuts there keep their order.
    along: f64,
    /// Whether the left of the curve lies towards the last end of the edge.
    left_up: bool,
    /// The triangle the curve comes from, and the one it goes into.
    from: u32,
    to: u32,
}

/// A point of the drawing inside a triangle: a cut on its border, or a
/// node of the drawing.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Point {
    Cut(u32),
    Node(u32),
}

/// The region of each walk, and of each region its walks and whether it
/// reaches the border of the mesh.
#[derive(Clone, Debug, Default)]
pub(super) struct Regions {
    pub of_walk: Vec<u32>,
    pub walks: Vec<Vec<u32>>,
    pub open: Vec<bool>,
}

/// Union-find.
struct Sets(Vec<u32>);

impl Sets {
    fn new(count: usize) -> Self {
        Self((0..count as u32).collect())
    }

    fn root(&mut self, mut i: u32) -> u32 {
        while self.0[i as usize] != i {
            self.0[i as usize] = self.0[self.0[i as usize] as usize];
            i = self.0[i as usize];
        }
        i
    }

    fn join(&mut self, a: u32, b: u32) {
        let (a, b) = (self.root(a), self.root(b));
        self.0[a.max(b) as usize] = a.min(b);
    }
}

/// A direction of its own for `seed`, each coordinate in [-1, 1].
fn hair(seed: u64) -> Vec3 {
    let mut state = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0x6A09_E667_F3BC_C909;
    let mut next = || {
        state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^= z >> 31;
        (z >> 11) as f64 / (1u64 << 52) as f64 - 1.0
    };
    Vec3::new(next(), next(), next())
}

/// Twice the signed area of `a b c` in the plane: positive when `c` is on
/// the left of `a b`.
fn orient(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

impl Mesh {
    pub fn new(mesh: &TriMesh) -> Self {
        let mut ends: Vec<(u64, u32)> = Vec::with_capacity(3 * mesh.triangles.len());
        for (t, triangle) in mesh.triangles.iter().enumerate() {
            for k in 0..3 {
                let (a, b) = (triangle[k], triangle[(k + 1) % 3]);
                ends.push((((a.min(b) as u64) << 32) | a.max(b) as u64, t as u32));
            }
        }
        ends.sort_unstable();
        let mut edges = Vec::new();
        let mut edge_start = Vec::new();
        let mut edge_triangles = Vec::with_capacity(ends.len());
        let mut triangle_edges = vec![[0u32; 3]; mesh.triangles.len()];
        for (n, &(key, t)) in ends.iter().enumerate() {
            if n == 0 || ends[n - 1].0 != key {
                edge_start.push(edge_triangles.len() as u32);
                edges.push([(key >> 32) as u32, key as u32]);
            }
            let e = edges.len() as u32 - 1;
            edge_triangles.push(t);
            let triangle = mesh.triangles[t as usize];
            for k in 0..3 {
                let (a, b) = (triangle[k], triangle[(k + 1) % 3]);
                if [a.min(b), a.max(b)] == edges[e as usize] {
                    triangle_edges[t as usize][k] = e;
                }
            }
        }
        edge_start.push(edge_triangles.len() as u32);
        let mut border = vec![false; mesh.positions.len()];
        for (e, ends) in edges.iter().enumerate() {
            if edge_start[e + 1] - edge_start[e] == 1 {
                border[ends[0] as usize] = true;
                border[ends[1] as usize] = true;
            }
        }
        let mean = if edges.is_empty() {
            0.0
        } else {
            let at = |v: u32| mesh.positions[v as usize];
            edges.iter().map(|&[a, b]| at(a).distance(at(b))).sum::<f64>() / edges.len() as f64
        };
        Self {
            hair: HAIR * mean,
            positions: mesh.positions.clone(),
            triangles: mesh.triangles.clone(),
            triangle_edges,
            edges,
            edge_start,
            edge_triangles,
            border,
        }
    }

    fn triangles_of(&self, edge: u32) -> &[u32] {
        &self.edge_triangles[self.edge_start[edge as usize] as usize..self.edge_start[edge as usize + 1] as usize]
    }

    /// The triangle across `edge` from `t`, if there is one.
    fn across(&self, edge: u32, t: u32) -> Option<u32> {
        self.triangles_of(edge).iter().copied().find(|&other| other != t)
    }

    /// A reading of points in the plane of triangle `t`, in which its
    /// corners turn counterclockwise.
    fn plane(&self, t: u32) -> impl Fn(Vec3) -> [f64; 2] + use<> {
        let [a, b, c] = self.triangles[t as usize].map(|v| self.positions[v as usize]);
        let normal = (b - a).cross(c - a);
        let normal = normal.try_normalize().unwrap_or_else(|| (b - a).normalize_or_zero().any_orthonormal_vector());
        let (s, t) = tangent_frame(normal);
        move |p: Vec3| [p.dot(s), p.dot(t)]
    }

    /// The cut where a curve leaves triangle `t` by its edge `k`, at share
    /// `along` of the edge from its first end, into `next`. Its left is the
    /// way the edge turns round `t`.
    fn leave(&self, t: u32, k: usize, along: f64, next: u32) -> Cut {
        let edge = self.triangle_edges[t as usize][k];
        let left_up = self.edges[edge as usize][1] == self.triangles[t as usize][(k + 1) % 3];
        Cut { edge, along, left_up, from: t, to: next }
    }

    /// The plane of `edge`, across the normal of its triangles: two
    /// directions in it.
    fn edge_plane(&self, edge: u32) -> (Vec3, Vec3) {
        let [u, v] = self.edges[edge as usize].map(|v| self.positions[v as usize]);
        let normal: Vec3 = self
            .triangles_of(edge)
            .iter()
            .map(|&t| {
                let [a, b, c] = self.triangles[t as usize].map(|v| self.positions[v as usize]);
                (b - a).cross(c - a).normalize_or_zero()
            })
            .sum();
        tangent_frame(normal.try_normalize().unwrap_or_else(|| (v - u).normalize_or_zero().any_orthonormal_vector()))
    }

    /// Where the stretch `p q` crosses `edge`, read in the plane of the
    /// edge: the share of the stretch, and the share of the edge from its
    /// first end. The same whichever triangle asks, so that the cuts of one
    /// edge keep the order the curves give them.
    fn crossing(&self, edge: u32, p: Vec3, q: Vec3) -> Option<(f64, f64)> {
        let [u, v] = self.edges[edge as usize].map(|v| self.positions[v as usize]);
        let (s, t) = self.edge_plane(edge);
        let flat = |x: Vec3| [x.dot(s), x.dot(t)];
        let (u2, v2, p2, q2) = (flat(u), flat(v), flat(p), flat(q));
        let (side_p, side_q) = (orient(u2, v2, p2), orient(u2, v2, q2));
        let (side_u, side_v) = (orient(p2, q2, u2), orient(p2, q2, v2));
        ((side_p >= 0.0) != (side_q >= 0.0) && (side_u >= 0.0) != (side_v >= 0.0))
            .then(|| (side_p / (side_p - side_q), side_u / (side_u - side_v)))
    }

    /// Where the line of the stretch `p q` meets the line of `edge`, as a
    /// share of the edge, read in its plane, for a stretch that leaves a
    /// triangle by it without crossing it there: past its ends, so that
    /// such cuts keep an order of their own. The nearest point to the
    /// middle of the stretch where the lines run alongside.
    fn meeting(&self, edge: u32, p: Vec3, q: Vec3) -> f64 {
        let [u, v] = self.edges[edge as usize].map(|v| self.positions[v as usize]);
        let (s, t) = self.edge_plane(edge);
        let flat = |x: Vec3| [x.dot(s), x.dot(t)];
        let (side_u, side_v) = (orient(flat(p), flat(q), flat(u)), orient(flat(p), flat(q), flat(v)));
        let share = side_u / (side_u - side_v);
        if share.is_finite() { share } else { nearest_share(u, v, p.lerp(q, 0.5)) }
    }

    /// Follows the stretch `p q`, from triangle `t` to triangle `target`
    /// where `q` lies, across the triangles: tells `cut` each edge crossed,
    /// and gives the triangle where it stops, `target` unless it lost its
    /// way. It leaves each triangle by the first edge the stretch crosses
    /// past where it came in. Where none is crossed, the stretch leaves the
    /// plane of the triangle (a fold): into the target next to it, or by
    /// the edge `q` is furthest beyond in the plane of the triangle.
    fn follow(&self, mut t: u32, p: Vec3, q: Vec3, target: u32, cut: &mut impl FnMut(Cut)) -> u32 {
        let (mut came_by, mut came_at) = (None, f64::NEG_INFINITY);
        for _ in 0..STEPS {
            if t == target {
                break;
            }
            let edges = self.triangle_edges[t as usize];
            let open = |k: usize| Some(edges[k]) != came_by && self.across(edges[k], t).is_some();
            let crossed = (0..3)
                .filter(|&k| open(k))
                .filter_map(|k| self.crossing(edges[k], p, q).map(|(at, along)| (k, at, along)))
                .filter(|&(_, at, _)| at >= came_at)
                .min_by(|a, b| a.1.total_cmp(&b.1));
            let (k, at, along) = match crossed {
                Some(found) => found,
                None => {
                    let flat = self.plane(t);
                    let c = self.triangles[t as usize].map(|v| flat(self.positions[v as usize]));
                    let beyond = |k: usize| orient(c[k], c[(k + 1) % 3], flat(q));
                    let Some(k) = (0..3)
                        .find(|&k| self.triangles_of(edges[k]).contains(&target))
                        .or_else(|| (0..3).filter(|&k| open(k)).min_by(|&a, &b| beyond(a).total_cmp(&beyond(b))))
                    else {
                        break;
                    };
                    (k, came_at, self.meeting(edges[k], p, q))
                }
            };
            let next = if self.triangles_of(edges[k]).contains(&target) {
                target
            } else {
                self.across(edges[k], t).expect("an open edge has a triangle across")
            };
            cut(self.leave(t, k, along, next));
            (t, came_by, came_at) = (next, Some(edges[k]), at);
        }
        t
    }

    /// Crosses from triangle `from` to triangle `to` by the fewest edges,
    /// when they are a few apart, each cut at the nearest point to `place`;
    /// tells `cut` each.
    fn bridge(&self, from: u32, to: u32, place: Vec3, cut: &mut impl FnMut(Cut)) {
        let mut parent: HashMap<u32, (u32, usize)> = HashMap::from([(from, (from, 0))]);
        let mut queue = VecDeque::from([(from, 0)]);
        while let Some((t, depth)) = queue.pop_front() {
            if t == to {
                let mut steps = Vec::new();
                let mut at = to;
                while at != from {
                    let (before, k) = parent[&at];
                    steps.push((before, k, at));
                    at = before;
                }
                for &(before, k, after) in steps.iter().rev() {
                    let [u, v] = self.edges[self.triangle_edges[before as usize][k] as usize]
                        .map(|v| self.positions[v as usize]);
                    cut(self.leave(before, k, nearest_share(u, v, place), after));
                }
                return;
            }
            if depth == BRIDGE {
                continue;
            }
            for (k, edge) in self.triangle_edges[t as usize].into_iter().enumerate() {
                for &next in self.triangles_of(edge) {
                    if let std::collections::hash_map::Entry::Vacant(slot) = parent.entry(next) {
                        slot.insert((t, k));
                        queue.push_back((next, depth + 1));
                    }
                }
            }
        }
    }
}

/// The share of the line of `a b`, from `a`, nearest to `place`.
fn nearest_share(a: Vec3, b: Vec3, place: Vec3) -> f64 {
    let span = b - a;
    if span.length_squared() > 0.0 { (place - a).dot(span) / span.length_squared() } else { 0.5 }
}

/// The cuts of the drawing, and where each lies among the cuts of its edge
/// of the mesh.
struct Cuts {
    cuts: Vec<Cut>,
    /// The cuts of each edge of the mesh cut, along it.
    of_edge: HashMap<u32, Vec<u32>>,
    /// The cuts of each edge of the drawing, along it.
    of_curve: Vec<Vec<u32>>,
    /// The triangle of each node of the drawing.
    node_triangle: Vec<Option<u32>>,
    /// The triangle each edge of the drawing ends in, with no cut.
    uncut: Vec<Option<u32>>,
    /// The place of each cut among those of its edge of the mesh.
    rank: Vec<u32>,
    /// The first piece of each edge of the mesh cut twice or more, as a
    /// vertex past those of the mesh.
    first_piece: HashMap<u32, u32>,
    pieces: u32,
}

impl Cuts {
    fn find(mesh: &Mesh, bvh: &Bvh, graph: &Graph) -> Self {
        // Each node moved by a hair along the surface, and its triangle.
        let mut node_point = Vec::with_capacity(graph.nodes.len());
        let mut node_triangle = Vec::with_capacity(graph.nodes.len());
        for (n, &node) in graph.nodes.iter().enumerate() {
            let normal =
                bvh.closest_point(node).map_or(Vec3::ZERO, |hit| bvh.area_vector(hit.triangle).normalize_or_zero());
            let away = hair(u64::MAX - n as u64);
            let point = node + (away - normal * away.dot(normal)) * mesh.hair;
            node_triangle.push(bvh.closest_point(point).map(|hit| hit.triangle));
            node_point.push(point);
        }
        let mut cuts: Vec<Cut> = Vec::new();
        let mut of_curve = vec![Vec::new(); graph.edges.len()];
        let mut uncut = vec![None; graph.edges.len()];
        for (curve, edge) in graph.edges.iter().enumerate() {
            let (Some(first), Some(last)) =
                (node_triangle[edge.ends[0] as usize], node_triangle[edge.ends[1] as usize])
            else {
                continue;
            };
            let mut found = Vec::new();
            let mut t = first;
            let count = edge.points.len();
            let points: Vec<Vec3> = (0..count)
                .map(|n| match n {
                    0 => node_point[edge.ends[0] as usize],
                    n if n + 1 == count => node_point[edge.ends[1] as usize],
                    n => edge.points[n] + hair(((curve as u64) << 32) | n as u64) * mesh.hair,
                })
                .collect();
            for (n, pair) in points.windows(2).enumerate() {
                let target =
                    if n + 2 == count { Some(last) } else { bvh.closest_point(pair[1]).map(|hit| hit.triangle) };
                let Some(target) = target else { continue };
                t = mesh.follow(t, pair[0], pair[1], target, &mut |cut| found.push(cut));
                if t != target {
                    mesh.bridge(t, target, pair[1], &mut |cut| found.push(cut));
                    t = target;
                }
            }
            if t != last {
                mesh.bridge(t, last, points[count - 1], &mut |cut| found.push(cut));
            }
            if found.is_empty() {
                uncut[curve] = Some(first);
            }
            for cut in found {
                of_curve[curve].push(cuts.len() as u32);
                cuts.push(cut);
            }
        }
        let mut of_edge: HashMap<u32, Vec<u32>> = HashMap::new();
        for (c, cut) in cuts.iter().enumerate() {
            of_edge.entry(cut.edge).or_default().push(c as u32);
        }
        for list in of_edge.values_mut() {
            list.sort_by(|&a, &b| cuts[a as usize].along.total_cmp(&cuts[b as usize].along));
        }
        let mut rank = vec![0u32; cuts.len()];
        let mut first_piece = HashMap::new();
        let mut pieces = 0;
        let mut cut_edges: Vec<u32> = of_edge.keys().copied().collect();
        cut_edges.sort_unstable();
        for e in cut_edges {
            let list = &of_edge[&e];
            for (j, &c) in list.iter().enumerate() {
                rank[c as usize] = j as u32;
            }
            if list.len() >= 2 {
                first_piece.insert(e, pieces);
                pieces += list.len() as u32 - 1;
            }
        }
        Self { cuts, of_edge, of_curve, node_triangle, uncut, rank, first_piece, pieces }
    }

    /// The vertex, or piece of edge, next to cut `c` towards the last end
    /// of its edge when `up`, else towards the first; pieces are numbered
    /// past the `vertices` of the mesh.
    fn beside(&self, mesh: &Mesh, c: u32, up: bool, vertices: u32) -> u32 {
        let cut = self.cuts[c as usize];
        let (j, count) = (self.rank[c as usize], self.of_edge[&cut.edge].len() as u32);
        let [a, b] = mesh.edges[cut.edge as usize];
        let piece = |k: u32| vertices + self.first_piece[&cut.edge] + k;
        match (up, j) {
            (true, j) if j + 1 < count => piece(j),
            (true, _) => b,
            (false, 0) => a,
            (false, j) => piece(j - 1),
        }
    }
}

impl Regions {
    pub fn find(mesh: &Mesh, bvh: &Bvh, graph: &Graph, faces: &Faces) -> Self {
        let cuts = Cuts::find(mesh, bvh, graph);
        let vertices = mesh.positions.len() as u32;
        let mut sets = Sets::new((vertices + cuts.pieces) as usize);
        let links = links(graph, &cuts);
        let mut armed = vec![false; mesh.triangles.len()];
        for &e in cuts.of_edge.keys() {
            for &t in mesh.triangles_of(e) {
                armed[t as usize] = true;
            }
        }
        for (t, triangle) in mesh.triangles.iter().enumerate() {
            if armed[t] {
                arcs(mesh, &cuts, t as u32, links.get(&(t as u32)).map_or(&[][..], |l| l), vertices, &mut sets);
            } else {
                sets.join(triangle[0], triangle[1]);
                sets.join(triangle[0], triangle[2]);
            }
        }
        let mut open_root = vec![false; sets.0.len()];
        for v in 0..vertices {
            if mesh.border[v as usize] {
                let root = sets.root(v);
                open_root[root as usize] = true;
            }
        }
        for (&e, &first) in &cuts.first_piece {
            if mesh.triangles_of(e).len() == 1 {
                for k in 0..cuts.of_edge[&e].len() as u32 - 1 {
                    let root = sets.root(vertices + first + k);
                    open_root[root as usize] = true;
                }
            }
        }
        let mut regions = Regions::default();
        let mut index: HashMap<u32, u32> = HashMap::new();
        for (w, face) in faces.faces.iter().enumerate() {
            let node = face.half_edges.iter().find_map(|&half| {
                let &c = cuts.of_curve[(half / 2) as usize].first()?;
                let left_up = cuts.cuts[c as usize].left_up == (half % 2 == 0);
                Some(cuts.beside(mesh, c, left_up, vertices))
            });
            // A walk inside one triangle: round its inside, a region of its
            // own; round its outside, the region of the triangle.
            let root = match node {
                Some(node) => Some(sets.root(node)),
                None if face.turning > 0.0 => None,
                None => {
                    let node = graph.edges[(face.half_edges[0] / 2) as usize].ends[(face.half_edges[0] % 2) as usize];
                    cuts.node_triangle[node as usize].map(|t| sets.root(mesh.triangles[t as usize][0]))
                }
            };
            let region = match root {
                Some(root) => *index.entry(root).or_insert_with(|| {
                    regions.walks.push(Vec::new());
                    regions.open.push(open_root[root as usize]);
                    regions.walks.len() as u32 - 1
                }),
                None => {
                    regions.walks.push(Vec::new());
                    regions.open.push(false);
                    regions.walks.len() as u32 - 1
                }
            };
            regions.walks[region as usize].push(w as u32);
            regions.of_walk.push(region);
        }
        regions
    }
}

/// The runs of the drawing inside each triangle, as pairs of the points
/// they join: from a node to the first cut after it, from one cut to the
/// next along a curve, from the last cut to the node, from node to node
/// along a curve that crosses no edge.
fn links(graph: &Graph, cuts: &Cuts) -> HashMap<u32, Vec<(Point, Point)>> {
    let mut links: HashMap<u32, Vec<(Point, Point)>> = HashMap::new();
    let mut link = |triangle: u32, a: Point, b: Point| links.entry(triangle).or_default().push((a, b));
    for (curve, edge) in graph.edges.iter().enumerate() {
        let (first, last) = (Point::Node(edge.ends[0]), Point::Node(edge.ends[1]));
        if let Some(triangle) = cuts.uncut[curve] {
            link(triangle, first, last);
        }
        let list = &cuts.of_curve[curve];
        let (Some(&head), Some(&tail)) = (list.first(), list.last()) else { continue };
        link(cuts.cuts[head as usize].from, first, Point::Cut(head));
        for pair in list.windows(2) {
            link(cuts.cuts[pair[0] as usize].to, Point::Cut(pair[0]), Point::Cut(pair[1]));
        }
        link(cuts.cuts[tail as usize].to, Point::Cut(tail), last);
    }
    links
}

/// A place round the border of a triangle: a corner, or a cut.
#[derive(Clone, Copy, Debug)]
enum Round {
    Corner(u32),
    Cut(u32),
}

/// Joins the regions of the arcs of triangle `t` that no run of the
/// drawing inside it comes between.
fn arcs(mesh: &Mesh, cuts: &Cuts, t: u32, links: &[(Point, Point)], vertices: u32, sets: &mut Sets) {
    // Round the border of the triangle: each corner, then the cuts of the
    // edge after it in the order it goes.
    let corners = mesh.triangles[t as usize];
    let mut round: Vec<Round> = Vec::new();
    for (k, &corner) in corners.iter().enumerate() {
        round.push(Round::Corner(corner));
        let e = mesh.triangle_edges[t as usize][k];
        if let Some(list) = cuts.of_edge.get(&e) {
            if mesh.edges[e as usize][0] == corner {
                round.extend(list.iter().map(|&c| Round::Cut(c)));
            } else {
                round.extend(list.iter().rev().map(|&c| Round::Cut(c)));
            }
        }
    }
    let arms: Vec<usize> = (0..round.len()).filter(|&i| matches!(round[i], Round::Cut(_))).collect();
    if arms.is_empty() {
        sets.join(corners[0], corners[1]);
        sets.join(corners[0], corners[2]);
        return;
    }
    let groups = groups(&round, &arms, links);
    let mut size: HashMap<u32, u32> = HashMap::new();
    for &group in &groups {
        *size.entry(group).or_insert(0) += 1;
    }
    let mut parting: Vec<u32> = size.iter().filter(|&(_, &n)| n >= 2).map(|(&g, _)| g).collect();
    parting.sort_unstable();
    // Arc `i` runs from arm `i` to the next. The arms of one group part the
    // arcs between them; two arcs on the same side of every group are in
    // one region.
    let mut seen = vec![0u32; parting.len()];
    let mut first_of: HashMap<Vec<u32>, u32> = HashMap::new();
    for i in 0..arms.len() {
        if let Ok(g) = parting.binary_search(&groups[i]) {
            seen[g] += 1;
        }
        let node = arc_node(cuts, &round, &arms, i, vertices, sets);
        let label: Vec<u32> = parting.iter().zip(&seen).map(|(g, &n)| n % size[g]).collect();
        match first_of.get(&label) {
            Some(&other) => sets.join(other, node),
            None => {
                first_of.insert(label, node);
            }
        }
    }
}

/// The group of each arm of a triangle: arms joined by runs of the drawing
/// inside it, through its nodes or not.
fn groups(round: &[Round], arms: &[usize], links: &[(Point, Point)]) -> Vec<u32> {
    let mut ids: HashMap<Point, u32> = HashMap::new();
    for &i in arms {
        if let Round::Cut(c) = round[i] {
            let next = ids.len() as u32;
            ids.insert(Point::Cut(c), next);
        }
    }
    let mut together = Sets::new(arms.len());
    for &(a, b) in links {
        let mut id = |point: Point| match point {
            Point::Cut(_) => ids.get(&point).copied(),
            Point::Node(_) => Some(*ids.entry(point).or_insert_with(|| {
                together.0.push(together.0.len() as u32);
                together.0.len() as u32 - 1
            })),
        };
        if let (Some(a), Some(b)) = (id(a), id(b)) {
            together.join(a, b);
        }
    }
    (0..arms.len() as u32).map(|a| together.root(a)).collect()
}

/// The vertex or piece of edge of arc `i` of a triangle, the corners it
/// passes joined.
fn arc_node(cuts: &Cuts, round: &[Round], arms: &[usize], i: usize, vertices: u32, sets: &mut Sets) -> u32 {
    let (from, to) = (arms[i], arms[(i + 1) % arms.len()]);
    let count = round.len();
    let span = (to + count - from - 1) % count;
    let passed: Vec<u32> = (1..=span)
        .filter_map(|k| match round[(from + k) % count] {
            Round::Corner(v) => Some(v),
            Round::Cut(_) => None,
        })
        .collect();
    if let Some(&first) = passed.first() {
        for &other in &passed[1..] {
            sets.join(first, other);
        }
        return first;
    }
    // Between two cuts of one edge, next to each other along it.
    let (Round::Cut(c), Round::Cut(d)) = (round[from], round[to]) else { unreachable!("arms are cuts") };
    let low = cuts.rank[c as usize].min(cuts.rank[d as usize]);
    vertices + cuts.first_piece[&cuts.cuts[c as usize].edge] + low
}
