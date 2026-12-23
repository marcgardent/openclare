//! Lays guide curves into a mesh as lines of edges.
//!
//! A guide curve is a polyline drawn on the surface, along which the quad
//! mesh should have a line of edges. The rest of the chain already knows how
//! to follow lines of edges of the work mesh: creases and borders. So a
//! curve is cut into the mesh: every edge it crosses is split where it
//! crosses, the pieces of the curve between two crossings become edges, and
//! those are marked to be kept like a crease.
//!
//! The curve is taken a short stretch at a time. Each stretch stands in a
//! plane, that of the stretch and of the direction the surface faces there;
//! the edges of the mesh that go through that plane, between the two ends
//! of the stretch and close to it, are the ones it crosses.

use std::collections::HashMap;

use super::dynamic_mesh::DynamicMesh;
use crate::math::Vec3;
use crate::spatial::Bvh;
use crate::stop::Stop;

/// A polyline on the surface for the quad mesh to have edges along.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct GuideCurve {
    pub points: Vec<Vec3>,
    /// Whether the last point joins the first.
    pub closed: bool,
    /// Whether the edges along it are hard edges of the result, as if the
    /// surface had a crease there, and not only a line of edges.
    pub sharp: bool,
    /// Whether the chain may let go of it where the quads cannot follow it:
    /// a curve that may be let go. One that may not (the default) is
    /// locked: other hard edges give way to it, and if nothing can hold it
    /// the piece is not meshed (see [`crate::Error::CurveLetGo`]).
    pub free: bool,
}

/// What laying the curves did.
#[derive(Clone, Debug, Default)]
pub(crate) struct Laid {
    /// The stretches of the curves, on the surface: what the vertices of
    /// the lines are held on from here on.
    pub segments: Vec<[Vec3; 2]>,
    /// For each stretch, whether it belongs to a curve drawn as a hard edge.
    pub sharp: Vec<bool>,
    /// For each stretch, the index of its curve among those given.
    pub curve: Vec<u32>,
    /// Places where two points of a curve in a row ended up with no edge
    /// between them: the line is broken there.
    pub gaps: usize,
}

/// The shortest way from `from` to `to` along edges of `mesh`, through
/// vertices no farther than `reach` from either and that are not among
/// `taken` (the line must not come back on itself); `None` if there is none.
fn bridge(mesh: &DynamicMesh, from: u32, to: u32, reach: f64, taken: &[u32]) -> Option<Vec<u32>> {
    let (start, goal) = (mesh.positions[from as usize], mesh.positions[to as usize]);
    if start.distance(goal) > reach {
        return None;
    }
    let mut best: HashMap<u32, (f64, u32)> = HashMap::from([(from, (0.0, from))]);
    let mut open = vec![from];
    while !open.is_empty() {
        // Few vertices are in reach: the nearest is found by looking.
        let (at, &v) = open.iter().enumerate().min_by(|a, b| best[a.1].0.total_cmp(&best[b.1].0))?;
        open.swap_remove(at);
        if v == to {
            let mut way = vec![to];
            while *way.last()? != from {
                way.push(best[way.last()?].1);
            }
            way.reverse();
            return Some(way);
        }
        let so_far = best[&v].0;
        for next in mesh.neighbors(v) {
            let p = mesh.positions[next as usize];
            let length = so_far + mesh.positions[v as usize].distance(p);
            let within = p.distance(start) <= reach && p.distance(goal) <= reach;
            let within = within && (next == to || !taken.contains(&next));
            if within && best.get(&next).is_none_or(|&(known, _)| length < known) {
                best.insert(next, (length, v));
                if !open.contains(&next) {
                    open.push(next);
                }
            }
        }
    }
    None
}

/// A crossing nearer than this to an end of the edge, as a share of its
/// length, uses the vertex there instead of making a new one next to it.
const SNAP: f64 = 0.2;
/// A vertex nearer than this to a curve, as a share of the mean edge, is on
/// it already; a point of a curve this near a face lies on it.
const ON: f64 = 1e-2;
/// Cosine of the angle two faces part by for the edge between them to be a
/// fold: a curve on it lies on both.
const FOLD_COS: f64 = 0.985;
/// Cosine of the angle three faces part by, two by two, for the point they
/// meet at to be a corner of the shape.
const CORNER_COS: f64 = 0.7;
/// A curve that passes a corner of the shape nearer than this, as a share of
/// the mean edge, goes through it: no quad fits between the two.
const THROUGH: f64 = 0.5;

/// Cuts `curves` into `mesh`, whose shape is `surface` (with `face_normals`
/// for its triangles), and marks them as lines to keep; not all of them once
/// `stop` is set.
pub(crate) fn imprint(
    mesh: &mut DynamicMesh,
    surface: &Bvh,
    face_normals: &[Vec3],
    curves: &[GuideCurve],
    stop: &Stop,
) -> Laid {
    let mut laid = Laid::default();
    if curves.iter().all(|curve| curve.points.len() < 2) {
        return laid;
    }
    let Some(mut imprinter) = Imprinter::new(mesh, surface, face_normals) else { return laid };
    let mut touched: Vec<u32> = Vec::new();
    for (index, curve) in curves.iter().enumerate().filter(|(_, curve)| curve.points.len() >= 2) {
        if stop.is_set() {
            break;
        }
        let (curve, corners) = imprinter.through_corners(curve);
        let curve = &curve;
        let stretches = imprinter.stretches_of(curve);
        if stretches.is_empty() {
            continue;
        }
        laid.segments.extend(stretches.iter().map(|stretch| [stretch.from, stretch.to()]));
        laid.sharp.resize(laid.segments.len(), curve.sharp);
        laid.curve.resize(laid.segments.len(), index as u32);
        let places = imprinter.places_near(&stretches);
        let crossings = imprinter.crossings(curve, &stretches, &places);
        let path = imprinter.cut_through(curve, &stretches, &places, crossings);
        imprinter.mark_path(curve, &path, &mut laid, &mut touched);
        // A corner of the shape is one of the curve too: held, or the line
        // would slide across it.
        for v in corners.into_iter().filter(|v| path.contains(v)) {
            imprinter.mesh.pin(v);
        }
        touched.extend(path);
    }
    // Where curves end, meet or cross a crease, a corner. Along a curve,
    // none: two crossings a hair apart can make it look as if it turned
    // sharply there, and a vertex held for that would keep the kink.
    for v in touched {
        imprinter.mesh.refresh_corner(v);
        imprinter.mesh.let_slide(v);
    }
    laid
}

/// A stretch of a curve, about as long as an edge, both ends on the surface.
#[derive(Clone, Copy)]
struct Stretch {
    from: Vec3,
    along: Vec3,
    /// To the side of the curve, on the surface.
    across: Vec3,
    /// Out of the surface.
    facing: Vec3,
    length: f64,
}

impl Stretch {
    fn to(&self) -> Vec3 {
        self.from + self.along * self.length
    }
}

/// Where a vertex near a curve is: how far from it, how far to its side,
/// and how far along it, in stretches.
#[derive(Clone, Copy)]
struct Place {
    away: f64,
    side: f64,
    along: f64,
}

/// An edge `(a, b)` that crosses a curve, `at` stretches along it.
struct Crossing {
    at: f64,
    a: u32,
    b: u32,
}

/// The mesh the curves are cut into, with its vertices by where they are.
struct Imprinter<'a> {
    mesh: &'a mut DynamicMesh,
    surface: &'a Bvh,
    face_normals: &'a [Vec3],
    /// The mean edge.
    spacing: f64,
    /// The vertices by where they are, to find those near a stretch.
    cells: HashMap<[i64; 3], Vec<u32>>,
}

impl<'a> Imprinter<'a> {
    fn new(mesh: &'a mut DynamicMesh, surface: &'a Bvh, face_normals: &'a [Vec3]) -> Option<Self> {
        let edges = mesh.edges();
        let length_of = |a: u32, b: u32| mesh.positions[a as usize].distance(mesh.positions[b as usize]);
        let spacing = edges.iter().map(|&(a, b)| length_of(a, b)).sum::<f64>() / edges.len().max(1) as f64;
        if !(spacing.is_finite() && spacing > 0.0) {
            return None;
        }
        let mut imprinter = Imprinter { mesh, surface, face_normals, spacing, cells: HashMap::new() };
        for v in (0..imprinter.mesh.vertex_count() as u32).filter(|&v| imprinter.mesh.is_live_vertex(v)) {
            let cell = imprinter.cell_of(imprinter.mesh.positions[v as usize]);
            imprinter.cells.entry(cell).or_default().push(v);
        }
        Some(imprinter)
    }

    fn cell_of(&self, p: Vec3) -> [i64; 3] {
        (p / (2.0 * self.spacing)).floor().to_array().map(|c| c as i64)
    }

    /// The point of the surface nearest to `point`, and the way the surface
    /// faces there: on a hard edge or a corner, the mean of the faces that
    /// meet there. Read from one of them alone, the other lies in the plane
    /// the sides of the curve are told by: no edge is seen to cross the
    /// curve, and the line is lost there.
    fn on_surface(&self, point: Vec3) -> Option<(Vec3, Vec3)> {
        let hit = self.surface.closest_point(point)?;
        let facing = self.facings_at(hit.point, FOLD_COS);
        let mean = facing.iter().copied().sum::<Vec3>();
        // Two sheets back to back have no mean.
        let facing = if mean.length() > 0.1 { mean.normalize() } else { self.face_normals[hit.triangle as usize] };
        Some((hit.point, facing))
    }

    /// The ways the faces at `point`, on the surface, face: one for all
    /// those that part by less than the angle of cosine `apart`.
    fn facings_at(&self, point: Vec3, apart: f64) -> Vec<Vec3> {
        let mut facings: Vec<Vec3> = Vec::new();
        while let Some(other) = self.surface.closest_point_where(point, ON * self.spacing, |t| {
            let normal = self.face_normals[t as usize];
            normal.length_squared() > 0.5 && facings.iter().all(|known| known.dot(normal) < apart)
        }) {
            facings.push(self.face_normals[other.triangle as usize]);
        }
        facings
    }

    /// The vertices in the cells round the box from `low` to `high`.
    fn vertices_within(&self, low: Vec3, high: Vec3) -> impl Iterator<Item = u32> + '_ {
        let (low, high) = (self.cell_of(low), self.cell_of(high));
        (low[0]..=high[0])
            .flat_map(move |x| (low[1]..=high[1]).flat_map(move |y| (low[2]..=high[2]).map(move |z| [x, y, z])))
            .filter_map(|cell| self.cells.get(&cell))
            .flatten()
            .copied()
            .filter(|&v| self.mesh.is_live_vertex(v))
    }

    /// `curve` through the corners of the shape it passes by, as one drawn
    /// along the edges of a box does those of the box, and the vertices at
    /// those corners. A curve drawn by hand, or thinned to stretches as long
    /// as an edge, goes across them.
    fn through_corners(&self, curve: &GuideCurve) -> (GuideCurve, Vec<u32>) {
        let points = &curve.points;
        let reach = THROUGH * self.spacing;
        // For each corner, how near the curve passes and where along it.
        let mut passed: HashMap<u32, (f64, f64)> = HashMap::new();
        let mut known: HashMap<u32, bool> = HashMap::new();
        for k in 0..points.len() - 1 + curve.closed as usize {
            let (from, to) = (points[k], points[(k + 1) % points.len()]);
            let way = to - from;
            for v in self.vertices_within(from.min(to) - Vec3::splat(reach), from.max(to) + Vec3::splat(reach)) {
                let p = self.mesh.positions[v as usize];
                let t = ((p - from).dot(way) / way.length_squared().max(f64::MIN_POSITIVE)).clamp(0.0, 1.0);
                let away = p.distance(from + way * t);
                if away < reach
                    && passed.get(&v).is_none_or(|&(nearest, _)| away < nearest)
                    && *known.entry(v).or_insert_with(|| self.facings_at(p, CORNER_COS).len() > 2)
                {
                    passed.insert(v, (away, k as f64 + t));
                }
            }
        }
        let mut corners: Vec<(f64, u32)> = passed.into_iter().map(|(v, (_, at))| (at, v)).collect();
        corners.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.cmp(&b.1)));
        let place = |v: u32| self.mesh.positions[v as usize];
        let mut through: Vec<Vec3> = Vec::with_capacity(points.len() + corners.len());
        let mut ahead = corners.iter().copied().peekable();
        for (k, &point) in points.iter().enumerate() {
            if corners.iter().all(|&(_, v)| place(v).distance(point) >= reach) {
                through.push(point);
            }
            while let Some((_, v)) = ahead.next_if(|&(at, _)| at < (k + 1) as f64 || k + 1 == points.len()) {
                through.push(place(v));
            }
        }
        if corners.is_empty() || through.len() < 2 {
            return (curve.clone(), Vec::new());
        }
        (GuideCurve { points: through, ..*curve }, corners.into_iter().map(|(_, v)| v).collect())
    }

    /// The points of `curve`, those closer than half an edge passed over:
    /// the crossings are told apart by how many stretches lie between them,
    /// so stretches much shorter than an edge would put those of one edge
    /// too far apart.
    fn points_of(&self, curve: &GuideCurve) -> Vec<Vec3> {
        let mut points: Vec<Vec3> = Vec::with_capacity(curve.points.len() + 1);
        let last_point = curve.points.len() - 1;
        for (k, &point) in curve.points.iter().enumerate() {
            let end = k == last_point && !curve.closed;
            match points.last() {
                Some(&kept) if kept.distance(point) < 0.5 * self.spacing => {
                    if end && points.len() > 1 {
                        *points.last_mut().expect("not empty") = point;
                    } else if end {
                        points.push(point);
                    }
                }
                _ => points.push(point),
            }
        }
        points
    }

    /// The stretches of `curve`, about as long as an edge, each end back on
    /// the surface.
    fn stretches_of(&self, curve: &GuideCurve) -> Vec<Stretch> {
        let points = self.points_of(curve);
        if points.len() < 2 {
            return Vec::new();
        }
        let mut ends: Vec<(Vec3, Vec3)> = Vec::new();
        let count = points.len() + curve.closed as usize;
        for k in 0..count - 1 {
            let (from, to) = (points[k], points[(k + 1) % points.len()]);
            let pieces = (from.distance(to) / self.spacing).ceil().max(1.0) as usize;
            ends.extend((0..pieces).filter_map(|step| self.on_surface(from.lerp(to, step as f64 / pieces as f64))));
        }
        if !curve.closed
            && let Some(end) = self.on_surface(*points.last().expect("at least two points"))
        {
            ends.push(end);
        }
        if curve.closed
            && let Some(&first) = ends.first()
        {
            ends.push(first);
        }
        ends.windows(2)
            .filter_map(|pair| {
                let ((from, facing_from), (to, facing_to)) = (pair[0], pair[1]);
                let (along, length) = ((to - from).normalize_or_zero(), from.distance(to));
                let facing = (facing_from + facing_to).normalize_or_zero();
                let across = along.cross(facing).normalize_or_zero();
                (length > 1e-9 * self.spacing && across.length_squared() > 0.5).then_some(Stretch {
                    from,
                    along,
                    across,
                    facing,
                    length,
                })
            })
            .collect()
    }

    /// Where each vertex near the curve is, told from the stretch nearest
    /// to it. Told stretch by stretch instead, with a plane each, the edges
    /// that pass where two stretches meet at an angle would be seen twice
    /// or not at all.
    fn places_near(&self, stretches: &[Stretch]) -> HashMap<u32, Place> {
        let reach = 2.0 * self.spacing;
        let mut places: HashMap<u32, Place> = HashMap::new();
        for (index, stretch) in stretches.iter().enumerate() {
            let Stretch { from, along, across, facing, length } = *stretch;
            let to = stretch.to();
            let (low, high) =
                (self.cell_of(from.min(to) - Vec3::splat(reach)), self.cell_of(from.max(to) + Vec3::splat(reach)));
            for x in low[0]..=high[0] {
                for y in low[1]..=high[1] {
                    for z in low[2]..=high[2] {
                        for &v in self.cells.get(&[x, y, z]).map_or(&[][..], Vec::as_slice) {
                            if !self.mesh.is_live_vertex(v) || self.mesh.normal(v).dot(facing) < 0.2 {
                                continue;
                            }
                            let offset = self.mesh.positions[v as usize] - from;
                            let run = offset.dot(along).clamp(0.0, length);
                            let away = (offset - along * run).length();
                            if away < reach && places.get(&v).is_none_or(|known| away < known.away) {
                                let along = index as f64 + run / length;
                                places.insert(v, Place { away, side: offset.dot(across), along });
                            }
                        }
                    }
                }
            }
        }
        places
    }

    /// Whether a vertex at `place` is on the curve. Told by the side it is
    /// on, one along an edge of the mesh the curve follows would be on either
    /// by the last digits, and the edge would be cut anywhere along it.
    fn is_on(&self, place: &Place) -> bool {
        place.away <= ON * self.spacing
    }

    /// The edges that cross the curve: their two ends on either side, about
    /// as far along it, neither on it; past the ends of an open curve none
    /// does. In order along the curve.
    fn crossings(&self, curve: &GuideCurve, stretches: &[Stretch], places: &HashMap<u32, Place>) -> Vec<Crossing> {
        let last = stretches.len() as f64;
        let mut crossings: Vec<Crossing> = Vec::new();
        for (&a, place_a) in places.iter().filter(|(_, place)| !self.is_on(place)) {
            for b in self.mesh.neighbors(a) {
                let Some(place_b) = places.get(&b).filter(|place| !self.is_on(place)) else { continue };
                let (side_a, side_b, along_a, along_b) = (place_a.side, place_b.side, place_a.along, place_b.along);
                if a > b || (side_a > 0.0) == (side_b > 0.0) {
                    continue;
                }
                let mut apart = (along_a - along_b).abs();
                if curve.closed {
                    apart = apart.min(last - apart);
                }
                let t = side_a / (side_a - side_b);
                let mut at = along_a + t * (along_b - along_a);
                if curve.closed && (along_a - along_b).abs() > 0.5 * last {
                    // The two ends are on either side of where the curve closes.
                    let (first, second) =
                        if along_a < along_b { (along_a + last, along_b) } else { (along_a, along_b + last) };
                    at = (first + t * (second - first)).rem_euclid(last);
                }
                let beyond = !curve.closed && (at <= 0.0 || at >= last);
                if apart < 3.0 && !beyond {
                    crossings.push(Crossing { at, a, b });
                }
            }
        }
        crossings.sort_by(|x, y| x.at.total_cmp(&y.at).then((x.a, x.b).cmp(&(y.a, y.b))));
        crossings
    }

    /// Brings the curve through the mesh at each crossing, and returns the
    /// vertices it goes through, in order along it. The vertices already on
    /// it (those of an edge of the mesh it follows, the one an end is at) are
    /// taken as they are, whatever holds them.
    fn cut_through(
        &mut self,
        curve: &GuideCurve,
        stretches: &[Stretch],
        places: &HashMap<u32, Place>,
        crossings: Vec<Crossing>,
    ) -> Vec<u32> {
        let mut on: HashMap<u32, f64> =
            places.iter().filter(|(_, place)| self.is_on(place)).map(|(&v, place)| (v, place.along)).collect();
        for Crossing { at, a, b } in crossings {
            if !self.mesh.has_edge(a, b) {
                continue;
            }
            // Where the edge crosses, told again from where its ends are now:
            // an end brought onto the curve by an earlier crossing has moved.
            let index = (at as usize).min(stretches.len() - 1);
            let Stretch { from, along, across, length, .. } = stretches[index];
            let (pa, pb) = (self.mesh.positions[a as usize], self.mesh.positions[b as usize]);
            let (side_a, side_b) = ((pa - from).dot(across), (pb - from).dot(across));
            if side_a * side_b > 0.0 {
                // It no longer does.
                continue;
            }
            let t = if side_a == side_b { 0.0 } else { side_a / (side_a - side_b) };
            let point = pa.lerp(pb, t);
            let (run, hair) = ((point - from).dot(along), ON * self.spacing);
            if !curve.closed && (index == 0 && run <= hair || index + 1 == stretches.len() && run >= length - hair) {
                // Told from how far along the curve its two ends are, it
                // seemed to; it crosses past the end, or right across it, as
                // an edge that cuts off the corner the curve ends at.
                continue;
            }
            let Some(vertex) = self.vertex_at(a, b, t, point, &on) else { continue };
            on.entry(vertex).or_insert(index as f64 + run / length);
        }
        let mut path: Vec<(f64, u32)> = on.into_iter().map(|(v, at)| (at, v)).collect();
        path.sort_by(|x, y| x.0.total_cmp(&y.0).then(x.1.cmp(&y.1)));
        let mut path: Vec<u32> = path.into_iter().map(|(_, v)| v).collect();
        if curve.closed && path.len() > 2 && path.first() == path.last() {
            path.pop();
        }
        path
    }

    /// The vertex the curve goes through where it crosses the edge `(a, b)`
    /// at `point`, `t` of the way; none if it is a vertex already `on` it.
    /// Close to a vertex, the curve goes through it rather than next to it,
    /// if it can be brought onto the curve: one that is held, or that would
    /// fold a triangle, is left alone and the edge is split after all.
    fn vertex_at(&mut self, a: u32, b: u32, t: f64, point: Vec3, on: &HashMap<u32, f64>) -> Option<u32> {
        let close = if t < SNAP { Some(a) } else { Some(b).filter(|_| t > 1.0 - SNAP) };
        let moved = close.filter(|&v| {
            !on.contains_key(&v)
                && self.mesh.feature_degree(v) == 0
                && self.mesh.move_keeps_orientation(v, point, u32::MAX)
        });
        match (moved, close) {
            (Some(v), _) => {
                self.mesh.positions[v as usize] = point;
                Some(v)
            }
            // Already on the line: the same vertex.
            (None, Some(v)) if on.contains_key(&v) => None,
            _ => {
                let v = self.mesh.split(a, b, point);
                let cell = self.cell_of(point);
                self.cells.entry(cell).or_default().push(v);
                Some(v)
            }
        }
    }

    /// Marks the edges between the vertices of `path` as a line. Where a
    /// crossing was missed between two of them (the surface turns sharply
    /// there, or the stretches met at an odd angle), the line goes on along
    /// the edges that are there, the shortest way.
    fn mark_path(&mut self, curve: &GuideCurve, path: &[u32], laid: &mut Laid, touched: &mut Vec<u32>) {
        let links = path.len() - (!curve.closed || path.len() < 3) as usize;
        for k in 0..links.min(path.len()) {
            let (a, b) = (path[k], path[(k + 1) % path.len()]);
            if a == b {
                continue;
            }
            if self.mesh.has_edge(a, b) {
                self.mesh.mark_feature(a, b);
                continue;
            }
            match bridge(self.mesh, a, b, 3.0 * self.spacing, path) {
                Some(way) => {
                    for pair in way.windows(2) {
                        self.mesh.mark_feature(pair[0], pair[1]);
                    }
                    touched.extend(way);
                }
                None => laid.gaps += 1,
            }
        }
    }
}

/// Does away with the triangles that a line runs round: two edges of the
/// line in a row and, closing them into a triangle, the chord between their
/// far ends. Such a triangle is bound to be flat once the line is straight
/// in the map, and the chord sends astray whatever is traced along the line.
/// The chord is turned to join the middle of the two edges to the vertex
/// that faced it, wherever that keeps the surface as it is.
pub(crate) fn unpinch(mesh: &mut DynamicMesh) {
    for _ in 0..4 {
        let mut turned = 0;
        for v in 0..mesh.vertex_count() as u32 {
            if !mesh.is_live_vertex(v) {
                continue;
            }
            let [a, b] = mesh.feature_neighbors(v)[..] else { continue };
            if mesh.has_edge(a, b) && !mesh.is_feature(a, b) && mesh.can_flip(a, b).is_some() {
                mesh.flip(a, b);
                turned += 1;
            }
        }
        if turned == 0 {
            break;
        }
    }
}
