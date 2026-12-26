//! The chain by slices, as a [`Remesher`] the caller injects
//! ([`openclare::RemeshConfig::chain`]): vote, height, rings, cage.

use std::time::{Duration, Instant};

use openclare::config::RemeshConfig;
use openclare::error::{Error, Result};
use openclare::math::Vec3;
use openclare::mesh::{PolyMesh, TriMesh};
use openclare::pipeline::{Pole, Report, Target};
use openclare::preprocess::HardEdges;
use openclare::recorder::Recorder;
use openclare::remesher::{Guides, HardEdgeFinder, Remesher, groups_under};
use openclare::spatial::Bvh;

use crate::cage::{self, Cage, CageSettings};
use crate::contours::Edges;
use crate::field::{self, FieldSettings};
use crate::levels::{self, Levels};
use crate::vote::{VoteSettings, vote};

/// The name the chain goes by.
pub const NAME: &str = "slices";

/// The chain by slices: a quad cage for a Catmull-Clark subdivision, its
/// edge loops along the rings that planes cut across each part of the
/// shape. A prototype: it follows no hard edge, curve, pole or density
/// drawn, and leaves the symmetry and the n-gons to the other chains.
#[derive(Clone, Debug, Default)]
pub struct Slices {
    pub vote: VoteSettings,
    pub field: FieldSettings,
    pub cage: CageSettings,
}

/// Everything the chain makes on the way, for the prototype's command.
pub struct Built {
    pub cage: Cage,
    pub levels: Levels,
    pub height: Vec<f64>,
    pub spacing: f64,
    pub timings: Vec<(&'static str, Duration)>,
}

impl Slices {
    /// The cage of `input` with edges about `spacing` long.
    pub fn build(&self, input: &TriMesh, spacing: f64) -> Built {
        let mut timings = Vec::new();
        let mut clock = Instant::now();
        let mut lap = |stage: &'static str, timings: &mut Vec<(&'static str, Duration)>| {
            timings.push((stage, clock.elapsed()));
            clock = Instant::now();
        };
        let edges = Edges::build(input);
        let found = vote(input, &self.vote);
        lap("vote", &mut timings);
        let height = field::height(input, &edges, &found, &self.field).value;
        lap("height", &mut timings);
        let levels = levels::cut(input, &edges, &height, spacing);
        lap("rings", &mut timings);
        let cage = cage::build(input, &height, &levels, spacing, &self.cage);
        lap("cage", &mut timings);
        Built { cage, levels, height, spacing, timings }
    }
}

/// The length of the edges of the cage `config` asks of `input`.
pub fn spacing(input: &TriMesh, config: &RemeshConfig) -> Result<f64> {
    match config.target {
        Target::QuadCount(0) => Err(Error::InvalidParams("target count is zero".into())),
        Target::QuadCount(count) => Ok((input.surface_area() / count as f64).sqrt()),
        Target::EdgeLength(length) => Ok(length),
        Target::SizeRange { largest, smallest } => Ok((largest * smallest).sqrt()),
    }
}

impl Remesher for Slices {
    fn name(&self) -> &str {
        NAME
    }

    fn remesh_recorded(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        _recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        config.validate()?;
        input.validate()?;
        let spacing = spacing(input, config)?;
        let built = self.build(input, spacing);
        if built.cage.mesh.faces.is_empty() {
            return Err(Error::InvalidParams("the slices made no cage of this mesh".into()));
        }
        let mut report = Report {
            edge_length: spacing,
            creases: built.cage.creases.clone(),
            timings: built.timings,
            poles: poles(&built.cage.mesh, input),
            stats: built.cage.mesh.stats(),
            ..Report::default()
        };
        report.working_vertices = input.positions.len();
        if let Some(groups) = guides.groups {
            report.face_groups = groups_under(&built.cage.mesh, &Bvh::build(input), groups);
        }
        if has_lines(guides, config) {
            report.guides_let_go = 1;
            report.line_causes = vec![(NO_LINES, 1)];
            report.curves_let_go = (0..guides.curves.len() as u32).collect();
        }
        Ok((built.cage.mesh, report))
    }

    /// The chain follows no hard edge of the input.
    fn hard_edges(&self, _: &mut HardEdgeFinder, _: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        config.validate()?;
        Ok(HardEdges::default())
    }
}

/// Why the lines drawn are let go.
const NO_LINES: &str = "the chain by slices follows no line drawn";

/// Whether `guides` ask for lines of edges: curves, edges of the input, or
/// the borders of groups. The plane of symmetry, held, was not drawn.
fn has_lines(guides: &Guides, config: &RemeshConfig) -> bool {
    !guides.curves.is_empty()
        || guides.lines.iter().any(|line| !guides.held.contains(line))
        || config.group_lines && guides.groups.is_some_and(|groups| groups.windows(2).any(|pair| pair[0] != pair[1]))
}

/// The irregular vertices of a closed quad mesh, where they lie on the
/// input and their valence.
fn poles(mesh: &PolyMesh, input: &TriMesh) -> Vec<Pole> {
    let surface = Bvh::build(input);
    let mut valence = vec![0u32; mesh.positions.len()];
    for face in &mesh.faces {
        for &v in face {
            valence[v as usize] += 1;
        }
    }
    valence
        .iter()
        .enumerate()
        .filter(|&(_, &k)| k > 0 && k != 4)
        .filter_map(|(v, &k)| {
            let hit = surface.closest_point(mesh.positions[v])?;
            let [a, b, c] = input.corners(hit.triangle as usize);
            Some(Pole {
                triangle: hit.triangle,
                barycentric: barycentric(hit.point, a, b, c),
                position: hit.point,
                valence: k.min(255) as u8,
                imposed: None,
            })
        })
        .collect()
}

/// The barycentric coordinates of `p` in the triangle `a b c`.
fn barycentric(p: Vec3, a: Vec3, b: Vec3, c: Vec3) -> [f64; 3] {
    let (v0, v1, v2) = (b - a, c - a, p - a);
    let (d00, d01, d11, d20, d21) = (v0.dot(v0), v0.dot(v1), v1.dot(v1), v2.dot(v0), v2.dot(v1));
    let denominator = d00 * d11 - d01 * d01;
    if denominator.abs() <= f64::MIN_POSITIVE {
        return [1.0, 0.0, 0.0];
    }
    let v = (d11 * d20 - d01 * d21) / denominator;
    let w = (d00 * d21 - d01 * d20) / denominator;
    [1.0 - v - w, v, w]
}
