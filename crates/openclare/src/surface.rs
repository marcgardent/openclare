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

use glam::{DQuat, DVec2};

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
/// Triangles a single trace may cross before it gives up.
const CROSSINGS: usize = 1 << 16;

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

/// A walk along the surface: the places where it crossed an edge, where it
/// ended, the frame it carried there, and whether a border stopped it.
#[derive(Clone, Debug)]
pub struct Trace {
    pub crossings: Vec<SurfacePoint>,
    pub end: SurfacePoint,
    pub frame: [Vec3; 2],
    pub stopped: bool,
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
}

impl Surface {
    pub fn new(mesh: &TriMesh) -> Self {
        let normals = (0..mesh.triangles.len()).map(|f| mesh.area_vector(f).normalize_or_zero()).collect();
        Self { mesh: mesh.clone(), opposite: twins(mesh).0, bvh: Bvh::build(mesh), normals }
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
        let mut face = start.face;
        let mut position = start.position;
        let mut way = self.flat(direction, face).normalize_or_zero();
        let mut frame = frame;
        let mut left = length.max(0.0);
        let mut crossings = Vec::new();
        let mut stopped = false;
        let mut stuck = 0;
        for _ in 0..CROSSINGS {
            if left <= 0.0 || way == Vec3::ZERO {
                break;
            }
            let normal = self.normal(face);
            let corners = self.mesh.corners(face as usize);
            // The edge the walk leaves by: the nearest along the way of those
            // it goes out through.
            let mut exit: Option<(usize, f64)> = None;
            for k in 0..3 {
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
            let Some((edge, distance)) = exit else { break };
            if distance >= left {
                position += left * way;
                break;
            }
            position += distance * way;
            left -= distance;
            stuck = if distance <= 1e-12 { stuck + 1 } else { 0 };
            let twin = self.opposite[3 * face as usize + edge];
            if twin == INVALID || stuck > 64 {
                stopped = true;
                break;
            }
            let next = twin / 3;
            // Unfold: turn about the shared edge by the angle between the two
            // triangles.
            let axis = (corners[(edge + 1) % 3] - corners[edge]).normalize();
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
        Trace { crossings, end: self.place(face, position), frame, stopped }
    }

    /// The end of a handle on the surface: the place reached by walking the
    /// length of `tangent` in its direction from `point` (the exponential
    /// map).
    pub fn exp(&self, point: &SurfacePoint, tangent: Vec3) -> SurfacePoint {
        let frame = tangent_frame(self.normal(point.face));
        let frame = [frame.0, frame.1];
        self.trace(point, tangent, tangent.length(), frame).end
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
        let mut last = Trace { crossings: Vec::new(), end: *start, frame, stopped: false };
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
            let trace = self.trace(&last.end, way, length, last.frame);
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
        let mut segment = self.roll_segment(a, b, step);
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

    /// `segment`, the handles as they are.
    fn roll_segment(&self, a: &Control, b: &Control, step: f64) -> Segment {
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
        let torn = stopped || miss > 1e-2 * scale;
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
