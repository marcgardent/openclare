//! A prototype of a remeshing chain by slices, kept apart from the engine.
//!
//! The shape is cut by stacks of parallel planes in many pseudo-random
//! orientations; each plane gives closed contours. Where a direction cuts the
//! shape into short contours that cross the surface and follow one another
//! without sliding sideways, as rings round an arm do, the shape runs along
//! that direction. Every triangle keeps the direction whose contour through
//! it is the best by that measure: the *vote*.
//!
//! This first step only votes. It remeshes nothing, and takes from the core
//! its public mesh types and normals only; the command also uses the core's
//! curvature, to check the vote.

pub mod contours;
pub mod directions;
pub mod vote;

pub use contours::{Edges, Slicing};
pub use directions::fibonacci_hemisphere;
pub use vote::{Vote, VoteSettings, vote};
