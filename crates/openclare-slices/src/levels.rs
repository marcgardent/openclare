//! The rings: the level sets of the height, put in order, and the pieces of
//! surface between two levels that join them.
//!
//! A level crosses a triangle along one segment, from the edge where the
//! triangle's border goes down through the level to the edge where it comes
//! back up: the higher side is then on the left, seen from outside. The
//! triangle across the second edge goes on from there, so each ring is read
//! in order, all of them turning the same way round the height.
//!
//! The surface between two levels falls into pieces. A piece joins the rings
//! on its lower side to those on its upper side: one to one along a tube,
//! one to none at the end of a limb, one to two where a limb branches off,
//! and so on. Those are the events the cage is built from.

use std::collections::HashMap;

use openclare::math::Vec3;
use openclare::mesh::TriMesh;

use crate::contours::Edges;

/// A ring: a closed level set, in order, the higher side on its left.
#[derive(Clone, Debug)]
pub struct Ring {
    /// Index of the level, into [`Levels::values`].
    pub level: usize,
    pub points: Vec<Vec3>,
    /// The pieces below and above it, indices into [`Levels::pieces`].
    pub below: u32,
    pub above: u32,
}

impl Ring {
    pub fn length(&self) -> f64 {
        let n = self.points.len();
        (0..n).map(|i| (self.points[(i + 1) % n] - self.points[i]).length()).sum()
    }
}

/// A piece of surface between two neighbouring levels (or below the first,
/// or above the last), with the rings that bound it.
#[derive(Clone, Debug, Default)]
pub struct Piece {
    /// Rings on its lower side, indices into [`Levels::rings`].
    pub lower: Vec<u32>,
    /// Rings on its upper side.
    pub upper: Vec<u32>,
    /// Its lowest and its highest vertex of the mesh: the tip a cap closes
    /// on.
    pub lowest: Option<u32>,
    pub highest: Option<u32>,
}

/// What the levels make of a mesh.
#[derive(Clone, Debug, Default)]
pub struct Levels {
    pub values: Vec<f64>,
    pub rings: Vec<Ring>,
    pub pieces: Vec<Piece>,
    /// Level sets that end on a border of the mesh, left out.
    pub open: usize,
    /// Pieces of surface no level crosses (a bump between two levels): the
    /// cage has nothing for them.
    pub lost: usize,
    /// The piece each vertex of the mesh lies in; `u32::MAX` for those of
    /// a piece lost, and for vertices on no triangle.
    pub vertex_piece: Vec<u32>,
}

/// Cuts `mesh` at the levels of `height` (one value per vertex) `spacing`
/// apart, the first half a spacing above the lowest value.
pub fn cut(mesh: &TriMesh, edges: &Edges, height: &[f64], spacing: f64) -> Levels {
    let finite = height.iter().copied().filter(|h| h.is_finite());
    let (low, high) = finite.fold((f64::INFINITY, f64::NEG_INFINITY), |(l, h), x| (l.min(x), h.max(x)));
    if spacing.is_nan() || spacing <= 0.0 || high <= low {
        return Levels::default();
    }
    let count = ((high - low) / spacing - 0.5).floor().max(0.0) as usize + 1;
    let values: Vec<f64> = (0..count).map(|k| low + (k as f64 + 0.5) * spacing).filter(|&v| v < high).collect();
    let levels = values.len();
    if levels == 0 {
        return Levels::default();
    }
    // The strip a height lies in: as many levels lie at or below it.
    let strip = |h: f64| {
        let mut b = (((h - low) / spacing + 0.5).floor().max(0.0) as usize).min(levels);
        while b < levels && values[b] <= h {
            b += 1;
        }
        while b > 0 && values[b - 1] > h {
            b -= 1;
        }
        b
    };
    let faces = mesh.triangles.len();
    let h = |v: u32| {
        let x = height[v as usize];
        if x.is_finite() { x } else { low }
    };

    // Each triangle is one node of each strip it spans.
    let mut first_strip = Vec::with_capacity(faces);
    let mut offset = Vec::with_capacity(faces + 1);
    offset.push(0u32);
    for tri in &mesh.triangles {
        let hs = tri.map(h);
        let (lo, hi) = (strip(hs[0].min(hs[1]).min(hs[2])), strip(hs[0].max(hs[1]).max(hs[2])));
        first_strip.push(lo);
        offset.push(offset.last().unwrap() + (hi - lo + 1) as u32);
    }
    let node = |f: usize, b: usize| offset[f] + (b - first_strip[f]) as u32;
    let mut pieces = UnionFind::new(*offset.last().unwrap() as usize);
    for (e, sides) in edges.triangles.iter().enumerate() {
        let [a, b] = edges.ends[e];
        let (ha, hb) = (h(a), h(b));
        for band in strip(ha.min(hb))..=strip(ha.max(hb)) {
            for &other in &sides[1..] {
                pieces.union(node(sides[0] as usize, band), node(other as usize, band));
            }
        }
    }

    // The segments of every level, keyed by the edge they start on.
    struct Segment {
        triangle: u32,
        start: Vec3,
        end_edge: u32,
    }
    let point_on = |e: u32, value: f64| {
        let [a, b] = edges.ends[e as usize];
        let (pa, pb) = (mesh.positions[a as usize], mesh.positions[b as usize]);
        let t = ((value - h(a)) / (h(b) - h(a))).clamp(0.0, 1.0);
        pa + (pb - pa) * t
    };
    let mut segments: Vec<Segment> = Vec::new();
    let mut starting: HashMap<(u32, u32), u32> = HashMap::new();
    let mut level_of: Vec<u32> = Vec::new();
    for (f, tri) in mesh.triangles.iter().enumerate() {
        let hs = tri.map(h);
        let (lo, hi) = (hs[0].min(hs[1]).min(hs[2]), hs[0].max(hs[1]).max(hs[2]));
        for (k, &l) in values.iter().enumerate().skip(first_strip[f]) {
            if l > hi {
                break;
            }
            if l <= lo {
                continue;
            }
            let above = hs.map(|x| x >= l);
            let (mut exit, mut entry) = (None, None);
            for c in 0..3 {
                let next = (c + 1) % 3;
                if above[c] && !above[next] {
                    exit = Some(edges.of_triangle[f][c]);
                } else if !above[c] && above[next] {
                    entry = Some(edges.of_triangle[f][c]);
                }
            }
            let (Some(exit), Some(entry)) = (exit, entry) else { continue };
            starting.insert((k as u32, exit), segments.len() as u32);
            segments.push(Segment { triangle: f as u32, start: point_on(exit, l), end_edge: entry });
            level_of.push(k as u32);
        }
    }

    // Segments chained into rings.
    let mut used = vec![false; segments.len()];
    let mut rings = Vec::new();
    let mut open = 0;
    for first in 0..segments.len() {
        if used[first] {
            continue;
        }
        let level = level_of[first];
        let mut chain = vec![first as u32];
        used[first] = true;
        let mut closed = false;
        let mut at = first;
        loop {
            match starting.get(&(level, segments[at].end_edge)) {
                Some(&next) if next as usize == first => {
                    closed = true;
                    break;
                }
                Some(&next) if !used[next as usize] => {
                    used[next as usize] = true;
                    chain.push(next);
                    at = next as usize;
                }
                _ => break,
            }
        }
        if !closed {
            // A level set that runs into a border, left out. Come upon from
            // its middle, it is walked in several pieces, each up to the one
            // before: only the piece that reaches the border counts.
            open += usize::from(!starting.contains_key(&(level, segments[at].end_edge)));
            continue;
        }
        if chain.len() < 3 {
            continue;
        }
        let t = segments[first].triangle as usize;
        let k = level as usize;
        rings.push(Ring {
            level: k,
            points: chain.iter().map(|&s| segments[s as usize].start).collect(),
            below: pieces.find(node(t, k)),
            above: pieces.find(node(t, k + 1)),
        });
    }

    // Pieces numbered from 0, with their rings and their extreme vertices.
    let mut number: HashMap<u32, u32> = HashMap::new();
    let mut list: Vec<Piece> = Vec::new();
    let mut id = |root: u32, list: &mut Vec<Piece>| {
        *number.entry(root).or_insert_with(|| {
            list.push(Piece::default());
            (list.len() - 1) as u32
        })
    };
    for (r, ring) in rings.iter_mut().enumerate() {
        ring.below = id(ring.below, &mut list);
        ring.above = id(ring.above, &mut list);
        list[ring.below as usize].upper.push(r as u32);
        list[ring.above as usize].lower.push(r as u32);
    }
    let mut lost_roots = std::collections::HashSet::new();
    let mut vertex_piece = vec![u32::MAX; mesh.positions.len()];
    for (f, tri) in mesh.triangles.iter().enumerate() {
        for &v in tri {
            let root = pieces.find(node(f, strip(h(v))));
            let Some(&p) = number.get(&root) else {
                lost_roots.insert(root);
                continue;
            };
            vertex_piece[v as usize] = p;
            let piece = &mut list[p as usize];
            if piece.lowest.is_none_or(|w| h(v) < h(w)) {
                piece.lowest = Some(v);
            }
            if piece.highest.is_none_or(|w| h(v) > h(w)) {
                piece.highest = Some(v);
            }
        }
    }
    Levels { values, rings, pieces: list, open, lost: lost_roots.len(), vertex_piece }
}

struct UnionFind {
    parent: Vec<u32>,
}

impl UnionFind {
    fn new(len: usize) -> Self {
        Self { parent: (0..len as u32).collect() }
    }

    fn find(&mut self, mut x: u32) -> u32 {
        while self.parent[x as usize] != x {
            let up = self.parent[self.parent[x as usize] as usize];
            self.parent[x as usize] = up;
            x = up;
        }
        x
    }

    fn union(&mut self, a: u32, b: u32) {
        let (a, b) = (self.find(a), self.find(b));
        if a != b {
            self.parent[a.max(b) as usize] = a.min(b);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use openclare::mesh::primitives;

    /// The side of a tube open at both ends, cut into slices across: each
    /// level is one line, from an end to the other, on either side.
    #[test]
    fn a_level_that_ends_on_a_border_counts_once() {
        let (around, along) = (48u32, 16u32);
        let mut mesh = TriMesh::default();
        for j in 0..=along {
            for i in 0..around {
                let angle = std::f64::consts::TAU * i as f64 / around as f64;
                mesh.positions.push(Vec3::new(angle.cos(), angle.sin(), 0.25 * j as f64));
            }
        }
        for j in 0..along {
            for i in 0..around {
                let (a, b) = (j * around + i, j * around + (i + 1) % around);
                mesh.triangles.push([a, b, b + around]);
                mesh.triangles.push([a, b + around, a + around]);
            }
        }
        let edges = Edges::build(&mesh);
        let height: Vec<f64> = mesh.positions.iter().map(|p| p.x).collect();
        let levels = cut(&mesh, &edges, &height, 0.5);
        assert_eq!(levels.values.len(), 4);
        assert_eq!(levels.rings.len(), 0);
        assert_eq!(levels.open, 8);
    }

    /// A torus lying flat, cut by its height: two circles at each level,
    /// joined to the two above by the pieces in between; the lowest piece is
    /// the bottom of the tube, a ring of surface below two circles.
    #[test]
    fn flat_torus_levels() {
        let mesh = primitives::torus(3.0, 1.0, 128, 48);
        let edges = Edges::build(&mesh);
        let height: Vec<f64> = mesh.positions.iter().map(|p| p.z).collect();
        let levels = cut(&mesh, &edges, &height, 0.5);
        assert_eq!(levels.values.len(), 4);
        assert_eq!(levels.rings.len(), 8);
        assert_eq!(levels.open, 0);
        let bottom: Vec<&Piece> = levels.pieces.iter().filter(|p| p.lower.is_empty()).collect();
        assert_eq!(bottom.len(), 1);
        assert_eq!(bottom[0].upper.len(), 2);
        // Every ring turns with the higher side on its left, seen from
        // outside: round the outer wall, counter-clockwise from above.
        for ring in &levels.rings {
            let n = ring.points.len();
            let turn: f64 = (0..n)
                .map(|i| {
                    let (a, b) = (ring.points[i], ring.points[(i + 1) % n]);
                    a.x * b.y - a.y * b.x
                })
                .sum();
            let outer = ring.points.iter().map(|p| p.truncate().length()).sum::<f64>() / n as f64 > 3.0;
            // On the outer wall the surface faces away from the axis, and
            // higher on the left is counter-clockwise from above; on the
            // inner wall it faces the axis, and the turn is the other way.
            let counter_clockwise = turn > 0.0;
            assert_eq!(counter_clockwise, outer, "ring at level {}", ring.level);
        }
    }
}
