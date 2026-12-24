//! Curves drawn on a surface as on a sheet of paper (docs/SURFACE_BEZIER.md):
//! the one implementation of the surface Bezier that the Blender add-on calls
//! through the C interface and Blade calls in Rust.
//!
//! A control point is a place of the mesh, a triangle and barycentric
//! coordinates in it beside its position; its two handles are tangent
//! vectors in the plane of that triangle. A segment is the planar cubic of
//! its four controls drawn in the tangent plane at its start and *rolled*
//! onto the mesh without slipping: each short step of the planar curve is
//! traced across the triangles along the straightest line (Polthier and
//! Schmies), the frame of the start carried with it, each triangle unfolded
//! onto the next about their shared edge. Where the walk misses the next
//! control point, the end of the planar curve is corrected by the miss read
//! in the frame carried there (shooting), and the far handle with it, until
//! the segment ends on its point and arrives along its handle. Every point
//! is on the mesh by construction; nothing is projected from the volume;
//! where the mesh unfolds flat (the faces of a box) the segment is exactly
//! the Bezier drawn on the unfolded sheet.
//!
//! A step that runs exactly through a vertex crosses no edge: it goes on
//! into the face that leaves as much angle round the vertex on its left as
//! on its right, half the total angle Θ each (the straightest line of
//! Polthier and Schmies, docs/GEODESICS.md).

use std::f64::consts::TAU;

use glam::{DMat3, DQuat, DVec2};

use crate::drawn::box_of;
use crate::math::{INVALID, Vec3, tangent_frame};
use crate::mesh::TriMesh;
use crate::mesh::topology::twins;
use crate::spatial::Bvh;

/// How many times the end of a segment is corrected at most.
const ROUNDS: usize = 40;
/// A segment ends this near its control point, as a part of its length.
const CLOSED: f64 = 1e-9;
/// How many times the handles of a segment that runs off the mesh are halved.
const HANDLE_HALVINGS: usize = 8;
/// A handle is not longer than this, in diagonals of the box of the mesh:
/// past it, a segment would go round and round the model.
const LONGEST_HANDLE: f64 = 10.0;
/// Triangles a single trace may cross before it gives up.
const CROSSINGS: usize = 1 << 16;
/// A walk this near a corner, as a part of the edge it crosses, goes through
/// the vertex.
const AT_CORNER: f64 = 1e-9;

/// A place of the surface: a triangle, the barycentric coordinates of its
/// second and third corners (the first is what is left of 1), and the
/// position they give, which is what readers take.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SurfacePoint {
    pub face: u32,
    pub barycentric: [f64; 2],
    pub position: Vec3,
}

/// A control point of a surface Bezier: its place, its two handles as
/// tangent vectors in the plane of its triangle, and whether it is a corner
/// (the handles free of each other) or not (kept opposite).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Control {
    pub point: SurfacePoint,
    pub left: Vec3,
    pub right: Vec3,
    pub corner: bool,
}

/// A walk along the surface: the places where it crossed an edge or went
/// through a vertex, where it ended, the frame it carried there, the way it
/// was going there (in the plane of the end's triangle), and whether a
/// border stopped it.
#[derive(Clone, Debug)]
pub struct Trace {
    pub crossings: Vec<SurfacePoint>,
    pub end: SurfacePoint,
    pub frame: [Vec3; 2],
    pub way: Vec3,
    pub stopped: bool,
}

/// A corner of a triangle at a vertex, in the fan of the triangles round
/// that vertex: the triangle, which of its corners it is, the unit vector
/// of its first edge leaving the vertex (the second is the next corner's
/// first, counter-clockwise about the normal), its angle, and the sum of
/// the angles of the corners before it in the fan.
#[derive(Clone, Copy, Debug)]
struct Corner {
    face: u32,
    corner: usize,
    edge: Vec3,
    angle: f64,
    start: f64,
}

/// The triangles round a vertex, counter-clockwise; closed when they go all
/// the way round (an inner vertex), else from a border edge to the other.
struct Fan {
    corners: Vec<Corner>,
    closed: bool,
}

impl Fan {
    /// The total angle Θ round the vertex.
    fn total(&self) -> f64 {
        self.corners.last().map_or(0.0, |c| c.start + c.angle)
    }
}

/// A segment rolled: its places from its start to its end (both included),
/// how far the walk ended from the end before it was put there, and whether
/// it could not be laid (a border met, or the end not reached).
#[derive(Clone, Debug)]
pub struct Segment {
    pub points: Vec<SurfacePoint>,
    pub miss: f64,
    pub torn: bool,
}

/// A curve laid: its places (a closed one does not repeat its first), the
/// index in `points` where each segment starts, and the segments torn.
#[derive(Clone, Debug, Default)]
pub struct Laid {
    pub points: Vec<SurfacePoint>,
    pub segment_starts: Vec<usize>,
    pub torn: Vec<usize>,
}

/// A triangle mesh to draw on: built once from the mesh as it is seen, then
/// asked at each move of the mouse. One thread at a time.
pub struct Surface {
    mesh: TriMesh,
    /// The twin of each half-edge (`Topology::opposite`).
    opposite: Vec<u32>,
    bvh: Bvh,
    normals: Vec<Vec3>,
    /// The longest handle taken (`LONGEST_HANDLE`).
    longest: f64,
}

impl Surface {
    pub fn new(mesh: &TriMesh) -> Self {
        let normals = (0..mesh.triangles.len()).map(|f| mesh.area_vector(f).normalize_or_zero()).collect();
        let [low, high] = box_of(&mesh.positions);
        let longest = LONGEST_HANDLE * low.distance(high);
        Self { mesh: mesh.clone(), opposite: twins(mesh).0, bvh: Bvh::build(mesh), normals, longest }
    }

    pub fn mesh(&self) -> &TriMesh {
        &self.mesh
    }

    /// The unit normal of a triangle; zero for a degenerate one.
    pub fn normal(&self, face: u32) -> Vec3 {
        self.normals[face as usize]
    }

    /// The place of `position`, taken to lie in triangle `face`.
    pub fn place(&self, face: u32, position: Vec3) -> SurfacePoint {
        let [a, b, c] = self.mesh.corners(face as usize);
        let (ab, ac, ap) = (b - a, c - a, position - a);
        let (d00, d01, d11) = (ab.dot(ab), ab.dot(ac), ac.dot(ac));
        let (d20, d21) = (ap.dot(ab), ap.dot(ac));
        let denominator = d00 * d11 - d01 * d01;
        let barycentric = if denominator.abs() > 1e-300 {
            [(d11 * d20 - d01 * d21) / denominator, (d00 * d21 - d01 * d20) / denominator]
        } else {
            [0.0, 0.0]
        };
        SurfacePoint { face, barycentric, position }
    }

    /// The position the barycentric coordinates of `point` give in its
    /// triangle.
    pub fn position(&self, point: &SurfacePoint) -> Vec3 {
        let [a, b, c] = self.mesh.corners(point.face as usize);
        let [v, w] = point.barycentric;
        a + v * (b - a) + w * (c - a)
    }

    /// The nearest place of the surface to `position`; with `facing`, only
    /// among the triangles that do not face away from it, so that a point
    /// on one side of a thin part does not land on the other side.
    pub fn nearest(&self, position: Vec3, facing: Option<Vec3>) -> Option<SurfacePoint> {
        let hit = match facing {
            None => self.bvh.closest_point(position),
            Some(facing) => {
                let facing = facing.normalize_or_zero();
                self.bvh.closest_point_where(position, f64::INFINITY, |t| self.normals[t as usize].dot(facing) >= -0.2)
            }
        }?;
        Some(self.place(hit.triangle, hit.point))
    }

    /// The first place of the surface a ray from `origin` along `direction`
    /// meets.
    pub fn ray(&self, origin: Vec3, direction: Vec3) -> Option<SurfacePoint> {
        let direction = direction.normalize_or_zero();
        let (distance, face) = self.bvh.first_hit(origin, direction, f64::INFINITY, |_, _| true)?;
        Some(self.place(face, origin + distance * direction))
    }

    /// `point` laid again on this surface: as it is if its triangle is still
    /// there and its barycentric coordinates still give its position, else
    /// the nearest place to its position (the mesh was edited).
    pub fn reanchor(&self, point: &SurfacePoint) -> Option<SurfacePoint> {
        if (point.face as usize) < self.mesh.triangles.len() {
            let at = self.position(point);
            if at.distance(point.position) <= 1e-9 * (1.0 + point.position.length()) {
                return Some(SurfacePoint { position: at, ..*point });
            }
        }
        self.nearest(point.position, None)
    }

    /// The triangles `point` lies on, its own first: several on an edge or a
    /// vertex of the mesh.
    fn triangles_at(&self, point: &SurfacePoint) -> Vec<u32> {
        let reach = 1e-6 * (1.0 + point.position.length());
        let mut found = vec![point.face];
        while let Some(hit) = self.bvh.closest_point_where(point.position, reach, |t| !found.contains(&t)) {
            found.push(hit.triangle);
        }
        found
    }

    /// Whether `way`, laid in the plane of `face`, goes into that triangle
    /// from `position`, on it, or along its side.
    fn goes_into(&self, face: u32, position: Vec3, way: Vec3) -> bool {
        let [a, b, c] = self.mesh.corners(face as usize);
        let size = (b - a).length().max((c - a).length());
        let [v, w] = self.place(face, position + 1e-3 * size * way).barycentric;
        [1.0 - v - w, v, w].iter().all(|&share| share >= -1e-6)
    }

    /// `point` on the triangle whose plane holds `way` best, among those it
    /// lies on: on an edge or a vertex of the mesh, as a point snapped to a
    /// hard edge, the triangle a handle goes into, not the first found. A
    /// handle flattened into the plane of a triangle across the edge would
    /// shrink to nothing. Of two triangles in one plane, that `way` goes
    /// into: from the other, at a corner of a box, the walk would have to go
    /// round the corner, whose angles do not make a turn, and would leave
    /// along another way.
    pub fn lying_along(&self, point: &SurfacePoint, way: Vec3) -> SurfacePoint {
        let way = way.normalize_or_zero();
        if way == Vec3::ZERO {
            return *point;
        }
        let read = |face: u32| (self.normal(face).dot(way).abs(), self.goes_into(face, point.position, way));
        let mut best = (point.face, read(point.face));
        for face in self.triangles_at(point) {
            let (off, into) = read(face);
            let (least, best_into) = best.1;
            if off < least - 1e-9 || (off < least + 1e-9 && into && !best_into) {
                best = (face, (off, into));
            }
        }
        if best.0 == point.face { *point } else { self.place(best.0, point.position) }
    }

    /// `point` on the triangle whose plane holds `chord` best, among those it
    /// lies on that hold `way` as well as any. A handle that runs along a hard
    /// edge lies on the faces of both its sides: the face the segment goes
    /// over is the one its chord says. Rolled from the other, a chord
    /// leaving the edge would be read as one along it.
    fn lying_toward(&self, point: &SurfacePoint, way: Vec3, chord: Vec3) -> SurfacePoint {
        let (way, chord) = (way.normalize_or_zero(), chord.normalize_or_zero());
        let mut best = self.lying_along(point, way);
        let most = self.normal(best.face).dot(way).abs() + 1e-6;
        let into = self.goes_into(best.face, point.position, way);
        let mut off = self.normal(best.face).dot(chord).abs();
        for face in self.triangles_at(point) {
            let (normal, holds) = (self.normal(face), !into || self.goes_into(face, point.position, way));
            if holds && normal.dot(way).abs() <= most && normal.dot(chord).abs() < off - 1e-9 {
                best = self.place(face, point.position);
                off = normal.dot(chord).abs();
            }
        }
        best
    }

    /// `vector` without its part across the plane of `face`.
    fn flat(&self, vector: Vec3, face: u32) -> Vec3 {
        let normal = self.normal(face);
        vector - normal * vector.dot(normal)
    }

    /// The walk from `start` along the surface: `length` in the direction of
    /// `direction` (flattened into the plane of the start's triangle), by
    /// the straightest line across the triangles. `frame` is carried along:
    /// each vector turned as the triangles are unfolded one onto the next.
    pub fn trace(&self, start: &SurfacePoint, direction: Vec3, length: f64, frame: [Vec3; 2]) -> Trace {
        self.walk(start, None, direction, length, frame)
    }

    /// `trace`, going on from a walk that arrived at `start` along `came`
    /// (in the plane of the start's triangle). It changes something only
    /// where `start` is on a vertex: the way on is then read against the way
    /// in, as a step through the vertex is, instead of against the start's
    /// triangle alone.
    fn walk(&self, start: &SurfacePoint, came: Option<Vec3>, direction: Vec3, length: f64, frame: [Vec3; 2]) -> Trace {
        let mut face = start.face;
        let mut position = start.position;
        let mut way = self.flat(direction, face).normalize_or_zero();
        let mut frame = frame;
        let mut left = length.max(0.0);
        let mut crossings = Vec::new();
        let mut stopped = false;
        let mut stuck = 0;
        // The corner of `face` the walk leaves from, when it is on one: the
        // edge across from it is then its only way out.
        let mut leaving = None;
        if left > 0.0
            && way != Vec3::ZERO
            && let Some(corner) = self.corner_at(face, position)
        {
            let back = came.map(|came| -self.flat(came, face).normalize_or_zero()).filter(|b| *b != Vec3::ZERO);
            match self.through_vertex(face, corner, back, way) {
                Some((next, corner, out)) => {
                    frame = turn_frame(frame, (way, self.normal(face)), (out, self.normal(next)));
                    (face, way, leaving) = (next, out, Some(corner));
                    position = self.mesh.corners(face as usize)[corner];
                }
                None => stopped = true,
            }
        }
        for _ in 0..CROSSINGS {
            if stopped || left <= 0.0 || way == Vec3::ZERO {
                break;
            }
            let normal = self.normal(face);
            let corners = self.mesh.corners(face as usize);
            // The edge the walk leaves by: the nearest along the way of those
            // it goes out through.
            let mut exit: Option<(usize, f64)> = None;
            for k in 0..3 {
                if leaving.is_some_and(|corner| k != (corner + 1) % 3) {
                    continue;
                }
                let (a, b) = (corners[k], corners[(k + 1) % 3]);
                let outward = (b - a).cross(normal);
                let size = outward.length();
                if size <= 0.0 {
                    continue;
                }
                let outward = outward / size;
                let speed = way.dot(outward);
                if speed <= 1e-14 {
                    continue;
                }
                let distance = ((a - position).dot(outward) / speed).max(0.0);
                if exit.is_none_or(|(_, best)| distance < best) {
                    exit = Some((k, distance));
                }
            }
            leaving = None;
            let Some((edge, distance)) = exit else { break };
            if distance >= left {
                position += left * way;
                break;
            }
            position += distance * way;
            left -= distance;
            stuck = if distance <= 1e-12 { stuck + 1 } else { 0 };
            // Through a vertex: no edge is crossed, the fan round it says
            // where the walk goes on.
            let (a, b) = (corners[edge], corners[(edge + 1) % 3]);
            let along = (position - a).dot(b - a) / (b - a).length_squared().max(1e-300);
            let vertex = if along <= AT_CORNER {
                Some(edge)
            } else if along >= 1.0 - AT_CORNER {
                Some((edge + 1) % 3)
            } else {
                None
            };
            if let Some(corner) = vertex {
                let Some((next, corner, out)) = self.through_vertex(face, corner, Some(-way), way) else {
                    stopped = true;
                    break;
                };
                frame = turn_frame(frame, (way, normal), (out, self.normal(next)));
                (face, way, leaving) = (next, out, Some(corner));
                position = self.mesh.corners(face as usize)[corner];
                crossings.push(self.place(face, position));
                continue;
            }
            let twin = self.opposite[3 * face as usize + edge];
            if twin == INVALID || stuck > 64 {
                stopped = true;
                break;
            }
            let next = twin / 3;
            // Unfold: turn about the shared edge by the angle between the two
            // triangles.
            let axis = (b - a).normalize();
            let after = self.normal(next);
            let angle = normal.cross(after).dot(axis).atan2(normal.dot(after));
            let turn = DQuat::from_axis_angle(axis, angle);
            way = (turn * way).normalize();
            frame = [turn * frame[0], turn * frame[1]];
            face = next;
            way = self.flat(way, face).normalize_or_zero();
            crossings.push(self.place(face, position));
        }
        // The carried frame kept exactly in the plane it arrived in.
        let normal = self.normal(face);
        let first = (frame[0] - normal * frame[0].dot(normal)).normalize_or_zero();
        let frame = [first, normal.cross(first)];
        Trace { crossings, end: self.place(face, position), frame, way, stopped }
    }

    /// The corner of `face` that `position` is on, if any.
    fn corner_at(&self, face: u32, position: Vec3) -> Option<usize> {
        let [v, w] = self.place(face, position).barycentric;
        [1.0 - v - w, v, w].iter().position(|&share| share >= 1.0 - AT_CORNER)
    }

    /// The triangles round corner `corner` of `face`, counter-clockwise
    /// about their normals; None if they do not go round in order (a
    /// vertex where the mesh is not a surface).
    fn fan(&self, face: u32, corner: usize) -> Option<Fan> {
        let limit = self.mesh.triangles.len();
        // Clockwise to a border, or all the way round.
        let (mut first, mut closed) = ((face, corner), false);
        for _ in 0..=limit {
            let twin = self.opposite[3 * first.0 as usize + first.1];
            if twin == INVALID {
                break;
            }
            first = (twin / 3, (twin as usize % 3 + 1) % 3);
            if first == (face, corner) {
                closed = true;
                break;
            }
        }
        let mut corners = Vec::new();
        let mut at = first;
        let mut start = 0.0;
        for _ in 0..=limit {
            let p = self.mesh.corners(at.0 as usize);
            let vertex = p[at.1];
            let edge = (p[(at.1 + 1) % 3] - vertex).normalize_or_zero();
            let other = (p[(at.1 + 2) % 3] - vertex).normalize_or_zero();
            let angle = edge.cross(other).length().atan2(edge.dot(other));
            corners.push(Corner { face: at.0, corner: at.1, edge, angle, start });
            start += angle;
            let twin = self.opposite[3 * at.0 as usize + (at.1 + 2) % 3];
            if twin == INVALID {
                return (!closed).then_some(Fan { corners, closed });
            }
            at = (twin / 3, twin as usize % 3);
            if at == first {
                return closed.then_some(Fan { corners, closed });
            }
        }
        None
    }

    /// Where a walk on corner `corner` of `face`, going along `way` (in the
    /// plane of `face`), goes on: the triangle, its corner at the vertex and
    /// the way in its plane. `back` is the way back to where the walk came
    /// from, in the plane of `face`, if it came through the vertex.
    ///
    /// Positions round the vertex are angles from the first edge of the fan,
    /// 0 to Θ. A walk that came from position α_in and turned by γ in the
    /// plane of its triangle (γ = π for straight on) leaves at
    /// α_in + γ Θ / 2π: straight on is half the total angle on each side.
    /// Without a way in, a way in the start's triangle stays there, and one
    /// out of it is spread over the rest of the fan in proportion.
    /// Round a vertex of the border, where the angles round it do not make
    /// a sheet with no edge, the walk turns by γ as on a flat part, the way
    /// it stays on the surface (if both, the one nearer the middle of the
    /// fan); None if it leaves the surface either way.
    fn through_vertex(&self, face: u32, corner: usize, back: Option<Vec3>, way: Vec3) -> Option<(u32, usize, Vec3)> {
        let fan = self.fan(face, corner)?;
        let total = fan.total();
        let here = *fan.corners.iter().find(|c| c.face == face && c.corner == corner)?;
        if total <= 0.0 {
            return None;
        }
        let normal = self.normal(face);
        let angle_from = |from: Vec3, to: Vec3| from.cross(to).dot(normal).atan2(from.dot(to));
        // The way in, and the turn from it, both as angles of the fan.
        let (at, turn) = match back {
            Some(back) => {
                let at = here.start + angle_from(here.edge, back).clamp(0.0, here.angle);
                (at, angle_from(back, way).rem_euclid(TAU))
            }
            None => {
                let inside = angle_from(here.edge, way);
                if (-AT_CORNER..=here.angle + AT_CORNER).contains(&inside) {
                    return Some((face, corner, way));
                }
                (here.start + here.angle, (inside - here.angle).rem_euclid(TAU))
            }
        };
        let out = if fan.closed {
            match back {
                Some(_) => at + turn * total / TAU,
                None => at + turn * (total - here.angle) / (TAU - here.angle),
            }
            .rem_euclid(total)
        } else {
            let after = if back.is_some() { turn } else { turn + here.angle };
            let base = if back.is_some() { at } else { here.start };
            let ways = [base + after, base + after - TAU];
            let on = |a: &f64| (-AT_CORNER..=total + AT_CORNER).contains(a);
            ways.into_iter().filter(on).min_by(|a, b| (a - 0.5 * total).abs().total_cmp(&(b - 0.5 * total).abs()))?
        };
        let out = out.clamp(0.0, total);
        let next = fan.corners[fan.corners.partition_point(|c| c.start <= out).saturating_sub(1)];
        let psi = (out - next.start).clamp(0.0, next.angle);
        let normal = self.normal(next.face);
        let side = normal.cross(next.edge).normalize_or_zero();
        Some((next.face, next.corner, (psi.cos() * next.edge + psi.sin() * side).normalize_or_zero()))
    }

    /// The end of a handle on the surface: the place reached by walking the
    /// length of `tangent` in its direction from `point` (the exponential
    /// map).
    pub fn exp(&self, point: &SurfacePoint, tangent: Vec3) -> SurfacePoint {
        let frame = tangent_frame(self.normal(point.face));
        let frame = [frame.0, frame.1];
        self.trace(point, tangent, tangent.length().min(self.longest), frame).end
    }

    /// A first guess of the end of the segment from `a` to `b` in the plane
    /// of `a`'s triangle, as far as the way there: the chord laid in that
    /// plane; where the chord leaves along the normal (`b` is behind a fold,
    /// as on the opposite side of a box), toward the place under the middle
    /// of the segment drawn in space with its handles, which say which way
    /// round the artist meant.
    fn toward(&self, a: &Control, b: &Control) -> Vec3 {
        let (start, target) = (a.point.position, b.point.position);
        let middle = 0.125 * (start + target) + 0.375 * (start + a.right + target + b.left);
        self.guess(&a.point, target, middle)
    }

    /// The chord from `start` to `target` laid in the plane of the start's
    /// triangle, as long as the chord; if that leaves little of it, toward
    /// the place under `middle`, as long as the way through it.
    fn guess(&self, start: &SurfacePoint, target: Vec3, middle: Vec3) -> Vec3 {
        let chord = target - start.position;
        let length = chord.length();
        let way = self.flat(chord, start.face);
        if way.length() >= 0.5 * length {
            return way.normalize_or_zero() * length;
        }
        let Some(middle) = self.nearest(middle, None) else { return way };
        let way = self.flat(middle.position - start.position, start.face);
        way.normalize_or_zero() * (middle.position.distance(start.position) + target.distance(middle.position))
    }

    /// The tangent vector at `point` whose end on the surface (`exp`) is
    /// `target`: the way there, found by shooting from the chord. What a
    /// handle dragged on the model becomes.
    pub fn log(&self, point: &SurfacePoint, target: &SurfacePoint) -> Vec3 {
        let (e1, e2) = tangent_frame(self.normal(point.face));
        let chord = target.position - point.position;
        let scale = chord.length();
        if scale <= 0.0 {
            return Vec3::ZERO;
        }
        let mut way = self.guess(point, target.position, point.position + 0.5 * chord);
        let mut best = (f64::INFINITY, way);
        for _ in 0..ROUNDS {
            let trace = self.trace(point, way, way.length(), [e1, e2]);
            let gap = target.position - trace.end.position;
            let miss = gap.length();
            if miss >= best.0 {
                break;
            }
            best = (miss, way);
            if miss <= CLOSED * scale {
                break;
            }
            let along = self.flat(gap, trace.end.face).normalize_or_zero() * miss;
            way += e1 * along.dot(trace.frame[0]) + e2 * along.dot(trace.frame[1]);
        }
        best.1
    }

    /// The planar curve `controls` (in the frame `frame` of the plane at
    /// `start`, the first at the origin) rolled onto the surface by `count`
    /// steps: the places walked and the trace of the last step.
    fn roll(
        &self,
        start: &SurfacePoint,
        controls: [DVec2; 4],
        frame: [Vec3; 2],
        count: usize,
    ) -> (Vec<SurfacePoint>, Trace) {
        let mut points = vec![*start];
        let mut last = Trace { crossings: Vec::new(), end: *start, frame, way: Vec3::ZERO, stopped: false };
        let mut before = controls[0];
        for k in 1..=count {
            let now = cubic(controls, k as f64 / count as f64);
            let step = now - before;
            before = now;
            let length = step.length();
            if length <= 0.0 {
                continue;
            }
            let way = last.frame[0] * step.x + last.frame[1] * step.y;
            // A step from where the last ended: through a vertex, it goes on
            // from the way the last came in.
            let came = Some(last.way).filter(|way| *way != Vec3::ZERO);
            let trace = self.walk(&last.end, came, way, length, last.frame);
            points.extend_from_slice(&trace.crossings);
            points.push(trace.end);
            let stopped = last.stopped || trace.stopped;
            last = Trace { stopped, ..trace };
        }
        (points, last)
    }

    /// The segment from control `a` to control `b`, rolled, by steps about
    /// `step` long. Where a handle carries the curve past a border of the
    /// mesh, the handles are drawn in (halved, again and again) until the
    /// curve stays on it: a border met by the curve itself, with the handles
    /// all in, tears the segment.
    pub fn segment(&self, a: &Control, b: &Control, step: f64) -> Segment {
        let (a, b) = (
            &Control { right: a.right.clamp_length_max(self.longest), ..*a },
            &Control { left: b.left.clamp_length_max(self.longest), ..*b },
        );
        let segment = self.roll_segment(a, b, step);
        let mut share = 1.0;
        for _ in 0..HANDLE_HALVINGS {
            if !segment.torn {
                break;
            }
            share *= 0.5;
            let (a, b) = (Control { right: a.right * share, ..*a }, Control { left: b.left * share, ..*b });
            let drawn = self.roll_segment(&a, &b, step);
            if !drawn.torn {
                return drawn;
            }
        }
        segment
    }

    /// `segment`, the handles as they are: each end on the triangle its
    /// handle goes into (`lying_along`); where that tears the segment, as
    /// it may from a vertex of the mesh or along a hard edge, on the one its
    /// chord goes over too (`lying_toward`), then on the triangles found first.
    fn roll_segment(&self, a: &Control, b: &Control, step: f64) -> Segment {
        let along = (
            Control { point: self.lying_along(&a.point, a.right), ..*a },
            Control { point: self.lying_along(&b.point, b.left), ..*b },
        );
        let segment = self.roll_faces(&along.0, &along.1, step);
        if !segment.torn {
            return segment;
        }
        let chord = b.point.position - a.point.position;
        let toward = (
            Control { point: self.lying_toward(&a.point, a.right, chord), ..*a },
            Control { point: self.lying_toward(&b.point, b.left, chord), ..*b },
        );
        if toward.0.point.face != along.0.point.face || toward.1.point.face != along.1.point.face {
            let over = self.roll_faces(&toward.0, &toward.1, step);
            if !over.torn {
                return over;
            }
        }
        if along.0.point.face == a.point.face && along.1.point.face == b.point.face {
            return segment;
        }
        let first = self.roll_faces(a, b, step);
        if first.torn { segment } else { first }
    }

    /// `roll_segment` from the triangles of `a` and `b` as they are.
    fn roll_faces(&self, a: &Control, b: &Control, step: f64) -> Segment {
        let normal = self.normal(a.point.face);
        let (e1, e2) = tangent_frame(normal);
        let frame = [e1, e2];
        let chart = |v: Vec3| DVec2::new(v.dot(e1), v.dot(e2));
        let first = chart(self.flat(a.right, a.point.face));
        let mut end = chart(self.toward(a, b));
        // The far handle in the plane of the start: turned the least way
        // between the two triangles, until a walk says better.
        let arrival = DQuat::from_rotation_arc(self.normal(b.point.face), normal);
        let mut handle = chart(arrival * self.flat(b.left, b.point.face));
        let length_of = |end: DVec2, handle: DVec2| first.length() + (end + handle - first).length() + handle.length();
        let mut best: Option<(f64, Vec<SurfacePoint>, bool, Vec3)> = None;
        let mut worse = 0;
        let scale = a.point.position.distance(b.point.position).max(1e-300);
        // The count of steps is kept from the first round: a count that
        // changed with the end would make the end jump.
        let count = ((1.5 * length_of(end, handle) / step).ceil() as usize).clamp(8, 4096);
        for _ in 0..ROUNDS {
            let (points, last) = self.roll(&a.point, [DVec2::ZERO, first, end + handle, end], frame, count);
            let gap = b.point.position - last.end.position;
            let miss = gap.length();
            if best.as_ref().is_none_or(|best| miss < best.0) {
                best = Some((miss, points, last.stopped, gap));
                worse = 0;
            } else {
                // Near a vertex of the mesh, whose angles do not sum to a
                // turn, the walk is not smooth in its end: the miss stops
                // falling there.
                worse += 1;
                if worse >= 3 {
                    break;
                }
            }
            if miss <= CLOSED * scale {
                break;
            }
            // The miss, read in the frame carried to the end, and the far
            // handle, read in that frame carried on to the control point
            // (read in the triangle the walk ended in, the handle would jump
            // as that triangle changes): their place in the plane of the start.
            let read = |v: Vec3, frame: [Vec3; 2]| DVec2::new(v.dot(frame[0]), v.dot(frame[1]));
            let along = self.flat(gap, last.end.face).normalize_or_zero() * miss;
            let on = self.trace(&last.end, along, miss, last.frame);
            end += read(along, last.frame);
            let turn = DQuat::from_rotation_arc(self.normal(b.point.face), self.normal(on.end.face));
            handle = read(turn * self.flat(b.left, b.point.face), on.frame);
        }
        let (miss, mut points, stopped, gap) = best.expect("one round at least");
        // A miss within half a step is the jumps of the walk near the
        // vertices of a dense, bumpy mesh, as a sculpt: spread below, not a
        // tear (issue #530), however short the segment.
        let torn = stopped || miss > (1e-2 * scale).max(0.5 * step);
        if miss > CLOSED * scale && !torn {
            // What is left of the miss is spread along the segment, each place
            // walked on the surface by its share of it.
            let lengths: Vec<f64> = std::iter::once(0.0)
                .chain(points.windows(2).scan(0.0, |sum, w| {
                    *sum += w[0].position.distance(w[1].position);
                    Some(*sum)
                }))
                .collect();
            let total = lengths.last().copied().unwrap_or(0.0).max(1e-300);
            for (point, along) in points.iter_mut().zip(&lengths) {
                let share = along / total * miss;
                let way = self.flat(gap, point.face);
                let frame = tangent_frame(self.normal(point.face));
                *point = self.trace(point, way, share, [frame.0, frame.1]).end;
            }
        }
        if let Some(last) = points.last_mut() {
            *last = b.point;
        }
        Segment { points, miss, torn }
    }

    /// The line of a curve on the surface, segment by segment.
    pub fn lay(&self, curve: &[Control], closed: bool, step: f64) -> Laid {
        let mut laid = Laid::default();
        let count = curve.len();
        let segments = if closed && count >= 2 { count } else { count.saturating_sub(1) };
        for k in 0..segments {
            let segment = self.segment(&curve[k], &curve[(k + 1) % count], step);
            laid.segment_starts.push(laid.points.len());
            if segment.torn {
                laid.torn.push(k);
            }
            laid.points.extend_from_slice(&segment.points[..segment.points.len() - 1]);
        }
        if !(closed && count >= 2)
            && let Some(last) = curve.last()
        {
            laid.points.push(last.point);
        }
        laid
    }

    /// The place `s` of the way (0 to 1, by length along the line laid
    /// with `step`) along segment `segment` of `curve`: where the end of a
    /// T pin rests on that segment (GP3.1, DRAW_ON_MESH.md §3 bis). None if
    /// the curve has no such segment.
    pub fn at(&self, curve: &[Control], closed: bool, segment: usize, s: f64, step: f64) -> Option<SurfacePoint> {
        let line = self.segment_line(curve, closed, segment, step)?;
        // A segment of no length (two controls at one place) lays a single
        // point: that is its every place.
        if line.len() < 2 {
            return line.first().copied();
        }
        let lengths = running_lengths(&line);
        let total = *lengths.last()?;
        let target = s.clamp(0.0, 1.0) * total;
        let i = lengths.partition_point(|&l| l < target).clamp(1, line.len() - 1);
        let span = lengths[i] - lengths[i - 1];
        let t = if span > 0.0 { (target - lengths[i - 1]) / span } else { 0.0 };
        let place = line[i - 1].position.lerp(line[i].position, t);
        // Between two places of the line, on the surface again.
        let facing = self.normal(line[i - 1].face);
        self.nearest(place, Some(facing))
    }

    /// The segment of `curve` whose line passes nearest `position`, and how
    /// far along it (0 to 1, by length) its nearest place is: what a T pin
    /// keeps of where its end rests, `at`'s other way. None for a curve of
    /// fewer than two points.
    pub fn along(&self, curve: &[Control], closed: bool, position: Vec3, step: f64) -> Option<(usize, f64)> {
        let count = curve.len();
        let segments = if closed && count >= 2 { count } else { count.saturating_sub(1) };
        let mut best: Option<(f64, usize, f64)> = None;
        for k in 0..segments {
            let Some(line) = self.segment_line(curve, closed, k, step) else { continue };
            let lengths = running_lengths(&line);
            let total = lengths.last().copied().unwrap_or(0.0);
            for i in 1..line.len() {
                let (a, b) = (line[i - 1].position, line[i].position);
                let ab = b - a;
                let t = if ab.length_squared() > 0.0 {
                    ((position - a).dot(ab) / ab.length_squared()).clamp(0.0, 1.0)
                } else {
                    0.0
                };
                let distance = (a + t * ab).distance(position);
                if best.is_none_or(|(d, _, _)| distance < d) {
                    let s = if total > 0.0 { (lengths[i - 1] + t * ab.length()) / total } else { 0.0 };
                    best = Some((distance, k, s));
                }
            }
        }
        best.map(|(_, k, s)| (k, s))
    }

    /// The line of segment `segment` of `curve`, from its control point to
    /// the next.
    fn segment_line(&self, curve: &[Control], closed: bool, segment: usize, step: f64) -> Option<Vec<SurfacePoint>> {
        let count = curve.len();
        let segments = if closed && count >= 2 { count } else { count.saturating_sub(1) };
        (segment < segments).then(|| self.segment(&curve[segment], &curve[(segment + 1) % count], step).points)
    }
}

/// The length of `line` from its start to each of its places.
fn running_lengths(line: &[SurfacePoint]) -> Vec<f64> {
    let mut total = 0.0;
    let mut lengths = Vec::with_capacity(line.len());
    for (i, p) in line.iter().enumerate() {
        if i > 0 {
            total += line[i - 1].position.distance(p.position);
        }
        lengths.push(total);
    }
    lengths
}

/// `frame` turned by the rotation that takes the way `from` in the plane of
/// normal `from.1` to the way `to` in the plane of normal `to.1`: the frame
/// keeps its angle to the way, through a vertex as across an edge.
fn turn_frame(frame: [Vec3; 2], from: (Vec3, Vec3), to: (Vec3, Vec3)) -> [Vec3; 2] {
    let basis = |(way, normal): (Vec3, Vec3)| DMat3::from_cols(way, normal.cross(way), normal);
    let turn = basis(to) * basis(from).transpose();
    [turn * frame[0], turn * frame[1]]
}

fn cubic(controls: [DVec2; 4], t: f64) -> DVec2 {
    let s = 1.0 - t;
    s * s * s * controls[0] + 3.0 * s * s * t * controls[1] + 3.0 * s * t * t * controls[2] + t * t * t * controls[3]
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A flat unit square cut in 6 × 6 squares, each two triangles.
    fn grid() -> TriMesh {
        let mut mesh = TriMesh { positions: Vec::new(), triangles: Vec::new() };
        let n = 6u32;
        for j in 0..=n {
            for i in 0..=n {
                mesh.positions.push(Vec3::new(i as f64 / n as f64, j as f64 / n as f64, 0.0));
            }
        }
        for j in 0..n {
            for i in 0..n {
                let v = j * (n + 1) + i;
                mesh.triangles.push([v, v + 1, v + n + 2]);
                mesh.triangles.push([v, v + n + 2, v + n + 1]);
            }
        }
        mesh
    }

    /// The grid folded down a right angle along x = 0.5: a hard edge, as of
    /// a box.
    fn folded() -> TriMesh {
        let mut mesh = grid();
        for p in &mut mesh.positions {
            if p.x > 0.5 {
                *p = Vec3::new(0.5, p.y, 0.5 - p.x);
            }
        }
        mesh
    }

    /// A handle at a point on the hard edge, at a vertex of the mesh or not,
    /// going over the edge from either face: the segment is rolled over it.
    #[test]
    fn a_handle_on_a_hard_edge_rolls_over_it() {
        let surface = Surface::new(&folded());
        for y in [0.5, 0.55] {
            let on_edge = Vec3::new(0.5, y, 0.0);
            let point = surface.nearest(on_edge, None).unwrap();
            for (end, handle, back) in [
                (Vec3::new(0.5, y, -0.3), Vec3::new(0.1, 0.0, 0.0), Vec3::new(0.0, 0.0, 0.1)),
                (Vec3::new(0.2, y, 0.0), Vec3::new(0.0, 0.0, 0.1), Vec3::new(0.1, 0.0, 0.0)),
            ] {
                let a = Control { point, left: -handle, right: handle, corner: false };
                let b = Control { point: surface.nearest(end, None).unwrap(), left: back, right: -back, corner: false };
                let laid = surface.lay(&[a, b], false, 0.01);
                assert!(laid.torn.is_empty(), "y {y}, handle {handle:?}: torn");
            }
        }
    }

    /// A handle that runs along the hard edge lies on both its faces: the
    /// segment is laid over the one its other end is on, as when an end of a
    /// curve on the edge of a box is dragged onto one side or the other.
    #[test]
    fn a_handle_along_a_hard_edge_goes_over_either_face() {
        let surface = Surface::new(&folded());
        let along = Vec3::new(0.0, 0.2, 0.0);
        for y in [0.0, 0.1, 0.5] {
            let point = surface.nearest(Vec3::new(0.5, y, 0.0), None).unwrap();
            for end in [Vec3::new(0.45, y + 0.45, 0.0), Vec3::new(0.5, y + 0.45, -0.05)] {
                let end = surface.nearest(end, None).unwrap();
                let there = [point, end].map(|point| Control { point, left: -along, right: along, corner: false });
                let back = [end, point].map(|point| Control { point, left: along, right: -along, corner: false });
                for curve in [there, back] {
                    let laid = surface.lay(&curve, false, 0.01);
                    assert!(laid.torn.is_empty(), "y {y}, to {:?}: torn", end.position);
                }
            }
        }
    }

    /// A straight curve from corner to corner of a box, as Convert to Mesh
    /// Overlay makes of its hard edges, stays on the edge, whichever of the
    /// faces there each of its ends was found on.
    #[test]
    fn a_curve_along_an_edge_of_a_box_stays_on_it() {
        let mut cubes = vec![crate::mesh::primitives::cube(1)];
        let corner = |x: u32, y: u32, z: u32| Vec3::new(x as f64, y as f64, z as f64) * 2.0 - Vec3::ONE;
        // The cube of Blender, its faces cut as Blender cuts them.
        cubes.push(TriMesh {
            positions: (0..8).map(|v| corner(v >> 2, v >> 1 & 1, v & 1)).collect(),
            triangles: [[0, 1, 3, 2], [2, 3, 7, 6], [6, 7, 5, 4], [4, 5, 1, 0], [2, 6, 4, 0], [7, 3, 1, 5]]
                .iter()
                .flat_map(|&[a, b, c, d]| [[a, b, c], [a, c, d]])
                .collect(),
        });
        for cube in &cubes {
            let surface = Surface::new(cube);
            for axis in 0..3 {
                for side in 0..8 {
                    let mut from = [side & 1, side >> 1 & 1, side >> 2];
                    let start = corner(from[0], from[1], from[2]);
                    from[axis] = 1 - from[axis];
                    let end = corner(from[0], from[1], from[2]);
                    let along = (end - start) / 3.0;
                    for (a, b) in (0..cube.triangles.len()).flat_map(|a| (0..cube.triangles.len()).map(move |b| (a, b)))
                    {
                        let (a, b) = (surface.place(a as u32, start), surface.place(b as u32, end));
                        if surface.position(&a).distance(start) > 1e-9 || surface.position(&b).distance(end) > 1e-9 {
                            continue;
                        }
                        let curve = [a, b].map(|point| Control { point, left: -along, right: along, corner: true });
                        let laid = surface.lay(&curve, false, 0.03);
                        assert!(laid.torn.is_empty(), "{start:?} to {end:?}: torn");
                        let way = along.normalize();
                        let off = laid.points.iter().map(|p| (p.position - start).reject_from(way).length());
                        let off = off.fold(0.0, f64::max);
                        assert!(off < 1e-6, "{start:?} on {} to {end:?} on {}: {off} off", a.face, b.face);
                    }
                }
            }
        }
    }

    /// A curve of straight segments on the grid, through `points` (x, y).
    fn straight(surface: &Surface, points: &[[f64; 2]]) -> Vec<Control> {
        points
            .iter()
            .map(|&[x, y]| Control {
                point: surface.nearest(Vec3::new(x, y, 0.0), None).unwrap(),
                left: Vec3::ZERO,
                right: Vec3::ZERO,
                corner: true,
            })
            .collect()
    }

    /// A T pin's end, put at a place along a segment and read back there.
    #[test]
    fn at_and_along_are_each_other_s_way() {
        let surface = Surface::new(&grid());
        let curve = straight(&surface, &[[0.1, 0.2], [0.9, 0.2], [0.9, 0.8]]);
        let step = 0.01;
        let middle = surface.at(&curve, false, 0, 0.5, step).unwrap();
        assert!(middle.position.distance(Vec3::new(0.5, 0.2, 0.0)) < 1e-9, "{:?}", middle.position);
        let quarter = surface.at(&curve, false, 1, 0.25, step).unwrap();
        assert!(quarter.position.distance(Vec3::new(0.9, 0.35, 0.0)) < 1e-9, "{:?}", quarter.position);
        let (segment, s) = surface.along(&curve, false, Vec3::new(0.3, 0.25, 0.0), step).unwrap();
        assert_eq!(segment, 0);
        assert!((s - 0.25).abs() < 1e-9, "{s}");
        let (segment, s) = surface.along(&curve, false, quarter.position, step).unwrap();
        assert!(segment == 1 && (s - 0.25).abs() < 1e-9, "{segment} {s}");
        assert!(surface.at(&curve, false, 2, 0.5, step).is_none(), "an open curve of three points has two segments");
        // A segment of no length: its one place, at any s.
        let still = straight(&surface, &[[0.4, 0.4], [0.4, 0.4]]);
        for s in [0.0, 0.5, 1.0] {
            let at = surface.at(&still, false, 0, s, step).unwrap();
            assert!(at.position.distance(Vec3::new(0.4, 0.4, 0.0)) < 1e-12, "{:?}", at.position);
        }
        assert_eq!(surface.along(&still, false, Vec3::new(0.5, 0.5, 0.0), step), None);
        let (segment, _) = surface.along(&curve, true, Vec3::new(0.5, 0.52, 0.0), step).unwrap();
        assert_eq!(segment, 2, "closed: the segment back to the start");
    }

    /// Handles that carry the curve past the border of the mesh are drawn
    /// in: the segment is laid, on the mesh, ending on its points.
    #[test]
    fn handles_past_the_border_are_drawn_in() {
        let surface = Surface::new(&grid());
        let mut curve = straight(&surface, &[[0.8, 0.2], [0.8, 0.7]]);
        curve[0].right = Vec3::new(0.9, 0.0, 0.0);
        curve[1].left = Vec3::new(0.9, 0.0, 0.0);
        let segment = surface.segment(&curve[0], &curve[1], 0.01);
        assert!(!segment.torn, "miss {}", segment.miss);
        assert!(segment.points.iter().all(|p| p.position.x <= 1.0 + 1e-9 && p.position.x >= -1e-9));
        let last = segment.points.last().unwrap();
        assert!(last.position.distance(Vec3::new(0.8, 0.7, 0.0)) < 1e-9);
    }

    /// Five equilateral triangles round a vertex at the origin, as at the
    /// top of an icosahedron: five corners of 60°, Θ = 300°. `turned` lists
    /// each triangle the other way round (the fan goes round the other way).
    fn five_fan(turned: bool) -> TriMesh {
        let step = TAU / 5.0;
        // The height that makes the slanted edges as long as the ring's.
        let height = (4.0 * (step / 2.0).sin().powi(2) - 1.0).sqrt();
        let mut positions = vec![Vec3::new(0.0, 0.0, height)];
        positions.extend((0..5).map(|i| Vec3::new((i as f64 * step).cos(), (i as f64 * step).sin(), 0.0)));
        let triangles = (0..5u32)
            .map(|i| {
                let (p, q) = (1 + i, 1 + (i + 1) % 5);
                if turned { [0, q, p] } else { [0, p, q] }
            })
            .collect();
        TriMesh { positions, triangles }
    }

    /// The unit way at `angle` from edge `from` to edge `to` of a triangle
    /// whose corner is at `vertex`.
    fn at_angle(vertex: Vec3, from: Vec3, to: Vec3, angle: f64) -> Vec3 {
        let u = (from - vertex).normalize();
        let w = (to - vertex - u * (to - vertex).dot(u)).normalize();
        angle.cos() * u + angle.sin() * w
    }

    /// The worked case of docs/GEODESICS.md: a step that arrives at the
    /// vertex in face 0, 20° from its first edge, leaves 20° + 300°/2 = 170°
    /// round, that is in face 2, 50° from its first edge; and the same place
    /// is reached with the triangles numbered the other way round.
    #[test]
    fn a_step_through_a_vertex_leaves_at_half_the_total_angle() {
        let mesh = five_fan(false);
        let surface = Surface::new(&mesh);
        let p = &mesh.positions;
        let side = p[1].distance(p[0]);
        let back = at_angle(p[0], p[1], p[2], 20f64.to_radians());
        let start = surface.place(0, p[0] + 0.5 * side * back);
        let way = -back;
        let frame = [way, surface.normal(0).cross(way)];
        let trace = surface.trace(&start, way, 0.5 * side + 0.3 * side, frame);
        let out = at_angle(p[0], p[3], p[4], 50f64.to_radians());
        assert_eq!(trace.end.face, 2);
        assert!(trace.end.position.distance(p[0] + 0.3 * side * out) < 1e-12, "{:?}", trace.end.position);
        assert!(!trace.stopped);
        assert!(trace.crossings.iter().any(|c| c.position == p[0]), "the vertex is a place of the walk");
        // The frame keeps its angle to the way.
        assert!(trace.frame[0].distance(out) < 1e-12 && trace.way.distance(out) < 1e-12);
        // Numbered the other way round: the same walk.
        let turned = Surface::new(&five_fan(true));
        let start = turned.nearest(start.position, None).unwrap();
        let again = turned.trace(&start, way, 0.8 * side, frame);
        assert!(again.end.position.distance(trace.end.position) < 1e-12, "{:?}", again.end.position);
    }

    /// A step that ends on the vertex, and the next that goes on straight
    /// from it, walk as the one step through it.
    #[test]
    fn a_step_from_a_vertex_goes_on_from_the_way_in() {
        let mesh = five_fan(false);
        let surface = Surface::new(&mesh);
        let p = &mesh.positions;
        let side = p[1].distance(p[0]);
        let back = at_angle(p[0], p[1], p[2], 20f64.to_radians());
        let start = surface.place(0, p[0] + 0.5 * side * back);
        let frame = [-back, surface.normal(0).cross(-back)];
        let whole = surface.trace(&start, -back, 0.8 * side, frame);
        let first = surface.trace(&start, -back, 0.5 * side, frame);
        assert!(first.end.position.distance(p[0]) < 1e-12);
        let second = surface.walk(&first.end, Some(first.way), first.frame[0], 0.3 * side, first.frame);
        assert!(second.end.position.distance(whole.end.position) < 1e-12, "{:?}", second.end.position);
        // Without the way in, a way out of the start's triangle is spread
        // over the rest of the fan: the way opposite the middle of face 0
        // leaves at 30° + 150° = 180°, along the first edge of face 3.
        let vertex = surface.place(0, p[0]);
        let middle = at_angle(p[0], p[1], p[2], 30f64.to_radians());
        let trace = surface.trace(&vertex, -middle, 0.4 * side, [Vec3::X, Vec3::Y]);
        let edge = (p[4] - p[0]).normalize();
        assert!(trace.end.position.distance(p[0] + 0.4 * side * edge) < 1e-12, "{:?}", trace.end.position);
        // A way into the start's triangle stays there.
        let inside = at_angle(p[0], p[1], p[2], 10f64.to_radians());
        let trace = surface.trace(&vertex, inside, 0.4 * side, [Vec3::X, Vec3::Y]);
        assert_eq!(trace.end.face, 0);
        assert!(trace.end.position.distance(p[0] + 0.4 * side * inside) < 1e-12);
    }

    /// On a flat grid, Θ = 360°: a step through a vertex, or along edges
    /// from vertex to vertex, goes straight on.
    #[test]
    fn a_step_through_a_flat_vertex_goes_straight() {
        let surface = Surface::new(&grid());
        let vertex = Vec3::new(1.0 / 6.0, 1.0 / 6.0, 0.0);
        let frame = [Vec3::X, Vec3::Y];
        for way in [Vec3::new(1.0, 2.0, 0.0), Vec3::new(1.0, 1.0, 0.0), Vec3::new(-3.0, 1.0, 0.0)] {
            let way = way.normalize();
            let start = surface.nearest(vertex - 0.1 * way, None).unwrap();
            let trace = surface.trace(&start, way, 0.2, frame);
            assert!(
                trace.end.position.distance(start.position + 0.2 * way) < 1e-12,
                "{way:?} {:?}",
                trace.end.position
            );
            assert!(!trace.stopped);
            assert!(trace.crossings.iter().any(|c| c.position.distance(vertex) < 1e-15), "{way:?}");
            assert!(trace.frame[0].distance(Vec3::X) < 1e-12);
        }
    }

    /// Along the border, through its vertices (Θ = 180°), the walk goes on
    /// along it; into a corner of the border, it stops.
    #[test]
    fn a_step_along_the_border_goes_through_its_vertices() {
        let surface = Surface::new(&grid());
        let start = surface.nearest(Vec3::new(0.05, 0.0, 0.0), None).unwrap();
        let trace = surface.trace(&start, Vec3::X, 0.8, [Vec3::X, Vec3::Y]);
        assert!(trace.end.position.distance(Vec3::new(0.85, 0.0, 0.0)) < 1e-12, "{:?}", trace.end.position);
        assert!(!trace.stopped);
        let trace = surface.trace(&start, Vec3::X, 1.5, [Vec3::X, Vec3::Y]);
        assert!(trace.stopped && trace.end.position.distance(Vec3::X) < 1e-12, "{:?}", trace.end.position);
    }

    #[test]
    fn a_trace_on_a_flat_grid_goes_straight() {
        let mesh = grid();
        let surface = Surface::new(&mesh);
        let start = surface.nearest(Vec3::new(0.1, 0.13, 0.0), None).unwrap();
        let frame = [Vec3::X, Vec3::Y];
        let trace = surface.trace(&start, Vec3::new(3.0, 2.0, 0.0), 0.7, frame);
        let expected = start.position + 0.7 * Vec3::new(3.0, 2.0, 0.0).normalize();
        assert!(trace.end.position.distance(expected) < 1e-12, "{:?}", trace.end.position);
        assert!(trace.crossings.len() > 3 && !trace.stopped);
        assert!(trace.frame[0].distance(Vec3::X) < 1e-12);
    }
}
