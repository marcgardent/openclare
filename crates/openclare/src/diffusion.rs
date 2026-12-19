//! Heat diffusion on a triangle mesh: a field spread over a length of the
//! surface, the same however the surface is cut into triangles.
//!
//! Averaging each vertex with its neighbours, so many times, spreads a field
//! as far as the graph of the mesh reaches, which is not as far each way
//! where the triangles are not laid alike: on a mirror symmetric shape cut
//! into triangles that are not, the two sides come out smoothed differently.
//! Heat flowing along the edges with cotangent weights is the Laplacian of
//! the surface, whatever the triangles, as far as they are fine enough: what
//! it spreads is the same on both sides.

use crate::mesh::TriMesh;

/// The time the heat flows to spread a field as far as `length`: as far as
/// (`length` / h)² passes of averaging each vertex with its six neighbours
/// at the distance h spread it, on an even mesh. A pass moves a weight
/// to each of the seven with a seventh of it, which adds 3/7 h² to its
/// variance along any direction; heat for a time t adds 2t.
pub fn time_for(length: f64) -> f64 {
    3.0 / 14.0 * length * length
}

/// The steps are as short as this share of the vertices needs them: the
/// few left, on the thinnest triangles, which would ask for many more
/// steps, take what they can at each (on Suzanne, the last thousandth of
/// the vertices of her work mesh would ask for three times as many).
const PACE_SHARE: f64 = 0.999;

/// Most steps a diffusion takes: a mesh that would need more has triangles
/// so thin that their vertices are let flow slower than the others.
const MOST_STEPS: usize = 4000;

/// How much of what a vertex can take a step lets in: under 1 keeps every
/// value between those it is spread from.
const STEP_SHARE: f64 = 0.9;

/// The edges of a mesh with their cotangent weights, and the area of each
/// vertex: what heat flows along.
pub struct Heat {
    /// Each edge once, its two vertices, and half the sum of the cotangents
    /// of the angles across it, kept no less than 0 for the heat to flow
    /// from hot to cold only.
    pub edges: Vec<([u32; 2], f64)>,
    /// The area each vertex stands for.
    pub areas: Vec<f64>,
    /// For each vertex, the sum of the weights of its edges over its area:
    /// how fast it takes what its neighbours have.
    rates: Vec<f64>,
}

impl Heat {
    /// The heat of `mesh`, whose vertices stand for `areas`.
    pub fn new(mesh: &TriMesh, areas: &[f64]) -> Self {
        let mut weights: std::collections::HashMap<(u32, u32), f64> = std::collections::HashMap::new();
        for (f, triangle) in mesh.triangles.iter().enumerate() {
            let corners = mesh.corners(f);
            for k in 0..3 {
                let (a, b) = (triangle[(k + 1) % 3], triangle[(k + 2) % 3]);
                let (u, v) = (corners[(k + 1) % 3] - corners[k], corners[(k + 2) % 3] - corners[k]);
                let sine = u.cross(v).length();
                if sine > 0.0 {
                    *weights.entry((a.min(b), a.max(b))).or_insert(0.0) += 0.5 * u.dot(v) / sine;
                }
            }
        }
        let mut edges: Vec<([u32; 2], f64)> =
            weights.into_iter().map(|((a, b), weight)| ([a, b], weight.max(0.0))).collect();
        edges.sort_by_key(|&(edge, _)| edge);
        let mut rates = vec![0.0; areas.len()];
        for &([a, b], weight) in &edges {
            rates[a as usize] += weight;
            rates[b as usize] += weight;
        }
        for (rate, &area) in rates.iter_mut().zip(areas) {
            *rate = if area > 0.0 { *rate / area } else { 0.0 };
        }
        Self { edges, areas: areas.to_vec(), rates }
    }

    /// The steps to flow for `time`: how many, and how long each vertex
    /// lets heat in at each, over its area: the same for all but the
    /// vertices faster than [`PACE_SHARE`] of them, or than [`MOST_STEPS`]
    /// allow, which take what they can and no more, for every value to stay
    /// between those it is spread from.
    pub fn steps(&self, time: f64) -> (usize, Vec<f64>) {
        let mut rates = self.rates.clone();
        let fastest = if rates.is_empty() {
            0.0
        } else {
            let at = ((rates.len() - 1) as f64 * PACE_SHARE) as usize;
            *rates.select_nth_unstable_by(at, f64::total_cmp).1
        };
        let steps = ((time * fastest / STEP_SHARE).ceil() as usize).clamp(1, MOST_STEPS);
        let step = time / steps as f64;
        let each = self
            .rates
            .iter()
            .zip(&self.areas)
            .map(|(&rate, &area)| {
                if area > 0.0 {
                    let most = if rate > 0.0 { STEP_SHARE / rate } else { step };
                    step.min(most) / area
                } else {
                    0.0
                }
            })
            .collect();
        (steps, each)
    }

    /// `values`, one per vertex, spread as heat for `time`.
    pub fn spread(&self, values: &[f64], time: f64) -> Vec<f64> {
        let (steps, each) = self.steps(time);
        let mut values = values.to_vec();
        let mut flow = vec![0.0; values.len()];
        for _ in 0..steps {
            flow.iter_mut().for_each(|f| *f = 0.0);
            for &([a, b], weight) in &self.edges {
                let moved = weight * (values[b as usize] - values[a as usize]);
                flow[a as usize] += moved;
                flow[b as usize] -= moved;
            }
            for ((value, flow), each) in values.iter_mut().zip(&flow).zip(&each) {
                *value += flow * each;
            }
        }
        values
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::geometry::vertex_areas;
    use crate::mesh::primitives;

    #[test]
    fn a_uniform_field_stays_and_the_total_is_kept() {
        let mesh = primitives::icosphere(3);
        let heat = Heat::new(&mesh, &vertex_areas(&mesh));
        let spread = heat.spread(&vec![2.5; mesh.positions.len()], 0.1);
        assert!(spread.iter().all(|v| (v - 2.5).abs() < 1e-12));

        let spike: Vec<f64> = (0..mesh.positions.len()).map(|v| if v == 7 { 1.0 } else { 0.0 }).collect();
        let spread = heat.spread(&spike, 0.05);
        let total = |values: &[f64]| values.iter().zip(&heat.areas).map(|(v, a)| v * a).sum::<f64>();
        assert!((total(&spread) - total(&spike)).abs() < 1e-12);
        assert!(spread.iter().all(|&v| (0.0..=1.0).contains(&v)), "the spread leaves the values of the spike");
        assert!(spread[7] < 0.5, "the spike has not spread");
    }

    #[test]
    fn a_spike_spreads_as_far_as_the_length_asked() {
        // On a fine flat grid, heat for time_for(L) spreads a spike to a
        // variance of 3/7 L² along each axis.
        let n = 81;
        let h = 1.0 / (n - 1) as f64;
        let mut mesh = TriMesh::default();
        for j in 0..n {
            for i in 0..n {
                mesh.positions.push(crate::math::Vec3::new(i as f64 * h, j as f64 * h, 0.0));
            }
        }
        for j in 0..n - 1 {
            for i in 0..n - 1 {
                let (a, b, c, d) = (j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i);
                mesh.triangles.push([a as u32, b as u32, c as u32]);
                mesh.triangles.push([a as u32, c as u32, d as u32]);
            }
        }
        let heat = Heat::new(&mesh, &vertex_areas(&mesh));
        let centre = (n / 2) * n + n / 2;
        let spike: Vec<f64> = (0..mesh.positions.len()).map(|v| if v == centre { 1.0 } else { 0.0 }).collect();
        let length = 0.1;
        let spread = heat.spread(&spike, time_for(length));
        let mass: f64 = spread.iter().zip(&heat.areas).map(|(v, a)| v * a).sum();
        let variance: f64 = spread
            .iter()
            .zip(&heat.areas)
            .zip(&mesh.positions)
            .map(|((v, a), p)| v * a * (p.x - 0.5).powi(2))
            .sum::<f64>()
            / mass;
        let expected = 3.0 / 7.0 * length * length;
        assert!((variance / expected - 1.0).abs() < 0.05, "variance {variance}, {expected} expected");
    }
}
