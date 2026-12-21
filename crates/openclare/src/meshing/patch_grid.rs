//! One grid of quads per rectangle of the T-mesh.
//!
//! The connectivity is that of the quantization. A vertex on an arc is
//! placed along the trace the arc is a piece of; a vertex inside a rectangle
//! is placed by starting from the rim and walking the seamless map inwards.
//! The whole grid of a rectangle is thereby stretched over its real extent:
//! where the whole lengths differ from the real ones, grid lines bend at the
//! rims, which is left to the relaxation that follows.

use std::collections::HashSet;

use super::{Kind, Mesher, Report};
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, Topology};
use crate::preprocess::WorkMesh;
use crate::quantization::{Quantization, Source};
use crate::spatial::Bvh;
use crate::tmesh::walk::Map;
use crate::tmesh::{HalfArc, Layout, NodeKind, TMesh};

pub struct PatchGrid;

impl Mesher for PatchGrid {
    fn kind(&self) -> Kind {
        Kind::PatchGrid
    }

    fn mesh(&self, work: &WorkMesh, layout: &Layout, quantization: &Quantization) -> Result<(PolyMesh, Report)> {
        let tmesh = &layout.tmesh;
        if !quantization.report.is_valid() || quantization.lengths.len() != tmesh.arcs.len() {
            return Err(Error::InvalidMesh("the quantization does not stand for a sound quad mesh".into()));
        }
        let lattice = quantization.lattice(tmesh);
        let topology = Topology::build(&work.mesh);
        let cut = &layout.map.cut;
        let map = Map::new(&work.mesh, &topology, &layout.map.uv, &cut.seam, &cut.transition);
        let rims: Vec<Option<Rim>> =
            (0..tmesh.patches.len()).map(|patch| Rim::new(tmesh, &quantization.lengths, patch)).collect();

        let mut report = Report { vertices: lattice.sources.len(), quads: lattice.quads.len(), ..Default::default() };
        let node_on_feature =
            |node: u32| tmesh.nodes[node as usize].arcs.iter().any(|&half| tmesh.arcs[half as usize / 2].feature);
        let drawn = drawn_arcs(work, tmesh, &map);
        let on_shape = |arc: usize| tmesh.arcs[arc].feature && !drawn[arc];
        let node_on_shape = |node: u32| tmesh.nodes[node as usize].arcs.iter().any(|&half| on_shape(half as usize / 2));
        let curves_drawn = !work.guide_lines.is_empty();
        // Each vertex goes where its points are on average. But some points
        // outrank the others: a singularity keeps the vertex where it is,
        // those on a line drawn keep it on that line, those on a border or
        // a hard edge of the shape keep it on that, and a corner of the
        // lines, or a singularity on one, keeps it where it is. Where an arc
        // of no length joins two of them (#195), the vertex goes to the one
        // that ranks higher: a singularity half a quad from a curve drawn
        // goes on the curve, and a curve drawn a quarter of a quad from the
        // edge of a box meets it there, rather than pull it off. A corner of
        // lines drawn, on no hard edge of the shape, yields to one: where a
        // loop runs onto the edge of a box, its corner stays on that edge
        // (#361).
        const FREE: u8 = 0;
        const SINGULAR: u8 = 1;
        const ON_DRAWN: u8 = 2;
        const DRAWN_CORNER: u8 = 3;
        const ON_FEATURE: u8 = 4;
        const PINNED: u8 = 5;
        let mut sum = vec![(Vec3::ZERO, 0.0); lattice.sources.len()];
        let mut rank = vec![FREE; lattice.sources.len()];
        let mut corner = vec![false; lattice.sources.len()];
        for (&source, &vertex) in lattice.points.iter().zip(&lattice.point_vertex) {
            let vertex = vertex as usize;
            let (position, standing) = match source {
                Source::Node(node) => {
                    let data = &tmesh.nodes[node as usize];
                    let walled = node_on_feature(node);
                    corner[vertex] |= data.kind == NodeKind::Corner || (data.kind != NodeKind::Junction && walled);
                    let standing = match data.kind {
                        NodeKind::Junction if node_on_shape(node) => ON_FEATURE,
                        NodeKind::Junction if walled => ON_DRAWN,
                        NodeKind::Junction => FREE,
                        NodeKind::Singularity { .. } if !walled => SINGULAR,
                        _ if curves_drawn && walled && !node_on_shape(node) => DRAWN_CORNER,
                        _ => PINNED,
                    };
                    (data.position, standing)
                }
                Source::Arc { arc, step } => {
                    let data = &tmesh.arcs[arc as usize];
                    let along = step as f64 / quantization.lengths[arc as usize] as f64;
                    let time = data.span[0] + along * (data.span[1] - data.span[0]);
                    let position = match tmesh.traces[data.trace as usize].locate(time) {
                        Some((face, point, _)) => map.position(face, point),
                        None => {
                            report.interpolated += 1;
                            let [from, to] = data.nodes.map(|node| tmesh.nodes[node as usize].position);
                            from.lerp(to, along)
                        }
                    };
                    let standing = match (data.feature, drawn[arc as usize]) {
                        (false, _) => FREE,
                        (true, true) => ON_DRAWN,
                        (true, false) => ON_FEATURE,
                    };
                    (position, standing)
                }
                Source::Patch { patch, i, j } => {
                    let rim = rims[patch as usize].as_ref().expect("a patch with a grid is a rectangle");
                    let (u, v) = rim.real(i as usize, j as usize);
                    let position = match rim.read(tmesh, &map, u, v) {
                        Some(position) => position,
                        None => {
                            report.interpolated += 1;
                            rim.between(tmesh, &map, i as usize, j as usize)
                        }
                    };
                    (position, FREE)
                }
            };
            // The first pinned, corner or singular point wins; otherwise only the
            // points of the highest standing seen so far are averaged.
            if standing > rank[vertex] {
                rank[vertex] = standing;
                sum[vertex] = (Vec3::ZERO, 0.0);
            }
            if standing == rank[vertex]
                && !(matches!(standing, PINNED | DRAWN_CORNER | SINGULAR) && sum[vertex].1 > 0.0)
            {
                sum[vertex].0 += position;
                sum[vertex].1 += 1.0;
            }
        }
        for vertex in 0..rank.len() as u32 {
            if corner[vertex as usize] {
                report.on_corner.push(vertex);
            } else if matches!(rank[vertex as usize], ON_DRAWN | ON_FEATURE) {
                report.on_feature.push(vertex);
            }
        }
        let positions = sum.into_iter().map(|(total, count)| total / f64::max(count, 1.0)).collect();
        let faces = lattice.quads.iter().map(|quad| quad.to_vec()).collect();
        Ok((PolyMesh { positions, faces }, report))
    }
}

/// For each arc of `tmesh`, whether it runs along a line drawn (a guide
/// curve, or a line asked for) rather than along a border or a hard edge of
/// the shape: told by the line of the work mesh nearest its middle.
fn drawn_arcs(work: &WorkMesh, tmesh: &TMesh, map: &Map) -> Vec<bool> {
    let shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
    let lines_drawn: HashSet<[u32; 2]> =
        work.guide_edges.iter().copied().filter(|edge| !shape.contains(edge)).collect();
    if lines_drawn.is_empty() {
        return vec![false; tmesh.arcs.len()];
    }
    let position = |v: u32| work.mesh.positions[v as usize];
    let lines =
        Bvh::from_triangles(work.feature_edges.iter().map(|&[a, b]| [position(a), position(b), position(b)]).collect());
    tmesh
        .arcs
        .iter()
        .map(|arc| {
            if !arc.feature || arc.border {
                return false;
            }
            let middle = match tmesh.traces[arc.trace as usize].locate(0.5 * (arc.span[0] + arc.span[1])) {
                Some((face, point, _)) => map.position(face, point),
                None => {
                    let [from, to] = arc.nodes.map(|node| tmesh.nodes[node as usize].position);
                    from.lerp(to, 0.5)
                }
            };
            lines
                .closest_point(middle)
                .is_some_and(|hit| lines_drawn.contains(&work.feature_edges[hit.triangle as usize]))
        })
        .collect()
}

/// The rim of a rectangle, laid out for reading points inside it.
struct Rim {
    /// Per side, its half-arcs with the real distance from the start of the
    /// side at which each begins.
    halves: [Vec<(HalfArc, f64)>; 4],
    /// Real length of each side.
    real: [f64; 4],
    /// Per side, the real distance from its start of each grid point on it.
    marks: [Vec<f64>; 4],
}

/// Each rectangle of the T-mesh as a grid of quads over its real extent,
/// for a viewer: as many quads a side as its real length in quad edges,
/// one at least and `most` at most, read through the seamless map as the
/// quads to come will be. The quads of each rectangle, by its four
/// corners; none for a patch that is no rectangle, nor where the map
/// cannot be read.
pub(crate) fn patch_fills(work: &WorkMesh, layout: &Layout, most: usize) -> Vec<Vec<[Vec3; 4]>> {
    let tmesh = &layout.tmesh;
    let topology = Topology::build(&work.mesh);
    let cut = &layout.map.cut;
    let map = Map::new(&work.mesh, &topology, &layout.map.uv, &cut.seam, &cut.transition);
    (0..tmesh.patches.len())
        .map(|patch| {
            let Some(rim) = Rim::extent(tmesh, patch) else { return Vec::new() };
            let count = |length: f64| (length.round() as usize).clamp(1, most.max(1));
            let (w, h) = (count(rim.real[0]), count(rim.real[1]));
            let points: Vec<Vec<Option<Vec3>>> = (0..=h)
                .map(|j| {
                    (0..=w)
                        .map(|i| {
                            let (u, v) = (rim.real[0] * i as f64 / w as f64, rim.real[1] * j as f64 / h as f64);
                            rim.read(tmesh, &map, u, v)
                        })
                        .collect()
                })
                .collect();
            let mut quads = Vec::with_capacity(w * h);
            for j in 0..h {
                for i in 0..w {
                    if let (Some(a), Some(b), Some(c), Some(d)) =
                        (points[j][i], points[j][i + 1], points[j + 1][i + 1], points[j + 1][i])
                    {
                        quads.push([a, b, c, d]);
                    }
                }
            }
            quads
        })
        .collect()
}

impl Rim {
    /// The sides of rectangle `patch` and their real lengths, without grid
    /// points: enough to read the surface at real coordinates.
    fn extent(tmesh: &TMesh, patch: usize) -> Option<Self> {
        let patch_data = &tmesh.patches[patch];
        let side_of = patch_data.side_of_each()?;
        let count = patch_data.boundary.len();
        let start = (0..count).find(|&at| side_of[at] == 0 && side_of[(at + count - 1) % count] == 3)?;
        let mut rim = Rim { halves: Default::default(), real: [0.0; 4], marks: Default::default() };
        for at in (0..count).map(|step| (start + step) % count) {
            let (half, side) = (patch_data.boundary[at], side_of[at] as usize);
            rim.halves[side].push((half, rim.real[side]));
            rim.real[side] += tmesh.arcs[half as usize / 2].length;
        }
        Some(rim)
    }

    fn new(tmesh: &TMesh, lengths: &[u32], patch: usize) -> Option<Self> {
        let patch = &tmesh.patches[patch];
        let side_of = patch.side_of_each()?;
        let count = patch.boundary.len();
        let start = (0..count).find(|&at| side_of[at] == 0 && side_of[(at + count - 1) % count] == 3)?;
        let mut rim = Rim { halves: Default::default(), real: [0.0; 4], marks: Default::default() };
        for at in (0..count).map(|step| (start + step) % count) {
            let (half, side) = (patch.boundary[at], side_of[at] as usize);
            let (real, whole) = (tmesh.arcs[half as usize / 2].length, lengths[half as usize / 2]);
            let from = rim.real[side];
            if rim.marks[side].is_empty() {
                rim.marks[side].push(0.0);
            }
            rim.marks[side].extend((1..=whole).map(|step| from + real * step as f64 / whole as f64));
            rim.halves[side].push((half, from));
            rim.real[side] += real;
        }
        let (w, h) = (rim.marks[0].len(), rim.marks[1].len());
        (rim.marks[2].len() == w && rim.marks[3].len() == h).then_some(rim)
    }

    /// Real coordinates, from the first corner along the first two sides,
    /// of grid point `(i, j)`: between where its grid lines leave the rim.
    fn real(&self, i: usize, j: usize) -> (f64, f64) {
        let (w, h) = (self.marks[0].len() - 1, self.marks[1].len() - 1);
        let (across, up) = (i as f64 / w as f64, j as f64 / h as f64);
        // The far sides run backwards round the rim.
        let u = (1.0 - up) * self.marks[0][i] + up * (self.real[2] - self.marks[2][w - i]);
        let v = (1.0 - across) * (self.real[3] - self.marks[3][h - j]) + across * self.marks[1][j];
        (u.clamp(0.0, self.real[0]), v.clamp(0.0, self.real[1]))
    }

    /// The point of a side at real distance `along` from its start: the
    /// triangle, the point in its coordinates, and the direction into the
    /// rectangle there.
    fn on_side(&self, tmesh: &TMesh, side: usize, along: f64) -> Option<(usize, [f64; 2], u8)> {
        let halves = &self.halves[side];
        let after = halves.partition_point(|&(_, from)| from <= along);
        let &(half, from) = halves.get(after.max(1) - 1)?;
        let arc = &tmesh.arcs[half as usize / 2];
        let forward = half.is_multiple_of(2);
        let run = (along - from).clamp(0.0, arc.length);
        let time = if forward { arc.span[0] + run } else { arc.span[1] - run };
        let (face, point, axis) = tmesh.traces[arc.trace as usize].locate(time)?;
        // The rectangle is on the left of its rim.
        Some((face, point, (axis + if forward { 1 } else { 3 }) % 4))
    }

    /// The point of the surface at real coordinates `(u, v)` of the
    /// rectangle: `u` along the first side, then `v` straight in. Where
    /// that way gets stuck, it is walked in from the other sides, the
    /// nearest first: a long rectangle beside a line drawn, read from its
    /// short side, may get stuck on a triangle the line runs round, when
    /// its long side is a few quads away.
    fn read(&self, tmesh: &TMesh, map: &Map, u: f64, v: f64) -> Option<Vec3> {
        let mut ways = self.ways_in(u, v);
        ways[1..].sort_by(|a, b| a.2.total_cmp(&b.2));
        ways.into_iter().find_map(|(side, along, distance)| {
            let (face, point, inwards) = self.on_side(tmesh, side, along)?;
            let (face, point) = map.walk(face, point, inwards, distance)?;
            Some(map.position(face, point))
        })
    }

    /// The ways in to real coordinates `(u, v)` from each side, the first
    /// side first: the side, how far along it the way leaves it, and how
    /// far in it goes. The far sides run backwards round the rim; the
    /// width and height there are between those of the sides at either
    /// end, as in [`Self::real`].
    fn ways_in(&self, u: f64, v: f64) -> [(usize, f64, f64); 4] {
        let across = if self.real[0] > 0.0 { u / self.real[0] } else { 0.0 };
        let up = if self.real[1] > 0.0 { v / self.real[1] } else { 0.0 };
        let height = (1.0 - across) * self.real[3] + across * self.real[1];
        let width = (1.0 - up) * self.real[0] + up * self.real[2];
        [
            (0, u, v),
            (1, up * self.real[1], (width - u).max(0.0)),
            (2, (1.0 - across) * self.real[2], (height - v).max(0.0)),
            (3, (1.0 - up) * self.real[3], u),
        ]
    }

    /// Grid point `(i, j)` put between the four points where its grid lines
    /// leave the rim, for when the map cannot be read.
    fn between(&self, tmesh: &TMesh, map: &Map, i: usize, j: usize) -> Vec3 {
        let (w, h) = (self.marks[0].len() - 1, self.marks[1].len() - 1);
        let on = |side: usize, mark: usize| {
            self.on_side(tmesh, side, self.marks[side][mark]).map(|(face, point, _)| map.position(face, point))
        };
        let ends = [(on(0, i), on(2, w - i), j as f64 / h as f64), (on(3, h - j), on(1, j), i as f64 / w as f64)];
        let mut sum = Vec3::ZERO;
        let mut count = 0.0;
        for (near, far, along) in ends {
            if let (Some(near), Some(far)) = (near, far) {
                sum += near.lerp(far, along);
                count += 1.0;
            }
        }
        sum / f64::max(count, 1.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rim(real: [f64; 4]) -> Rim {
        Rim { halves: Default::default(), real, marks: Default::default() }
    }

    #[test]
    fn every_way_in_reaches_the_same_point() {
        // A long strip beside a line: 8 across, 50 along, the point one in
        // from the long side on the left.
        let ways = rim([8.0, 50.0, 8.0, 50.0]).ways_in(1.0, 20.0);
        assert_eq!(ways, [(0, 1.0, 20.0), (1, 20.0, 7.0), (2, 7.0, 30.0), (3, 30.0, 1.0)]);
    }

    #[test]
    fn the_far_sides_take_the_width_and_height_where_the_way_goes_in() {
        // The far side longer than the first: halfway up, the strip is 9
        // across.
        let ways = rim([8.0, 50.0, 10.0, 50.0]).ways_in(4.0, 25.0);
        assert_eq!(ways[1], (1, 25.0, 5.0));
        assert_eq!(ways[2], (2, 5.0, 25.0));
    }
}
