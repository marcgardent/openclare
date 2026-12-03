use super::TriMesh;
use crate::math::INVALID;

/// Connectivity of a [`TriMesh`].
///
/// Half-edge `3 * f + k` runs from corner `k` to corner `(k + 1) % 3` of
/// triangle `f`.
#[derive(Clone, Debug, Default)]
pub struct Topology {
    /// Twin of each half-edge, or [`INVALID`] on a boundary.
    pub opposite: Vec<u32>,
    /// One-ring vertex neighbours, sorted by index.
    pub neighbors: Vec<Vec<u32>>,
    /// Directed edges used by more than one triangle (non-manifold or
    /// inconsistently wound input).
    pub non_manifold_edges: usize,
}

impl Topology {
    pub fn build(mesh: &TriMesh) -> Self {
        let (opposite, non_manifold_edges) = twins(mesh);
        let mut neighbors = vec![Vec::new(); mesh.positions.len()];
        for h in 0..3 * mesh.triangles.len() {
            let (a, b) = half_edge_vertices(mesh, h);
            neighbors[a as usize].push(b);
            neighbors[b as usize].push(a);
        }
        for list in &mut neighbors {
            list.sort_unstable();
            list.dedup();
        }

        Self { opposite, neighbors, non_manifold_edges }
    }

    pub fn boundary_half_edges(&self) -> impl Iterator<Item = usize> + '_ {
        (0..self.opposite.len()).filter(|&h| self.opposite[h] == INVALID)
    }

    pub fn is_closed(&self) -> bool {
        self.boundary_half_edges().next().is_none()
    }

    /// Number of undirected edges.
    pub fn edge_count(&self) -> usize {
        self.neighbors.iter().map(Vec::len).sum::<usize>() / 2
    }
}

/// The twin of each half-edge, [`INVALID`] on a boundary, and how many
/// directed edges repeat one before them. Where a directed edge is used more
/// than once, the twin of the opposite way is the last half-edge along it.
/// The half-edges leaving each vertex are sorted by the vertex they reach,
/// so that a twin is looked for among those of one vertex: no map of all the
/// edges, which takes several times longer on a big mesh.
pub fn twins(mesh: &TriMesh) -> (Vec<u32>, usize) {
    let half_edges = 3 * mesh.triangles.len();
    let mut start = vec![0usize; mesh.positions.len() + 1];
    for h in 0..half_edges {
        start[half_edge_vertices(mesh, h).0 as usize + 1] += 1;
    }
    for v in 1..start.len() {
        start[v] += start[v - 1];
    }
    // Each half-edge leaving a vertex, as the vertex it reaches (high bits)
    // and its own index (low bits): sorted, by the vertex reached, then in
    // the order of the half-edges.
    let mut leaving = vec![0u64; half_edges];
    let mut next = start.clone();
    for h in 0..half_edges {
        let (a, b) = half_edge_vertices(mesh, h);
        leaving[next[a as usize]] = (u64::from(b) << 32) | h as u64;
        next[a as usize] += 1;
    }
    let mut non_manifold_edges = 0;
    for v in 0..mesh.positions.len() {
        let out = &mut leaving[start[v]..start[v + 1]];
        out.sort_unstable();
        non_manifold_edges += out.windows(2).filter(|pair| pair[0] >> 32 == pair[1] >> 32).count();
    }
    let opposite = (0..half_edges)
        .map(|h| {
            let (a, b) = half_edge_vertices(mesh, h);
            let out = &leaving[start[b as usize]..start[b as usize + 1]];
            let past = out.partition_point(|&key| key >> 32 <= u64::from(a));
            match past.checked_sub(1).map(|last| out[last]) {
                Some(key) if key >> 32 == u64::from(a) => key as u32,
                _ => INVALID,
            }
        })
        .collect();
    (opposite, non_manifold_edges)
}

#[inline]
pub fn half_edge_vertices(mesh: &TriMesh, h: usize) -> (u32, u32) {
    let tri = mesh.triangles[h / 3];
    (tri[h % 3], tri[(h + 1) % 3])
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use super::*;
    use crate::math::Vec3;

    /// The twins as a map of every directed edge finds them: each later
    /// half-edge along a directed edge takes its place.
    fn by_map(mesh: &TriMesh) -> (Vec<u32>, usize) {
        let mut by_endpoints = HashMap::new();
        let mut repeated = 0;
        for h in 0..3 * mesh.triangles.len() {
            if by_endpoints.insert(half_edge_vertices(mesh, h), h as u32).is_some() {
                repeated += 1;
            }
        }
        let opposite = (0..3 * mesh.triangles.len())
            .map(|h| {
                let (a, b) = half_edge_vertices(mesh, h);
                by_endpoints.get(&(b, a)).copied().unwrap_or(INVALID)
            })
            .collect();
        (opposite, repeated)
    }

    #[test]
    fn twins_are_those_of_a_map_of_the_edges() {
        // Random triangles over few vertices: borders, edges used many times
        // either way, and triangles with a repeated corner.
        let mut seed = 0x2545_f491_4f6c_dd1du64;
        let mut random = |below: u32| {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            (seed % u64::from(below)) as u32
        };
        for (vertices, triangles) in [(3, 1), (4, 2), (5, 12), (8, 40), (30, 200), (200, 300)] {
            let positions = (0..vertices).map(|v| Vec3::new(f64::from(v), 0.0, 0.0)).collect();
            let triangles = (0..triangles).map(|_| [random(vertices), random(vertices), random(vertices)]).collect();
            let mesh = TriMesh { positions, triangles };
            assert_eq!(twins(&mesh), by_map(&mesh), "{vertices} vertices");
            let topology = Topology::build(&mesh);
            assert_eq!((topology.opposite, topology.non_manifold_edges), by_map(&mesh));
        }
    }
}
