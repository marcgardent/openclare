use std::sync::Arc;

use crate::config::RemeshConfig;
use crate::error::Result;
use crate::mesh::TriMesh;
use crate::pipeline::Target;
use crate::preprocess::{self, HardEdges, WorkMesh};
use crate::recorder::Silent;

use super::sizes::{WorkSize, quad_size_with};
use super::{Guides, chosen};

/// One shape whose hard edges are found again and again under other
/// settings, as a host shows them while they are being set: what depends on
/// the shape alone (the surface stitched, its pieces, each cleaned with its
/// topology) is done once, the first time it is needed, and so is the size
/// of the quads for settings already met. The edges found are those
/// [`Remesher::hard_edges`] finds on the shape afresh: the same code, on the
/// same meshes.
pub struct HardEdgeFinder {
    pub(super) input: TriMesh,
    /// What is found on `input` as it is, for the chains that do not stitch
    /// it.
    pub(super) whole: Prepared,
    /// `input` stitched and cut into its pieces, for the chain that does.
    pub(super) stitched: Option<Stitched>,
    /// The density painted that the sizes kept were found with.
    density: Option<Vec<f64>>,
}

impl HardEdgeFinder {
    pub fn new(input: TriMesh) -> Self {
        Self { input, whole: Prepared::default(), stitched: None, density: None }
    }

    /// The hard edges under `config`, as [`Remesher::hard_edges`] finds
    /// them with the chain `config` asks for (see [`chosen`]).
    pub fn find(&mut self, guides: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        chosen(config).hard_edges(self, guides, config)
    }

    /// The sizes of quads found with a density painted other than `density`
    /// are forgotten.
    pub(super) fn forget_sizes_unless(&mut self, density: Option<&[f64]>) {
        if self.density.as_deref() == density {
            return;
        }
        self.density = density.map(<[f64]>::to_vec);
        self.whole.forget_sizes();
        if let Some(stitched) = &mut self.stitched {
            stitched.whole.forget_sizes();
            stitched.each.iter_mut().for_each(Prepared::forget_sizes);
        }
    }
}

/// The input of a [`HardEdgeFinder`] as the quad-layout chain takes it.
pub(super) struct Stitched {
    pub(super) mended: Option<crate::mesh::Mended>,
    pub(super) pieces: Vec<(TriMesh, Vec<u32>)>,
    /// What is found on the surface stitched, when it is in one piece; and
    /// on each piece, when in several.
    pub(super) whole: Prepared,
    pub(super) each: Vec<Prepared>,
}

impl Stitched {
    pub(super) fn new(input: &TriMesh) -> Self {
        let mended = input.stitched();
        let pieces = mended.as_ref().map_or(input, |mended| &mended.mesh).pieces();
        let each = pieces.iter().map(|_| Prepared::default()).collect();
        Self { mended, pieces, whole: Prepared::default(), each }
    }
}

/// How many sizes of quads a [`Prepared`] keeps, the last found.
const SIZES_KEPT: usize = 16;

/// What has been found on one surface of a [`HardEdgeFinder`]: the surface
/// cleaned, with its topology; the edge of its quads for each set of
/// settings met, by what that depends on; and the work mesh of the last
/// analysis, for sizes asked for (see [`quad_size_with`]).
#[derive(Default)]
pub(super) struct Prepared {
    surface: Option<preprocess::Surface>,
    sizes: Vec<(Vec<u64>, f64)>,
    looked_at: Option<(Vec<u64>, Arc<WorkMesh>)>,
}

impl Prepared {
    /// The edge of the quads [`quad_size`] gives `mesh` under `config`.
    pub(super) fn edge_length(
        &mut self,
        mesh: &TriMesh,
        config: &RemeshConfig,
        size: &WorkSize,
        guides: Option<&Guides>,
    ) -> Result<f64> {
        let key = size_key(config, size, guides.is_some_and(|guides| guides.density.is_some()));
        if let Some(&(_, edge_length)) = self.sizes.iter().find(|(known, _)| *known == key) {
            return Ok(edge_length);
        }
        let kept = &mut self.looked_at;
        let mut looked_at = |key: Vec<u64>, make: &dyn Fn() -> Result<WorkMesh>| {
            if let Some((known, made)) = kept.as_ref()
                && *known == key
            {
                return Ok(Arc::clone(made));
            }
            *kept = None;
            let made = Arc::new(make()?);
            *kept = Some((key, Arc::clone(&made)));
            Ok(made)
        };
        let edge_length = quad_size_with(mesh, config, size, guides, &mut Silent, &mut looked_at)?.edge_length;
        if self.sizes.len() == SIZES_KEPT {
            self.sizes.remove(0);
        }
        self.sizes.push((key, edge_length));
        Ok(edge_length)
    }

    /// The hard edges [`preprocess::hard_edges`] finds on `mesh` under
    /// `request`.
    pub(super) fn hard_edges(&mut self, mesh: &TriMesh, request: &preprocess::Request) -> Result<HardEdges> {
        if self.surface.is_none() {
            self.surface = Some(preprocess::Surface::new(mesh)?);
        }
        Ok(self.surface.as_ref().expect("made above").hard_edges(request))
    }

    fn forget_sizes(&mut self) {
        self.sizes.clear();
        self.looked_at = None;
    }
}

/// Everything [`quad_size`] reads of `config` and `size`, and whether a
/// density is painted, as numbers to compare.
fn size_key(config: &RemeshConfig, size: &WorkSize, painted: bool) -> Vec<u64> {
    let angle = |angle: Option<f64>| [angle.is_some() as u64, angle.map_or(0, f64::to_bits)];
    let target = match config.target {
        Target::QuadCount(count) => [0, count as u64, 0],
        Target::EdgeLength(length) => [1, length.to_bits(), 0],
        Target::SizeRange { largest, smallest } => [2, largest.to_bits(), smallest.to_bits()],
    };
    let mut key = target.to_vec();
    key.extend(angle(config.crease_angle));
    key.extend(angle(config.edge_angle));
    key.extend([
        config.adaptivity.to_bits(),
        config.quads_around.to_bits(),
        config.quads_a_turn.to_bits(),
        config.most_quads as u64,
        config.density_contrast.to_bits(),
        size.per_quad.to_bits(),
        size.least as u64,
        size.most as u64,
        painted as u64,
    ]);
    key
}
