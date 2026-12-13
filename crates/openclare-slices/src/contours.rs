//! Cutting a triangle mesh by a stack of parallel planes.
//!
//! A plane crosses a triangle along one segment, between two of its edges.
//! The point where it crosses an edge is shared by the two triangles of that
//! edge, so segments that share a point belong to the same contour. The
//! contours are found by joining segments at their shared points, without
//! putting them in order: what the vote needs of a contour is its length and
//! the triangles it crosses.

use std::collections::HashMap;

use openclare::math::Vec3;
use openclare::mesh::TriMesh;

/// The edges of a mesh, numbered, and the triangles on each side of them.
pub struct Edges {
    /// The edges of each triangle: edge `k` joins corners `k` and `k + 1`.
    pub of_triangle: Vec<[u32; 3]>,
    /// The triangles that share an edge with each triangle.
    pub neighbors: Vec<Vec<u32>>,
    /// The two vertices of each edge.
    pub ends: Vec<[u32; 2]>,
    /// The triangles on each edge: two inside, one on a border.
    pub triangles: Vec<Vec<u32>>,
    pub count: usize,
}

impl Edges {
    pub fn build(mesh: &TriMesh) -> Self {
        let mut index: HashMap<(u32, u32), u32> = HashMap::with_capacity(mesh.triangles.len() * 2);
        let mut sides: Vec<Vec<u32>> = Vec::new();
        let mut ends = Vec::new();
        let mut of_triangle = Vec::with_capacity(mesh.triangles.len());
        for (f, tri) in mesh.triangles.iter().enumerate() {
            let mut ids = [0; 3];
            for k in 0..3 {
                let (a, b) = (tri[k], tri[(k + 1) % 3]);
                let key = (a.min(b), a.max(b));
                let next = index.len() as u32;
                let id = *index.entry(key).or_insert(next);
                if id as usize == sides.len() {
                    sides.push(Vec::new());
                    ends.push([key.0, key.1]);
                }
                sides[id as usize].push(f as u32);
                ids[k] = id;
            }
            of_triangle.push(ids);
        }
        let mut neighbors = vec![Vec::new(); mesh.triangles.len()];
        for faces in &sides {
            for &a in faces {
                for &b in faces {
                    if a != b {
                        neighbors[a as usize].push(b);
                    }
                }
            }
        }
        Self { of_triangle, neighbors, ends, count: sides.len(), triangles: sides }
    }
}

/// What one stack of planes makes of the mesh.
pub struct Slicing {
    /// For each triangle, the score of the best contour that crosses it
    /// (see [`slice`]); infinite where no plane of the stack crosses it.
    pub score: Vec<f64>,
    pub contours: usize,
    pub segments: usize,
}

/// Cuts `mesh` by `planes` planes across `direction`, evenly spaced between
/// the lowest and the highest point of the mesh along it (both left out),
/// and scores each contour: its length, times one plus `drift_weight` times
/// its drift.
///
/// The drift is how far the contours slide sideways from one plane to the
/// next, per unit of distance between the planes: none across a straight
/// tube, the tangent of the angle between the planes and the tube's cross
/// section otherwise. The length alone only grows with the square of that
/// angle, which makes a weak vote; the drift grows with the angle itself.
/// Contours of two neighbouring planes are matched through the strip of
/// surface between them: a strip that holds one piece of surface joins
/// the contours on its two sides, and where a shape branches, the strip
/// joins one contour to several, whose centre is then taken together.
pub fn slice(mesh: &TriMesh, edges: &Edges, direction: Vec3, planes: usize, drift_weight: f64) -> Slicing {
    let faces = mesh.triangles.len();
    let height: Vec<f64> = mesh.positions.iter().map(|p| p.dot(direction)).collect();
    let (low, high) = height.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(l, h), &x| (l.min(x), h.max(x)));
    let step = (high - low) / (planes + 1) as f64;
    if step.is_nan() || step <= 0.0 {
        return Slicing { score: vec![f64::INFINITY; faces], contours: 0, segments: 0 };
    }
    let level = |k: usize| low + (k + 1) as f64 * step;
    // The strip a height lies in: strip `b` lies below level `b` and at or
    // above level `b - 1`.
    let strip = |h: f64| {
        let mut b = (((h - low) / step).floor().max(0.0) as usize).min(planes);
        while b < planes && level(b) <= h {
            b += 1;
        }
        while b > 0 && level(b - 1) > h {
            b -= 1;
        }
        b
    };

    // Each triangle is one node of the strips it spans.
    let mut first_strip = Vec::with_capacity(faces);
    let mut offset = Vec::with_capacity(faces + 1);
    offset.push(0u32);
    for tri in &mesh.triangles {
        let h = tri.map(|v| height[v as usize]);
        let (lo, hi) = (strip(h[0].min(h[1]).min(h[2])), strip(h[0].max(h[1]).max(h[2])));
        first_strip.push(lo);
        offset.push(offset.last().unwrap() + (hi - lo + 1) as u32);
    }
    let node = |f: usize, b: usize| offset[f] + (b - first_strip[f]) as u32;
    let mut pieces = UnionFind::with_len(*offset.last().unwrap() as usize);
    for (e, sides) in edges.triangles.iter().enumerate() {
        let [a, b] = edges.ends[e];
        let (ha, hb) = (height[a as usize], height[b as usize]);
        for band in strip(ha.min(hb))..=strip(ha.max(hb)) {
            for &other in &sides[1..] {
                pieces.union(node(sides[0] as usize, band), node(other as usize, band));
            }
        }
    }

    // The segments: their triangle, level, length and middle; their ends
    // name the points shared with other segments.
    let mut face_of = Vec::new();
    let mut level_of = Vec::new();
    let mut length = Vec::new();
    let mut middle = Vec::new();
    let mut first_at: HashMap<u64, u32> = HashMap::new();
    let mut joins = UnionFind::default();
    for (f, tri) in mesh.triangles.iter().enumerate() {
        let h = tri.map(|v| height[v as usize]);
        let (lo, hi) = (h[0].min(h[1]).min(h[2]), h[0].max(h[1]).max(h[2]));
        // Levels l with lo < l <= hi: a corner at or above the level is above.
        for k in first_strip[f]..planes {
            let l = level(k);
            if l > hi {
                break;
            }
            if l <= lo {
                continue;
            }
            let mut ends = [(0u64, Vec3::ZERO); 2];
            let mut found = 0;
            for e in 0..3 {
                let (a, b) = (e, (e + 1) % 3);
                if (h[a] >= l) != (h[b] >= l) {
                    let t = (l - h[a]) / (h[b] - h[a]);
                    let pa = mesh.positions[tri[a] as usize];
                    let pb = mesh.positions[tri[b] as usize];
                    ends[found] = (k as u64 * edges.count as u64 + edges.of_triangle[f][e] as u64, pa + (pb - pa) * t);
                    found += 1;
                }
            }
            debug_assert_eq!(found, 2);
            let segment = face_of.len() as u32;
            face_of.push(f as u32);
            level_of.push(k);
            length.push((ends[0].1 - ends[1].1).length());
            middle.push((ends[0].1 + ends[1].1) * 0.5);
            joins.add();
            for (key, _) in ends {
                match first_at.entry(key) {
                    std::collections::hash_map::Entry::Occupied(other) => joins.union(segment, *other.get()),
                    std::collections::hash_map::Entry::Vacant(slot) => {
                        slot.insert(segment);
                    }
                }
            }
        }
    }
    let segments = face_of.len();

    // Each piece of strip: the centre of the contours on its lower side and
    // on its upper side, then how far apart they are, across the planes.
    let mut lower = HashMap::<u32, (Vec3, f64)>::new();
    let mut upper = HashMap::<u32, (Vec3, f64)>::new();
    let mut below_of = Vec::with_capacity(segments);
    let mut above_of = Vec::with_capacity(segments);
    for s in 0..segments {
        let (f, k) = (face_of[s] as usize, level_of[s]);
        let (below, above) = (pieces.find(node(f, k)), pieces.find(node(f, k + 1)));
        let weighted = (middle[s] * length[s], length[s]);
        let add = |sum: &mut (Vec3, f64)| {
            sum.0 += weighted.0;
            sum.1 += weighted.1;
        };
        add(upper.entry(below).or_insert((Vec3::ZERO, 0.0)));
        add(lower.entry(above).or_insert((Vec3::ZERO, 0.0)));
        below_of.push(below);
        above_of.push(above);
    }
    let drift_of = |piece: u32| -> Option<f64> {
        let (l, u) = (lower.get(&piece)?, upper.get(&piece)?);
        if l.1 <= 0.0 || u.1 <= 0.0 {
            return None;
        }
        let shift = u.0 / u.1 - l.0 / l.1;
        Some((shift - direction * shift.dot(direction)).length() / step)
    };

    let mut total = vec![0.0; segments];
    let mut drift = vec![(0.0, 0.0); segments];
    for s in 0..segments {
        let root = joins.find(s as u32) as usize;
        total[root] += length[s];
        let known: Vec<f64> = [below_of[s], above_of[s]].into_iter().filter_map(drift_of).collect();
        if !known.is_empty() {
            drift[root].0 += length[s] * known.iter().sum::<f64>() / known.len() as f64;
            drift[root].1 += length[s];
        }
    }
    let mut score = vec![f64::INFINITY; faces];
    let mut contours = 0;
    for (s, &f) in face_of.iter().enumerate() {
        let root = joins.find(s as u32) as usize;
        if root == s {
            contours += 1;
        }
        let (sum, weight) = drift[root];
        let slide = if weight > 0.0 { sum / weight } else { 0.0 };
        let f = f as usize;
        score[f] = score[f].min(total[root] * (1.0 + drift_weight * slide));
    }
    Slicing { score, contours, segments }
}

/// For each triangle the planes across `direction` cross, the axis of the
/// contour through it, read off the surface rather than the planes: the
/// direction most nearly square to the normals along the contour, which is
/// the axis of a tube the contour goes round, whichever way the planes cut
/// it. `None` where the normals along the contour do not span a plane (a
/// flat part, a bump) or the axis is more than `reach` radians from
/// `direction`: the planes' own direction is then the best there is. Only
/// the triangles `wanted` keeps are looked at.
pub fn axes(
    mesh: &TriMesh,
    edges: &Edges,
    direction: Vec3,
    planes: usize,
    reach: f64,
    wanted: &dyn Fn(usize) -> bool,
) -> Vec<(u32, Vec3)> {
    let height: Vec<f64> = mesh.positions.iter().map(|p| p.dot(direction)).collect();
    let (low, high) = height.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(l, h), &x| (l.min(x), h.max(x)));
    let step = (high - low) / (planes + 1) as f64;
    if step.is_nan() || step <= 0.0 {
        return Vec::new();
    }
    let mut face_of = Vec::new();
    let mut length = Vec::new();
    let mut first_at: HashMap<u64, u32> = HashMap::new();
    let mut joins = UnionFind::default();
    for (f, tri) in mesh.triangles.iter().enumerate() {
        let h = tri.map(|v| height[v as usize]);
        let (lo, hi) = (h[0].min(h[1]).min(h[2]), h[0].max(h[1]).max(h[2]));
        let first = (((lo - low) / step).floor().max(0.0) as usize).saturating_sub(1);
        for k in first..planes {
            let l = low + (k + 1) as f64 * step;
            if l > hi {
                break;
            }
            if l <= lo {
                continue;
            }
            let mut ends = [(0u64, Vec3::ZERO); 2];
            let mut found = 0;
            for e in 0..3 {
                let (a, b) = (e, (e + 1) % 3);
                if (h[a] >= l) != (h[b] >= l) && found < 2 {
                    let t = (l - h[a]) / (h[b] - h[a]);
                    let pa = mesh.positions[tri[a] as usize];
                    let pb = mesh.positions[tri[b] as usize];
                    ends[found] = (k as u64 * edges.count as u64 + edges.of_triangle[f][e] as u64, pa + (pb - pa) * t);
                    found += 1;
                }
            }
            if found < 2 {
                continue;
            }
            let segment = face_of.len() as u32;
            face_of.push(f as u32);
            length.push((ends[0].1 - ends[1].1).length());
            joins.add();
            for (key, _) in ends {
                match first_at.entry(key) {
                    std::collections::hash_map::Entry::Occupied(other) => joins.union(segment, *other.get()),
                    std::collections::hash_map::Entry::Vacant(slot) => {
                        slot.insert(segment);
                    }
                }
            }
        }
    }
    // The normals along each contour, as a tensor.
    let normal = |f: usize| {
        let [a, b, c] = mesh.corners(f);
        (b - a).cross(c - a).normalize_or_zero()
    };
    let mut tensor: HashMap<u32, [[f64; 3]; 3]> = HashMap::new();
    let roots: Vec<u32> = (0..face_of.len() as u32).map(|s| joins.find(s)).collect();
    let mut keep: std::collections::HashSet<u32> = std::collections::HashSet::new();
    for (s, &f) in face_of.iter().enumerate() {
        if wanted(f as usize) {
            keep.insert(roots[s]);
        }
    }
    for (s, &f) in face_of.iter().enumerate() {
        if !keep.contains(&roots[s]) {
            continue;
        }
        let n = normal(f as usize).to_array();
        let m = tensor.entry(roots[s]).or_default();
        for i in 0..3 {
            for j in 0..3 {
                m[i][j] += length[s] * n[i] * n[j];
            }
        }
    }
    let axis: HashMap<u32, Vec3> = tensor
        .iter()
        .filter_map(|(&root, m)| {
            let (least, next) = smallest_eigen(m);
            // The normals span a plane: the second smallest is well above
            // the smallest.
            let trace = m[0][0] + m[1][1] + m[2][2];
            (next.1 > 0.15 * trace && least.1 < 0.25 * next.1).then_some((root, least.0))
        })
        .collect();
    let cos_reach = reach.cos();
    face_of
        .iter()
        .enumerate()
        .filter(|&(_, &f)| wanted(f as usize))
        .filter_map(|(s, &f)| {
            let a = *axis.get(&roots[s])?;
            let a = if a.dot(direction) < 0.0 { -a } else { a };
            (a.dot(direction) >= cos_reach).then_some((f, a))
        })
        .collect()
}

/// The eigenvector of the smallest eigenvalue of a symmetric 3×3 matrix,
/// with that eigenvalue, and the second smallest eigenvalue (with its
/// vector): by power iteration on the matrix shifted by its trace.
fn smallest_eigen(m: &[[f64; 3]; 3]) -> ((Vec3, f64), (Vec3, f64)) {
    let trace = m[0][0] + m[1][1] + m[2][2];
    let apply = |v: Vec3| {
        Vec3::new(
            m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z,
            m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z,
            m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z,
        )
    };
    let power = |start: Vec3, against: Option<Vec3>| {
        let mut v = start.normalize();
        for _ in 0..100 {
            let mut next = v * trace - apply(v);
            if let Some(a) = against {
                next -= a * next.dot(a);
            }
            if next.length_squared() <= 0.0 {
                break;
            }
            v = next.normalize();
        }
        (v, v.dot(apply(v)))
    };
    let least = power(Vec3::new(0.31, 0.53, 0.79), None);
    let next = power(Vec3::new(0.83, -0.41, 0.37), Some(least.0));
    (least, next)
}

#[derive(Default)]
struct UnionFind {
    parent: Vec<u32>,
}

impl UnionFind {
    fn with_len(len: usize) -> Self {
        Self { parent: (0..len as u32).collect() }
    }

    fn add(&mut self) {
        self.parent.push(self.parent.len() as u32);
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
    use std::f64::consts::TAU;

    /// A horizontal plane through a torus lying flat cuts it in two circles;
    /// a vertical plane through its axis, in two small circles.
    #[test]
    fn torus_contours() {
        let mesh = primitives::torus(3.0, 1.0, 256, 64);
        let edges = Edges::build(&mesh);
        let flat = slice(&mesh, &edges, Vec3::Z, 1, 0.0);
        assert_eq!(flat.contours, 2);
        let across = slice(&mesh, &edges, Vec3::Y, 1, 0.0);
        assert_eq!(across.contours, 2);
        // The plane y = 0 cuts the tube across: circles of radius 1.
        let shortest = across.score.iter().cloned().fold(f64::INFINITY, f64::min);
        assert!((shortest - TAU).abs() < 0.01 * TAU, "{shortest}");
    }
}
