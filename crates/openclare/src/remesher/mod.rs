//! Method-independent entry point.
//!
//! Every remeshing chain (`quad-layout`, `integer-grid`, the Instant Meshes
//! baseline, `triangles`) is a [`Remesher`]. Callers pick one by [`Method`]
//! and get it from [`create`]; nothing outside this module names a concrete
//! chain. A chain the core does not build, from a crate of its own, is
//! injected by the caller instead ([`RemeshConfig::chain`]), and names itself.

use crate::clock::Instant;
use std::fmt;
use std::str::FromStr;
use std::sync::Arc;

use crate::config::RemeshConfig;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::Report;
use crate::preprocess::{GuideCurve, HardEdges};
use crate::recorder::{Recorder, Silent};
use crate::spatial::Bvh;

mod ahead;
mod drafted;
mod hard_edges;
mod instant;
mod integer_grid;
mod piece;
mod pieces;
mod poles;
mod quad_layout;
mod relay;
mod settle;
mod sizes;
mod triangles;

pub use hard_edges::HardEdgeFinder;
pub use instant::InstantMeshes;
pub use integer_grid::IntegerGrid;
pub(crate) use poles::poles_of;
pub use quad_layout::QuadLayout;
pub use sizes::{Analysis, PROPOSED_COUNT, PROPOSED_RANGE, PROPOSED_STEP, PROPOSED_TRIES, PROPOSED_YIELD};
pub use triangles::Triangles;

/// What the user drew on the input to steer the result, as opposed to the
/// settings, which do not depend on the model.
#[derive(Clone, Copy, Default)]
pub struct Guides<'a> {
    /// A density painted on the vertices of the input, as one weight each:
    /// 0 for the least dense, 1 for the most. How far apart the two are is
    /// a setting, [`RemeshConfig::density_contrast`]. A vertex that was not
    /// painted is simply at 0.
    pub density: Option<&'a [f64]>,
    /// Curves drawn on the input for the quad mesh to have lines of edges
    /// along: an edge loop round an eye, a line down the middle of a back.
    pub curves: &'a [GuideCurve],
    /// Edges of the input for the quad mesh to have lines of edges along,
    /// each given by where its two ends are.
    pub lines: &'a [[Vec3; 2]],
    /// Those of [`Self::lines`] the quad mesh must keep: where a piece
    /// cannot be meshed with all its lines, these are tried alone before
    /// any is let go. The plane of symmetry, drawn into the model.
    pub held: &'a [[Vec3; 2]],
    /// A group for each triangle of the input: its material, say. The report
    /// says which group each face of the quad mesh lies in
    /// ([`Report::face_groups`]). With [`RemeshConfig::group_lines`], the
    /// quad mesh has a line of edges where two groups meet, so that no face
    /// straddles two of them.
    pub groups: Option<&'a [u32]>,
    /// Poles placed by the user: the quad mesh has an irregular vertex of
    /// that valence there, and places the others it needs freely.
    pub poles: &'a [ImposedPole],
    /// Edges of the input the host found to be hard, each given by where its
    /// two ends are. They are no lines to follow: where the quad mesh has a
    /// line of edges along one, for whatever reason, a mesh fitted to be
    /// subdivided ([`crate::fitting::Kind::LimitSurface`]) has a full crease,
    /// whatever its angle. Without that fitter they are not read.
    pub hard: &'a [[Vec3; 2]],
}

/// A pole the user placed: a point on the input and the valence the vertex
/// of the quad mesh there is to have, 3 or 5.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ImposedPole {
    pub position: Vec3,
    pub valence: u8,
}

impl ImposedPole {
    /// Its index in quarter turns, as the cross field counts it.
    fn index(&self) -> i8 {
        4 - self.valence as i8
    }
}

/// A complete triangle-to-quad remeshing chain.
pub trait Remesher: Send + Sync {
    /// The chain's name: that of its [`Method`] for a chain of the core, its
    /// own for one injected by the caller.
    fn name(&self) -> &str;

    fn remesh(&self, input: &TriMesh, config: &RemeshConfig) -> Result<(PolyMesh, Report)> {
        self.remesh_guided(input, &Guides::default(), config)
    }

    /// The same, steered by `guides`. A chain is free to ignore those it has
    /// no use for.
    fn remesh_guided(&self, input: &TriMesh, guides: &Guides, config: &RemeshConfig) -> Result<(PolyMesh, Report)> {
        self.remesh_recorded(input, guides, config, &mut Silent)
    }

    /// The same, showing `recorder` what each stage makes on the way. What
    /// comes out does not depend on who listens.
    fn remesh_recorded(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)>;

    /// The hard edges of `input` the chain would follow under `config`, and
    /// those sharper than [`RemeshConfig::edge_angle`] it would leave out,
    /// in vertices of `input`, found without remeshing: by the code the
    /// chain finds them with, at the size of the quads it would make (see
    /// [`preprocess::hard_edges`]). Where vertices of `input` were welded
    /// together, an edge names one of those at each end. `input` is that of
    /// `finder`, which keeps what depends on it alone from one call to the
    /// next.
    fn hard_edges(&self, finder: &mut HardEdgeFinder, guides: &Guides, config: &RemeshConfig) -> Result<HardEdges>;
}

/// The chains [`create`] knows how to build.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Method {
    /// Local orientation and position fields (Jakob et al. 2015). The
    /// reference floor the other chains are measured against.
    InstantMeshes,
    /// Cross field, singularity simplification, integer-grid parametrization
    /// and extraction of its grid lines. The integers come from greedy
    /// rounding for now, which makes this chain provisional.
    IntegerGrid,
    /// Cross field, singularity simplification, seamless map, T-mesh,
    /// quantization, and one grid of quads per rectangle of the T-mesh.
    QuadLayout,
    /// Triangles, not quads: the isotropic triangle mesh the other chains
    /// start from, given as the result (DT-179).
    Triangles,
}

impl Method {
    pub const ALL: &[Method] = &[Method::InstantMeshes, Method::IntegerGrid, Method::QuadLayout, Method::Triangles];

    pub fn name(self) -> &'static str {
        match self {
            Method::InstantMeshes => "instant-meshes",
            Method::IntegerGrid => "integer-grid",
            Method::QuadLayout => "quad-layout",
            Method::Triangles => "triangles",
        }
    }
}

impl fmt::Display for Method {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.name())
    }
}

impl FromStr for Method {
    type Err = Error;

    fn from_str(name: &str) -> Result<Self> {
        Method::ALL.iter().copied().find(|m| m.name() == name).ok_or_else(|| {
            let known: Vec<&str> = Method::ALL.iter().map(|m| m.name()).collect();
            Error::InvalidParams(format!("unknown method '{name}' (known: {})", known.join(", ")))
        })
    }
}

/// Builds the chain for `method` with its default tuning.
pub fn create(method: Method) -> Box<dyn Remesher> {
    match method {
        Method::InstantMeshes => Box::new(InstantMeshes::default()),
        Method::IntegerGrid => Box::new(IntegerGrid::default()),
        Method::QuadLayout => Box::new(QuadLayout::default()),
        Method::Triangles => Box::new(Triangles::default()),
    }
}

/// A chain injected by the caller ([`RemeshConfig::chain`]): one the core
/// does not build itself, from a crate of its own. Two are taken to be the
/// same when they have the same name.
#[derive(Clone)]
pub struct Chain(pub Arc<dyn Remesher>);

impl Chain {
    pub fn new(chain: impl Remesher + 'static) -> Self {
        Self(Arc::new(chain))
    }
}

impl fmt::Debug for Chain {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Chain({})", self.0.name())
    }
}

impl PartialEq for Chain {
    fn eq(&self, other: &Self) -> bool {
        self.0.name() == other.0.name()
    }
}

/// The chain `config` asks for: the one injected, if any, before that of
/// its method.
pub fn chosen(config: &RemeshConfig) -> Arc<dyn Remesher> {
    match &config.chain {
        Some(chain) => Arc::clone(&chain.0),
        None => Arc::from(create(config.method)),
    }
}

/// The middle of `face`, one of those of `mesh`.
pub(crate) fn middle_of(mesh: &PolyMesh, face: &[u32]) -> Vec3 {
    face.iter().map(|&v| mesh.positions[v as usize]).sum::<Vec3>() / face.len() as f64
}

/// For each face of `mesh`, the group of the triangle of the input under
/// its middle: `surface` is the input, `groups` that of each triangle.
pub fn groups_under(mesh: &PolyMesh, surface: &Bvh, groups: &[u32]) -> Vec<u32> {
    let group_at = |p: Vec3| surface.closest_point(p).map_or(0, |hit| groups[hit.triangle as usize]);
    mesh.faces.iter().map(|face| group_at(middle_of(mesh, face))).collect()
}

/// Times the stages of a chain.
/// The time of a piece outside the stages of the run kept (see
/// [`QuadLayout::remesh_piece`]): runs thrown away, and the work between the
/// stages.
pub const OTHER_TIME: &str = "other runs and work";

struct Stopwatch(Instant);

impl Stopwatch {
    fn start() -> Self {
        Self(Instant::now())
    }

    fn lap(&mut self, report: &mut Report, stage: &'static str) {
        report.timings.push((stage, self.0.elapsed()));
        self.0 = Instant::now();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mesh::primitives;
    use crate::pipeline::{self, Params, Target};

    #[test]
    fn every_method_round_trips_through_its_name() {
        for &method in Method::ALL {
            assert_eq!(method.name().parse::<Method>().unwrap(), method);
            assert_eq!(create(method).name(), method.name());
        }
        assert!("no-such-method".parse::<Method>().is_err());
    }

    /// A chain from outside the core, under a name of its own: here the
    /// triangles chain, renamed.
    struct Injected;

    impl Remesher for Injected {
        fn name(&self) -> &str {
            "injected"
        }

        fn remesh_recorded(
            &self,
            input: &TriMesh,
            guides: &Guides,
            config: &RemeshConfig,
            recorder: &mut dyn Recorder,
        ) -> Result<(PolyMesh, Report)> {
            Triangles::default().remesh_recorded(input, guides, config, recorder)
        }

        fn hard_edges(&self, finder: &mut HardEdgeFinder, guides: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
            Triangles::default().hard_edges(finder, guides, config)
        }
    }

    #[test]
    fn an_injected_chain_comes_before_the_method() {
        let source = primitives::torus(1.0, 0.4, 48, 24);
        let config = RemeshConfig {
            method: Method::InstantMeshes,
            target: Target::QuadCount(400),
            chain: Some(Chain::new(Injected)),
            ..RemeshConfig::default()
        };
        assert_eq!(chosen(&config).name(), "injected");
        let (mesh, _) = config.remesh(&source).unwrap();
        assert!(mesh.faces.iter().all(|face| face.len() == 3), "the method's quads, not the chain's triangles");
        let without = RemeshConfig { chain: None, ..config };
        assert_eq!(chosen(&without).name(), Method::InstantMeshes.name());
    }

    #[test]
    fn factory_built_chain_matches_the_direct_call() {
        let source = primitives::torus(1.0, 0.4, 48, 24);
        let config =
            RemeshConfig { method: Method::InstantMeshes, target: Target::QuadCount(400), ..RemeshConfig::default() };
        let (via_factory, _) = config.remesh(&source).unwrap();
        let params = Params { target: Target::QuadCount(400), ..Default::default() };
        let (direct, _) = pipeline::remesh(&source, &params).unwrap();
        assert_eq!(via_factory.faces, direct.faces);
        assert_eq!(via_factory.positions, direct.positions);
    }
}
