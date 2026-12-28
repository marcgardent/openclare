//! Simplification by edge collapse under the quadric error metric
//! (Garland & Heckbert, "Surface Simplification Using Quadric Error Metrics",
//! 1997). Used to bring a very dense input down to a size the rest of the
//! preprocessing can afford, while staying close to the surface.

use crate::threads::pooled;
use std::cmp::Ordering;
use std::collections::BinaryHeap;

use glam::DMat3;
use rayon::prelude::*;

use super::dynamic_mesh::DynamicMesh;
use crate::math::Vec3;
use crate::stop::Stop;

/// Weight of the planes that pin feature edges in place, relative to the
/// ordinary face planes.
const FEATURE_WEIGHT: f64 = 1.0e3;

/// Sum of squared distances to a set of planes, as the quadratic form
/// `p^T A p + 2 b^T p + c`.
#[derive(Clone, Copy, Default)]
struct Quadric {
    /// Upper triangle of the symmetric `A`: xx, xy, xz, yy, yz, zz.
    a: [f64; 6],
    b: Vec3,
    c: f64,
}

impl Quadric {
    /// The plane through `point` with unit `normal`, weighted.
    fn plane(normal: Vec3, point: Vec3, weight: f64) -> Self {
        let d = -normal.dot(point);
        let n = normal;
        Self {
            a: [n.x * n.x, n.x * n.y, n.x * n.z, n.y * n.y, n.y * n.z, n.z * n.z].map(|v| v * weight),
            b: n * (d * weight),
            c: d * d * weight,
        }
    }

    fn add(&mut self, other: &Quadric) {
        for k in 0..6 {
            self.a[k] += other.a[k];
        }
        self.b += other.b;
        self.c += other.c;
    }

    fn matrix(&self) -> DMat3 {
        let [xx, xy, xz, yy, yz, zz] = self.a;
        DMat3::from_cols(Vec3::new(xx, xy, xz), Vec3::new(xy, yy, yz), Vec3::new(xz, yz, zz))
    }

    fn error(&self, p: Vec3) -> f64 {
        (p.dot(self.matrix() * p) + 2.0 * self.b.dot(p) + self.c).max(0.0)
    }

    /// The point of least error, when the planes pin one down.
    fn minimizer(&self) -> Option<Vec3> {
        let matrix = self.matrix();
        let scale = self.a[0] + self.a[3] + self.a[5];
        // Nearly coplanar or collinear planes leave the minimum undetermined.
        (matrix.determinant().abs() > 1e-9 * scale * scale * scale).then(|| matrix.inverse() * -self.b)
    }
}

#[derive(Clone)]
struct Candidate {
    cost: f64,
    from: u32,
    to: u32,
    position: Vec3,
    /// Versions of both ends when the candidate was priced.
    stamps: (u32, u32),
}

impl Candidate {
    /// Whether its edge is still there, and as it was when priced.
    fn stands(&self, mesh: &DynamicMesh, stamps: &[u32]) -> bool {
        self.stamps == (stamps[self.from as usize], stamps[self.to as usize]) && mesh.has_edge(self.from, self.to)
    }
}

impl PartialEq for Candidate {
    fn eq(&self, other: &Self) -> bool {
        self.cmp(other) == Ordering::Equal
    }
}
impl Eq for Candidate {}
impl PartialOrd for Candidate {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}
impl Ord for Candidate {
    /// Reversed on cost so that the heap pops the cheapest; ties broken by
    /// index to keep the result deterministic.
    fn cmp(&self, other: &Self) -> Ordering {
        other.cost.total_cmp(&self.cost).then_with(|| (other.from, other.to).cmp(&(self.from, self.to)))
    }
}

/// Collapses edges, cheapest first, until `target_triangles` remain or no
/// collapse is possible any more; fewer of them once `stop` is set.
pub(crate) fn decimate(mesh: &mut DynamicMesh, target_triangles: usize, stop: &Stop) {
    Descent::new(mesh, stop).go_on(mesh, target_triangles, stop);
}

/// Where a decimation is at, the mesh aside: what it takes to go on with it.
/// A clone goes on from there as many times as wanted, each time to the very
/// mesh a decimation begun anew comes to.
#[derive(Clone)]
pub(crate) struct Descent {
    quadrics: Vec<Quadric>,
    stamps: Vec<u32>,
    heap: BinaryHeap<Candidate>,
}

impl Descent {
    /// The beginning of a decimation of `mesh`; of no use once `stop` is set.
    pub(crate) fn new(mesh: &DynamicMesh, stop: &Stop) -> Self {
        let quadrics = vertex_quadrics(mesh);
        let stamps = vec![0u32; mesh.vertex_count()];
        let edges = if stop.is_set() { Vec::new() } else { mesh.edges() };
        let priced: Vec<Candidate> = pooled(|| {
            let edges = edges.into_par_iter().filter(|_| !stop.is_set());
            edges.filter_map(|(a, b)| price(mesh, &quadrics, &stamps, a, b)).collect()
        });
        Self { quadrics, stamps, heap: BinaryHeap::from(priced) }
    }

    /// Collapses edges of `mesh`, the one this was begun on, as
    /// [`decimate`] does.
    pub(crate) fn go_on(&mut self, mesh: &mut DynamicMesh, target_triangles: usize, stop: &Stop) {
        let Self { quadrics, stamps, heap } = self;
        while mesh.triangle_count() > target_triangles && !stop.is_set() {
            let Some(candidate) = heap.pop() else { break };
            if !candidate.stands(mesh, stamps) {
                continue;
            }
            let Candidate { from, to, position, .. } = candidate;
            if !mesh.can_collapse(from, to, position) {
                continue;
            }

            mesh.collapse(from, to, position);
            let merged = quadrics[from as usize];
            quadrics[to as usize].add(&merged);
            stamps[to as usize] += 1;
            for neighbor in mesh.neighbors(to) {
                heap.extend(price(mesh, quadrics, stamps, to, neighbor));
            }
        }
    }

    /// Drops the candidates that no longer stand, most of them after many
    /// collapses, for it to be kept. The collapses to come are the same: a
    /// candidate that does not stand never does again, since only a collapse
    /// onto an end, which changes its version, gives that end an edge; and
    /// two that stand are never of the same edge, so that which comes first
    /// does not depend on how the heap is laid out.
    pub(crate) fn lighten(&mut self, mesh: &DynamicMesh) {
        self.heap.retain(|candidate| candidate.stands(mesh, &self.stamps));
        self.heap.shrink_to_fit();
    }
}

fn vertex_quadrics(mesh: &DynamicMesh) -> Vec<Quadric> {
    let mut quadrics = vec![Quadric::default(); mesh.vertex_count()];
    for tri in mesh.triangles() {
        let corners = tri.map(|v| mesh.positions[v as usize]);
        let area_vector = 0.5 * (corners[1] - corners[0]).cross(corners[2] - corners[0]);
        let area = area_vector.length();
        let Some(normal) = area_vector.try_normalize() else { continue };
        let face = Quadric::plane(normal, corners[0], area);
        for v in tri {
            quadrics[v as usize].add(&face);
        }
        // A feature edge is held by a plane standing on it, square to the
        // face: moving off the line costs as much as leaving the surface.
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            if mesh.is_feature(a, b)
                && let Some(wall) = (corners[(k + 1) % 3] - corners[k]).cross(normal).try_normalize()
            {
                let wall = Quadric::plane(wall, corners[k], FEATURE_WEIGHT * area);
                quadrics[a as usize].add(&wall);
                quadrics[b as usize].add(&wall);
            }
        }
    }
    quadrics
}

/// The collapse of edge `a-b` to consider, if any: which end goes, where the
/// survivor lands, and at what cost.
fn price(mesh: &DynamicMesh, quadrics: &[Quadric], stamps: &[u32], a: u32, b: u32) -> Option<Candidate> {
    let (pa, pb) = (mesh.positions[a as usize], mesh.positions[b as usize]);
    let mut sum = quadrics[a as usize];
    sum.add(&quadrics[b as usize]);

    let on_feature = |v: u32| mesh.feature_degree(v) > 0;
    let (from, to, position) = match (on_feature(a), on_feature(b)) {
        (false, false) => {
            let middle = 0.5 * (pa + pb);
            // The optimum is only trusted near the edge: far away it is the
            // intersection of nearly parallel planes.
            let reach = pa.distance_squared(pb);
            let best = sum
                .minimizer()
                .filter(|p| p.distance_squared(middle) <= reach)
                .into_iter()
                .chain([pa, pb, middle])
                .min_by(|p, q| sum.error(*p).total_cmp(&sum.error(*q)))?;
            (a, b, best)
        }
        // A vertex of a feature line does not leave it: the free end moves in.
        (true, false) => (b, a, pa),
        (false, true) => (a, b, pb),
        (true, true) if mesh.is_feature(a, b) => {
            if !mesh.is_corner(a) {
                (a, b, pb)
            } else {
                (b, a, pa)
            }
        }
        (true, true) => return None,
    };
    let stamps = (stamps[from as usize], stamps[to as usize]);
    Some(Candidate { cost: sum.error(position), from, to, position, stamps })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mesh::{Topology, TriMesh, primitives};

    /// The twelve edges of [`primitives::cube`], cut in `segments`.
    fn edges_of_the_cube(cube: &TriMesh) -> Vec<[u32; 2]> {
        let on_edge = |v: u32| cube.positions[v as usize].abs().to_array().iter().filter(|&&c| c == 1.0).count() >= 2;
        let along_an_axis = |a: u32, b: u32| {
            let way = (cube.positions[a as usize] - cube.positions[b as usize]).abs().to_array();
            way.iter().filter(|&&c| c > 0.0).count() == 1
        };
        let edges = DynamicMesh::new(cube, &[]).edges();
        edges.into_iter().filter(|&(a, b)| on_edge(a) && on_edge(b) && along_an_axis(a, b)).map(Into::into).collect()
    }

    fn assert_closed_sphere(mesh: &TriMesh) {
        let topology = Topology::build(mesh);
        assert!(topology.is_closed());
        assert_eq!(topology.non_manifold_edges, 0);
        assert_eq!(mesh.positions.len() as i64 - topology.edge_count() as i64 + mesh.triangles.len() as i64, 2);
    }

    #[test]
    fn it_stops_at_the_count_asked_for() {
        // A collapse on a closed surface removes two triangles.
        let source = primitives::cube(12);
        assert_eq!(source.triangles.len(), 1728);
        for (target, reached) in [(5000, 1728), (1728, 1728), (1727, 1726), (1000, 1000), (301, 300)] {
            let mut mesh = DynamicMesh::new(&source, &edges_of_the_cube(&source));
            decimate(&mut mesh, target, &Stop::default());
            assert_eq!(mesh.triangle_count(), reached, "{target} asked for");
            assert_eq!(mesh.triangles().count(), reached, "{target} asked for");
        }
    }

    #[test]
    fn going_on_ends_with_the_mesh_of_one_decimation() {
        // Lines held or not; on the cube most collapses cost nothing, and
        // only the numbers of the vertices tell which comes first.
        let (cube, ball) = (primitives::cube(12), primitives::icosphere(4));
        for (source, features) in [(&cube, edges_of_the_cube(&cube)), (&cube, Vec::new()), (&ball, Vec::new())] {
            let never = Stop::default();
            let mut partway = DynamicMesh::new(source, &features);
            let mut descent = Descent::new(&partway, &never);
            descent.go_on(&mut partway, 1000, &never);
            let before = descent.heap.len();
            descent.lighten(&partway);
            assert!(descent.heap.len() < before);
            for target in [1000, 700, 301, 100, 0] {
                let (mut gone_on, mut anew) = (partway.clone(), DynamicMesh::new(source, &features));
                descent.clone().go_on(&mut gone_on, target, &never);
                decimate(&mut anew, target, &never);
                let (gone_on, anew) = (gone_on.finish(), anew.finish());
                assert_eq!(gone_on.0, anew.0, "{target} asked for");
                assert_eq!(gone_on.1, anew.1, "{target} asked for");
            }
        }
    }

    #[test]
    fn a_count_out_of_reach_ends_with_the_simplest_mesh() {
        let mut mesh = DynamicMesh::new(&primitives::icosphere(2), &[]);
        decimate(&mut mesh, 0, &Stop::default());
        assert!(mesh.triangle_count() >= 4 && mesh.triangle_count() < 40, "{} triangles", mesh.triangle_count());
        assert_closed_sphere(&mesh.finish().0);
    }

    #[test]
    fn a_dense_cube_keeps_its_volume_its_edges_and_its_corners() {
        let source = primitives::cube(12);
        let edges = edges_of_the_cube(&source);
        assert_eq!(edges.len(), 12 * 12);
        // With its edges held as lines, and by the quadrics alone.
        for features in [&edges[..], &[]] {
            let held = !features.is_empty();
            let mut mesh = DynamicMesh::new(&source, features);
            decimate(&mut mesh, 100, &Stop::default());
            assert_eq!(mesh.triangle_count(), 100, "edges held: {held}");
            let (mesh, features) = mesh.finish();
            assert_closed_sphere(&mesh);
            assert!((mesh.signed_volume() - 8.0).abs() < 1e-9, "held {held}: volume {}", mesh.signed_volume());
            let sides = |p: &Vec3| p.abs().to_array().iter().filter(|c| (**c - 1.0).abs() < 1e-9).count();
            assert_eq!(mesh.positions.iter().filter(|p| sides(p) == 3).count(), 8, "edges held: {held}");
            assert!(mesh.positions.iter().all(|p| sides(p) >= 1), "edges held: {held}");
            if held {
                let ends = |&[a, b]: &[u32; 2]| (mesh.positions[a as usize], mesh.positions[b as usize]);
                assert!(features.iter().map(ends).all(|(a, b)| sides(&a) >= 2 && sides(&b) >= 2));
                let length: f64 = features.iter().map(ends).map(|(a, b)| a.distance(b)).sum();
                assert!((length - 24.0).abs() < 1e-9, "edges {length} long");
            }
        }
    }

    #[test]
    fn a_ball_keeps_its_volume() {
        // From 5,120 triangles to 320: the vertices go off the ball, where
        // the quadrics are least, and make up for most of what is cut off by
        // as many triangles with their vertices on it.
        let source = primitives::icosphere(4);
        let mut mesh = DynamicMesh::new(&source, &[]);
        decimate(&mut mesh, 320, &Stop::default());
        let (mesh, _) = mesh.finish();
        assert_eq!(mesh.triangles.len(), 320);
        assert_closed_sphere(&mesh);
        let kept = mesh.signed_volume() / source.signed_volume();
        let inscribed = primitives::icosphere(2);
        assert_eq!(inscribed.triangles.len(), 320);
        let cut_off = 1.0 - inscribed.signed_volume() / source.signed_volume();
        assert!((kept - 1.0).abs() < 0.6 * cut_off, "volume kept: {kept}, {cut_off} cut off otherwise");
        assert!(mesh.positions.iter().all(|p| (p.length() - 1.0).abs() < 0.03));
    }

    #[test]
    fn what_is_flat_goes_before_what_is_not() {
        // A sheet with one vertex lifted out of it: the rest is flat, and
        // costs nothing to remove.
        let mut source = primitives::plane(10);
        let peak = source.positions.iter().position(|p| p.length() < 1e-12).unwrap();
        source.positions[peak].z = 0.1;
        let border = Topology::build(&source);
        let edges = DynamicMesh::new(&source, &[]).edges();
        let on_border = |a: u32, b: u32| {
            let (a, b) = (source.positions[a as usize], source.positions[b as usize]);
            (a.x == b.x && a.x.abs() == 1.0) || (a.y == b.y && a.y.abs() == 1.0)
        };
        assert!(!border.is_closed());
        let features: Vec<[u32; 2]> = edges.into_iter().filter(|&(a, b)| on_border(a, b)).map(Into::into).collect();
        assert_eq!(features.len(), 40);
        let mut mesh = DynamicMesh::new(&source, &features);
        decimate(&mut mesh, 60, &Stop::default());
        let (mesh, _) = mesh.finish();
        assert!(mesh.triangles.len() <= 60);
        let top = mesh.positions.iter().map(|p| p.z).fold(0.0, f64::max);
        assert!((top - 0.1).abs() < 1e-12, "the peak is at {top}");
        let area: f64 = (0..mesh.triangles.len()).map(|t| mesh.area_vector(t).z).sum();
        assert!((area - 4.0).abs() < 1e-9, "the sheet covers {area}");
    }

    #[test]
    fn a_quadric_is_the_squared_distance_to_its_planes() {
        let normal = Vec3::new(1.0, 2.0, 2.0) / 3.0;
        let on_it = Vec3::new(0.5, -1.0, 2.0);
        let along = normal.cross(Vec3::X);
        let plane = Quadric::plane(normal, on_it, 3.0);
        for (away, aside) in [(0.0, 0.0), (0.0, 4.0), (0.5, 0.0), (-2.0, 1.5)] {
            let error = plane.error(on_it + normal * away + along * aside);
            assert!((error - 3.0 * away * away).abs() < 1e-9, "{away} away, {aside} aside: {error}");
        }

        let mut both = plane;
        both.add(&Quadric::plane(Vec3::Z, Vec3::ZERO, 0.5));
        let p = Vec3::new(0.3, 0.7, -1.1);
        let expected = 3.0 * normal.dot(p - on_it).powi(2) + 0.5 * p.z * p.z;
        assert!((both.error(p) - expected).abs() < 1e-9);
    }

    #[test]
    fn the_least_error_is_where_three_planes_meet_and_nowhere_with_fewer() {
        let meeting = Vec3::new(1.0, -2.0, 0.5);
        let normals = [Vec3::new(1.0, 1.0, 0.0).normalize(), Vec3::new(0.0, 1.0, 1.0).normalize(), Vec3::X];
        let mut sum = Quadric::default();
        assert!(sum.minimizer().is_none());
        for (normal, weight) in normals.into_iter().zip([2.0, 0.1, 5.0]) {
            assert!(sum.minimizer().is_none());
            sum.add(&Quadric::plane(normal, meeting, weight));
        }
        let least = sum.minimizer().unwrap();
        assert!(least.distance(meeting) < 1e-9, "{least}");
        assert!(sum.error(least) < 1e-12);
    }

    /// A flat square of side 2 in triangles, with the line `x = 0` across it
    /// held, and the vertex in its middle, on that line.
    fn sheet_with_a_line() -> (DynamicMesh, u32) {
        let source = primitives::plane(4);
        let at = |v: u32| source.positions[v as usize];
        let line: Vec<[u32; 2]> = DynamicMesh::new(&source, &[])
            .edges()
            .into_iter()
            .filter(|&(a, b)| at(a).x == 0.0 && at(b).x == 0.0)
            .map(Into::into)
            .collect();
        assert_eq!(line.len(), 4);
        let middle = source.positions.iter().position(|p| p.length() == 0.0).unwrap() as u32;
        (DynamicMesh::new(&source, &line), middle)
    }

    #[test]
    fn a_line_held_costs_far_more_to_leave_than_the_surface() {
        let (mesh, middle) = sheet_with_a_line();
        let quadric = vertex_quadrics(&mesh)[middle as usize];
        // Triangles of area 1/8: six touch the vertex, and each of the two
        // edges of the line at it is on two.
        let step = 0.1;
        let off = |way: Vec3| quadric.error(way * step) / (step * step);
        assert!(off(Vec3::Y).abs() < 1e-9, "along the line: {}", off(Vec3::Y));
        assert!((off(Vec3::Z) - 6.0 / 8.0).abs() < 1e-9, "off the surface: {}", off(Vec3::Z));
        assert!((off(Vec3::X) - FEATURE_WEIGHT * 4.0 / 8.0).abs() < 1e-6, "off the line: {}", off(Vec3::X));
    }

    #[test]
    fn a_vertex_of_a_line_stays_on_it() {
        let (mesh, middle) = sheet_with_a_line();
        let quadrics = vertex_quadrics(&mesh);
        let stamps: Vec<u32> = (0..mesh.vertex_count() as u32).collect();
        let vertex = |x: f64, y: f64| mesh.positions.iter().position(|&p| p == Vec3::new(x, y, 0.0)).unwrap() as u32;
        let priced = |a: u32, b: u32| {
            price(&mesh, &quadrics, &stamps, a, b).map(|found| {
                assert_eq!(found.stamps, (found.from, found.to));
                (found.from, found.to, found.position)
            })
        };
        // The free end comes to the line, whichever way the edge is told.
        let beside = vertex(0.5, 0.0);
        assert_eq!(priced(beside, middle), Some((beside, middle, Vec3::ZERO)));
        assert_eq!(priced(middle, beside), Some((beside, middle, Vec3::ZERO)));
        // Along the line, an end of it stays where it is.
        let (next, end) = (vertex(0.0, 0.5), vertex(0.0, 1.0));
        assert!(mesh.is_corner(end) && !mesh.is_corner(next));
        assert_eq!(priced(next, end), Some((next, end, mesh.positions[end as usize])));
        assert_eq!(priced(end, next), Some((next, end, mesh.positions[end as usize])));
        // Two vertices of lines with no line between them are left apart.
        let mut square = DynamicMesh::new(&primitives::plane(1), &[]);
        let diagonal =
            square.edges().into_iter().find(|&(a, b)| square.neighbors(a).len() + square.neighbors(b).len() == 6);
        let (a, b) = diagonal.unwrap();
        for (x, y) in square.edges() {
            if (x, y) != (a, b) {
                square.mark_feature(x, y);
            }
        }
        assert!(price(&square, &vertex_quadrics(&square), &[0; 4], a, b).is_none());
    }

    #[test]
    fn the_survivor_does_not_land_far_from_its_edge() {
        // Planes that meet at (0, 0, 10), one of them all but the same as
        // another: far from the edge, whose ends are left as the choice.
        let mesh = DynamicMesh::new(&primitives::plane(1), &[]);
        let (a, b) = mesh.edges()[0];
        let (pa, pb) = (mesh.positions[a as usize], mesh.positions[b as usize]);
        let far = Vec3::new(0.0, 0.0, 10.0);
        let quadrics = |meeting: Vec3| {
            let mut sum = Quadric::default();
            for normal in [Vec3::X, Vec3::Y, Vec3::Z] {
                sum.add(&Quadric::plane(normal, meeting, 1.0));
            }
            vec![sum; 4]
        };
        let landed = |meeting: Vec3| price(&mesh, &quadrics(meeting), &[0; 4], a, b).unwrap();
        let near = 0.5 * (pa + pb) + Vec3::new(0.0, 0.0, 0.5);
        assert!(landed(near).position.distance(near) < 1e-9);
        assert!(landed(near).cost < 1e-9);
        // The middle of the edge is the nearest of the three to it.
        let fallback = landed(far);
        assert!(fallback.position.distance(0.5 * (pa + pb)) < 1e-9, "{}", fallback.position);
        assert!((fallback.cost - 2.0 * fallback.position.distance_squared(far)).abs() < 1e-6);
    }
}
