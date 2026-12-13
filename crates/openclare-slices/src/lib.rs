//! A prototype of a remeshing chain by slices, kept apart from the engine.
//!
//! The shape is cut by stacks of parallel planes in many pseudo-random
//! orientations; each plane gives closed contours. Where a direction cuts the
//! shape into short contours that cross the surface and follow one another
//! without sliding sideways, as rings round an arm do, the shape runs along
//! that direction. Every triangle keeps the direction whose contour through
//! it is the best by that measure: the *vote*.
//!
//! The second step builds a quad cage on that vote ([`Slices`], a chain the
//! caller injects into the core, [`openclare::RemeshConfig::chain`]): the
//! planes across the voted direction of each region cut the rings, the
//! level sets of one height whose gradient follows the vote ([`field`],
//! [`levels`]); each ring is fitted with Bézier segments ([`bezier`]); quads
//! join ring to ring, branch to branch and close the ends ([`cage`]). The
//! cage is made for a Catmull-Clark subdivision: its limit surface fits the
//! source, and the corners of the rings give its creases.
//!
//! The crate takes from the core its public types and stages only (mesh,
//! sparse solve, closest points, fitting of the limit surface) and changes
//! nothing in it.

pub mod bezier;
pub mod cage;
pub mod chain;
pub mod contours;
pub mod directions;
pub mod field;
pub mod levels;
pub mod vote;

pub use cage::{Cage, CageSettings};
pub use chain::{NAME, Slices};
pub use contours::{Edges, Slicing};
pub use directions::fibonacci_hemisphere;
pub use vote::{Vote, VoteSettings, vote};
