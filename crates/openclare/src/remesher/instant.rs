use crate::config::RemeshConfig;
use crate::error::Result;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::{self, Params, Report};
use crate::preprocess::{self, HardEdges};
use crate::recorder::Recorder;

use super::hard_edges::HardEdgeFinder;
use super::{Guides, Method, Remesher};

/// Tuning of the Instant Meshes chain (see [`pipeline::remesh`]). It reads
/// the target, the crease angle and the seed of the configuration; the
/// field settings do not apply to it.
#[derive(Clone, Debug)]
pub struct InstantMeshes {
    pub pure_quad: bool,
    pub orientation_iterations: usize,
    pub position_iterations: usize,
    pub relax_iterations: usize,
}

impl Default for InstantMeshes {
    fn default() -> Self {
        let params = Params::default();
        Self {
            pure_quad: params.pure_quad,
            orientation_iterations: params.orientation_iterations,
            position_iterations: params.position_iterations,
            relax_iterations: params.relax_iterations,
        }
    }
}

impl Remesher for InstantMeshes {
    fn name(&self) -> &str {
        Method::InstantMeshes.name()
    }

    fn remesh_recorded(
        &self,
        input: &TriMesh,
        _: &Guides,
        config: &RemeshConfig,
        _: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        config.validate()?;
        let params = Params {
            target: config.target,
            pure_quad: self.pure_quad,
            crease_angle: config.crease_angle,
            align_boundaries: true,
            orientation_iterations: self.orientation_iterations,
            position_iterations: self.position_iterations,
            relax_iterations: self.relax_iterations,
            seed: config.seed,
        };
        pipeline::remesh(input, &params)
    }

    /// Only the creases of [`RemeshConfig::crease_angle`]: this chain has
    /// no use for [`RemeshConfig::edge_angle`], nor for the size of the
    /// quads in finding them.
    fn hard_edges(&self, finder: &mut HardEdgeFinder, _: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        config.validate()?;
        let request = preprocess::Request { crease_angle: config.crease_angle, ..Default::default() };
        finder.whole.hard_edges(&finder.input, &request)
    }
}
