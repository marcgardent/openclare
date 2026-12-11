//! Patches closed by curves drawn on a surface, filled with quads at once
//! (docs/DRAW_ON_MESH.md, milestones G1 and G3, strategy A): what the
//! add-on shows while the artist draws.
//!
//! The curves are polylines laid on the surface. Where they cross, where an
//! end stops on a curve and where a curve turns sharply, they are cut into
//! edges between nodes ([`graph`]). Walking round the nodes in the order the
//! edges leave them gives the faces of the drawing ([`faces`]); a face is a
//! patch when its border turns by more than half a turn the way it goes, so
//! that it closes a small region and not the rest of the model. Its sides
//! are the runs of its border between corners, nodes where it turns by more
//! than [`CORNER`].
//!
//! Each edge gets a number of quads near its length over the size asked
//! for, under what makes every patch fillable ([`counts`]): an even number
//! round each patch, equal numbers on the opposite sides of a four-sided
//! patch. Each patch is then filled ([`fill`]): four sides by a grid, three,
//! five and six by quads round one pole at its middle, two sides or fewer
//! by a grid on corners added along the border. Patches meet on their
//! shared edges with the same vertices, so the quads make one mesh.
//!
//! Not yet: a hole of the surface or a closed curve inside a patch (the
//! grid goes over it), more than six sides (Takayama 2014).

mod counts;
mod faces;
mod fill;
mod graph;

use crate::math::Vec3;
use crate::mesh::TriMesh;
use crate::spatial::Bvh;

/// A border turning by more than this at a node, in radians, has a corner
/// there.
pub const CORNER: f64 = 40.0 * std::f64::consts::PI / 180.0;
/// A face is a patch when its border turns by more than this the way it
/// goes: half a turn, so that the region it closes holds less than a
/// quarter of a sphere's curvature.
pub const CLOSING: f64 = std::f64::consts::PI;
/// Rounds of smoothing of the inner vertices of the quads.
const ROUNDS: usize = 6;

/// A curve as laid on the surface: its points, and whether it closes on
/// itself (a closed one does not repeat its first point).
#[derive(Clone, Debug, Default)]
pub struct Curve {
    pub points: Vec<Vec3>,
    pub closed: bool,
}

/// Why a patch was left empty.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Unfilled {
    /// More than six sides.
    Sides(usize),
    /// Four sides whose opposite numbers of quads could not be made equal.
    Opposite,
    /// Three, five or six sides whose numbers of quads no pole can join.
    Uneven,
    /// An odd number of quads round it, which no quad mesh can have.
    Odd,
}

/// A patch of the drawing: its border as a closed polyline, its sides (its
/// corners), and why it is empty, if it is.
#[derive(Clone, Debug)]
pub struct Patch {
    pub border: Vec<Vec3>,
    pub sides: usize,
    pub unfilled: Option<Unfilled>,
}

/// The quads of every patch filled, one mesh, and every patch found.
#[derive(Clone, Debug, Default)]
pub struct Patches {
    pub positions: Vec<Vec3>,
    pub quads: Vec<[u32; 4]>,
    /// The patch each quad fills, an index into `patches`.
    pub quad_patch: Vec<u32>,
    pub patches: Vec<Patch>,
}

/// A surface to fill patches on: built once for a shape, then asked at each
/// change of the curves.
pub struct Patcher {
    bvh: Bvh,
}

impl Patcher {
    pub fn new(mesh: &TriMesh) -> Self {
        Self { bvh: Bvh::build(mesh) }
    }

    /// The unit normal of the surface nearest `position`; zero on an empty
    /// surface.
    pub(crate) fn normal_at(&self, position: Vec3) -> Vec3 {
        self.bvh
            .closest_point(position)
            .map_or(Vec3::ZERO, |hit| self.bvh.area_vector(hit.triangle).normalize_or_zero())
    }

    /// The nearest place of the surface to `position`.
    pub(crate) fn onto(&self, position: Vec3) -> Vec3 {
        self.bvh.closest_point(position).map_or(position, |hit| hit.point)
    }

    /// The patches the curves close, filled with quads of about `size`.
    pub fn fill(&self, curves: &[Curve], size: f64) -> Patches {
        if size.is_nan() || size <= 0.0 {
            return Patches::default();
        }
        let graph = graph::Graph::build(curves, size, self);
        let found = faces::Faces::find(&graph, self, size);
        let numbers = counts::solve(&graph, &found, size);
        fill::Filler::new(self, &graph, &found, &numbers).run(ROUNDS)
    }
}

#[cfg(test)]
mod tests;
