//! The quads of each patch, from the numbers along its edges.
//!
//! Every edge is cut into its number of equal steps once, so that the two
//! patches either side of it share those vertices. A patch of four sides is
//! a grid, its inner vertices first placed by the Coons patch of its four
//! sides; three, five and six sides are quads round a pole at the middle,
//! each corner's quad a grid between two sides and two spokes; two sides or
//! fewer, a grid on four corners put along the border. A ring is filled by
//! rows between its two borders, cut into as many steps and paired from
//! their nearest pair of points. The inner vertices are then smoothed on
//! the surface.

use std::collections::HashMap;

use super::faces::{Face, Faces, Verdict, points_of, ring_of};
use super::graph::Graph;
use super::{Patch, Patcher, Patches, Unfilled, too_many};
use crate::error::Result;
use crate::math::Vec3;

/// The most quads laid in the patches: they are shown while the curves are
/// drawn, not made to be kept.
const MOST_QUADS: f64 = 4e6;

pub(super) struct Filler<'a> {
    surface: &'a Patcher,
    graph: &'a Graph,
    faces: &'a Faces,
    numbers: &'a [u32],
    size: f64,
    out: Patches,
    /// Whether each vertex lies on an edge of the drawing.
    fixed: Vec<bool>,
    node_vertex: HashMap<u32, u32>,
    edge_vertices: HashMap<u32, Vec<u32>>,
}

/// Where the spokes of a pole meet the sides: for side `i` of `numbers[i]`
/// quads, how many lie before its spoke. The quad at corner `i` is a grid
/// between side `i - 1` and side `i`, so `a[i + 2] = numbers[i] - a[i]`
/// round the patch; none where the sides cannot be joined so.
pub(super) fn splits(numbers: &[u32]) -> Option<Vec<u32>> {
    let count = numbers.len();
    let mut before = vec![0i64; count];
    let mut seen = vec![false; count];
    for start in 0..count {
        if seen[start] {
            continue;
        }
        // Along the orbit, a[j] = constant + sign * a[start].
        let mut orbit = Vec::new();
        let (mut j, mut constant, mut sign) = (start, 0i64, 1i64);
        loop {
            seen[j] = true;
            orbit.push((j, constant, sign));
            constant = numbers[j] as i64 - constant;
            sign = -sign;
            j = (j + 2) % count;
            if j == start {
                break;
            }
        }
        let first = if sign == 1 {
            if constant != 0 {
                return None;
            }
            numbers[start] as i64 / 2
        } else {
            if constant % 2 != 0 {
                return None;
            }
            constant / 2
        };
        for (j, constant, sign) in orbit {
            before[j] = constant + sign * first;
        }
    }
    let fits = (0..count).all(|i| before[i] >= 1 && before[i] < numbers[i] as i64);
    fits.then(|| before.into_iter().map(|a| a as u32).collect())
}

/// Why a patch with `numbers` along its sides cannot be filled, if it
/// cannot.
fn verdict(numbers: &[u32]) -> Option<Unfilled> {
    let count = numbers.len();
    let total: u32 = numbers.iter().sum();
    if count > 6 {
        return Some(Unfilled::Sides(count));
    }
    if total % 2 == 1 {
        return Some(Unfilled::Odd);
    }
    match count {
        0 | 1 if total < 4 => Some(Unfilled::Uneven),
        2 if numbers[0] == numbers[1] && numbers[0] < 2 => Some(Unfilled::Uneven),
        4 if numbers[0] != numbers[2] || numbers[1] != numbers[3] => Some(Unfilled::Opposite),
        3 | 5 | 6 if splits(numbers).is_none() => Some(Unfilled::Uneven),
        _ => None,
    }
}

impl<'a> Filler<'a> {
    pub fn new(surface: &'a Patcher, graph: &'a Graph, faces: &'a Faces, numbers: &'a [u32], size: f64) -> Self {
        Self {
            surface,
            graph,
            faces,
            numbers,
            size,
            out: Patches::default(),
            fixed: Vec::new(),
            node_vertex: HashMap::new(),
            edge_vertices: HashMap::new(),
        }
    }

    pub fn run(mut self, rounds: usize) -> Result<Patches> {
        let faces = self.faces;
        for region in &faces.regions {
            let walks: Vec<&Face> = region.walks.iter().map(|&w| &faces.faces[w as usize]).collect();
            let borders = walks.iter().map(|face| ring_of(self.graph, &face.half_edges)).collect();
            let index = self.out.patches.len() as u32;
            match region.verdict {
                Verdict::Open | Verdict::Rest => continue,
                Verdict::Disk => {
                    let face = walks[0];
                    let numbers: Vec<u32> = face
                        .sides()
                        .iter()
                        .map(|side| side.iter().map(|&half| self.numbers[(half / 2) as usize]).sum())
                        .collect();
                    let unfilled = verdict(&numbers);
                    self.out.patches.push(Patch { borders, sides: face.corners.len(), unfilled });
                    if unfilled.is_none() {
                        // At most a square of that many quads round it, or
                        // six corners of one.
                        let round = numbers.iter().sum::<u32>() as f64;
                        self.room_for(round * round / 12.0)?;
                        self.fill(face, &numbers, index);
                    }
                }
                Verdict::Ring => {
                    let round =
                        |face: &Face| face.half_edges.iter().map(|&half| self.numbers[(half / 2) as usize]).sum();
                    let (outer, inner): (u32, u32) = (round(walks[0]), round(walks[1]));
                    let unfilled = if outer != inner {
                        Some(Unfilled::Opposite)
                    } else if outer < 3 {
                        Some(Unfilled::Uneven)
                    } else {
                        None
                    };
                    self.out.patches.push(Patch { borders, sides: 0, unfilled });
                    if unfilled.is_none() {
                        // Every point of a border is paired with the other's.
                        self.room_for(outer as f64 * inner as f64 / 16.0)?;
                        self.rows(walks[0], walks[1], index)?;
                    }
                }
                Verdict::Twice => {
                    let sides = walks[0].corners.len();
                    self.out.patches.push(Patch { borders, sides, unfilled: Some(Unfilled::Twice) });
                }
                Verdict::Borders => {
                    let unfilled = Some(Unfilled::Borders(walks.len()));
                    self.out.patches.push(Patch { borders, sides: 0, unfilled });
                }
            }
        }
        self.relax(rounds);
        Ok(self.out)
    }

    /// A ring filled by rows between its borders `first` and `second`: the
    /// second taken the other way round, so that both go the same way, and
    /// paired with the first from their nearest pair of points, so that the
    /// spokes do not twist; as many rows as the mean gap over the size.
    fn rows(&mut self, first: &Face, second: &Face, patch: u32) -> Result<()> {
        let (bottom, _) = self.ring(first);
        let (mut top, _) = self.ring(second);
        top.reverse();
        let count = bottom.len();
        let at = |v: u32| self.out.positions[v as usize];
        let (mut nearest, mut shift) = (f64::INFINITY, 0);
        for (i, &a) in bottom.iter().enumerate() {
            for (j, &b) in top.iter().enumerate() {
                let distance = at(a).distance_squared(at(b));
                if distance < nearest {
                    (nearest, shift) = (distance, (j + count - i) % count);
                }
            }
        }
        let paired = |i: usize| top[(i + shift) % count];
        let gap = (0..count).map(|i| at(bottom[i]).distance(at(paired(i)))).sum::<f64>() / count as f64;
        self.room_for(gap / self.size * count as f64)?;
        let rows = ((gap / self.size).round() as usize).max(1);
        let ends: Vec<(Vec3, Vec3)> = (0..count).map(|i| (at(bottom[i]), at(paired(i)))).collect();
        let mut ids: Vec<Vec<u32>> = vec![bottom.clone()];
        for r in 1..rows {
            let row = ends
                .iter()
                .map(|&(from, to)| {
                    let onto = self.surface.onto(from.lerp(to, r as f64 / rows as f64));
                    self.vertex(onto, false)
                })
                .collect();
            ids.push(row);
        }
        ids.push((0..count).map(paired).collect());
        for r in 0..rows {
            for i in 0..count {
                let next = (i + 1) % count;
                self.out.quads.push([ids[r][i], ids[r][next], ids[r + 1][next], ids[r + 1][i]]);
                self.out.quad_patch.push(patch);
            }
        }
        Ok(())
    }

    /// Fails if `quads` more would be past the most that are laid.
    fn room_for(&self, quads: f64) -> Result<()> {
        if self.out.quads.len() as f64 + quads > MOST_QUADS {
            return Err(too_many("quads in the patches"));
        }
        Ok(())
    }

    fn vertex(&mut self, position: Vec3, fixed: bool) -> u32 {
        self.out.positions.push(position);
        self.fixed.push(fixed);
        self.out.positions.len() as u32 - 1
    }

    fn node(&mut self, node: u32) -> u32 {
        if let Some(&vertex) = self.node_vertex.get(&node) {
            return vertex;
        }
        let vertex = self.vertex(self.graph.nodes[node as usize], true);
        self.node_vertex.insert(node, vertex);
        vertex
    }

    /// The vertices of an edge cut into its number of equal steps, from its
    /// first node to its last.
    fn edge(&mut self, edge: u32) -> Vec<u32> {
        if let Some(vertices) = self.edge_vertices.get(&edge) {
            return vertices.clone();
        }
        let steps = self.numbers[edge as usize] as usize;
        let [first, last] = self.graph.edges[edge as usize].ends;
        let points = points_of(self.graph, 2 * edge);
        let mut vertices = vec![self.node(first)];
        for place in cut(&points, steps).into_iter().skip(1).take(steps.saturating_sub(1)) {
            vertices.push(self.vertex(place, true));
        }
        vertices.push(self.node(last));
        self.edge_vertices.insert(edge, vertices.clone());
        vertices
    }

    /// The vertices round a face, and the place among them where each of
    /// its half-edges begins.
    fn ring(&mut self, face: &Face) -> (Vec<u32>, Vec<usize>) {
        let mut ring = Vec::new();
        let mut starts = Vec::new();
        for &half in &face.half_edges {
            starts.push(ring.len());
            let mut vertices = self.edge(half / 2);
            if half % 2 == 1 {
                vertices.reverse();
            }
            ring.extend_from_slice(&vertices[..vertices.len() - 1]);
        }
        (ring, starts)
    }

    fn fill(&mut self, face: &Face, numbers: &[u32], patch: u32) {
        let (ring, starts) = self.ring(face);
        let corners: Vec<usize> = face.corners.iter().map(|&k| starts[k]).collect();
        let total = ring.len();
        match corners.len() {
            0 | 1 => {
                let across = (total + 2) / 4;
                self.grid(&ring, corners.first().copied().unwrap_or(0), across, total / 2 - across, patch);
            }
            2 => self.lens(&ring, corners[0], numbers, patch),
            4 => self.grid(&ring, corners[0], numbers[0] as usize, numbers[1] as usize, patch),
            _ => self.pole(&ring, &corners, numbers, patch),
        }
    }

    /// Two sides: a grid on four corners, the two of the patch and two put
    /// on the middles of its sides when they are equal, else on the longer
    /// side, the extra quads half before and half after.
    fn lens(&mut self, ring: &[u32], first: usize, numbers: &[u32], patch: u32) {
        let (n0, n1) = (numbers[0] as usize, numbers[1] as usize);
        if n0 == n1 {
            self.grid(ring, first, n0 / 2, n0 - n0 / 2, patch);
        } else if n0 > n1 {
            self.grid(ring, first, (n0 - n1) / 2, n1, patch);
        } else {
            self.grid(ring, first + n0, (n1 - n0) / 2, n0, patch);
        }
    }

    /// A grid of `across` by `up` quads inside the closed `ring` of
    /// `2 (across + up)` vertices, its first corner at `start`, the way the
    /// ring goes.
    fn grid(&mut self, ring: &[u32], start: usize, across: usize, up: usize, patch: u32) {
        let count = ring.len();
        let at = |k: usize| ring[(start + k) % count];
        let bottom: Vec<u32> = (0..=across).map(at).collect();
        let right: Vec<u32> = (0..=up).map(|j| at(across + j)).collect();
        let top: Vec<u32> = (0..=across).map(|i| at(2 * across + up - i)).collect();
        let left: Vec<u32> = (0..=up).map(|j| at((2 * (across + up) - j) % count)).collect();
        let positions = |side: &[u32]| -> Vec<Vec3> { side.iter().map(|&v| self.out.positions[v as usize]).collect() };
        let (low, high, west, east) = (positions(&bottom), positions(&top), positions(&left), positions(&right));
        let (p00, p10, p01, p11) = (low[0], low[across], high[0], high[across]);
        let mut ids = vec![0u32; (across + 1) * (up + 1)];
        for j in 0..=up {
            for i in 0..=across {
                let id = if j == 0 {
                    bottom[i]
                } else if j == up {
                    top[i]
                } else if i == 0 {
                    left[j]
                } else if i == across {
                    right[j]
                } else {
                    let (u, v) = (i as f64 / across as f64, j as f64 / up as f64);
                    let coons = (1.0 - v) * low[i] + v * high[i] + (1.0 - u) * west[j] + u * east[j]
                        - ((1.0 - u) * (1.0 - v) * p00 + u * (1.0 - v) * p10 + (1.0 - u) * v * p01 + u * v * p11);
                    let onto = self.surface.onto(coons);
                    self.vertex(onto, false)
                };
                ids[j * (across + 1) + i] = id;
            }
        }
        for j in 0..up {
            for i in 0..across {
                let corner = |di: usize, dj: usize| ids[(j + dj) * (across + 1) + i + di];
                self.out.quads.push([corner(0, 0), corner(1, 0), corner(1, 1), corner(0, 1)]);
                self.out.quad_patch.push(patch);
            }
        }
    }

    /// Quads round a pole at the middle of the patch: from the point of
    /// each side where its spoke starts, a spoke to the pole, and a grid in
    /// each corner between two sides and two spokes.
    fn pole(&mut self, ring: &[u32], corners: &[usize], numbers: &[u32], patch: u32) {
        let (count, sides) = (ring.len(), corners.len());
        let before = splits(numbers).expect("the verdict let it through");
        let middle: Vec3 = ring.iter().map(|&v| self.out.positions[v as usize]).sum::<Vec3>() / count as f64;
        let centre = self.vertex(self.surface.onto(middle), false);
        let feet: Vec<usize> = (0..sides).map(|i| corners[i] + before[i] as usize).collect();
        let spokes: Vec<Vec<u32>> = (0..sides)
            .map(|i| {
                let steps = before[(i + 1) % sides] as usize;
                let (foot, to) = (ring[feet[i] % count], self.out.positions[centre as usize]);
                let from = self.out.positions[foot as usize];
                let mut spoke = vec![foot];
                for q in 1..steps {
                    let onto = self.surface.onto(from.lerp(to, q as f64 / steps as f64));
                    spoke.push(self.vertex(onto, false));
                }
                spoke.push(centre);
                spoke
            })
            .collect();
        for i in 0..sides {
            let previous = (i + sides - 1) % sides;
            let (a, s) = (before[i] as usize, spokes[i].len() - 1);
            let back = spokes[previous].len() - 1;
            let mut quad_ring: Vec<u32> = (0..a).map(|q| ring[(corners[i] + q) % count]).collect();
            quad_ring.extend_from_slice(&spokes[i][..s]);
            quad_ring.extend((0..back).map(|q| spokes[previous][back - q]));
            let after = (numbers[previous] - before[previous]) as usize;
            quad_ring.extend((0..after).map(|q| ring[(feet[previous] + q) % count]));
            self.grid(&quad_ring, 0, a, s, patch);
        }
    }

    /// The inner vertices moved, `rounds` times, to the middle of their
    /// neighbours and back onto the surface.
    fn relax(&mut self, rounds: usize) {
        let mut neighbours: Vec<Vec<u32>> = vec![Vec::new(); self.out.positions.len()];
        for quad in &self.out.quads {
            for k in 0..4 {
                let (a, b) = (quad[k], quad[(k + 1) % 4]);
                if !neighbours[a as usize].contains(&b) {
                    neighbours[a as usize].push(b);
                    neighbours[b as usize].push(a);
                }
            }
        }
        for _ in 0..rounds {
            let moved: Vec<Vec3> = (0..self.out.positions.len())
                .map(|v| {
                    let around = &neighbours[v];
                    if self.fixed[v] || around.is_empty() {
                        return self.out.positions[v];
                    }
                    let middle =
                        around.iter().map(|&n| self.out.positions[n as usize]).sum::<Vec3>() / around.len() as f64;
                    self.surface.onto(middle)
                })
                .collect();
            self.out.positions = moved;
        }
    }
}

/// `steps + 1` points cut along `points` at equal lengths, both ends
/// included.
fn cut(points: &[Vec3], steps: usize) -> Vec<Vec3> {
    let lengths: Vec<f64> = std::iter::once(0.0)
        .chain(points.windows(2).scan(0.0, |walked, pair| {
            *walked += pair[0].distance(pair[1]);
            Some(*walked)
        }))
        .collect();
    let total = lengths[lengths.len() - 1];
    let mut segment = 0;
    (0..=steps)
        .map(|k| {
            let wanted = total * k as f64 / steps.max(1) as f64;
            while segment + 2 < lengths.len() && lengths[segment + 1] < wanted {
                segment += 1;
            }
            let span = lengths[segment + 1] - lengths[segment];
            let t = if span > 0.0 { ((wanted - lengths[segment]) / span).clamp(0.0, 1.0) } else { 0.0 };
            points[segment].lerp(points[segment + 1], t)
        })
        .collect()
}
