//! Whole lengths of the arcs, and the quads they make.

use crate::tmesh::TMesh;

/// Whole lengths of the arcs, at a scale, and what they make.
#[derive(Clone, Debug, PartialEq)]
pub(super) struct Lengths {
    /// The whole length of each arc.
    pub(super) whole: Vec<i64>,
    pub(super) scale: f64,
    /// The quads the whole lengths make.
    pub(super) quads: usize,
    /// The least whole length of each arc: 1 for the arcs held from
    /// vanishing, 0 for the others.
    pub(super) lower_bounds: Vec<i64>,
}

/// Whole lengths as numbers.
pub(super) fn numbers(x: &[i64]) -> Vec<f64> {
    x.iter().map(|&length| length as f64).collect()
}

/// The arcs on the first side of each rectangle of a T-mesh and on the
/// second, found once to count the quads of many lengths.
pub(super) struct PatchSizes(Vec<[Vec<usize>; 2]>);

impl PatchSizes {
    pub(super) fn of(tmesh: &TMesh) -> Self {
        let sides = tmesh
            .patches
            .iter()
            .map(|patch| {
                let mut arcs = [Vec::new(), Vec::new()];
                if let Some(side_of) = patch.side_of_each() {
                    for (&half, &side) in patch.boundary.iter().zip(&side_of) {
                        if side < 2 {
                            arcs[side as usize].push(half as usize / 2);
                        }
                    }
                }
                arcs
            })
            .collect();
        Self(sides)
    }

    /// The quads the lengths `x` make, as [`count_quads`] counts them.
    pub(super) fn quads(&self, x: &[i64]) -> usize {
        self.0
            .iter()
            .map(|arcs| {
                let size = arcs.each_ref().map(|arcs| arcs.iter().map(|&arc| x[arc]).sum::<i64>());
                (size[0] * size[1]) as usize
            })
            .sum()
    }
}

pub(super) fn count_quads(tmesh: &TMesh, x: &[i64]) -> usize {
    tmesh
        .patches
        .iter()
        .map(|patch| {
            let mut size = [0i64; 2];
            if let Some(side_of) = patch.side_of_each() {
                for (&half, &side) in patch.boundary.iter().zip(&side_of) {
                    if side < 2 {
                        size[side as usize] += x[half as usize / 2];
                    }
                }
            }
            (size[0] * size[1]) as usize
        })
        .sum()
}
