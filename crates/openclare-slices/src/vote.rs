//! The vote of the directions.
//!
//! For each direction of the stacks and each triangle, the score is that of
//! the contour through the triangle: its length, made worse by how much the
//! contours slide sideways from one plane to the next (see
//! [`crate::contours::slice`]). A ring round an arm is the shortest contour
//! through a point of the arm, and the rings follow one another without
//! sliding: the planes across the arm win there, and their direction is the
//! arm's own. Two things keep the vote honest:
//!
//! - a plane almost tangent to the surface makes tiny contours round any
//!   bump, so a direction only votes where it lies near the tangent plane,
//!   that is where its planes cut across the surface (`max_tilt`), judged on
//!   normals smoothed over the bumps of a sculpt;
//! - scores are relative to the best one of the triangle, then averaged with
//!   the neighbours a number of times, so that a region agrees on its
//!   direction instead of each triangle going its own way.

use openclare::threads::pooled;
use std::collections::VecDeque;
use std::time::Instant;

use rayon::prelude::*;

use openclare::geometry::vertex_normals;
use openclare::math::Vec3;
use openclare::mesh::TriMesh;

use crate::contours::{Edges, slice};
use crate::directions::fibonacci_hemisphere;

#[derive(Clone, Debug)]
pub struct VoteSettings {
    /// Directions of the stacks of planes, over the half sphere.
    pub directions: usize,
    /// Planes in each stack.
    pub planes: usize,
    /// How far, in degrees, a direction may leave the tangent plane of a
    /// triangle and still vote there.
    pub max_tilt: f64,
    /// Weight of the drift of the contours against their length (see
    /// [`crate::contours::slice`]); 0 for the length alone.
    pub drift_weight: f64,
    /// Rounds of averaging with the neighbours, of the scores.
    pub smoothing: usize,
    /// Rounds of averaging with the neighbours, of the normals that decide
    /// whether a direction cuts across the surface: the bumps of a sculpt
    /// (scales, warts) would otherwise turn them every which way.
    pub normal_smoothing: usize,
    /// Relative scores above this count as this: a direction much worse
    /// than the best is simply out, however much worse.
    pub cap: f32,
}

impl Default for VoteSettings {
    fn default() -> Self {
        Self {
            directions: 64,
            planes: 200,
            max_tilt: 30.0,
            drift_weight: 1.0,
            smoothing: 20,
            normal_smoothing: 10,
            cap: 4.0,
        }
    }
}

/// What the vote found.
pub struct Vote {
    pub directions: Vec<Vec3>,
    /// The direction each triangle voted for, an index into `directions`;
    /// `None` where no direction could vote.
    pub winner: Vec<Option<u32>>,
    /// How much the best direction beats the best of those more than 30°
    /// away from it, as a ratio of their scores (1 = a tie).
    pub margin: Vec<f32>,
    pub contours: usize,
    pub segments: usize,
    /// Seconds spent cutting, and voting.
    pub slicing_seconds: f64,
    pub voting_seconds: f64,
}

pub fn vote(mesh: &TriMesh, settings: &VoteSettings) -> Vote {
    let start = Instant::now();
    let faces = mesh.triangles.len();
    let edges = Edges::build(mesh);
    let vertex = vertex_normals(mesh);
    let mut normals: Vec<Vec3> = mesh
        .triangles
        .iter()
        .map(|t| t.iter().map(|&v| vertex[v as usize]).sum::<Vec3>().normalize_or_zero())
        .collect();
    for _ in 0..settings.normal_smoothing {
        normals = pooled(|| {
            (0..faces)
                .into_par_iter()
                .map(|f| {
                    let around = edges.neighbors[f].iter().map(|&g| normals[g as usize]).sum::<Vec3>();
                    (normals[f] + around).normalize_or_zero()
                })
                .collect()
        });
    }
    let directions = fibonacci_hemisphere(settings.directions);
    let tilt = settings.max_tilt.to_radians().sin();

    // One row of scores per direction.
    let rows: Vec<(Vec<f32>, usize, usize)> = pooled(|| {
        directions
            .par_iter()
            .map(|&d| {
                let cut = slice(mesh, &edges, d, settings.planes, settings.drift_weight);
                let mut score = cut.score;
                fill_from_neighbors(&mut score, &edges.neighbors);
                let row = score
                    .iter()
                    .zip(&normals)
                    .map(|(&s, n)| if n.dot(d).abs() <= tilt { s as f32 } else { f32::INFINITY })
                    .collect();
                (row, cut.contours, cut.segments)
            })
            .collect()
    });
    let contours = rows.iter().map(|r| r.1).sum();
    let segments = rows.iter().map(|r| r.2).sum();
    let mut scores: Vec<Vec<f32>> = rows.into_iter().map(|r| r.0).collect();
    let slicing_seconds = start.elapsed().as_secs_f64();

    let start = Instant::now();
    // Relative to the best of each triangle.
    let best: Vec<f32> = (0..faces).map(|f| scores.iter().map(|row| row[f]).fold(f32::INFINITY, f32::min)).collect();
    pooled(|| {
        scores.par_iter_mut().for_each(|row| {
            for (s, b) in row.iter_mut().zip(&best) {
                *s = if b.is_finite() { (*s / b).min(settings.cap) } else { settings.cap };
            }
        })
    });
    // Regions agree.
    for _ in 0..settings.smoothing {
        pooled(|| {
            scores.par_iter_mut().for_each(|row| {
                let before = row.clone();
                for (f, s) in row.iter_mut().enumerate() {
                    let around = &edges.neighbors[f];
                    *s = (before[f] + around.iter().map(|&g| before[g as usize]).sum::<f32>())
                        / (1 + around.len()) as f32;
                }
            })
        });
    }
    let apart = 30f64.to_radians().cos();
    let mut winner = vec![None; faces];
    let mut margin = vec![1.0; faces];
    for f in 0..faces {
        if !best[f].is_finite() {
            continue;
        }
        let (w, s) = (0..directions.len())
            .map(|d| (d, scores[d][f]))
            .fold((0, f32::INFINITY), |a, b| if b.1 < a.1 { b } else { a });
        winner[f] = Some(w as u32);
        let rival = (0..directions.len())
            .filter(|&d| directions[d].dot(directions[w]).abs() < apart)
            .map(|d| scores[d][f])
            .fold(f32::INFINITY, f32::min);
        margin[f] = rival / s;
    }
    Vote {
        directions,
        winner,
        margin,
        contours,
        segments,
        slicing_seconds,
        voting_seconds: start.elapsed().as_secs_f64(),
    }
}

/// Gives each triangle no plane crossed the score of the nearest one that
/// was crossed, counted in triangles.
fn fill_from_neighbors(score: &mut [f64], neighbors: &[Vec<u32>]) {
    let mut queue: VecDeque<u32> = (0..score.len() as u32).filter(|&f| score[f as usize].is_finite()).collect();
    while let Some(f) = queue.pop_front() {
        for &g in &neighbors[f as usize] {
            if !score[g as usize].is_finite() {
                score[g as usize] = score[f as usize];
                queue.push_back(g);
            }
        }
    }
}
