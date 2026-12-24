//! The curves drawn on a mesh, looked over before anything is worked out
//! from them. They may come from a file made by someone else: a coordinate
//! that is not a number, or a line a billion times longer than the mesh,
//! would have a grid of cells or a list of points grow until the memory is
//! spent.

use crate::error::{Error, Result};
use crate::math::Vec3;

/// A point further than this from the box of the mesh, in diagonals of it,
/// was not drawn on it.
const FAR: f64 = 100.0;
/// The curves together are not longer than this, in diagonals of the box.
const LONGEST: f64 = 1e4;

/// The box of `vertices`: its lowest corner and its highest.
pub(crate) fn box_of(vertices: &[Vec3]) -> [Vec3; 2] {
    let ends = (Vec3::splat(f64::INFINITY), Vec3::splat(f64::NEG_INFINITY));
    let (low, high) = vertices.iter().fold(ends, |(low, high), &v| (low.min(v), high.max(v)));
    [low, high]
}

/// Refuses curves no one drew on a mesh whose box is `[low, high]`: a point
/// that is not finite or far from it, or a length out of all proportion.
/// Returns their length.
pub(crate) fn check<'a>(curves: impl Iterator<Item = &'a [Vec3]>, [low, high]: [Vec3; 2]) -> Result<f64> {
    let diagonal = low.distance(high);
    let mut length = 0.0;
    for (k, points) in curves.enumerate() {
        for point in points {
            if !point.is_finite() {
                return Err(Error::InvalidParams(format!("curve {} has a point that is not a number", k + 1)));
            }
            if point.distance(point.clamp(low, high)) > FAR * diagonal {
                return Err(Error::InvalidParams(format!(
                    "curve {} is too far from the mesh to be drawn on it",
                    k + 1
                )));
            }
        }
        length += points.windows(2).map(|pair| pair[0].distance(pair[1])).sum::<f64>();
        if length > LONGEST * diagonal {
            return Err(Error::InvalidParams("the curves are too long for this mesh".into()));
        }
    }
    Ok(length)
}
