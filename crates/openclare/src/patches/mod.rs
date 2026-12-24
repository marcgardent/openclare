//! Patches closed by curves drawn on a surface, filled with quads at once
//! (docs/DRAW_ON_MESH.md, milestones G1 and G3, strategy A): what the
//! add-on shows while the artist draws.
//!
//! The method is docs/PATCHES.md. The curves are polylines laid on the
//! surface. Where they cross, where an end stops on a curve and where a
//! curve turns sharply, they are cut into edges between nodes ([`graph`]).
//! Walking round the nodes in the order the edges leave them gives the
//! border walks of the drawing ([`faces`]). The walks that one can join on
//! the surface without crossing a curve bound the same region, read on the
//! mesh ([`regions`]). A region is judged by its borders: it reaches the
//! border of the mesh (open), or its curvature reaches half a turn (the
//! rest of the model), or it is a patch: a disk of one border, a ring of
//! two. The sides of a disk are the runs of its border between corners,
//! nodes where it turns by more than [`CORNER`].
//!
//! Each edge gets a number of quads near its length over the size asked
//! for, under what makes every patch fillable ([`counts`]): an even number
//! round each disk, equal numbers on the opposite sides of a four-sided
//! disk, the same number on both borders of a ring. Each patch is then
//! filled ([`fill`]): four sides by a grid, three, five and six by quads
//! round one pole at its middle, two sides or fewer by a grid on corners
//! added along the border, a ring by rows. Patches meet on their shared
//! edges with the same vertices, so the quads make one mesh.
//!
//! Not yet: a hole of the surface inside a patch (the grid goes over it),
//! more than six sides (Takayama 2014).

mod counts;
mod faces;
mod fill;
mod graph;
mod regions;

use crate::drawn;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::TriMesh;
use crate::spatial::Bvh;

/// A border turning by more than this at a node, in radians, has a corner
/// there.
pub const CORNER: f64 = 40.0 * std::f64::consts::PI / 180.0;
/// A region is small, a patch, when its curvature stays under this: half a
/// turn, a quarter of a sphere's. For one border, a border that turns by
/// more than half a turn the way it goes.
pub const SMALL: f64 = std::f64::consts::PI;
/// Rounds of smoothing of the inner vertices of the quads.
const ROUNDS: usize = 6;
/// The most quads along the curves, all together: past it, their numbers
/// would no longer hold in 32 bits once added up.
const MOST_EDGES: f64 = 1e6;

fn too_many(what: &str) -> Error {
    Error::InvalidParams(format!("too many {what}"))
}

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
    /// A border that passes a node twice.
    Twice,
    /// Three borders or more: they ask to be joined by a curve.
    Borders(usize),
}

/// A patch of the drawing, or a region left red: its borders as closed
/// polylines (one for a disk, two for a ring, as many as it has for a red
/// region), its sides (the corners of a disk, none for a ring), and why it
/// is empty, if it is.
#[derive(Clone, Debug)]
pub struct Patch {
    pub borders: Vec<Vec<Vec3>>,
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
    /// The box of the surface.
    bounds: [Vec3; 2],
    mesh: regions::Mesh,
}

impl Patcher {
    pub fn new(mesh: &TriMesh) -> Self {
        Self { bvh: Bvh::build(mesh), bounds: drawn::box_of(&mesh.positions), mesh: regions::Mesh::new(mesh) }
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
    /// Fails for curves that were not drawn on this surface, or that would
    /// take more quads or crossings than can be laid while they are drawn.
    pub fn fill(&self, curves: &[Curve], size: f64) -> Result<Patches> {
        if size.is_nan() || size <= 0.0 {
            return Ok(Patches::default());
        }
        let length = drawn::check(curves.iter().map(|curve| curve.points.as_slice()), self.bounds)?;
        if length > MOST_EDGES * size {
            return Err(too_many("quads along the curves"));
        }
        let graph = graph::Graph::build(curves, size, self)?;
        let mut found = faces::Faces::find(&graph, self, size);
        found.judge(&regions::Regions::find(&self.mesh, &self.bvh, &graph, &found));
        let numbers = counts::solve(&graph, &found, size);
        fill::Filler::new(self, &graph, &found, &numbers, size).run(ROUNDS)
    }
}

#[cfg(test)]
mod tests;
