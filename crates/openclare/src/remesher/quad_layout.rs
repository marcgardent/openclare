use crate::config::RemeshConfig;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::Report;
use crate::preprocess::HardEdges;
use crate::recorder::Recorder;
use crate::relax::Squaring;
use crate::spatial::Bvh;
use crate::stop::Stop;
use crate::threads::pooled;

use super::drafted;
use super::hard_edges::{HardEdgeFinder, Prepared, Stitched};
use super::pieces::curves_by_piece;
use super::poles::{group_borders, poles_of};
use super::sizes::{WorkSize, sharp_request};
use super::{Guides, Method, Remesher, groups_under, middle_of};

/// Tuning of the quad-layout chain: what the configuration does not cover.
#[derive(Clone, Debug)]
pub struct QuadLayout {
    /// Triangles of the work mesh per quad asked for, and the bounds it is
    /// kept within.
    pub triangles_per_quad: f64,
    pub min_triangles: usize,
    pub max_triangles: usize,
    /// How close to the number of quads asked for is close enough.
    pub budget_tolerance: f64,
    /// Final placement of the vertices.
    pub relaxer: Squaring,
    /// How far round a curve drawn locked, in quad edges, the hard edges
    /// found by their angle give way to it: 0 until a run lets go of one.
    pub locked_clearance: f64,
    /// Set, its long stages end soon with [`Error::Cancelled`]: for what is
    /// begun before it is known to be needed (see `ahead`).
    pub stop: Stop,
}

impl Default for QuadLayout {
    fn default() -> Self {
        Self {
            triangles_per_quad: 10.0,
            min_triangles: 20_000,
            max_triangles: 120_000,
            budget_tolerance: 0.02,
            relaxer: Squaring::default(),
            locked_clearance: 0.0,
            stop: Stop::default(),
        }
    }
}

impl Remesher for QuadLayout {
    fn name(&self) -> &str {
        Method::QuadLayout.name()
    }

    fn remesh_recorded(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        config.validate()?;
        input.validate()?;
        let expect = |what: &str, given: Option<usize>, wanted: usize, of: &str| match given {
            Some(given) if given != wanted => Err(Error::InvalidParams(format!("{given} {what} for {wanted} {of}"))),
            _ => Ok(()),
        };
        expect("weights painted", guides.density.map(<[f64]>::len), input.positions.len(), "vertices")?;
        expect("groups", guides.groups.map(<[u32]>::len), input.triangles.len(), "triangles")?;

        // Borders torn apart are stitched first: the pieces are those of the
        // surface, not of the way it was written down.
        let mended = input.stitched();
        let (stitched, density) = mended_density(input, mended.as_ref(), guides.density);
        let groups = match &mended {
            Some(mended) => guides
                .groups
                .map(|groups| mended.triangle_was.iter().map(|&f| groups[f as usize]).collect::<Vec<u32>>()),
            None => guides.groups.map(<[u32]>::to_vec),
        };
        let mut lines = guides.lines.to_vec();
        if let Some(groups) = groups.as_ref().filter(|_| config.group_lines) {
            lines.extend(group_borders(stitched, groups));
        }
        let guides = &Guides { density: density.as_deref(), lines: &lines, groups: None, ..*guides };
        // What a draft lays out is for the run after it alone (see `drafted`).
        if config.draft {
            drafted::forget();
        }
        let made = self.remesh_stitched(stitched, guides, config, recorder);
        if !config.draft || made.is_err() {
            drafted::forget();
        }
        let (mesh, mut report) = made?;
        if let Some(mended) = &mended {
            (report.welded_vertices, report.edges_taken_apart) = (mended.welded, mended.taken_apart);
        }
        report.poles = poles_of(&mesh, input, guides.poles, 2.0 * report.edge_length);
        if let Some(groups) = &groups {
            // Each face is of the group of the triangle under its middle.
            // One whose corners, seen from a little inside it, are not all
            // of that group lies across a border between two.
            let surface = Bvh::build(stitched);
            let group_at = |p: Vec3| surface.closest_point(p).map_or(0, |hit| groups[hit.triangle as usize]);
            report.face_groups = groups_under(&mesh, &surface, groups);
            for (face, &group) in mesh.faces.iter().zip(&report.face_groups) {
                let middle = middle_of(&mesh, face);
                let inside = |&v: &u32| group_at(middle.lerp(mesh.positions[v as usize], 0.8));
                report.faces_across_groups += face.iter().any(|v| inside(v) != group) as usize;
            }
        }
        Ok((mesh, report))
    }

    /// Found as the chain finds them: on the surface stitched, piece by
    /// piece, each at the size of the quads of its share. The pieces are
    /// looked at side by side, each on a thread of its own.
    fn hard_edges(&self, finder: &mut HardEdgeFinder, guides: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        use rayon::prelude::*;

        config.validate()?;
        finder.input.validate()?;
        if let Some(density) = guides.density
            && density.len() != finder.input.positions.len()
        {
            return Err(Error::InvalidParams(format!(
                "{} weights painted for {} vertices",
                density.len(),
                finder.input.positions.len()
            )));
        }
        finder.forget_sizes_unless(guides.density);
        let HardEdgeFinder { input, stitched, .. } = finder;
        let stitched = stitched.get_or_insert_with(|| Stitched::new(input));
        let (surface, density) = mended_density(input, stitched.mended.as_ref(), guides.density);
        let mended = &stitched.mended;
        let was = |v: u32| mended.as_ref().map_or(v, |mended| mended.vertex_was[v as usize]);
        let guides = &Guides { density: density.as_deref(), groups: None, ..*guides };
        // As `fields` sizes the quads of a piece, then as preprocessing
        // finds its hard edges.
        let piece_edges = |prepared: &mut Prepared,
                           piece: &TriMesh,
                           config: &RemeshConfig,
                           guides: &Guides,
                           least: usize| {
            let size =
                WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles, stop: Stop::default() };
            let edge_length = prepared.edge_length(piece, config, &size, Some(guides))?;
            prepared.hard_edges(piece, &sharp_request(config, edge_length))
        };
        let pieces = &stitched.pieces;
        if pieces.len() <= 1 {
            let found = piece_edges(&mut stitched.whole, surface, config, guides, self.min_triangles)?;
            let back = |edges: Vec<[u32; 2]>| edges.into_iter().map(|edge| edge.map(was)).collect();
            return Ok(HardEdges { kept: back(found.kept), left_out: back(found.left_out) });
        }
        let asked = self.ask_pieces(surface, pieces, guides, config)?;
        let curves = curves_by_piece(pieces, guides.curves);
        let found: Vec<Option<HardEdges>> = pooled(|| {
            stitched
                .each
                .par_iter_mut()
                .zip(pieces.par_iter())
                .zip(asked.shares.par_iter())
                .zip(curves.par_iter())
                .map(|(((prepared, (piece, origin)), share), (curves, _))| {
                    let share = (*share)?;
                    let density: Option<Vec<f64>> =
                        guides.density.map(|density| origin.iter().map(|&v| density[v as usize]).collect());
                    let piece_guides = Guides { density: density.as_deref(), curves, ..*guides };
                    let piece_config = asked.config_of(config, share);
                    // A piece the chain could not size is not meshed either.
                    let least = self.least_for(piece, asked.area);
                    piece_edges(prepared, piece, &piece_config, &piece_guides, least).ok()
                })
                .collect()
        });
        let mut all = HardEdges::default();
        for (found, (_, origin)) in found.into_iter().zip(pieces) {
            let Some(found) = found else { continue };
            let back = |edge: [u32; 2]| edge.map(|v| was(origin[v as usize]));
            all.kept.extend(found.kept.into_iter().map(back));
            all.left_out.extend(found.left_out.into_iter().map(back));
        }
        Ok(all)
    }
}

/// The surface the quad-layout chain works on, `input` as `mended` (if it
/// was), and the density painted on `input` carried over to it.
fn mended_density<'a>(
    input: &'a TriMesh,
    mended: Option<&'a crate::mesh::Mended>,
    density: Option<&[f64]>,
) -> (&'a TriMesh, Option<Vec<f64>>) {
    match mended {
        Some(mended) => {
            (&mended.mesh, density.map(|density| mended.vertex_was.iter().map(|&v| density[v as usize]).collect()))
        }
        None => (input, density.map(<[f64]>::to_vec)),
    }
}
