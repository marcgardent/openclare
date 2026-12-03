//! Sparse linear algebra: a thin layer over `faer`, so that the rest of the
//! crate deals in plain slices and never names the library.

use std::sync::Mutex;

use faer::Side;
use faer::linalg::solvers::Solve;
use faer::sparse::linalg::solvers::{Llt, SymbolicLlt};
use faer::sparse::{Argsort, Pair, SparseColMat, SymbolicSparseColMat, Triplet};

use crate::error::{Error, Result};

/// A symmetric positive definite matrix being assembled entry by entry.
/// Entries added to the same place accumulate.
pub struct SymmetricBuilder {
    size: usize,
    entries: Vec<Triplet<usize, usize, f64>>,
}

impl SymmetricBuilder {
    pub fn new(size: usize) -> Self {
        Self { size, entries: Vec::new() }
    }

    pub fn size(&self) -> usize {
        self.size
    }

    /// Adds `value` at `(row, col)`. Both triangles must be filled: adding
    /// an off-diagonal entry does not add its mirror image.
    #[inline]
    pub fn add(&mut self, row: usize, col: usize, value: f64) {
        if value != 0.0 {
            self.entries.push(Triplet::new(row, col, value));
        }
    }

    /// Adds `weight * row^T row` for a sparse row given as `(column, value)`
    /// pairs: the contribution of one squared linear term.
    pub fn add_squared(&mut self, row: &[(usize, f64)], weight: f64) {
        for &(i, a) in row {
            for &(j, b) in row {
                self.add(i, j, weight * a * b);
            }
        }
    }

    /// Cholesky factorization, ready to solve against any number of
    /// right-hand sides.
    pub fn factorize(&self) -> Result<Factorization> {
        let matrix = SparseColMat::<usize, f64>::try_new_from_triplets(self.size, self.size, &self.entries)
            .map_err(|e| Error::Numerical(format!("cannot assemble the sparse system: {e:?}")))?;
        let llt = matrix
            .sp_cholesky(Side::Lower)
            .map_err(|e| Error::Numerical(format!("the system is not positive definite: {e:?}")))?;
        Ok(Factorization { llt, size: self.size })
    }

    /// The same factorization as `factorize`, to the last bit, taking from
    /// `reuse` what the one before it worked out from the places of its
    /// entries alone: the order the entries are summed in, when they were
    /// added at the same places in the same order, and the symbolic
    /// factorization (the ordering of the unknowns, the shape of the factor),
    /// when the matrix has the same places. A sequence of solves of one
    /// problem mostly differs in its values only.
    pub fn factorize_reusing(&self, reuse: &Reuse) -> Result<Factorization> {
        fn assembly(error: impl std::fmt::Debug) -> Error {
            Error::Numerical(format!("cannot assemble the sparse system: {error:?}"))
        }
        fn not_definite(error: impl std::fmt::Debug) -> Error {
            Error::Numerical(format!("the system is not positive definite: {error:?}"))
        }
        let values: Vec<f64> = self.entries.iter().map(|entry| entry.val).collect();
        let mut kept = reuse.kept.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let same_places = kept.as_ref().is_some_and(|kept| {
            kept.size == self.size
                && kept.places.len() == self.entries.len()
                && kept
                    .places
                    .iter()
                    .zip(&self.entries)
                    .all(|(place, entry)| place.row == entry.row && place.col == entry.col)
        });
        if !same_places {
            let places: Vec<Pair<usize, usize>> =
                self.entries.iter().map(|entry| Pair { row: entry.row, col: entry.col }).collect();
            let (pattern, argsort) =
                SymbolicSparseColMat::try_new_from_indices(self.size, self.size, &places).map_err(assembly)?;
            // The symbolic factorization holds while the pattern does.
            let symbolic = kept.take().and_then(|kept| {
                (kept.size == self.size
                    && kept.pattern.col_ptr() == pattern.col_ptr()
                    && kept.pattern.row_idx() == pattern.row_idx())
                .then_some(kept.symbolic)
                .flatten()
            });
            *kept = Some(Kept { size: self.size, places, pattern, argsort, symbolic });
        }
        let kept = kept.as_mut().expect("kept just above");
        let matrix = SparseColMat::<usize, f64>::new_from_argsort(kept.pattern.clone(), &kept.argsort, &values)
            .map_err(assembly)?;
        let symbolic = match &kept.symbolic {
            Some(symbolic) => symbolic.clone(),
            None => {
                let symbolic = SymbolicLlt::try_new(matrix.symbolic(), Side::Lower).map_err(not_definite)?;
                kept.symbolic = Some(symbolic.clone());
                symbolic
            }
        };
        let llt = Llt::try_new_with_symbolic(symbolic, matrix.as_ref(), Side::Lower).map_err(not_definite)?;
        Ok(Factorization { llt, size: self.size })
    }
}

/// What a factorization leaves for the next one of the same problem
/// (`SymmetricBuilder::factorize_reusing`): only the last one is kept.
#[derive(Default)]
pub struct Reuse {
    kept: Mutex<Option<Kept>>,
}

struct Kept {
    size: usize,
    /// The places of the entries, in the order they were added.
    places: Vec<Pair<usize, usize>>,
    /// The places of the matrix, and in which order the entries are summed
    /// into them.
    pattern: SymbolicSparseColMat<usize>,
    argsort: Argsort<usize>,
    symbolic: Option<SymbolicLlt<usize>>,
}

pub struct Factorization {
    llt: Llt<usize, f64>,
    size: usize,
}

impl Factorization {
    pub fn solve(&self, rhs: &[f64]) -> Vec<f64> {
        assert_eq!(rhs.len(), self.size);
        let mut column = faer::Mat::<f64>::from_fn(self.size, 1, |i, _| rhs[i]);
        self.llt.solve_in_place(&mut column);
        (0..self.size).map(|i| column[(i, 0)]).collect()
    }
}

/// Solves a small dense symmetric positive definite system, `matrix` given
/// row after row, by Cholesky factorization.
pub fn solve_dense(size: usize, matrix: &[f64], rhs: &[f64]) -> Result<Vec<f64>> {
    assert_eq!(matrix.len(), size * size);
    assert_eq!(rhs.len(), size);
    // The lower triangle, row after row.
    let mut lower = vec![0.0; size * size];
    for i in 0..size {
        for j in 0..=i {
            let mut sum = matrix[i * size + j];
            for k in 0..j {
                sum -= lower[i * size + k] * lower[j * size + k];
            }
            if i == j {
                if sum.is_nan() || sum <= 0.0 {
                    return Err(Error::Numerical("the dense system is not positive definite".into()));
                }
                lower[i * size + i] = sum.sqrt();
            } else {
                lower[i * size + j] = sum / lower[j * size + j];
            }
        }
    }
    let mut x = rhs.to_vec();
    for i in 0..size {
        for k in 0..i {
            x[i] -= lower[i * size + k] * x[k];
        }
        x[i] /= lower[i * size + i];
    }
    for i in (0..size).rev() {
        for k in i + 1..size {
            x[i] -= lower[k * size + i] * x[k];
        }
        x[i] /= lower[i * size + i];
    }
    Ok(x)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A random symmetric positive definite system over `size` unknowns:
    /// entries at random places, several at the same place, in random order.
    fn random_system(size: usize, seed: &mut u64, places: Option<&[(usize, usize)]>) -> SymmetricBuilder {
        let mut random = || {
            *seed ^= *seed << 13;
            *seed ^= *seed >> 7;
            *seed ^= *seed << 17;
            *seed
        };
        let mut builder = SymmetricBuilder::new(size);
        let chosen: Vec<(usize, usize)> = match places {
            Some(places) => places.to_vec(),
            None => {
                (0..6 * size).map(|_| ((random() % size as u64) as usize, (random() % size as u64) as usize)).collect()
            }
        };
        for &(i, j) in &chosen {
            let value = (random() % 1000) as f64 / 3000.0 + 0.01;
            builder.add(i, j, value);
            builder.add(j, i, value);
        }
        for i in 0..size {
            builder.add(i, i, 4.0 * size as f64);
        }
        builder
    }

    #[test]
    fn a_factorization_reusing_the_one_before_is_the_same_to_the_bit() {
        let mut seed = 0x9e37_79b9_7f4a_7c15u64;
        let reuse = Reuse::default();
        let size = 40;
        let places: Vec<(usize, usize)> = (0..200).map(|k| ((k * 7) % size, (k * 13 + 5) % size)).collect();
        let rhs: Vec<f64> = (0..size).map(|i| (i as f64).sin()).collect();
        // The same places with other values; other places with the same
        // pattern (the order of the entries changed); another pattern.
        let mut reversed = places.clone();
        reversed.reverse();
        let systems = [
            random_system(size, &mut seed, Some(&places)),
            random_system(size, &mut seed, Some(&places)),
            random_system(size, &mut seed, Some(&reversed)),
            random_system(size, &mut seed, None),
            random_system(size, &mut seed, Some(&places)),
        ];
        for system in &systems {
            let fresh = system.factorize().unwrap().solve(&rhs);
            let reused = system.factorize_reusing(&reuse).unwrap().solve(&rhs);
            assert_eq!(
                fresh.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
                reused.iter().map(|x| x.to_bits()).collect::<Vec<_>>()
            );
        }
        // A system that is not positive definite is told so, either way.
        let mut negative = SymmetricBuilder::new(2);
        negative.add(0, 0, -1.0);
        negative.add(1, 1, 1.0);
        assert!(negative.factorize().is_err() && negative.factorize_reusing(&reuse).is_err());
    }

    #[test]
    fn a_dense_system_is_solved() {
        let matrix = [4.0, 2.0, 0.6, 2.0, 5.0, 1.0, 0.6, 1.0, 3.0];
        let x = solve_dense(3, &matrix, &[1.0, 2.0, 3.0]).unwrap();
        for i in 0..3 {
            let row: f64 = (0..3).map(|j| matrix[i * 3 + j] * x[j]).sum();
            assert!((row - (i + 1) as f64).abs() < 1e-12);
        }
        assert!(solve_dense(2, &[1.0, 2.0, 2.0, 1.0], &[1.0, 1.0]).is_err());
    }

    #[test]
    fn solves_a_small_laplacian() {
        // 1D chain with both ends tied down: -x[i-1] + 2 x[i] - x[i+1] = 1.
        let n = 50;
        let mut builder = SymmetricBuilder::new(n);
        for i in 0..n {
            builder.add(i, i, 1.0);
            builder.add(i, i, 1.0);
            if i + 1 < n {
                builder.add(i, i + 1, -1.0);
                builder.add(i + 1, i, -1.0);
            }
        }
        let x = builder.factorize().unwrap().solve(&vec![1.0; n]);
        // The exact solution is the parabola i (n + 1 - i) / 2, counting from 1.
        for (i, value) in x.iter().enumerate() {
            let expected = (i + 1) as f64 * (n - i) as f64 / 2.0;
            assert!((value - expected).abs() < 1e-9, "x[{i}] = {value}, expected {expected}");
        }
    }

    #[test]
    fn squared_rows_assemble_a_least_squares_system() {
        // Minimise (x0 - 1)^2 + (x1 - 2)^2 + 100 (x0 - x1)^2.
        let mut builder = SymmetricBuilder::new(2);
        builder.add_squared(&[(0, 1.0)], 1.0);
        builder.add_squared(&[(1, 1.0)], 1.0);
        builder.add_squared(&[(0, 1.0), (1, -1.0)], 100.0);
        let x = builder.factorize().unwrap().solve(&[1.0, 2.0]);
        assert!((x[0] + x[1] - 3.0).abs() < 1e-12);
        assert!((x[1] - x[0] - 1.0 / 201.0).abs() < 1e-12);
    }

    #[test]
    fn an_indefinite_system_is_reported() {
        let mut builder = SymmetricBuilder::new(2);
        builder.add(0, 0, 1.0);
        builder.add(1, 1, -1.0);
        assert!(builder.factorize().is_err());
    }
}
