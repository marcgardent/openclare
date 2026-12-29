//! The cage: quads between the rings, made for a Catmull-Clark subdivision.
//!
//! Each ring is fitted with Bézier segments and gets a number of vertices,
//! even, near its length over the size of the quads, taken on its segments
//! with one on each corner. Each piece of surface between two levels is then
//! filled with quads, by what it joins:
//!
//! - one ring below, one above (a tube): a strip of quads from ring to ring.
//!   Where the two have different numbers of vertices, a few quads take two
//!   edges of the longer ring for none of the other (a pair of poles, 3 and
//!   5, the usual way of changing the number of edges round a tube);
//! - one ring, nothing on the other side (the end of a limb): a cap, a grid
//!   of quads whose four corners are on the ring;
//! - several rings on a side (a limb branching off): the rings of that side
//!   are joined into one loop by bridges between their nearest vertices, two
//!   edges each, through a vertex of the piece between them, and the piece is
//!   a strip or a cap of that loop. Where a bridge leaves a ring, a pole of
//!   valence 5 (the crotch, the armpit).
//!
//! The ring numbers change along a tube only when the length of the ring has
//! drifted far from what its number asks: a ring keeps the number of the one
//! before it as long as its quads stay within a factor of their size.
//!
//! Then the cage is smoothed on the source and its vertices moved off the
//! surface so that its limit surface, not its faces, fits the source
//! ([`openclare::fitting::Kind::LimitSurface`]). The edges that run from a
//! corner of a ring to a corner of the next get a crease.

use std::collections::HashMap;

use openclare::fitting::{Fitter, LeastSquares};
use openclare::math::Vec3;
use openclare::mesh::{PolyMesh, TriMesh};
use openclare::spatial::Bvh;

use crate::bezier::{self, FitSettings};
use crate::levels::Levels;

/// Tuning of the cage.
#[derive(Clone, Debug)]
pub struct CageSettings {
    /// A ring keeps the number of vertices of the ring before it along a
    /// tube while its length over that number stays within this factor of
    /// the size of the quads, either way.
    pub keep_count: f64,
    /// Towards the end of a limb, a ring shorter than this share of the ring
    /// before it is left to the cap.
    pub cap_shrink: f64,
    /// A branch whose rings are all shorter than this many times the size
    /// of the quads, ending in a cap (a finger, a toe, a horn at the scale
    /// of a coarse cage), is left out: the cage goes over its root.
    pub prune: f64,
    /// Rounds of smoothing of the cage on the source.
    pub smoothing: usize,
    /// Fit the limit surface of the cage to the source.
    pub fit_limit: bool,
    /// Fit of the rings by Bézier segments.
    pub fit: FitSettings,
}

impl Default for CageSettings {
    fn default() -> Self {
        Self {
            keep_count: 1.6,
            cap_shrink: 0.85,
            prune: 3.0,
            smoothing: 4,
            fit_limit: true,
            fit: FitSettings::default(),
        }
    }
}

/// A cage and what went into it.
#[derive(Clone, Debug, Default)]
pub struct Cage {
    pub mesh: PolyMesh,
    /// Edges from a corner of a ring to a corner of the next, with a weight
    /// from the sharpness of the corners.
    pub creases: Vec<([u32; 2], f64)>,
    /// The Bézier chain of each ring, as a fine polyline: what the cage
    /// was taken on.
    pub curves: Vec<Vec<Vec3>>,
    /// Pieces joined by bridges, and the bridges made.
    pub junctions: usize,
    pub bridges: usize,
    pub caps: usize,
    /// Edges of the cage with more than two faces, or a face that comes
    /// back on one of its vertices: 0 for a sound cage.
    pub defects: usize,
}

/// Builds the cage of `source` from the rings of `levels`, `spacing` apart,
/// with quads of edges about `spacing` long.
pub fn build(source: &TriMesh, height: &[f64], levels: &Levels, spacing: f64, settings: &CageSettings) -> Cage {
    let surface = Bvh::build(source);
    let onto = |p: Vec3| surface.closest_point(p).map_or(p, |hit| hit.point);
    let mut builder = Builder::default();
    let mut cage = Cage::default();
    let fit = FitSettings { scale: spacing, ..settings.fit.clone() };

    // Each ring's length at the scale of the quads, not that of the grain.
    let lengths: Vec<f64> =
        levels.rings.iter().map(|ring| perimeter(&bezier::resample(&ring.points, spacing / 2.0, 3, 4096))).collect();
    let pruned = pruned(levels, &lengths, settings.prune * spacing);
    // The rings of each piece the cage keeps: those of branches too thin
    // for it left out, and the pieces of those branches with them.
    let sides: Vec<Option<(Vec<u32>, Vec<u32>)>> = levels
        .pieces
        .iter()
        .map(|piece| {
            let keep = |rings: &[u32]| rings.iter().copied().filter(|&r| !pruned[r as usize]).collect::<Vec<u32>>();
            let (lower, upper) = (keep(&piece.lower), keep(&piece.upper));
            (lower.len() + upper.len() > 0 || piece.lower.len() + piece.upper.len() == 0).then_some((lower, upper))
        })
        .collect();
    let lower_of = |p: u32| sides[p as usize].as_ref().map_or(&[][..], |s| &s.0[..]);
    let upper_of = |p: u32| sides[p as usize].as_ref().map_or(&[][..], |s| &s.1[..]);

    // The rings joined one to one, along a tube: the ring before and the
    // ring after each.
    let tube = |p: u32| lower_of(p).len() == 1 && upper_of(p).len() == 1;
    let before = |r: usize| tube(levels.rings[r].below).then(|| lower_of(levels.rings[r].below)[0] as usize);
    let after = |r: usize| tube(levels.rings[r].above).then(|| upper_of(levels.rings[r].above)[0] as usize);

    // Towards the end of a limb the rings shrink fast: those are left to the
    // cap, which then covers the whole end, as the face of a cube covers the
    // end of a quad sphere, rather than adding a pair of poles at each ring.
    let mut dropped = pruned.clone();
    for (r, ring) in levels.rings.iter().enumerate() {
        if pruned[r] {
            continue;
        }
        let ends = |p: u32| lower_of(p).len() + upper_of(p).len() == 1;
        for (end, step) in [(ring.above, &before as &dyn Fn(usize) -> Option<usize>), (ring.below, &after)] {
            if !ends(end) {
                continue;
            }
            let mut at = r;
            while let Some(next) = step(at) {
                if dropped[next] || lengths[at] >= settings.cap_shrink * lengths[next] {
                    break;
                }
                dropped[at] = true;
                at = next;
            }
        }
    }

    // The number of vertices of each ring, lowest level first.
    let mut order: Vec<usize> = (0..levels.rings.len()).filter(|&r| !dropped[r]).collect();
    order.sort_by_key(|&r| levels.rings[r].level);
    let mut count = vec![0usize; levels.rings.len()];
    for &r in &order {
        let wanted = lengths[r] / spacing;
        count[r] = match before(r).filter(|&b| !dropped[b]).map(|b| count[b]) {
            Some(n)
                if n > 0
                    && (n as f64 / wanted) <= settings.keep_count
                    && (wanted / n as f64) <= settings.keep_count =>
            {
                n
            }
            _ => even(wanted),
        };
    }
    // A strip takes at most two edges of one side for each edge of the
    // other (the quads that take two never side by side): where a side is
    // longer than three times the other, the other's longest ring gets more
    // vertices.
    let merged_length = |rings: &[u32], count: &[usize]| {
        let rings: Vec<u32> = rings.iter().copied().filter(|&r| !dropped[r as usize]).collect();
        rings.iter().map(|&r| count[r as usize]).sum::<usize>() + 4 * rings.len().saturating_sub(1)
    };
    for _ in 0..16 {
        let mut changed = false;
        for p in 0..levels.pieces.len() as u32 {
            let (lower, upper) = (lower_of(p), upper_of(p));
            let (a, b) = (merged_length(lower, &count), merged_length(upper, &count));
            if a == 0 || b == 0 {
                continue;
            }
            let (short, long) = if a < b { (lower, b) } else { (upper, a) };
            if 3 * merged_length(short, &count) >= long {
                continue;
            }
            let Some(&widest) = short.iter().filter(|&&r| !dropped[r as usize]).max_by_key(|&&r| count[r as usize])
            else {
                continue;
            };
            let others = merged_length(short, &count) - count[widest as usize];
            count[widest as usize] = even(long.div_ceil(3).saturating_sub(others) as f64 + 1.0);
            changed = true;
        }
        if !changed {
            break;
        }
    }

    // Each ring's vertices, on its Bézier chain.
    let mut ring_vertices: Vec<Vec<u32>> = vec![Vec::new(); levels.rings.len()];
    for &r in &order {
        let chain = bezier::fit(&levels.rings[r].points, &fit);
        cage.curves.push(bezier::polyline(&chain, 12));
        let samples = bezier::sample(&chain, count[r]);
        ring_vertices[r] = samples.iter().map(|s| builder.vertex(s.position, s.corner, r as u32)).collect();
    }

    // The vertices of each piece of the source, for bridges and caps.
    let mut members: Vec<Vec<u32>> = vec![Vec::new(); levels.pieces.len()];
    for (v, &p) in levels.vertex_piece.iter().enumerate() {
        if (p as usize) < members.len() {
            members[p as usize].push(v as u32);
        }
    }
    // The piece a run of rings left to a cap ends on.
    let end_of = |mut r: usize, upwards: bool| loop {
        let next = if upwards { after(r) } else { before(r) };
        match next {
            Some(n) if dropped[n] => r = n,
            _ => break if upwards { levels.rings[r].above } else { levels.rings[r].below } as usize,
        }
    };

    for (p, sides) in sides.iter().enumerate() {
        let Some((piece_lower, piece_upper)) = sides else { continue };
        let any_dropped = |rings: &[u32]| rings.iter().any(|&r| dropped[r as usize]);
        if any_dropped(piece_lower) || any_dropped(piece_upper) {
            // The start of a run of rings left to a cap: the cap closes the
            // kept ring on the tip of the run's last piece.
            if piece_lower.len() == 1 && piece_upper.len() == 1 {
                let (low, high) = (piece_lower[0] as usize, piece_upper[0] as usize);
                if !dropped[low] && dropped[high] {
                    let end = end_of(high, true);
                    let tip = tip(source, height, &members[end], true, spacing);
                    builder.cap(&ring_vertices[low], tip, &onto);
                    cage.caps += 1;
                } else if dropped[low] && !dropped[high] {
                    let end = end_of(low, false);
                    let tip = tip(source, height, &members[end], false, spacing);
                    let reversed: Vec<u32> = ring_vertices[high].iter().rev().copied().collect();
                    builder.cap(&reversed, tip, &onto);
                    cage.caps += 1;
                }
            }
            continue;
        }
        let lower = merged(piece_lower, &ring_vertices, &members[p], source, &mut builder, &mut cage);
        let upper = merged(piece_upper, &ring_vertices, &members[p], source, &mut builder, &mut cage);
        match (lower, upper) {
            (Some(a), Some(b)) => builder.loft(&a, &b),
            (Some(a), None) => {
                let tip = tip(source, height, &members[p], true, spacing);
                builder.cap(&a, tip, &onto);
                cage.caps += 1;
            }
            (None, Some(b)) => {
                let tip = tip(source, height, &members[p], false, spacing);
                let reversed: Vec<u32> = b.iter().rev().copied().collect();
                builder.cap(&reversed, tip, &onto);
                cage.caps += 1;
            }
            (None, None) => {}
        }
    }

    builder.dissolve_lone_vertices();
    let mut mesh = PolyMesh { positions: builder.positions.clone(), faces: builder.faces.clone() };
    cage.defects = defects(&mesh);
    let held: Vec<bool> = builder.corner.iter().map(|&c| c > 0.0).collect();
    smooth(&mut mesh, &held, settings.smoothing, &onto);
    if settings.fit_limit {
        // Held to a quarter of an edge, not to the half `limit-surface` allows:
        // with that, the limit surface of a ring strays too far, and the
        // corners of a long box leave its edges.
        LeastSquares { limit_surface: true, ..LeastSquares::default() }.fit(
            &mut mesh,
            source,
            &surface,
            None,
            &[],
            1.0,
        );
    }
    cage.creases = creases(&mesh, &builder);
    cage.mesh = mesh;
    cage
}

/// The rings of the branches too thin for the cage: from a piece where a
/// shape branches, a run of rings along a tube to a cap, every ring of it
/// shorter than `shortest`. Where every branch of a piece is thin, the piece
/// closes over them as a cap; unless it has no ring on its other side,
/// where the widest stays.
fn pruned(levels: &Levels, lengths: &[f64], shortest: f64) -> Vec<bool> {
    let mut pruned = vec![false; levels.rings.len()];
    let pieces = &levels.pieces;
    let tube = |p: u32| pieces[p as usize].lower.len() == 1 && pieces[p as usize].upper.len() == 1;
    for piece in pieces {
        for (side, upwards) in [(&piece.upper, true), (&piece.lower, false)] {
            if side.len() < 2 {
                continue;
            }
            let mut thin: Vec<(u32, Vec<u32>)> = Vec::new();
            for &first in side {
                let mut run = vec![first];
                let mut at = first as usize;
                let end = loop {
                    let next = if upwards { levels.rings[at].above } else { levels.rings[at].below };
                    if !tube(next) {
                        break next;
                    }
                    at = if upwards { pieces[next as usize].upper[0] } else { pieces[next as usize].lower[0] } as usize;
                    run.push(at as u32);
                };
                let capped = pieces[end as usize].lower.len() + pieces[end as usize].upper.len() == 1;
                if capped && run.iter().all(|&r| lengths[r as usize] < shortest) {
                    thin.push((first, run));
                }
            }
            // Every branch of the side thin, and nothing on the other
            // side: the widest stays, or the piece would be left open.
            let other = if upwards { &piece.lower } else { &piece.upper };
            if thin.len() == side.len() && other.is_empty() {
                let widest = side.iter().copied().max_by(|&a, &b| lengths[a as usize].total_cmp(&lengths[b as usize]));
                thin.retain(|(first, _)| Some(*first) != widest);
            }
            for (_, run) in thin {
                for r in run {
                    pruned[r as usize] = true;
                }
            }
        }
    }
    pruned
}

/// The nearest even number to `x`, 4 at least.
fn even(x: f64) -> usize {
    (((x / 2.0).round() as usize) * 2).max(4)
}

fn perimeter(points: &[Vec3]) -> f64 {
    let n = points.len();
    (0..n).map(|i| (points[(i + 1) % n] - points[i]).length()).sum()
}

/// Where a cap closes: the middle of the part of the piece nearest its end
/// (the highest part for a cap above its ring, the lowest below), within a
/// quarter of a spacing of the end.
fn tip(source: &TriMesh, height: &[f64], members: &[u32], highest: bool, spacing: f64) -> Vec3 {
    let sign = if highest { 1.0 } else { -1.0 };
    let end = members.iter().map(|&v| sign * height[v as usize]).fold(f64::NEG_INFINITY, f64::max);
    let near: Vec<Vec3> = members
        .iter()
        .filter(|&&v| sign * height[v as usize] >= end - 0.25 * spacing)
        .map(|&v| source.positions[v as usize])
        .collect();
    if near.is_empty() {
        return Vec3::ZERO;
    }
    near.iter().copied().sum::<Vec3>() / near.len() as f64
}

/// The rings `rings` of one side of a piece as one loop: the ring itself
/// for one, joined by bridges for several (see the module); none for none.
fn merged(
    rings: &[u32],
    ring_vertices: &[Vec<u32>],
    members: &[u32],
    source: &TriMesh,
    builder: &mut Builder,
    cage: &mut Cage,
) -> Option<Vec<u32>> {
    match rings.len() {
        0 => return None,
        1 => return Some(ring_vertices[rings[0] as usize].clone()),
        _ => {}
    }
    cage.junctions += 1;
    // A tree over the rings, by their nearest vertices (Prim).
    let loops: Vec<&Vec<u32>> = rings.iter().map(|&r| &ring_vertices[r as usize]).collect();
    let mut in_tree = vec![false; loops.len()];
    in_tree[0] = true;
    // For each ring, the bridges leaving it: (at which of its vertices, to
    // which ring, at which of that ring's vertices, through which vertex).
    let mut leaving: Vec<Vec<(usize, usize, usize, u32)>> = vec![Vec::new(); loops.len()];
    for _ in 1..loops.len() {
        let mut best = (f64::INFINITY, 0, 0, 0, 0);
        for (i, a) in loops.iter().enumerate().filter(|(i, _)| in_tree[*i]) {
            for (j, b) in loops.iter().enumerate().filter(|(j, _)| !in_tree[*j]) {
                for (ia, &va) in a.iter().enumerate() {
                    for (jb, &vb) in b.iter().enumerate() {
                        let d = (builder.positions[va as usize] - builder.positions[vb as usize]).length_squared();
                        if d < best.0 {
                            best = (d, i, ia, j, jb);
                        }
                    }
                }
            }
        }
        let (_, i, ia, j, jb) = best;
        in_tree[j] = true;
        let (pa, pb) = (builder.positions[loops[i][ia] as usize], builder.positions[loops[j][jb] as usize]);
        // Through the vertex of the piece most between the two ends.
        let through = members
            .iter()
            .map(|&v| source.positions[v as usize])
            .min_by(|x, y| {
                ((*x - pa).length() + (*x - pb).length()).total_cmp(&((*y - pa).length() + (*y - pb).length()))
            })
            .unwrap_or((pa + pb) * 0.5);
        let middle = builder.vertex(through, 0.0, u32::MAX);
        leaving[i].push((ia, j, jb, middle));
        cage.bridges += 1;
    }
    // Round the tree, each ring walked from where it was entered.
    fn tour(
        ring: usize,
        entry: usize,
        loops: &[&Vec<u32>],
        leaving: &[Vec<(usize, usize, usize, u32)>],
        out: &mut Vec<u32>,
        closing: bool,
    ) {
        let n = loops[ring].len();
        for step in 0..n {
            let at = (entry + step) % n;
            out.push(loops[ring][at]);
            for &(from, child, child_at, middle) in &leaving[ring] {
                if from == at {
                    out.push(middle);
                    tour(child, child_at, loops, leaving, out, true);
                    out.push(middle);
                    out.push(loops[ring][at]);
                }
            }
        }
        if closing {
            out.push(loops[ring][entry]);
        }
    }
    let mut out = Vec::new();
    tour(0, 0, &loops, &leaving, &mut out, false);
    Some(out)
}

/// The cage as it is being made.
#[derive(Default)]
struct Builder {
    positions: Vec<Vec3>,
    /// The break of the ring at each vertex, in degrees: 0 off a corner.
    corner: Vec<f64>,
    /// The ring each vertex lies on; `u32::MAX` for the others.
    ring: Vec<u32>,
    faces: Vec<Vec<u32>>,
}

impl Builder {
    /// A vertex on two quads only, which share both its edges (a strip that
    /// took two edges of a ring of four capped by one quad): the two quads
    /// become one, without it. Vertices left on no face are taken out.
    fn dissolve_lone_vertices(&mut self) {
        loop {
            let mut on: Vec<Vec<usize>> = vec![Vec::new(); self.positions.len()];
            for (f, face) in self.faces.iter().enumerate() {
                for &v in face {
                    on[v as usize].push(f);
                }
            }
            let mut merged = false;
            for (v, faces) in on.iter().enumerate() {
                let &[f, g] = &faces[..] else { continue };
                let v = v as u32;
                let (p, q) = (&self.faces[f], &self.faces[g]);
                if p.len() != 4 || q.len() != 4 {
                    continue;
                }
                // p = (v, a, x, b), q = (v, b, y, a).
                let turn = |face: &Vec<u32>| {
                    let k = face.iter().position(|&w| w == v).unwrap();
                    [face[k], face[(k + 1) % 4], face[(k + 2) % 4], face[(k + 3) % 4]]
                };
                let ([_, a, x, b], [_, b2, y, a2]) = (turn(p), turn(q));
                if a != a2 || b != b2 || x == y {
                    continue;
                }
                self.faces[f] = vec![a, x, b, y];
                self.faces.swap_remove(g);
                merged = true;
                break;
            }
            if !merged {
                break;
            }
        }
        let mut used = vec![false; self.positions.len()];
        for face in &self.faces {
            for &v in face {
                used[v as usize] = true;
            }
        }
        let mut new_index = vec![u32::MAX; self.positions.len()];
        let mut kept = 0u32;
        for v in 0..self.positions.len() {
            if used[v] {
                new_index[v] = kept;
                self.positions[kept as usize] = self.positions[v];
                self.corner[kept as usize] = self.corner[v];
                self.ring[kept as usize] = self.ring[v];
                kept += 1;
            }
        }
        self.positions.truncate(kept as usize);
        self.corner.truncate(kept as usize);
        self.ring.truncate(kept as usize);
        for face in &mut self.faces {
            for v in face.iter_mut() {
                *v = new_index[*v as usize];
            }
        }
    }

    fn vertex(&mut self, position: Vec3, corner: f64, ring: u32) -> u32 {
        self.positions.push(position);
        self.corner.push(corner);
        self.ring.push(ring);
        (self.positions.len() - 1) as u32
    }

    /// Quads between the loop `a` and the loop `b`, `b` on the left of `a`
    /// as it runs (seen from outside), both turning the same way. Where one
    /// is longer, quads take two of its edges for none of the other: as
    /// evenly spread as can be. `b` is started where the strip is least
    /// twisted.
    fn loft(&mut self, a: &[u32], b: &[u32]) {
        let (p, q) = (a.len(), b.len());
        if p == 0 || q == 0 {
            return;
        }
        let a_longer = p >= q;
        // Two edges of the longer for none of the other: the difference is
        // even, both being even.
        let wedges = p.abs_diff(q) / 2;
        let regular = p.min(q);
        let steps = regular + wedges;
        let is_wedge = |s: usize| wedges > 0 && (s + 1) * wedges / steps > s * wedges / steps;
        // The rungs from `a` to `b` of each step, for a start of `b`.
        let pos = |v: u32| self.positions[v as usize];
        let cost = |shift: usize| {
            let (mut i, mut j, mut sum) = (0, shift, 0.0);
            for s in 0..steps {
                sum += (pos(a[i % p]) - pos(b[j % q])).length_squared();
                match (is_wedge(s), a_longer) {
                    (false, _) => {
                        i += 1;
                        j += 1;
                    }
                    (true, true) => i += 2,
                    (true, false) => j += 2,
                }
            }
            sum
        };
        let shift = (0..q).min_by(|&x, &y| cost(x).total_cmp(&cost(y))).unwrap_or(0);
        let (mut i, mut j) = (0, shift);
        for s in 0..steps {
            let ai = |k: usize| a[(i + k) % p];
            let bj = |k: usize| b[(j + k) % q];
            match (is_wedge(s), a_longer) {
                (false, _) => {
                    self.faces.push(vec![ai(0), ai(1), bj(1), bj(0)]);
                    i += 1;
                    j += 1;
                }
                (true, true) => {
                    self.faces.push(vec![ai(0), ai(1), ai(2), bj(0)]);
                    i += 2;
                }
                (true, false) => {
                    self.faces.push(vec![ai(0), bj(2), bj(1), bj(0)]);
                    j += 2;
                }
            }
        }
    }

    /// Closes the loop `ring` (the disk on its left, seen from outside) by a
    /// grid: the loop is cut into four sides of `a`, `b`, `a` and `b` edges
    /// (`a + b` half its length, so that the grid has its four poles of
    /// valence 3 on the loop and none inside), at the place and in the
    /// proportions that make its four corners closest to a rectangle of
    /// square cells. The
    /// inside of the grid is blended from its sides (a Coons patch), raised
    /// towards `tip` and laid on the surface.
    fn cap(&mut self, ring: &[u32], tip: Vec3, onto: &dyn Fn(Vec3) -> Vec3) {
        let n = ring.len();
        if n < 4 || n % 2 == 1 {
            return;
        }
        let half = n / 2;
        let position = |k: usize| self.positions[ring[k % n] as usize];
        // The four corners of the grid should make a rectangle whose sides
        // hold their edges at the same step: the chords between them,
        // each over its count of edges, alike, and the diagonals equal.
        let mut best = (f64::INFINITY, 0, 1);
        for a in 1..half {
            let b = half - a;
            for start in 0..n {
                let corners =
                    [position(start), position(start + a), position(start + a + b), position(start + 2 * a + b)];
                let chord = |k: usize| (corners[(k + 1) % 4] - corners[k]).length();
                let steps = [chord(0) / a as f64, chord(1) / b as f64, chord(2) / a as f64, chord(3) / b as f64];
                let mean = steps.iter().sum::<f64>() / 4.0;
                let diagonals = [(corners[2] - corners[0]).length(), (corners[3] - corners[1]).length()];
                let skew = (diagonals[0] - diagonals[1]) / (diagonals[0] + diagonals[1]).max(f64::MIN_POSITIVE);
                let spread = steps.iter().map(|s| (s - mean).powi(2)).sum::<f64>()
                    / (mean * mean).max(f64::MIN_POSITIVE)
                    + skew * skew;
                if spread < best.0 - 1e-12 {
                    best = (spread, start, a);
                }
            }
        }
        let (_, start, a) = best;
        let b = half - a;
        // The grid, (a + 1) by (b + 1) vertices: i along the first side,
        // j along the second.
        let at = |k: usize| ring[(start + k) % n];
        let border = |i: usize, j: usize| -> Option<u32> {
            match (i, j) {
                (_, 0) => Some(at(i)),
                (i, _) if i == a => Some(at(a + j)),
                (_, j) if j == b => Some(at(a + b + (a - i))),
                (0, _) => Some(at(2 * a + b + (b - j))),
                _ => None,
            }
        };
        let p = |i: usize, j: usize, this: &Self| this.positions[border(i, j).unwrap() as usize];
        // The middle of the loop: what the tip raises.
        let middle = (0..n).map(position).sum::<Vec3>() / n as f64;
        let mut grid = vec![vec![0u32; b + 1]; a + 1];
        for (i, row) in grid.iter_mut().enumerate() {
            for (j, cell) in row.iter_mut().enumerate() {
                if let Some(v) = border(i, j) {
                    *cell = v;
                    continue;
                }
                let (u, v) = (i as f64 / a as f64, j as f64 / b as f64);
                let coons = (p(i, 0, self) * (1.0 - v) + p(i, b, self) * v)
                    + (p(0, j, self) * (1.0 - u) + p(a, j, self) * u)
                    - (p(0, 0, self) * ((1.0 - u) * (1.0 - v))
                        + p(a, 0, self) * (u * (1.0 - v))
                        + p(a, b, self) * (u * v)
                        + p(0, b, self) * ((1.0 - u) * v));
                let bump = 16.0 * u * (1.0 - u) * v * (1.0 - v);
                *cell = self.vertex(onto(coons + (tip - middle) * bump), 0.0, u32::MAX);
            }
        }
        for i in 0..a {
            for j in 0..b {
                self.faces.push(vec![grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]);
            }
        }
    }
}

/// Edges with more than two faces, faces with a repeated vertex, and edges
/// walked twice the same way (two faces turned against each other).
fn defects(mesh: &PolyMesh) -> usize {
    let mut walked: HashMap<(u32, u32), usize> = HashMap::new();
    let mut bad = 0;
    for face in &mesh.faces {
        let n = face.len();
        if (0..n).any(|i| (i + 1..n).any(|j| face[i] == face[j])) {
            bad += 1;
        }
        for k in 0..n {
            *walked.entry((face[k], face[(k + 1) % n])).or_default() += 1;
        }
    }
    bad + walked.values().filter(|&&c| c > 1).count()
}

/// Laplacian smoothing on the source: each vertex to the middle of its
/// neighbours, then back onto the surface; those `held` stay.
fn smooth(mesh: &mut PolyMesh, held: &[bool], rounds: usize, onto: &dyn Fn(Vec3) -> Vec3) {
    let mut neighbours = vec![Vec::new(); mesh.positions.len()];
    for face in &mesh.faces {
        let n = face.len();
        for k in 0..n {
            let (a, b) = (face[k], face[(k + 1) % n]);
            neighbours[a as usize].push(b);
            neighbours[b as usize].push(a);
        }
    }
    for list in &mut neighbours {
        list.sort_unstable();
        list.dedup();
    }
    for _ in 0..rounds {
        let before = mesh.positions.clone();
        for (v, p) in mesh.positions.iter_mut().enumerate() {
            if held.get(v).copied().unwrap_or(false) || neighbours[v].is_empty() {
                continue;
            }
            let mean = neighbours[v].iter().map(|&w| before[w as usize]).sum::<Vec3>() / neighbours[v].len() as f64;
            *p = onto(0.5 * (before[v] + mean));
        }
    }
}

/// The creases: edges from a corner of one ring to a corner of another,
/// weighted by the sharper of the two corners, as the core weighs folds
/// (none at 30°, full at 70°).
fn creases(mesh: &PolyMesh, builder: &Builder) -> Vec<([u32; 2], f64)> {
    let mut seen = std::collections::HashSet::new();
    let mut out = Vec::new();
    for face in &mesh.faces {
        let n = face.len();
        for k in 0..n {
            let (a, b) = (face[k], face[(k + 1) % n]);
            let (ca, cb) = (builder.corner[a as usize], builder.corner[b as usize]);
            if ca <= 0.0 || cb <= 0.0 || builder.ring[a as usize] == builder.ring[b as usize] {
                continue;
            }
            if !seen.insert((a.min(b), a.max(b))) {
                continue;
            }
            let weight = ((ca.min(cb) - 30.0) / 40.0).clamp(0.0, 1.0);
            if weight > 0.0 {
                out.push(([a.min(b), a.max(b)], weight));
            }
        }
    }
    out
}
