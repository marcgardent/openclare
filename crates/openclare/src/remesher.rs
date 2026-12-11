//! Method-independent entry point.
//!
//! Every remeshing chain (the Instant Meshes baseline, the parametrization
//! chain for organic shapes, the patch chain for hard surfaces later) is a
//! [`Remesher`]. Callers pick one by [`Method`] and get it from [`create`];
//! nothing outside this module names a concrete chain.

use crate::clock::Instant;
use std::collections::{HashMap, HashSet};
use std::fmt;
use std::str::FromStr;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Mutex, mpsc};

use crate::config::RemeshConfig;
use crate::creases::{Crease, Creases};
use crate::crossfield;
use crate::error::{Error, Result};
use crate::extract::{extract_faces, grid::graph_from_parametrization};
use crate::fitting;
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::meshing;
use crate::parametrization;
use crate::pipeline::{self, Params, Pole, Report, Target};
use crate::preprocess::{self, GuideCurve, HardEdges, WorkMesh};
use crate::quantization;
use crate::recorder::{self, Recorder, Shape, Silent};
use crate::relax::{Features, Laplacian, Relaxer, Squaring};
use crate::singularity;
use crate::sizing;
use crate::spatial::Bvh;
use crate::thickness;
use crate::tmesh;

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
    /// A group for each triangle of the input: its material, say. Where two
    /// groups meet the quad mesh has a line of edges, so that no face
    /// straddles two of them, and the report says which group each face of
    /// the quad mesh lies in ([`Report::face_groups`]).
    pub groups: Option<&'a [u32]>,
    /// Poles placed by the user: the quad mesh has an irregular vertex of
    /// that valence there, and places the others it needs freely.
    pub poles: &'a [ImposedPole],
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

/// The vertex of `work` each pole is at: the nearest, if it is within
/// `reach` of it (else the pole is on another piece of the input), not on
/// a border, and not taken by an earlier one.
fn imposed_on(work: &WorkMesh, poles: &[ImposedPole], reach: f64) -> Vec<(u32, i8)> {
    let mut sides: HashMap<(u32, u32), usize> = HashMap::new();
    for tri in &work.mesh.triangles {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            *sides.entry((a.min(b), a.max(b))).or_default() += 1;
        }
    }
    let mut on_border = vec![false; work.mesh.positions.len()];
    for (&(a, b), _) in sides.iter().filter(|&(_, &count)| count == 1) {
        (on_border[a as usize], on_border[b as usize]) = (true, true);
    }
    let mut imposed: Vec<(u32, i8)> = Vec::new();
    for pole in poles {
        let positions = &work.mesh.positions;
        let nearest = (0..positions.len()).min_by(|&a, &b| {
            positions[a].distance_squared(pole.position).total_cmp(&positions[b].distance_squared(pole.position))
        });
        let Some(v) = nearest else { continue };
        if positions[v].distance(pole.position) > reach || on_border[v] || imposed.iter().any(|&(u, _)| u == v as u32) {
            continue;
        }
        imposed.push((v as u32, pole.index()));
    }
    imposed
}

/// The irregular vertices of `mesh` away from its borders, each found on
/// `input`, and matched to the pole placed by the user of its valence
/// within `reach` of it, the nearest.
fn poles_of(mesh: &PolyMesh, input: &TriMesh, placed: &[ImposedPole], reach: f64) -> Vec<Pole> {
    let mut valence = vec![0u8; mesh.positions.len()];
    let mut sides: HashMap<(u32, u32), usize> = HashMap::new();
    for face in &mesh.faces {
        for k in 0..face.len() {
            let (a, b) = (face[k], face[(k + 1) % face.len()]);
            *sides.entry((a.min(b), a.max(b))).or_default() += 1;
        }
    }
    let mut on_border = vec![false; mesh.positions.len()];
    for (&(a, b), &count) in &sides {
        valence[a as usize] += 1;
        valence[b as usize] += 1;
        if count == 1 {
            (on_border[a as usize], on_border[b as usize]) = (true, true);
        }
    }
    let surface = Bvh::build(input);
    (0..mesh.positions.len())
        .filter(|&v| valence[v] != 4 && valence[v] > 0 && !on_border[v])
        .filter_map(|v| {
            let position = mesh.positions[v];
            let hit = surface.closest_point(position)?;
            let imposed = placed
                .iter()
                .enumerate()
                .filter(|(_, pole)| pole.valence == valence[v] && pole.position.distance(position) <= reach)
                .min_by(|a, b| a.1.position.distance(position).total_cmp(&b.1.position.distance(position)))
                .map(|(k, _)| k as u32);
            Some(Pole {
                triangle: hit.triangle,
                barycentric: barycentric_of(input.corners(hit.triangle as usize), hit.point),
                position: hit.point,
                valence: valence[v],
                imposed,
            })
        })
        .collect()
}

/// A piece with less than this share of the area of the model is left out.
const NEGLIGIBLE_AREA: f64 = 1e-12;

/// The edges of `mesh` between two triangles of different `groups`, each by
/// where its two ends are.
fn group_borders(mesh: &TriMesh, groups: &[u32]) -> Vec<[Vec3; 2]> {
    let mut sides: HashMap<(u32, u32), (u32, u32)> = HashMap::new();
    for (tri, &group) in mesh.triangles.iter().zip(groups) {
        for k in 0..3 {
            let (a, b) = (tri[k], tri[(k + 1) % 3]);
            let seen = sides.entry((a.min(b), a.max(b))).or_insert((0, group));
            // Two faces of different groups: a border. A third face, or two
            // of the same group, and it is none.
            seen.0 += if seen.0 == 0 || (seen.0 == 1 && seen.1 != group) { 1 } else { 2 };
            if seen.0 == 1 {
                seen.1 = group;
            }
        }
    }
    let mut borders: Vec<(u32, u32)> =
        sides.into_iter().filter(|&(_, (count, _))| count == 2).map(|(edge, _)| edge).collect();
    borders.sort_unstable();
    borders.into_iter().map(|(a, b)| [mesh.positions[a as usize], mesh.positions[b as usize]]).collect()
}

/// A complete triangle-to-quad remeshing chain.
pub trait Remesher {
    fn method(&self) -> Method;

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
    fn method(&self) -> Method {
        Method::InstantMeshes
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

/// Tuning of the triangles chain (DT-179): the isotropic triangle mesh the
/// quad chains start from, given as the result, for simulation, 3D printing
/// and collision.
#[derive(Clone, Debug)]
pub struct Triangles {
    /// Fewest and most triangles made, whatever is asked.
    pub min_triangles: usize,
    pub max_triangles: usize,
    /// The most triangles a mesh made finer where the shape asks for
    /// smaller ones may have, as a share of those asked.
    pub refined_most: f64,
}

impl Default for Triangles {
    fn default() -> Self {
        Self { min_triangles: 100, max_triangles: 2_000_000, refined_most: 3.0 }
    }
}

/// The area of an equilateral triangle of edge 1: what turns a number of
/// triangles into the length of their edges, and back.
const EQUILATERAL: f64 = 0.433_012_701_892_219_3;
/// How many triangles a run of the triangles chain makes, how long their
/// edges are, and the largest and smallest where sizes are asked for.
struct TriangleSize {
    triangles: usize,
    edge_length: f64,
    bounds: Option<(f64, f64)>,
}

/// How far from the number asked the triangles of different sizes may come
/// out before the mesh is made again at a better scale.
const COUNT_SLACK: f64 = 0.05;

impl Triangles {
    /// How many triangles, and how long their edges, `config` asks of
    /// `input`, with the bounds of their sizes where sizes are asked for.
    /// For sizes the lengths are of the edges of the triangles, and the
    /// number is what that makes; for a number it is of triangles.
    fn size(
        &self,
        input: &TriMesh,
        config: &RemeshConfig,
        guides: Option<&Guides>,
        report: &mut Report,
        recorder: &mut dyn Recorder,
    ) -> Result<TriangleSize> {
        let area = input.surface_area();
        let (triangles, edge, bounds) = match config.target {
            Target::QuadCount(0) => return Err(Error::InvalidParams("target count is zero".into())),
            Target::QuadCount(count) => (count as f64, (area / (EQUILATERAL * count as f64)).sqrt(), None),
            _ => {
                let size = WorkSize { per_quad: 2.0, least: self.min_triangles, most: self.max_triangles };
                let QuadSize { quads, edge_length, bounds, analysis } =
                    quad_size(input, config, &size, guides, recorder)?;
                if let Some((largest, smallest, wanted, below)) = analysis {
                    (report.largest_edge, report.smallest_edge) = (largest, smallest);
                    (report.quads_wanted, report.below_smallest) = (wanted / EQUILATERAL, below);
                }
                (quads / EQUILATERAL, edge_length, bounds)
            }
        };
        let triangles = (triangles as usize).clamp(self.min_triangles, self.max_triangles);
        Ok(TriangleSize { triangles, edge_length: edge, bounds })
    }
}

impl Remesher for Triangles {
    fn method(&self) -> Method {
        Method::Triangles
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
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let TriangleSize { triangles, edge_length, bounds } =
            self.size(input, config, Some(guides), &mut report, recorder)?;
        report.edge_length = edge_length;

        recorder.begin("preprocessing")?;
        let mut lines = guides.lines.to_vec();
        if let Some(groups) = guides.groups {
            lines.extend(group_borders(input, groups));
        }
        let request = preprocess::Request {
            triangles,
            curves: guides.curves,
            lines: &lines,
            refinement: None,
            ..sharp_request(config, edge_length)
        };
        let preprocessor = preprocess::create(preprocess::Kind::Isotropic);
        let mut work = preprocessor.preprocess(input, &request)?;
        let painted = painted_of(input, guides, config.density_contrast);
        if config.adaptivity > 0.0 || painted.is_some() || config.quads_around > 0.0 || bounds.is_some() {
            // Smaller triangles where the shape asks for them, as many in
            // all as asked: the sizes are read on the mesh of one size,
            // a coarser one is made for the number to come out right once
            // it is made finer where they are smaller, and the sizes read
            // again on it for that.
            recorder.begin("sizing")?;
            let asked = sizing::Request {
                edge_length,
                bounds,
                adaptivity: config.adaptivity,
                painted,
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            let sizer = sizing::create(sizing::Kind::Curvature);
            let factors = sizer.size(&work, &asked)?;
            let area: f64 = work.areas.iter().sum();
            let more: f64 = factors.iter().zip(&work.areas).map(|(f, a)| a / f.powi(2)).sum::<f64>() / area;
            let coarser = ((triangles as f64 / more.max(1.0)) as usize).max(self.min_triangles);
            let coarse = preprocess::Request { triangles: coarser, ..request };
            let base = preprocessor.preprocess(input, &coarse)?;
            let lengths: Vec<f64> = sizer.size(&base, &asked)?.iter().map(|f| f * edge_length).collect();
            let most = (self.refined_most * triangles as f64) as usize;
            let finer = |base: &WorkMesh, coarse: preprocess::Request, lengths: &[f64]| -> Result<Option<WorkMesh>> {
                match preprocess::Refinement::new(base, lengths, coarse.triangles, most) {
                    Some(refinement) => Ok(Some(
                        preprocessor
                            .preprocess(input, &preprocess::Request { refinement: Some(&refinement), ..coarse })?,
                    )),
                    None => Ok(None),
                }
            };
            work = finer(&base, coarse, &lengths)?.unwrap_or(base);
            // Made finer only where the sizes are below those of the
            // coarser mesh, never coarser: the number may come out off. The
            // coarser mesh is made again, at the scale that puts it right.
            let made = work.mesh.triangles.len() as f64;
            if (made / triangles as f64 - 1.0).abs() > COUNT_SLACK {
                let again = ((coarser as f64 * triangles as f64 / made) as usize).max(self.min_triangles);
                let coarse = preprocess::Request { triangles: again, ..request };
                let base = preprocessor.preprocess(input, &coarse)?;
                let lengths: Vec<f64> = sizer.size(&base, &asked)?.iter().map(|f| f * edge_length).collect();
                work = finer(&base, coarse, &lengths)?.unwrap_or(base);
            }
            clock.lap(&mut report, "sizing");
        }
        report.working_vertices = work.mesh.positions.len();
        report.work_slivers = preprocess::slivers(&work.mesh);
        report.feature_edges = work.feature_edges.len();
        report.guide_gaps = work.guide_gaps;
        report.tip_edges_let_go = work.tip_edges_let_go;
        clock.lap(&mut report, "preprocess");
        recorder::show_work(recorder, &work);

        let mesh = PolyMesh {
            positions: work.mesh.positions.clone(),
            faces: work.mesh.triangles.iter().map(|t| t.to_vec()).collect(),
        };
        // The edges are those of the work mesh: what it says of them is
        // said of the result as it is.
        let mut faces_of: HashMap<[u32; 2], usize> = HashMap::new();
        for t in &work.mesh.triangles {
            for k in 0..3 {
                let (a, b) = (t[k], t[(k + 1) % 3]);
                *faces_of.entry([a.min(b), a.max(b)]).or_default() += 1;
            }
        }
        let key = |[a, b]: [u32; 2]| [a.min(b), a.max(b)];
        let set = |edges: &[[u32; 2]]| edges.iter().map(|&edge| key(edge)).collect::<HashSet<_>>();
        let (drawn, sharp, of_the_shape) =
            (set(&work.guide_edges), set(&work.sharp_guide_edges), set(&work.shape_guide_edges));
        let mut hard_edges = Vec::new();
        for &edge in &work.feature_edges {
            let edge = key(edge);
            let inner = faces_of.get(&edge) == Some(&2);
            if sharp.contains(&edge) {
                report.sharp_curve_edges.push(edge);
                hard_edges.push(edge);
            } else if of_the_shape.contains(&edge) || (inner && !drawn.contains(&edge)) {
                hard_edges.push(edge);
            } else if drawn.contains(&edge) {
                report.guide_edges.push(edge);
            }
        }
        report.curve_edges = work.guide_edge_curves.iter().map(|&(edge, curve)| (key(edge), curve)).collect();
        let surface = Bvh::build(input);
        report.creases = Creases::default().mark(&mesh, input, &surface, &hard_edges);
        report.hard_edges = hard_edges;
        if let Some(groups) = guides.groups {
            // Each triangle of the group of the input under its middle.
            report.face_groups = work
                .mesh
                .triangles
                .iter()
                .map(|t| {
                    let middle = t.iter().map(|&v| work.mesh.positions[v as usize]).sum::<Vec3>() / 3.0;
                    surface.closest_point(middle).map_or(0, |hit| groups[hit.triangle as usize])
                })
                .collect();
        }
        report.crossing_faces = crate::mesh::intersections::crossing_triangles(&work.mesh);
        clock.lap(&mut report, "intersections");
        report.stats = mesh.stats();
        recorder.record("result/triangles", Shape::Polygons(&mesh));
        Ok((mesh, report))
    }

    fn hard_edges(&self, finder: &mut HardEdgeFinder, _: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        config.validate()?;
        let HardEdgeFinder { input, whole, .. } = finder;
        input.validate()?;
        let edge_length = self.size(input, config, None, &mut Report::default(), &mut Silent)?.edge_length;
        whole.hard_edges(input, &sharp_request(config, edge_length))
    }
}

/// Tuning of the integer-grid chain: what the configuration does not cover.
#[derive(Clone, Debug)]
pub struct IntegerGrid {
    /// Triangles of the work mesh per quad asked for, and the bounds it is
    /// kept within: enough of them for the fields to be accurate, few enough
    /// for the solves to stay quick.
    pub triangles_per_quad: f64,
    pub min_triangles: usize,
    pub max_triangles: usize,
    /// Most stiffening rounds against inverted triangles in the map.
    pub stiffening_rounds: usize,
    /// Smoothing passes on the final mesh.
    pub relax_iterations: usize,
}

impl Default for IntegerGrid {
    fn default() -> Self {
        Self {
            triangles_per_quad: 10.0,
            min_triangles: 20_000,
            max_triangles: 120_000,
            stiffening_rounds: 40,
            relax_iterations: 2,
        }
    }
}

impl Remesher for IntegerGrid {
    fn method(&self) -> Method {
        Method::IntegerGrid
    }

    fn remesh_recorded(
        &self,
        input: &TriMesh,
        _: &Guides,
        config: &RemeshConfig,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let size = WorkSize { per_quad: self.triangles_per_quad, least: self.min_triangles, most: self.max_triangles };
        // Its extraction counts on quads of one size: no sizing.
        let Fields { work, field, edge_length, .. } =
            fields(input, config, &size, None, true, Corners::Free, 0.0, &mut report, &mut clock, recorder)?;

        recorder.begin("parametrization")?;
        let map_request =
            parametrization::Request { edge_length, stiffening_rounds: self.stiffening_rounds, draft: config.draft };
        let map =
            parametrization::create(parametrization::Kind::IntegerGrid).parametrize(&work, &field, &map_request)?;
        report.map_inversions = map.report.flipped;
        clock.lap(&mut report, "parametrization");

        recorder.begin("extraction")?;
        let mut graph = graph_from_parametrization(&work.mesh, &work.normals, &map.uv);
        graph.remove_spurious_vertices();
        graph.prune_dangling_edges();
        graph.sort_counter_clockwise();
        let extraction = extract_faces(&graph, 8);
        report.open_loops = extraction.open_loops;
        let mut mesh = extraction.mesh;
        mesh.dissolve_valence_two();
        mesh.drop_back_to_back();
        mesh.repair_to_quads();
        clock.lap(&mut report, "extraction");
        recorder.record("extraction/quads", Shape::Polygons(&mesh));

        let relaxer = Laplacian { iterations: self.relax_iterations };
        settle(&mut mesh, input, &work, edge_length, None, &relaxer, config.volume_fit, config.fitter, recorder)?
            .0
            .into_report(&mut report);
        clock.lap(&mut report, "relaxation");

        report.stats = mesh.stats();
        Ok((mesh, report))
    }

    fn hard_edges(&self, finder: &mut HardEdgeFinder, _: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        config.validate()?;
        let HardEdgeFinder { input, whole, .. } = finder;
        input.validate()?;
        let size = WorkSize { per_quad: self.triangles_per_quad, least: self.min_triangles, most: self.max_triangles };
        let edge_length = whole.edge_length(input, config, &size, None)?;
        whole.hard_edges(input, &sharp_request(config, edge_length))
    }
}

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
        }
    }
}

impl Remesher for QuadLayout {
    fn method(&self) -> Method {
        Method::QuadLayout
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
        if let Some(groups) = &groups {
            lines.extend(group_borders(stitched, groups));
        }
        let guides = &Guides { density: density.as_deref(), lines: &lines, groups: None, ..*guides };
        let (mesh, mut report) = self.remesh_stitched(stitched, guides, config, recorder)?;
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
            for face in &mesh.faces {
                let middle = face.iter().map(|&v| mesh.positions[v as usize]).sum::<Vec3>() / face.len() as f64;
                let group = group_at(middle);
                let inside = |&v: &u32| group_at(middle.lerp(mesh.positions[v as usize], 0.8));
                report.faces_across_groups += face.iter().any(|v| inside(v) != group) as usize;
                report.face_groups.push(group);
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
        let piece_edges =
            |prepared: &mut Prepared, piece: &TriMesh, config: &RemeshConfig, guides: &Guides, least: usize| {
                let size = WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles };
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
        let found: Vec<Option<HardEdges>> = stitched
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
            .collect();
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

/// One shape whose hard edges are found again and again under other
/// settings, as a host shows them while they are being set: what depends on
/// the shape alone (the surface stitched, its pieces, each cleaned with its
/// topology) is done once, the first time it is needed, and so is the size
/// of the quads for settings already met. The edges found are those
/// [`Remesher::hard_edges`] finds on the shape afresh: the same code, on the
/// same meshes.
pub struct HardEdgeFinder {
    input: TriMesh,
    /// What is found on `input` as it is, for the chains that do not stitch
    /// it.
    whole: Prepared,
    /// `input` stitched and cut into its pieces, for the chain that does.
    stitched: Option<Stitched>,
    /// The density painted that the sizes kept were found with.
    density: Option<Vec<f64>>,
}

impl HardEdgeFinder {
    pub fn new(input: TriMesh) -> Self {
        Self { input, whole: Prepared::default(), stitched: None, density: None }
    }

    /// The hard edges under `config`, as [`Remesher::hard_edges`] finds
    /// them with the chain `config` names.
    pub fn find(&mut self, guides: &Guides, config: &RemeshConfig) -> Result<HardEdges> {
        create(config.method).hard_edges(self, guides, config)
    }

    /// The sizes of quads found with a density painted other than `density`
    /// are forgotten.
    fn forget_sizes_unless(&mut self, density: Option<&[f64]>) {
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
struct Stitched {
    mended: Option<crate::mesh::Mended>,
    pieces: Vec<(TriMesh, Vec<u32>)>,
    /// What is found on the surface stitched, when it is in one piece; and
    /// on each piece, when in several.
    whole: Prepared,
    each: Vec<Prepared>,
}

impl Stitched {
    fn new(input: &TriMesh) -> Self {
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
struct Prepared {
    surface: Option<preprocess::Surface>,
    sizes: Vec<(Vec<u64>, f64)>,
    looked_at: Option<(Vec<u64>, WorkMesh)>,
}

impl Prepared {
    /// The edge of the quads [`quad_size`] gives `mesh` under `config`.
    fn edge_length(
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
        let edge_length = quad_size_with(mesh, config, size, guides, &mut Silent, &mut self.looked_at)?.edge_length;
        if self.sizes.len() == SIZES_KEPT {
            self.sizes.remove(0);
        }
        self.sizes.push((key, edge_length));
        Ok(edge_length)
    }

    /// The hard edges [`preprocess::hard_edges`] finds on `mesh` under
    /// `request`.
    fn hard_edges(&mut self, mesh: &TriMesh, request: &preprocess::Request) -> Result<HardEdges> {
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

/// What each piece of a surface in several is asked for, by
/// [`QuadLayout::ask_pieces`].
struct PiecesAsked {
    /// Sizes asked for rather than a number: each piece is given them as
    /// they are.
    sized: bool,
    /// The area of the whole surface, and the edge of the quads asked for
    /// over the whole of it.
    area: f64,
    edge_length: f64,
    /// The quads of each piece; `None` for a piece left out.
    shares: Vec<Option<usize>>,
    /// The pieces thin all along, given more quads for their thickness:
    /// each with the share it had before and the one it has.
    thin: Vec<(usize, usize, usize)>,
}

impl PiecesAsked {
    /// The configuration of a piece of `share` quads.
    fn config_of(&self, config: &RemeshConfig, share: usize) -> RemeshConfig {
        let target = if self.sized { config.target } else { Target::QuadCount(share) };
        RemeshConfig { target, ..config.clone() }
    }
}

impl QuadLayout {
    /// The quads each of the `pieces` of `input` is asked for: its share of
    /// the target, and more for a piece thin all along.
    fn ask_pieces(
        &self,
        input: &TriMesh,
        pieces: &[(TriMesh, Vec<u32>)],
        guides: &Guides,
        config: &RemeshConfig,
    ) -> Result<PiecesAsked> {
        let area = input.surface_area();
        // With sizes asked for, each piece is given them as they are and
        // makes the quads its shape calls for: the shares only tell which
        // pieces are too small to be meshed at all.
        let sized = matches!(config.target, Target::SizeRange { .. });
        let (quads, edge_length) = match config.target {
            Target::QuadCount(0) => return Err(Error::InvalidParams("target quad count is zero".into())),
            Target::QuadCount(count) => (count as f64, (area / count as f64).sqrt()),
            Target::EdgeLength(length) if length.is_finite() && length > 0.0 => (area / (length * length), length),
            Target::EdgeLength(length) => {
                return Err(Error::InvalidParams(format!("edge length {length} is not positive")));
            }
            Target::SizeRange { largest, smallest } => {
                check_sizes(largest, smallest)?;
                (area / (largest * smallest), (largest * smallest).sqrt())
            }
        };
        if let Some(density) = guides.density
            && density.len() != input.positions.len()
        {
            return Err(Error::InvalidParams(format!(
                "{} weights painted for {} vertices",
                density.len(),
                input.positions.len()
            )));
        }
        let mut shares = shares_of(pieces, guides, config, quads);
        // A piece thin all along is given the quads its thickness calls
        // for, out of the number asked for: the others have that many fewer,
        // and keep half of the number between them whatever is called for.
        let mut thin = Vec::new();
        if !sized {
            let needs: Vec<(usize, usize, usize)> = pieces
                .iter()
                .zip(&shares)
                .enumerate()
                .filter_map(|(index, ((piece, _), share))| {
                    let share = (*share)?;
                    quads_for_thickness(piece, share, edge_length, config).map(|needed| (index, share, needed))
                })
                .collect();
            let called_for: usize = needs.iter().map(|&(_, share, needed)| needed - share).sum();
            let others: usize =
                shares.iter().flatten().sum::<usize>() - needs.iter().map(|&(_, share, _)| share).sum::<usize>();
            let given = called_for.min(others).min((quads / 2.0) as usize);
            if given > 0 {
                let part = given as f64 / called_for as f64;
                let left = 1.0 - given as f64 / others as f64;
                for (index, share) in shares.iter_mut().enumerate() {
                    let Some(share) = share else { continue };
                    match needs.iter().find(|&&(thin, ..)| thin == index) {
                        Some(&(_, had, needed)) => {
                            *share = had + ((needed - had) as f64 * part).round() as usize;
                            thin.push((index, had, *share));
                        }
                        None => *share = ((*share as f64 * left).round() as usize).max(1),
                    }
                }
            }
        }
        Ok(PiecesAsked { sized, area, edge_length, shares, thin })
    }

    /// The fewest triangles the work mesh of `piece` is given, out of a
    /// surface of `area`: a work mesh in proportion, since a button does
    /// not need the triangles a body does.
    fn least_for(&self, piece: &TriMesh, area: f64) -> usize {
        ((self.min_triangles as f64 * piece.surface_area() / area) as usize).max(MIN_PIECE_TRIANGLES)
    }

    /// The chain on a surface whose torn borders are stitched.
    fn remesh_stitched(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let pieces = input.pieces();
        if pieces.len() <= 1 {
            let (mesh, mut report) = self.remesh_piece(input, guides, config, self.min_triangles, recorder)?;
            report.pieces = 1;
            report.pieces_fell_back = report.fell_back as usize;
            return Ok((mesh, report));
        }

        // Each piece is meshed on its own, with its share of the quads, so
        // that one piece the layout cannot handle does not drag the others
        // to the other chain with it.
        let asked = self.ask_pieces(input, &pieces, guides, config)?;
        let (sized, area, edge_length, shares) = (asked.sized, asked.area, asked.edge_length, &asked.shares);
        for &(index, had, share) in &asked.thin {
            let note = format!("thin all along: {share} quads for its thickness, not {had}");
            recorder::Piece::new(recorder, index, pieces.len()).record("notes/thin", Shape::Note(&note));
        }
        let thin_pieces = asked.thin.len();
        let quads_for_thin_pieces: usize = asked.thin.iter().map(|&(_, had, share)| share - had).sum();

        let curves = curves_by_piece(&pieces, guides.curves);
        let mut merged = PolyMesh::default();
        let mut report =
            Report { edge_length, pieces: pieces.len(), thin_pieces, quads_for_thin_pieces, ..Default::default() };
        // One piece through the chain, told to `recorder` under its name.
        let one = |index: usize, share: usize, recorder: &mut dyn Recorder| {
            let (piece, origin) = &pieces[index];
            let density: Option<Vec<f64>> =
                guides.density.map(|density| origin.iter().map(|&v| density[v as usize]).collect());
            let piece_guides = Guides { density: density.as_deref(), curves: &curves[index].0, ..*guides };
            let piece_config = asked.config_of(config, share);
            let mut least = self.least_for(piece, area);
            let mut recorder = recorder::Piece::new(recorder, index, pieces.len());
            // A locked curve let go is told by its index among those given.
            let given = |done: Result<(PolyMesh, Report)>| match done {
                Err(Error::CurveLetGo { curves: let_go, cause }) => {
                    let mut given: Vec<usize> = let_go.into_iter().map(|k| curves[index].1[k]).collect();
                    given.sort_unstable();
                    given.dedup();
                    Err(Error::CurveLetGo { curves: given, cause })
                }
                done => done,
            };
            let mut done = given(self.remesh_piece(piece, &piece_guides, &piece_config, least, &mut recorder));
            // That work mesh may be too coarse for a small piece full of
            // detail, the rim of a wheel: its sizes then change by several
            // times within a few triangles, the field follows them with
            // singularities that cannot be cancelled, and the layout has more
            // patches than the piece has quads to give. Many times its share
            // comes out. It is done again on finer work meshes, up to the one
            // a piece alone is given, and what comes nearest its share is kept.
            let mut made = match &done {
                Ok((mesh, _)) if !sized => mesh.faces.len(),
                _ => 0,
            };
            while !config.draft && made as f64 > OVERSHOOT * share.max(4) as f64 && least < self.min_triangles {
                least = (least * 4).min(self.min_triangles);
                let note = format!("{made} quads for {share}: done again on a work mesh of {least} triangles");
                recorder.record("notes/work mesh", Shape::Note(&note));
                let again = given(self.remesh_piece(piece, &piece_guides, &piece_config, least, &mut recorder));
                let Ok((mesh, _)) = &again else { break };
                let off = |quads: usize| quads.abs_diff(share);
                let nearest = done.as_ref().map_or(usize::MAX, |(mesh, _)| off(mesh.faces.len()));
                made = mesh.faces.len();
                if off(made) < nearest {
                    done = again;
                }
            }
            done
        };
        let asked: Vec<(usize, usize)> =
            shares.iter().enumerate().filter_map(|(index, share)| share.map(|share| (index, share))).collect();
        report.pieces_skipped = pieces.len() - asked.len();
        let meshed = each_piece(&asked, recorder, one)?;

        let mut first_error = None;
        for (&(index, _), done) in asked.iter().zip(meshed) {
            let mut recorder = recorder::Piece::new(recorder, index, pieces.len());
            // A locked curve that could not be held: nothing is made, the
            // other pieces no more than this one, and the user is told which.
            if let Err(error @ Error::CurveLetGo { .. }) = done {
                return Err(error);
            }
            // A piece no chain made anything of, and smaller than a quad of
            // the mesh asked for: a screw, a rivet. Its box stands for it,
            // where it would otherwise be missing.
            let failed = match &done {
                Ok((mesh, _)) if mesh.faces.is_empty() => Some("came out with no face".to_string()),
                Err(error) => Some(error.to_string()),
                Ok(_) => None,
            };
            if let Some(why) = &failed
                && let Some(stand_in) = box_of(&pieces[index].0, edge_length)
            {
                let offset = merged.positions.len() as u32;
                merged.positions.extend(stand_in.positions);
                merged
                    .faces
                    .extend(stand_in.faces.into_iter().map(|face| face.into_iter().map(|v| v + offset).collect()));
                report.pieces_boxed += 1;
                recorder.record("notes/boxed", Shape::Note(&format!("its box stands for it: {why}")));
                continue;
            }
            match done {
                // A piece that comes out with no face at all is as good as
                // not meshed.
                Ok((mesh, _)) if mesh.faces.is_empty() => {
                    report.pieces_failed += 1;
                    recorder.record("notes/not meshed", Shape::Note("came out with no face"));
                }
                Ok((mesh, mut done)) => {
                    let offset = merged.positions.len() as u32;
                    let listed = done.hard_edges.iter_mut().chain(done.guide_edges.iter_mut());
                    let listed = listed.chain(done.sharp_curve_edges.iter_mut());
                    let listed = listed.chain(done.curve_edges.iter_mut().map(|(edge, _)| edge));
                    for edge in listed.chain(done.creases.iter_mut().map(|(edge, _)| edge)) {
                        *edge = edge.map(|v| v + offset);
                    }
                    // The piece numbers its curves among its own.
                    for (_, curve) in &mut done.curve_edges {
                        *curve = curves[index].1[*curve as usize] as u32;
                    }
                    merged.positions.extend(mesh.positions);
                    merged
                        .faces
                        .extend(mesh.faces.into_iter().map(|face| face.into_iter().map(|v| v + offset).collect()));
                    report.absorb(done);
                }
                Err(error) => {
                    report.pieces_failed += 1;
                    recorder.record("notes/not meshed", Shape::Note(&error.to_string()));
                    first_error.get_or_insert(error);
                }
            }
        }
        if let (true, Some(error)) = (merged.faces.is_empty(), first_error) {
            return Err(error);
        }
        report.fell_back = report.pieces_fell_back == report.pieces;
        report.stats = merged.stats();
        Ok((merged, report))
    }
}

/// Fewest triangles the work mesh of one piece among several is given.
const MIN_PIECE_TRIANGLES: usize = 1500;

/// Rectangles from which a layout of more rectangles than quads asked for is
/// given up, for the other chain. Every rectangle left open holds a quad at
/// least, so most of them would have to close up; the quantization holds
/// arcs open again, round after round, for the singularities to stay apart,
/// and looks for the number at ever smaller scales, at a cost that grows
/// faster than the number of arcs: hours for a watermill whose railings ask
/// for small quads (5,500 rectangles for 3,000 quads; DT-155). A field with
/// that many singularities is noise at the size of the quads asked for.
/// A smaller layout is quantized all the same, in seconds, and the nearest
/// it comes to the number is kept: a sphere asked for four quads, or a
/// small piece then done again on a finer work mesh (`remesh_stitched`).
const UNDERFED_LAYOUT: usize = 1000;

/// A layout of `rectangles` the quantization is not to be asked `quads` of
/// (see [`UNDERFED_LAYOUT`]).
fn underfed(rectangles: usize, quads: f64) -> bool {
    rectangles > UNDERFED_LAYOUT && rectangles as f64 > quads
}

/// How many times its share of the quads a piece among several may come out
/// with before it is done again on a finer work mesh.
const OVERSHOOT: f64 = 1.5;

/// Fewest quads a piece is asked for: one for an open sheet; for a closed
/// shape, what it cannot do without, a cube for a ball and four rings of
/// four for anything with a hole through it.
fn least_quads(piece: &TriMesh) -> usize {
    let topology = crate::mesh::Topology::build(piece);
    if !topology.is_closed() {
        return 1;
    }
    let euler = piece.positions.len() as i64 - topology.edge_count() as i64 + piece.triangles.len() as i64;
    if euler >= 2 { 6 } else { 16 }
}

/// The bounding box of a piece as a mesh of six quads, facing out, if the
/// piece is smaller than `edge` from corner to corner: what stands for a
/// piece that small when nothing else could be made of it. A flat piece
/// gives the one quad it lies in, facing the way the piece does.
fn box_of(piece: &TriMesh, edge: f64) -> Option<PolyMesh> {
    let (low, high) =
        piece.positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(low, high), &p| (low.min(p), high.max(p)));
    let size = high - low;
    if piece.positions.is_empty() || size.length() >= edge || size.length() <= 0.0 {
        return None;
    }
    let corner = |k: usize| {
        Vec3::new(
            if k & 1 == 0 { low.x } else { high.x },
            if k & 2 == 0 { low.y } else { high.y },
            if k & 4 == 0 { low.z } else { high.z },
        )
    };
    // Each face with its normal pointing out: the corners are numbered by
    // which side they are on along x (1), y (2) and z (4).
    const FACES: [[u32; 4]; 6] = [[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]];
    let flat = (0..3).find(|&axis| size.to_array()[axis] <= 1e-9 * size.length());
    let faces: Vec<Vec<u32>> = match flat {
        None => FACES.iter().map(|face| face.to_vec()).collect(),
        Some(axis) => {
            // Its two faces across that axis are one and the same: the one
            // that faces as the piece does is kept.
            let facing: Vec3 = (0..piece.triangles.len()).map(|f| piece.area_vector(f)).fold(Vec3::ZERO, |a, b| a + b);
            let side = if facing.to_array()[axis] < 0.0 { 2 * axis } else { 2 * axis + 1 };
            vec![FACES[side].to_vec()]
        }
    };
    let mut made = PolyMesh::default();
    let mut number = [u32::MAX; 8];
    for face in faces {
        let face = face
            .into_iter()
            .map(|k| {
                // On a flat piece the two sides are at the same place.
                let k = flat.map_or(k, |axis| k & !(1 << axis)) as usize;
                if number[k] == u32::MAX {
                    number[k] = made.positions.len() as u32;
                    made.positions.push(corner(k));
                }
                number[k]
            })
            .collect();
        made.faces.push(face);
    }
    Some(made)
}

/// How many pieces are meshed at a time: as many as the machine has cores,
/// or what `OPENCLARE_THREADS` says.
pub(crate) fn threads() -> usize {
    let asked = std::env::var("OPENCLARE_THREADS").ok().and_then(|text| text.parse::<usize>().ok());
    asked.unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |count| count.get())).max(1)
}

/// What a piece meshed on another thread tells of its stages: passed on to
/// the thread that was asked for the mesh, which alone speaks to whoever
/// follows the run, and which says back when the run is to stop.
struct Relay<'a> {
    stages: mpsc::Sender<String>,
    stopped: &'a AtomicBool,
}

impl Recorder for Relay<'_> {
    fn is_listening(&self) -> bool {
        false
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}

    fn begin(&mut self, stage: &str) -> Result<()> {
        if self.stopped.load(Ordering::Relaxed) {
            return Err(Error::Cancelled);
        }
        // Nobody to tell any more: the run is ending.
        let _ = self.stages.send(stage.to_string());
        Ok(())
    }
}

/// What the chain makes of one piece.
type Meshed = Result<(PolyMesh, Report)>;

/// Runs `one` on each of the pieces `asked` for (its index and its share of
/// the quads) and gives what each made, in their order. The pieces do not
/// depend on one another: they are meshed several at a time, on as many
/// threads as [`threads`] says, and the result is the same as one after the
/// other. They are taken one after the other when the recorder keeps what
/// the stages show (shapes cannot be passed from a thread to another), and
/// when there is one thread or one piece.
///
/// The stages of every piece are told to `recorder` from this thread, as
/// they come. An error from it stops the run: the pieces under way end at
/// their next stage, and the error is what is given back.
fn each_piece<F>(asked: &[(usize, usize)], recorder: &mut dyn Recorder, one: F) -> Result<Vec<Meshed>>
where
    F: Fn(usize, usize, &mut dyn Recorder) -> Meshed + Sync,
{
    let threads = threads().min(asked.len());
    if threads <= 1 || recorder.is_listening() {
        let mut meshed = Vec::with_capacity(asked.len());
        for &(index, share) in asked {
            let done = one(index, share, recorder);
            if matches!(done, Err(Error::Cancelled)) {
                return Err(Error::Cancelled);
            }
            meshed.push(done);
        }
        return Ok(meshed);
    }

    let slots: Vec<Mutex<Option<Meshed>>> = asked.iter().map(|_| Mutex::new(None)).collect();
    let (next, stopped) = (AtomicUsize::new(0), AtomicBool::new(false));
    let (stages, told) = mpsc::channel();
    let mut refused = None;
    std::thread::scope(|scope| {
        for _ in 0..threads {
            let mut relay = Relay { stages: stages.clone(), stopped: &stopped };
            let (slots, next, one) = (&slots, &next, &one);
            scope.spawn(move || {
                loop {
                    // The largest pieces first: `asked` is in that order.
                    let turn = next.fetch_add(1, Ordering::Relaxed);
                    let Some(&(index, share)) = asked.get(turn) else { break };
                    let done = one(index, share, &mut relay);
                    *slots[turn].lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(done);
                }
            });
        }
        // Only the threads at work hold the channel now: it ends with them.
        drop(stages);
        for stage in told {
            if refused.is_none()
                && let Err(error) = recorder.begin(&stage)
            {
                stopped.store(true, Ordering::Relaxed);
                refused = Some(error);
            }
        }
    });
    if let Some(error) = refused {
        return Err(error);
    }
    Ok(slots
        .into_iter()
        .map(|slot| slot.into_inner().unwrap_or_else(|poisoned| poisoned.into_inner()).unwrap_or(Err(Error::Cancelled)))
        .collect())
}

/// Fewest quads that go round a piece thin all along, whatever the preset
/// says of thin parts: with fewer than four a wire has no section.
const LEAST_AROUND: f64 = 4.0;

/// How many times smaller than the size asked for the quads of a thin piece
/// may get. Thinner than that, a piece keeps quads longer than it is thick:
/// a guard on what a model of hairs would otherwise ask for.
const THIN_PIECE_RANGE: f64 = 16.0;

/// The quads a piece needs for an edge no longer than it is thick, when that
/// is more than the `share` it has: `None` for a piece thick enough for its
/// quads, which is every piece but a ring, a strap, a wire. `nominal` is the
/// edge of the quads asked for over the whole model.
fn quads_for_thickness(piece: &TriMesh, share: usize, nominal: f64, config: &RemeshConfig) -> Option<usize> {
    if share == 0 {
        return None;
    }
    let area = piece.surface_area();
    let around = config.quads_around.max(LEAST_AROUND);
    let edge = (area / share as f64).sqrt();
    let girth = thickness::typical_girth(piece, around * edge);
    let wanted = (girth / around).max(nominal / THIN_PIECE_RANGE);
    // Not thin, or thick beyond the reach (an infinite girth).
    if wanted.is_nan() || wanted >= edge {
        return None;
    }
    let needed = (area / (wanted * wanted)).ceil() as usize;
    (needed > share).then_some(needed)
}

/// How many quads each piece is asked for, out of `quads` in all: in
/// proportion to its area, weighted by the painted density if there is one,
/// and never less than a piece can be meshed with. `None` for a piece that
/// the configuration says to leave out as too small.
fn shares_of(pieces: &[(TriMesh, Vec<u32>)], guides: &Guides, config: &RemeshConfig, quads: f64) -> Vec<Option<usize>> {
    let contrast = config.density_contrast;
    let weights: Vec<f64> = pieces
        .iter()
        .map(|(piece, origin)| match guides.density {
            None => piece.surface_area(),
            // A weight of 1 calls for `contrast` times the quads of a
            // weight of 0, between pieces as within one.
            Some(density) => (0..piece.triangles.len())
                .map(|f| {
                    let painted: f64 = piece.triangles[f].iter().map(|&v| density[origin[v as usize] as usize]).sum();
                    piece.area_vector(f).length() * contrast.powf(painted / 3.0)
                })
                .sum(),
        })
        .collect();
    let total: f64 = weights.iter().sum();
    let fair: Vec<f64> = weights.iter().map(|weight| quads * weight / total.max(f64::MIN_POSITIVE)).collect();
    // A piece with next to no area is no surface to mesh: the sliver two
    // parts leave between them, say. It is left out whatever the setting.
    let area: f64 = pieces.iter().map(|(piece, _)| piece.surface_area()).sum();
    let kept: Vec<bool> = fair
        .iter()
        .zip(pieces)
        .map(|(&share, (piece, _))| share >= config.skip_pieces_under && piece.surface_area() > NEGLIGIBLE_AREA * area)
        .collect();
    // A piece left out has no floor and takes nothing.
    let floors: Vec<usize> =
        pieces.iter().zip(&kept).map(|((piece, _), &kept)| if kept { least_quads(piece) } else { 0 }).collect();
    let mut shares: Vec<usize> = fair
        .iter()
        .zip(&floors)
        .zip(&kept)
        .map(|((&share, &floor), &kept)| if kept { (share.round() as usize).max(floor) } else { 0 })
        .collect();
    // What the small pieces took beyond their due comes off the others, as
    // far as their own floors allow.
    let asked = quads.round() as usize;
    let mut excess = shares.iter().sum::<usize>().saturating_sub(asked);
    let spare: usize = shares.iter().zip(&floors).map(|(share, floor)| share - floor).sum();
    if excess > 0 && spare > 0 {
        let cut = (excess as f64 / spare as f64).min(1.0);
        for (share, &floor) in shares.iter_mut().zip(&floors) {
            let less = (((*share - floor) as f64) * cut).floor() as usize;
            let less = less.min(excess);
            *share -= less;
            excess -= less;
        }
    }
    shares.into_iter().zip(kept).map(|(share, kept)| kept.then_some(share)).collect()
}

/// The share of `curves` that lies on each of `pieces`: each point goes to
/// the piece whose surface is nearest it, and a piece is given the runs of
/// points in a row that went to it. A curve wholly on one piece is given to
/// it as drawn; one that crosses from piece to piece (a loop round a head
/// that passes over the eyes) is cut where it does. Without this, every
/// piece was given every curve, laid on it wherever it projected: a loop
/// round the head squashed onto each eye, which then let it go, at the
/// cost of every try that letting go takes (#389).
///
/// Each piece's curves come with the index of the curve each was cut from,
/// among those given.
fn curves_by_piece(pieces: &[(TriMesh, Vec<u32>)], curves: &[GuideCurve]) -> Vec<(Vec<GuideCurve>, Vec<usize>)> {
    let mut by_piece: Vec<(Vec<GuideCurve>, Vec<usize>)> = vec![(Vec::new(), Vec::new()); pieces.len()];
    if curves.is_empty() {
        return by_piece;
    }
    let surfaces: Vec<Bvh> = pieces.iter().map(|(piece, _)| Bvh::build(piece)).collect();
    let nearest = |p: Vec3| -> usize {
        let mut best = (f64::INFINITY, 0);
        for (index, surface) in surfaces.iter().enumerate() {
            if let Some(hit) = surface.closest_point_where(p, best.0.sqrt(), |_| true)
                && hit.distance_squared < best.0
            {
                best = (hit.distance_squared, index);
            }
        }
        best.1
    };
    for (index, curve) in curves.iter().enumerate() {
        let owner: Vec<usize> = curve.points.iter().map(|&p| nearest(p)).collect();
        let Some(&first) = owner.first() else { continue };
        if owner.iter().all(|&o| o == first) {
            by_piece[first].0.push(curve.clone());
            by_piece[first].1.push(index);
            continue;
        }
        // Runs of points in a row on one piece; on a closed curve, the run
        // the start falls in goes on from the end.
        let count = owner.len();
        let start = if curve.closed {
            (0..count).find(|&k| owner[k] != owner[(k + count - 1) % count]).unwrap_or(0)
        } else {
            0
        };
        let mut run: Vec<Vec3> = Vec::new();
        for step in 0..count {
            let k = (start + step) % count;
            run.push(curve.points[k]);
            let ends = step + 1 == count || owner[(k + 1) % count] != owner[k];
            if ends {
                if run.len() >= 2 {
                    let points = std::mem::take(&mut run);
                    by_piece[owner[k]].0.push(GuideCurve { points, closed: false, ..curve.clone() });
                    by_piece[owner[k]].1.push(index);
                }
                run.clear();
            }
        }
    }
    by_piece
}

/// Which runs of the chain are finished (quantized and meshed) once the map
/// is made: whether a map that lets go of lines is worth going on with.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Hold {
    /// Every run: what it lets go of is told with the mesh.
    Any,
    /// Runs whose map holds the locked curves drawn: a mesh without one of
    /// them is not wanted (#389).
    Locked,
    /// Runs whose map holds every line, curves drawn and hard edges alike:
    /// a run tried in case it does better than one already finished.
    All,
}

/// Which tries a run on one work mesh makes where its map folds or lets go
/// of a line. The first run of a piece makes them all: without its acute
/// corners held, with no singularity cancelled across its lines, with its
/// curves let go round acute corners. The runs after it, on other work
/// meshes or with hard edges let go, make the last alone, which is what
/// holds loops on another work mesh (`loops_let_go_together_leave_the_edges_of_a_cube_whole`).
/// On the demo head, where the map folds whatever is tried, the others cost
/// one layout of 20 to 40 s on each work mesh, for the same mesh.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Tries {
    All,
    LastOnly,
}

/// What is done where a curve drawn meets a hard edge at an acute angle.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Corners {
    /// The corner is given a quarter turn.
    Held,
    /// The field matches the two lines as it will.
    Free,
    /// The curve is let go round it.
    Released,
}

/// Whether acute corners were held in the field `outcome` was made from.
fn outcome_held_corners(outcome: &LayoutOutcome) -> bool {
    matches!(outcome, LayoutOutcome::Done(_, report, _) | LayoutOutcome::LetGo(report, _) if report.corners_held > 0)
}

/// Why lines are let go round the tips where two meet at an acute angle.
const TIPS_LET_GO: &str = "let go round tips where two lines meet at an acute angle";
/// Why hard edges of the shape are let go, with lines drawn on it.
const EDGE_LET_GO: &str = "a hard edge is let go of or broken";
/// Why the curves are let go when a piece is done again without its lines.
const LINES_DROPPED: &str = "the map folds over with them, and with the hard edges near them";
/// Why a curve is let go that the map kept on grid lines: they were given no
/// length, and the curve came out as a single vertex, or none.
const CURVE_LOST: &str = "a curve came out with no edge along it";
const UNDERFED: &str = "the layout has more rectangles than quads asked for";

/// The work meshes a piece is tried again on, when a line drawn on it is let
/// go: how many times the triangles of the first. Whether the map folds with
/// the lines hangs on how the triangles fall more than on the size of the
/// quads. Of 38 runs where it folded (564 loop files on a cube), the first leaves
/// 14, the second 9 and the third 2; a fourth, at 0.75, none less.
const OTHER_WORK_MESHES: [f64; 3] = [1.15, 0.87, 1.32];

/// How far round a locked curve, in quad edges, the hard edges found by
/// their angle give way to it once a run let go of it; then all of them
/// do (#389). On a box, a loop that cuts across an edge takes a stretch of
/// it; on a low-poly head, whose facets are as many hard edges, the loop is
/// held at last without them.
const LOCKED_CLEARANCE: f64 = 2.0;

/// How bad what a run on a piece with lines drawn lets go of is, the lines
/// round acute tips aside, the worst first: no mesh, the other chain, a hard
/// edge of the shape, a line drawn, nothing but a quad turned over; then how
/// few edges run along the curves.
fn badness(run: &Result<(PolyMesh, Report)>) -> (u8, std::cmp::Reverse<usize>) {
    let Ok((_, report)) = run else { return (5, std::cmp::Reverse(0)) };
    let worst = if report.fell_back {
        4
    } else if report.line_causes.iter().any(|(cause, _)| *cause == EDGE_LET_GO) {
        3
    } else if report.guides_let_go > 0 {
        2
    } else {
        u8::from(report.turned_over > 0)
    };
    (worst, std::cmp::Reverse(report.curve_edges.len()))
}

enum LayoutOutcome {
    /// The mesh, its report, and how many edges of the hard edges of the
    /// shape followed where they can be (see [`RemeshConfig::edge_angle`])
    /// the map let go of.
    Done(PolyMesh, Report, usize),
    FallBack {
        cause: &'static str,
        underfed: bool,
    },
    /// The map lets go of a line, on a run asked to hold them all: not
    /// quantized nor meshed, since only a run that holds them is wanted.
    /// The report so far, and the edges of the shape let go.
    LetGo(Report, usize),
}

impl QuadLayout {
    /// The chain on one connected piece. `least` is the fewest triangles its
    /// work mesh is given. Lines let go round acute tips before anything is
    /// laid out are let go as much as those the map lets go of, and told so.
    fn remesh_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let began = Instant::now();
        let (mesh, mut report) = self.remesh_piece_on_some(input, guides, config, least, recorder)?;
        // The stages are those of the run kept: the time of the runs thrown
        // away (done again without the lines, or on another work mesh) and
        // of the work between the stages is told apart, so that the stages
        // add up to the time the piece took.
        let staged: std::time::Duration = report.timings.iter().map(|(_, time)| *time).sum();
        report.timings.push((OTHER_TIME, began.elapsed().saturating_sub(staged)));
        if report.tip_edges_let_go > 0 {
            let note = format!("{} edges of lines let go round acute tips", report.tip_edges_let_go);
            recorder.record("notes/lines", Shape::Note(&note));
            report.guides_let_go = report.guides_let_go.max(1);
            if !report.line_causes.iter().any(|(cause, _)| *cause == TIPS_LET_GO) {
                report.line_causes.push((TIPS_LET_GO, 1));
            }
        }
        Ok((mesh, report))
    }

    /// [`Self::remesh_piece_once`], done again while it lets go of a line
    /// that must be kept: a locked curve drawn, or a line asked for.
    ///
    /// Where a locked curve is let go, the hard edges found by their angle
    /// give way to it first: they are kept where the quads can follow them,
    /// a curve drawn is kept whatever it takes (#389). Then other work
    /// meshes are tried, on which a run is only finished if the map holds
    /// its lines: the first run that lets go of nothing is kept, or the
    /// least bad of them all. A locked curve still let go after all that is
    /// an error that names it ([`Error::CurveLetGo`]), not a mesh without it.
    /// Curves free to be let go are tried once, on the first work mesh.
    fn remesh_piece_on_some(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        // A curve lost is counted as let go once a run is over: within it, it
        // would have the curves let go round their corners, or all of them,
        // for one that is lost.
        let count_lost = |run: &mut Result<(PolyMesh, Report)>| {
            if let Ok((_, report)) = run
                && report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST)
            {
                report.guides_let_go = report.guides_let_go.max(1);
            }
        };
        let locked: Vec<usize> = (0..guides.curves.len()).filter(|&k| !guides.curves[k].free).collect();
        // With a locked curve, a run that lets it go is not worth finishing.
        // A draft, which does not try again, is finished whatever it lets
        // go of: a locked curve let go is told by its report, not by an
        // error that the tries of a run might have spared.
        let first = if locked.is_empty() || config.draft { Hold::Any } else { Hold::Locked };
        let mut kept = self.remesh_piece_once(input, guides, config, least, first, Tries::All, recorder);
        count_lost(&mut kept);
        if (locked.is_empty() && guides.lines.is_empty()) || config.draft {
            return kept;
        }
        let retried = if locked.is_empty() { Hold::All } else { Hold::Locked };
        // The locked curves a run let go of.
        let locked_let_go = |run: &Result<(PolyMesh, Report)>| -> Vec<usize> {
            match run {
                Ok((_, report)) => {
                    let all = report.fell_back
                        || report.line_causes.iter().any(|(cause, _)| *cause == CURVE_LOST || *cause == LINES_DROPPED);
                    let let_go: HashSet<usize> = report.curves_let_go.iter().map(|&k| k as usize).collect();
                    locked.iter().copied().filter(|k| all || let_go.contains(k)).collect()
                }
                Err(Error::Numerical(_)) => locked.clone(),
                Err(_) => Vec::new(),
            }
        };
        // Which of two runs is better: the one that holds its locked curves,
        // then the least bad.
        let better = |run: &Result<(PolyMesh, Report)>, than: &Result<(PolyMesh, Report)>| {
            (locked_let_go(run).len(), badness(run)) < (locked_let_go(than).len(), badness(than))
        };
        // Then the run is done again on other work meshes; with a locked
        // curve let go, the hard edges found by their angle give way to it,
        // near it first, then all of them, and the work meshes are tried
        // again with each. Those runs are made once each, without the tries
        // of [`Self::remesh_piece_once`] that the first run made: on a
        // low-poly head, where each costs seconds, they were most of the
        // time (#389).
        let mut phases = vec![(0.0, config.clone())];
        if !locked.is_empty() && config.edge_angle.is_some() {
            phases.push((LOCKED_CLEARANCE, config.clone()));
            phases.push((0.0, RemeshConfig { edge_angle: None, ..config.clone() }));
        }
        for (phase, (clearance, phase_config)) in phases.iter().enumerate() {
            let base = Self { locked_clearance: *clearance, ..self.clone() };
            if phase > 0 {
                if locked_let_go(&kept).is_empty() {
                    break;
                }
                let note = if phase_config.edge_angle.is_some() {
                    format!(
                        "done again with the hard edges found by their angle let go within {clearance} quads of a locked curve"
                    )
                } else {
                    "done again without the hard edges found by their angle: they give way to a locked curve"
                        .to_string()
                };
                recorder.record("notes/lines", Shape::Note(&note));
                let mut other =
                    base.remesh_piece_once(input, guides, phase_config, least, retried, Tries::LastOnly, recorder);
                count_lost(&mut other);
                match &other {
                    Err(Error::Numerical(_)) | Ok(_) => {}
                    Err(_) => return other,
                }
                if better(&other, &kept) {
                    kept = other;
                }
            }
            for times in OTHER_WORK_MESHES {
                let again = match &kept {
                    Err(Error::Numerical(_)) => true,
                    Err(_) => false,
                    // More triangles do not make for more quads.
                    Ok((_, report)) => {
                        badness(&kept).0 > 0 && !report.fallback_causes.iter().any(|(cause, _)| *cause == UNDERFED)
                    }
                };
                if !again {
                    break;
                }
                let note = format!(
                    "done again on another work mesh, of {times} times the triangles: lines were let go, or quads turned over"
                );
                recorder.record("notes/lines", Shape::Note(&note));
                let scaled = |triangles: usize| (triangles as f64 * times) as usize;
                let chain = Self {
                    triangles_per_quad: self.triangles_per_quad * times,
                    max_triangles: scaled(self.max_triangles),
                    ..base.clone()
                };
                // Only finished if its map holds the lines that must be kept:
                // the locked curves, or once they are held, every line.
                let hold = if locked_let_go(&kept).is_empty() { Hold::All } else { retried };
                let mut other = chain.remesh_piece_once(
                    input,
                    guides,
                    phase_config,
                    scaled(least),
                    hold,
                    Tries::LastOnly,
                    recorder,
                );
                count_lost(&mut other);
                match &other {
                    Err(Error::Numerical(_)) | Ok(_) => {}
                    Err(_) => return other,
                }
                if better(&other, &kept) {
                    kept = other;
                }
            }
        }
        let let_go = locked_let_go(&kept);
        if !let_go.is_empty() {
            let cause = match &kept {
                Ok((_, report)) => report.line_causes.first().map_or("the map folds over with it", |(cause, _)| cause),
                Err(_) => "no mesh could be made with it",
            };
            return Err(Error::CurveLetGo { curves: let_go, cause: cause.to_string() });
        }
        kept
    }

    /// [`Self::remesh_piece`], before what was let go round the tips is told,
    /// on one work mesh. `hold` says which of its runs are finished (see
    /// [`Hold`]); unless it is [`Hold::Any`], a piece whose map lets go of
    /// what must be held is not done again without its lines, and comes out
    /// as an error, cheaply. `tries` says whether a map that folds or lets
    /// go is laid out again (see [`Tries`]).
    fn remesh_piece_once(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        hold: Hold,
        tries: Tries,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let drawn = !guides.curves.is_empty() || !guides.lines.is_empty();
        // The tries below: all of them on the first run, the last alone on
        // the runs after it (see [`Tries`]).
        let tries_all = drawn && tries == Tries::All && !config.draft;
        let tries_last = drawn && !config.draft;
        // The acute corners between a curve drawn and a hard edge are given
        // a quarter turn, to hold both (see
        // [`singularity::lock_acute_corners`]). Where the map cannot be made
        // so, or folds, the chain is run again without: the field then
        // matches the two lines as it will, and the one of the two that
        // lets go of less is kept.
        let mut outcome = match self.layout_piece(input, guides, config, least, true, Corners::Held, hold, recorder) {
            Ok(outcome) => outcome,
            Err(Error::Numerical(cause)) if drawn && !config.draft => {
                recorder
                    .record("notes/lines", Shape::Note(&format!("done again without its acute corners held: {cause}")));
                // Where that cannot be made either, it is the lines at the
                // tips that cannot all be followed, whatever the field does
                // between them: they are let go there.
                match self.layout_piece(input, guides, config, least, true, Corners::Free, hold, recorder) {
                    Err(Error::Numerical(cause)) => {
                        recorder.record(
                            "notes/lines",
                            Shape::Note(&format!("done again with its curves let go round acute corners: {cause}")),
                        );
                        self.layout_piece(input, guides, config, least, true, Corners::Released, hold, recorder)?
                    }
                    again => again?,
                }
            }
            Err(error) => return Err(error),
        };
        // Whether a map lets go of any line, curves drawn and hard edges
        // alike. The runs below are tried for a map that does not, and only
        // finished if it does not: those that let go are cut short.
        let strict = Hold::All;
        let misses = |outcome: &LayoutOutcome| match outcome {
            LayoutOutcome::Done(_, report, shape) => report.guides_let_go > 0 || *shape > 0,
            LayoutOutcome::LetGo(..) => true,
            LayoutOutcome::FallBack { underfed, .. } => !underfed,
        };
        if tries_all && misses(&outcome) && outcome_held_corners(&outcome) {
            recorder.record("notes/lines", Shape::Note("done again without its acute corners held: the map let go"));
            // Without, the map may not be made either: the first is kept.
            if let Ok(again) = self.layout_piece(input, guides, config, least, true, Corners::Free, strict, recorder)
                && !misses(&again)
            {
                outcome = again;
            }
        }
        // Cancelling singularities across a line drawn changes how the field
        // turns inside it, and the map may then fold with the line: a loop
        // drawn on the flat face of a box, between singularities half a
        // quad on either side of it (#195). Before any line is let go, the
        // chain is run again with no cancellation across the lines.
        if tries_all && misses(&outcome) && config.singularity_reach > 0.0 {
            recorder.record("notes/lines", Shape::Note("done again with no singularities cancelled across its lines"));
            let again = match self.layout_piece(input, guides, config, least, false, Corners::Held, strict, recorder) {
                Err(Error::Numerical(_)) => None,
                again => Some(again?),
            };
            if let Some(again) = again
                && !misses(&again)
            {
                outcome = again;
            }
        }
        // Last, the curves are let go round those corners, and that is
        // told: better than letting go of all of them.
        let acute = match &outcome {
            LayoutOutcome::Done(_, report, shape) | LayoutOutcome::LetGo(report, shape) => {
                report.acute_corners > 0 || *shape > 0
            }
            LayoutOutcome::FallBack { .. } => true,
        };
        if tries_last && acute && misses(&outcome) {
            recorder.record("notes/lines", Shape::Note("done again with its curves let go round acute corners"));
            // With singularities cancelled across the lines, then without;
            // as above, only a map that lets go of nothing more is taken.
            for across_lines in [true, false] {
                if !across_lines && config.singularity_reach <= 0.0 {
                    break;
                }
                if let Ok(again) =
                    self.layout_piece(input, guides, config, least, across_lines, Corners::Released, strict, recorder)
                    && matches!(again, LayoutOutcome::Done(..))
                    && !misses(&again)
                {
                    // What was let go round the tips is told with the rest
                    // (see [`Self::remesh_piece`]).
                    outcome = again;
                    break;
                }
            }
        }
        // A piece that must hold its lines is not done again without them;
        // without retries, no piece is.
        let finishing = hold == Hold::Any;
        let again = finishing && !config.draft;
        let every_curve = (0..guides.curves.len() as u32).collect::<Vec<u32>>();
        match outcome {
            LayoutOutcome::Done(mesh, report, 0) => Ok((mesh, report)),
            LayoutOutcome::LetGo(..) => Err(Error::Numerical("the map lets go of a line that must be held".into())),
            LayoutOutcome::FallBack { cause, .. } if !finishing => Err(Error::Numerical(cause.into())),
            LayoutOutcome::Done(mesh, mut report, _) => {
                // The map let go of hard edges of the shape with the lines
                // drawn: the field was made for those lines, and without
                // them it may not fold the map with the hard edges. A box
                // with its edges and no line drawn on it is better than a
                // box rounded where the line was let go (#195).
                let held: Vec<[Vec3; 2]> =
                    guides.lines.iter().copied().filter(|line| guides.held.contains(line)).collect();
                if again && (!guides.curves.is_empty() || held.len() < guides.lines.len()) {
                    let free = Guides { curves: &[], lines: &held, ..*guides };
                    recorder.record(
                        "notes/lines",
                        Shape::Note("done again without its lines: letting go of them took hard edges with them"),
                    );
                    if let LayoutOutcome::Done(mesh, mut report, 0) =
                        self.try_layout_piece(input, &free, config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(LINES_DROPPED, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                if drawn {
                    report.guides_let_go = 1;
                    report.line_causes.push((EDGE_LET_GO, 1));
                }
                Ok((mesh, report))
            }
            LayoutOutcome::FallBack { cause, underfed } => {
                // Lines that must be kept are tried alone first, without the
                // others, the curves and the hard edges.
                let held: Vec<[Vec3; 2]> =
                    guides.lines.iter().copied().filter(|line| guides.held.contains(line)).collect();
                let more = held.len() < guides.lines.len() || !guides.curves.is_empty() || config.edge_angle.is_some();
                if !config.draft && !underfed && !held.is_empty() && more {
                    let kept = Guides { curves: &[], lines: &held, ..*guides };
                    let kept_config = RemeshConfig { edge_angle: None, ..config.clone() };
                    recorder
                        .record("notes/lines", Shape::Note(&format!("done again with its held lines only: {cause}")));
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &kept, &kept_config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                // With guide curves, the first thing to try is to do without
                // them: the layout without the lines drawn is still better
                // than the other chain. The hard edges of the shape are kept
                // the first time: a curve that cannot be held should not cost
                // a box its edges (#195).
                let drawn = !guides.curves.is_empty() || !guides.lines.is_empty();
                if !config.draft && !underfed && drawn && config.edge_angle.is_some() {
                    let free = Guides { curves: &[], lines: &held, ..*guides };
                    recorder.record(
                        "notes/lines",
                        Shape::Note(&format!("done again without its lines, with its hard edges: {cause}")),
                    );
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &free, config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        return Ok((mesh, report));
                    }
                }
                if !config.draft && !underfed && (drawn || config.edge_angle.is_some()) {
                    let free = Guides { curves: &[], lines: &[], ..*guides };
                    let free_config = RemeshConfig { edge_angle: None, ..config.clone() };
                    recorder.record("notes/lines", Shape::Note(&format!("done again without its lines: {cause}")));
                    if let LayoutOutcome::Done(mesh, mut report, _) =
                        self.try_layout_piece(input, &free, &free_config, least, true, recorder)?
                    {
                        report.guides_let_go = 1;
                        report.line_causes = vec![(cause, 1)];
                        report.curves_let_go = every_curve;
                        if drawn && config.edge_angle.is_some() {
                            report.line_causes.push((EDGE_LET_GO, 1));
                        }
                        return Ok((mesh, report));
                    }
                }
                fall_back(input, config, least, cause, recorder)
            }
        }
    }

    /// Runs the layout and quantization chain on one connected piece, or
    /// tells why the provisional chain must take over.
    fn try_layout_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        across_lines: bool,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        self.layout_piece(input, guides, config, least, across_lines, Corners::Held, Hold::Any, recorder)
    }

    /// [`Self::try_layout_piece`], with the acute corners of the curves
    /// drawn held or not.
    #[allow(clippy::too_many_arguments)]
    fn layout_piece(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        least: usize,
        across_lines: bool,
        corners: Corners,
        hold: Hold,
        recorder: &mut dyn Recorder,
    ) -> Result<LayoutOutcome> {
        let mut clock = Stopwatch::start();
        let mut report = Report::default();
        let size = WorkSize { per_quad: self.triangles_per_quad, least, most: self.max_triangles };
        let Fields { work, field, edge_length, quads } = fields(
            input,
            config,
            &size,
            Some(guides),
            across_lines,
            corners,
            self.locked_clearance,
            &mut report,
            &mut clock,
            recorder,
        )?;

        recorder.begin("layout")?;
        let layout = tmesh::create(tmesh::Kind::Motorcycle).build(&work, &field, &tmesh::Request { edge_length })?;
        report.map_inversions = layout.tmesh.report.map_inversions;
        report.guides_let_go = layout.map.report.guides_off_grid as usize;
        let shape_let_go = if work.shape_guide_edges.is_empty() {
            0
        } else {
            let shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
            layout.map.report.loose_guides.iter().filter(|edge| shape.contains(*edge)).count()
        };
        let loose: HashSet<[u32; 2]> = layout.map.report.loose_guides.iter().copied().collect();
        let mut curves_let_go: Vec<u32> =
            work.guide_edge_curves.iter().filter(|(edge, _)| loose.contains(edge)).map(|&(_, curve)| curve).collect();
        curves_let_go.sort_unstable();
        curves_let_go.dedup();
        report.curves_let_go = curves_let_go;
        if layout.map.report.guides_off_grid {
            let whole = layout.map.report.loose_guides.len() == work.guide_edges.len();
            report.line_causes = vec![(
                if whole { "the map folds over with them, whole" } else { "the map folds over near part of them" },
                1,
            )];
        }
        clock.lap(&mut report, "layout");
        recorder::show_map(recorder, &work, &layout.map);
        recorder::show_layout(recorder, &work, &layout.tmesh);
        // A run that lets go of what must be held is not quantized: that is
        // where the time goes, and its mesh would not be kept.
        let lets_go = match hold {
            Hold::Any => false,
            Hold::Locked => {
                report.curves_let_go.iter().any(|&k| guides.curves.get(k as usize).is_some_and(|c| !c.free))
            }
            Hold::All => layout.map.report.guides_off_grid || shape_let_go > 0,
        };
        if lets_go {
            return Ok(LayoutOutcome::LetGo(report, shape_let_go));
        }
        // A piece of surface with neither singularity nor border (a torus)
        // has no layout; a layout that went wrong cannot be meshed from, nor
        // can vertices be read off a map that folds over. In all those
        // cases the provisional chain takes over.
        let layout_report = &layout.tmesh.report;
        let is_underfed = underfed(layout.tmesh.patches.len(), quads);
        let cause = if layout.tmesh.patches.is_empty() || layout_report.uncut_triangles > 0 {
            Some("nothing to cut the surface from (no singularity, border or hard edge)")
        } else if layout_report.map_inversions > 0 {
            Some("the map folds over")
        } else if layout_report.off_grid_edges > 0 {
            Some("a border or hard edge is off the grid lines of the map")
        } else if layout_report.lost_traces > 0 || layout_report.overlaps > 0 {
            Some("a trace got lost")
        } else if !layout_report.is_valid() {
            Some("the layout is not made of rectangles")
        } else if is_underfed {
            Some(UNDERFED)
        } else {
            None
        };
        if let Some(cause) = cause {
            return Ok(LayoutOutcome::FallBack { cause, underfed: is_underfed });
        }

        recorder.begin("quantization")?;
        let request = quantization::Request {
            quads: Some((quads.round() as usize).max(1)),
            tolerance: self.budget_tolerance,
            close_turns: config.close_loops,
            merge_singularities: config.merge_singularities,
            closing_work: (config.closing_work > 0).then_some(config.closing_work),
            slow: (config.quality == crate::config::Quality::Slow).then(|| quantization::Slow {
                selector: config.ring_selector.clone(),
                time_limit: std::time::Duration::from_secs_f64(config.slow_time_limit),
                work_limit: (config.slow_work_limit > 0.0).then_some(config.slow_work_limit),
            }),
            experiment: quantization::Experiment::from_env()?,
        };
        let quantized = quantization::create(quantization::Kind::WalkCancelling).quantize_told(
            &layout.tmesh,
            &request,
            &mut |step| recorder.begin(step),
        )?;
        clock.lap(&mut report, "quantization");
        recorder::show_lengths(recorder, &work, &layout.tmesh, &quantized);
        if !quantized.report.is_valid() || quantized.report.quads == 0 {
            return Ok(LayoutOutcome::FallBack { cause: "no sound whole lengths for the layout", underfed: false });
        }

        recorder.begin("meshing")?;
        let (mut mesh, meshed) = meshing::create(meshing::Kind::PatchGrid).mesh(&work, &layout, &quantized)?;
        clock.lap(&mut report, "meshing");
        recorder.record("meshing/quads", Shape::Polygons(&mesh));

        // The layout knows which vertices lie on a border or a hard edge.
        let held = Some((meshed.on_feature, meshed.on_corner));
        let (mut lines, mut guide) = settle(
            &mut mesh,
            input,
            &work,
            edge_length,
            held,
            &self.relaxer,
            config.volume_fit,
            config.fitter,
            recorder,
        )?;
        clock.lap(&mut report, "relaxation");

        // Closing the loops round a part may ask a strip for a row of quads
        // it has no room for, which folds over. Where the mesh has a fold,
        // the other lengths the quantization could have kept are meshed in
        // turn, the plain lengths last, until one does not fold; of those
        // meshed, the one with the fewest folds is kept, then the fewest
        // spirals.
        if quantized.report.turns_held > 0 {
            let surface = Bvh::build(input);
            let spirals = |quantized: &quantization::Quantization| quantized.report.spirals.unwrap_or(f64::INFINITY);
            let mut kept = (crate::metrics::folded_faces(input, &surface, &mesh), spirals(&quantized));
            for candidate in &quantized.candidates {
                if kept.0 == 0 {
                    break;
                }
                if !candidate.report.is_valid() || candidate.report.quads == 0 {
                    continue;
                }
                let (mut other, meshed) = meshing::create(meshing::Kind::PatchGrid).mesh(&work, &layout, candidate)?;
                let held = Some((meshed.on_feature, meshed.on_corner));
                let (other_lines, other_guide) = settle(
                    &mut other,
                    input,
                    &work,
                    edge_length,
                    held,
                    &self.relaxer,
                    config.volume_fit,
                    config.fitter,
                    recorder,
                )?;
                let other_kept = (crate::metrics::folded_faces(input, &surface, &other), spirals(candidate));
                if other_kept < kept {
                    let note = if candidate.report.turns_held == 0 {
                        format!("loops left as they were: closing them folded {} quads over", kept.0)
                    } else {
                        format!("other loops closed: the first ones folded {} quads over", kept.0)
                    };
                    recorder.record("notes/loops", Shape::Note(&note));
                    (mesh, lines, guide, kept) = (other, other_lines, other_guide, other_kept);
                }
            }
            clock.lap(&mut report, "folds");
        }
        // Quads turned over beside a curve, whatever the lengths: put back.
        if !work.guide_lines.is_empty() {
            let surface = Bvh::build(input);
            if unfold(&mut mesh, input, &surface, guide.as_ref()) {
                lines = lines_of(&mut mesh, input, &work, &surface, guide.as_ref());
            }
        }
        // A hard edge may be broken without the map knowing of it. Where an
        // acute corner was held, that is what broke it; elsewhere it is let
        // go of like those the map knows of.
        let mut shape_let_go = shape_let_go;
        if breaks_a_hard_edge(&mesh, &work, edge_length) {
            // With a locked curve, the hard edge gives way to it: the mesh
            // that holds the curve is kept, and tells of the edge.
            let locked = matches!(hold, Hold::Locked);
            if report.corners_held > 0 && !locked {
                let cause = "a hard edge is broken round an acute corner held";
                recorder.record("notes/lines", Shape::Note(cause));
                return Ok(LayoutOutcome::FallBack { cause, underfed: false });
            }
            if shape_let_go == 0 {
                recorder.record("notes/lines", Shape::Note("a hard edge is broken"));
            }
            shape_let_go = shape_let_go.max(1);
        }
        lines.into_report(&mut report);
        let lost = lost_curves(&mesh, &work, edge_length);
        if !lost.is_empty() {
            report.line_causes.push((CURVE_LOST, 1));
            report.curves_let_go.extend(lost);
            report.curves_let_go.sort_unstable();
            report.curves_let_go.dedup();
        }

        report.turned_over = turned_over(&mesh, input, &work, edge_length);
        report.stats = mesh.stats();
        Ok(LayoutOutcome::Done(mesh, report, shape_let_go))
    }
}

/// Hands the job to the integer-grid chain, and says so in the report.
fn fall_back(
    input: &TriMesh,
    config: &RemeshConfig,
    least: usize,
    cause: &'static str,
    recorder: &mut dyn Recorder,
) -> Result<(PolyMesh, Report)> {
    recorder.record("notes/fallback", Shape::Note(&format!("meshed by the integer-grid chain instead: {cause}")));
    let chain = IntegerGrid { min_triangles: least, ..Default::default() };
    let (mesh, mut report) = chain.remesh_recorded(input, &Guides::default(), config, recorder)?;
    report.fell_back = true;
    report.fallback_causes = vec![(cause, 1)];
    Ok((mesh, report))
}

/// How large a work mesh a chain computes on.
struct WorkSize {
    per_quad: f64,
    least: usize,
    most: usize,
}

/// What a shape calls for, measured once: how many quads any largest and
/// smallest quad make of it is then told at once, without meshing anything.
pub struct Analysis {
    /// One for each piece of the shape.
    pieces: Vec<sizing::Demand>,
    /// For each vertex of the shape, where it lies on the work mesh of its
    /// piece: the piece, a triangle of its work mesh and how much of each
    /// corner. None for a vertex of a piece that was not looked at.
    at_input: Vec<Option<(u32, [u32; 3], [f64; 3])>>,
}

impl Analysis {
    /// Measures `input` under `config`, of which the adaptivity, the quads
    /// round a thin part and the contrast of the paint count, and not the
    /// target: no size is set yet. Curvature and thickness are read at the
    /// scale of the quads of a mesh of a few thousand.
    pub fn of(input: &TriMesh, guides: &Guides, config: &RemeshConfig) -> Result<Self> {
        config.validate()?;
        input.validate()?;
        // (As it is given: borders that the chain would stitch are borders
        // here, which makes a torn shell thinner than it is.)
        let chain = QuadLayout::default();
        let all = input.surface_area();
        let reference = (all / REFERENCE_QUADS).sqrt();
        if !(reference.is_finite() && reference > 0.0) {
            return Err(Error::InvalidMesh("a shape without a surface".into()));
        }
        let mut pieces = Vec::new();
        let mut at_input = vec![None; input.positions.len()];
        for (piece, origin) in input.pieces() {
            let area = piece.surface_area();
            let triangles = ((chain.triangles_per_quad * area / (reference * reference)) as usize)
                .clamp(MIN_PIECE_TRIANGLES, chain.max_triangles);
            let request = preprocess::Request {
                triangles,
                crease_angle: config.crease_angle,
                curvature_scale: Some(reference),
                edge_angle: config.edge_angle,
                ..Default::default()
            };
            // A piece no work mesh can be made of asks for nothing: it will
            // not be meshed either.
            let Ok(work) = preprocess::create(preprocess::Kind::Isotropic).preprocess(&piece, &request) else {
                continue;
            };
            let density: Option<Vec<f64>> = guides
                .density
                .filter(|density| density.len() == input.positions.len())
                .map(|density| origin.iter().map(|&v| density[v as usize]).collect());
            let painted = density.as_deref().map(|weights| sizing::Painted {
                source: &piece,
                weights,
                contrast: config.density_contrast,
            });
            let request = sizing::Request {
                edge_length: reference,
                bounds: None,
                adaptivity: config.adaptivity,
                painted,
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            let demand = sizing::Demand::measure(&sizing::Curvature::default(), &work, &request)?;
            // Each vertex of the piece reads the work mesh where it is nearest.
            let surface = Bvh::build(&work.mesh);
            let index = pieces.len() as u32;
            for (v, &at) in origin.iter().enumerate() {
                let Some(hit) = surface.closest_point(piece.positions[v]) else { continue };
                let corners = work.mesh.triangles[hit.triangle as usize];
                let shares = barycentric_of(corners.map(|c| work.mesh.positions[c as usize]), hit.point);
                at_input[at as usize] = Some((index, corners, shares));
            }
            pieces.push(demand);
        }
        if pieces.is_empty() {
            return Err(Error::InvalidMesh("no piece of the shape could be looked at".into()));
        }
        Ok(Self { pieces, at_input })
    }

    /// For each vertex of the shape, the edge its quads would have with
    /// quads between `smallest` and `largest`, and whether its shape calls
    /// for smaller ones than the smallest there. A vertex of a piece that
    /// was not looked at has no size (not a number).
    pub fn at_vertices(&self, largest: f64, smallest: f64) -> (Vec<f64>, Vec<bool>) {
        let reading = sizing::Reading::between(largest, smallest);
        let sizes: Vec<Vec<f64>> = self.pieces.iter().map(|piece| piece.sizes(&reading)).collect();
        let asked: Vec<Vec<f64>> = self.pieces.iter().map(|piece| piece.asks_at_vertices(&reading)).collect();
        self.at_input
            .iter()
            .map(|at| match at {
                Some(at) => (read_at(&sizes, at), read_at(&asked, at) < smallest),
                None => (f64::NAN, false),
            })
            .unzip()
    }

    /// For each vertex of the shape, the edge its quads would have with
    /// `quads` quads asked for, as a number and not as sizes: what the chain
    /// sizes them with then, each piece read for the edge of as many quads
    /// of one size (see [`sizing::Demand::for_as_many`]). A vertex of a
    /// piece that was not looked at has no size (not a number).
    pub fn at_vertices_for(&self, quads: f64) -> Vec<f64> {
        let edge_length = (self.area() / quads).sqrt();
        let tuning = sizing::Curvature::default();
        let sizes: Vec<Vec<f64>> =
            self.pieces.iter().map(|piece| piece.sizes(&piece.for_as_many(&tuning, edge_length))).collect();
        self.at_input.iter().map(|at| at.as_ref().map_or(f64::NAN, |at| read_at(&sizes, at))).collect()
    }

    /// The area of the surface.
    pub fn area(&self) -> f64 {
        self.pieces.iter().map(sizing::Demand::area).sum()
    }

    /// How many quads there would be with quads between `smallest` and
    /// `largest`.
    pub fn quads(&self, largest: f64, smallest: f64) -> f64 {
        let reading = sizing::Reading::between(largest, smallest);
        self.pieces.iter().map(|piece| piece.quads(&reading)).sum()
    }

    /// The share of the surface that calls for quads smaller than
    /// `smallest`, with `largest` for the largest.
    pub fn below(&self, largest: f64, smallest: f64) -> f64 {
        let reading = sizing::Reading::between(largest, smallest);
        let under: f64 = self.pieces.iter().map(|piece| piece.below(&reading) * piece.area()).sum();
        under / self.area().max(f64::MIN_POSITIVE)
    }

    /// The smallest quad to go with `largest`, the largest quad the user
    /// asked for: how coarse the whole is to be is a matter of taste, and
    /// of what the mesh is for. The smallest comes down by steps of
    /// [`PROPOSED_STEP`] as long as each is worth it: as long as it gives
    /// what it calls for to more than [`PROPOSED_YIELD`] of a point of the
    /// surface for each per cent of quads it adds. A step that gains
    /// nothing is not taken, even when it costs nothing. A surface bumpy
    /// all over stops early, a smooth one with a few tight bends goes down
    /// to them. Then the thin parts (see [`Analysis::thin`]): the smallest
    /// is no larger than what nineteen twentieths of their surface calls
    /// for, whatever it costs, since quads round them were asked for. It is
    /// never less than [`PROPOSED_RANGE`] times less than the largest.
    pub fn smallest_for(&self, largest: f64) -> f64 {
        let floor = largest / PROPOSED_RANGE;
        let mut smallest = largest;
        let (mut quads, mut below) = (self.quads(largest, smallest), self.below(largest, smallest));
        while smallest / PROPOSED_STEP >= floor {
            let finer = smallest / PROPOSED_STEP;
            let (more, less) = (self.quads(largest, finer), self.below(largest, finer));
            let (gained, cost) = (100.0 * (below - less), 100.0 * (more / quads - 1.0));
            if gained <= PROPOSED_YIELD * cost {
                break;
            }
            (smallest, quads, below) = (finer, more, less);
        }
        let thin = self.thin_parts(largest);
        let all: f64 = thin.iter().map(|&(_, area)| area).sum();
        let mut under = 0.0;
        for (size, area) in thin {
            under += area;
            if under > 0.05 * all {
                smallest = smallest.min(size);
                break;
            }
        }
        smallest.clamp(floor, largest)
    }

    /// A largest and a smallest quad that make about `quads` quads, the
    /// smallest being [`Analysis::smallest_for`] the largest: the number
    /// the user asked for, told as sizes. None when `quads` is not a
    /// number of quads.
    ///
    /// Every quad being no larger than the largest, the largest is at least
    /// the edge of as many quads of one size. It is then raised for the
    /// smaller quads to fit in the number: the count goes about as the
    /// inverse square of the largest, which is followed until it is within
    /// [`PROPOSED_COUNT`] of the number, or [`PROPOSED_TRIES`] times.
    pub fn proposal_for(&self, quads: f64) -> Option<(f64, f64)> {
        if !(quads.is_finite() && quads >= 1.0) {
            return None;
        }
        let mut largest = (self.area() / quads).sqrt();
        let mut best = (f64::INFINITY, largest, largest);
        for _ in 0..PROPOSED_TRIES {
            let smallest = self.smallest_for(largest);
            let made = self.quads(largest, smallest);
            let off = (made / quads - 1.0).abs();
            if off < best.0 {
                best = (off, largest, smallest);
            }
            if off <= PROPOSED_COUNT || !(made.is_finite() && made > 0.0) {
                break;
            }
            largest *= (made / quads).sqrt();
        }
        Some((best.1, best.2))
    }

    /// The share of the surface on thin parts at the scale of `largest`,
    /// and the share of those that get the quads round them asked for with
    /// `smallest` for the smallest quad, both from 0 to 1.
    pub fn thin(&self, largest: f64, smallest: f64) -> (f64, f64) {
        let thin = self.thin_parts(largest);
        let all: f64 = thin.iter().map(|&(_, area)| area).sum();
        let served: f64 = thin.iter().filter(|&&(size, _)| size >= smallest).map(|&(_, area)| area).sum();
        // (An empty sum is -0.)
        ((all / self.area().max(f64::MIN_POSITIVE)).max(0.0), if all > 0.0 { (served / all).max(0.0) } else { 1.0 })
    }

    /// The thin parts at the scale of `largest`, smallest first: the edge
    /// each vertex of them calls for and the area it stands for. A part is
    /// thin there when it asks for quads smaller than the largest to go
    /// round it: fingers, a wire, a wrist under coarse quads. A part found
    /// thin but thick enough for the largest asks for nothing: a limb, a
    /// torso.
    fn thin_parts(&self, largest: f64) -> Vec<(f64, f64)> {
        let mut thin: Vec<(f64, f64)> =
            self.pieces.iter().flat_map(|piece| piece.thin_parts()).filter(|&(size, _)| size < largest).collect();
        thin.sort_by(|a, b| a.0.total_cmp(&b.0));
        thin
    }
}

/// The value at a vertex of the shape of `values`, one list per piece of
/// [`Analysis`] with one value per vertex of its work mesh: those of the
/// corners of the triangle the vertex lies on, each by its share.
fn read_at(values: &[Vec<f64>], (piece, corners, shares): &(u32, [u32; 3], [f64; 3])) -> f64 {
    (0..3).map(|k| shares[k] * values[*piece as usize][corners[k] as usize]).sum()
}

/// How much of each corner of a triangle a point of it is made of.
fn barycentric_of([a, b, c]: [Vec3; 3], p: Vec3) -> [f64; 3] {
    let (ab, ac, ap) = (b - a, c - a, p - a);
    let (d00, d01, d11, d20, d21) = (ab.dot(ab), ab.dot(ac), ac.dot(ac), ap.dot(ab), ap.dot(ac));
    let det = d00 * d11 - d01 * d01;
    if det.abs() < 1e-300 {
        return [1.0, 0.0, 0.0];
    }
    let v = (d11 * d20 - d01 * d21) / det;
    let w = (d00 * d21 - d01 * d20) / det;
    [1.0 - v - w, v, w]
}

/// Quads of the mesh at whose scale a shape is looked at before any size is
/// set.
const REFERENCE_QUADS: f64 = 4000.0;
/// How [`Analysis::smallest_for`] comes down, and how near the number
/// [`Analysis::proposal_for`] makes, in how many tries.
pub const PROPOSED_STEP: f64 = 1.5;
pub const PROPOSED_YIELD: f64 = 0.25;
pub const PROPOSED_RANGE: f64 = 16.0;
pub const PROPOSED_COUNT: f64 = 0.01;
pub const PROPOSED_TRIES: usize = 8;

/// The density painted on `input`, if any, as the sizer takes it.
fn painted_of<'a>(input: &'a TriMesh, guides: &Guides<'a>, contrast: f64) -> Option<sizing::Painted<'a>> {
    guides.density.map(|weights| sizing::Painted { source: input, weights, contrast })
}

/// Whether `largest` and `smallest` are the sizes of quads they are given as.
fn check_sizes(largest: f64, smallest: f64) -> Result<()> {
    if smallest.is_finite() && smallest > 0.0 && largest.is_finite() && largest >= smallest {
        return Ok(());
    }
    Err(Error::InvalidParams(format!("quads from {smallest} to {largest}: not a smallest and a largest size")))
}

/// What the stages common to the field-based chains produce.
struct Fields {
    work: WorkMesh,
    field: crossfield::CrossField,
    /// Edge length of the quads to come, and how many that makes.
    edge_length: f64,
    quads: f64,
}

/// Longest edge of the work mesh for the edge of a quad, where the quads are
/// smaller than its triangles.
const WORK_EDGE_PER_QUAD: f64 = 1.0;
/// How many times the triangles it is asked for a work mesh made finer may
/// have.
const REFINED_MOST: usize = 2;

/// Preprocessing, sizing, cross field and singularity simplification.
/// `guides` is given by the chains whose quads may vary in size.
#[allow(clippy::too_many_arguments)]
fn fields(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    across_lines: bool,
    corners: Corners,
    locked_clearance: f64,
    report: &mut Report,
    clock: &mut Stopwatch,
    recorder: &mut dyn Recorder,
) -> Result<Fields> {
    config.validate()?;
    input.validate()?;
    let QuadSize { quads, edge_length, bounds, analysis } = quad_size(input, config, size, guides, recorder)?;
    if let Some((largest, smallest, wanted, below)) = analysis {
        (report.largest_edge, report.smallest_edge) = (largest, smallest);
        (report.quads_wanted, report.below_smallest) = (wanted, below);
        clock.lap(report, "analysis");
    }
    report.edge_length = edge_length;

    recorder.begin("preprocessing")?;
    let triangles = ((size.per_quad * quads) as usize).clamp(size.least, size.most);
    let work_request = preprocess::Request {
        triangles,
        curves: guides.map_or(&[], |guides| guides.curves),
        lines: guides.map_or(&[], |guides| guides.lines),
        refinement: None,
        release_tips: corners == Corners::Released,
        locked_clearance: locked_clearance * edge_length,
        ..sharp_request(config, edge_length)
    };
    let mut work = preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &work_request)?;
    report.working_vertices = work.mesh.positions.len();
    report.work_slivers = preprocess::slivers(&work.mesh);
    report.feature_edges = work.feature_edges.len();
    report.guide_gaps = work.guide_gaps;
    report.tip_edges_let_go = work.tip_edges_let_go;
    clock.lap(report, "preprocess");
    recorder::show_work(recorder, &work);

    if let Some(guides) = guides {
        recorder.begin("sizing")?;
        let request = sizing::Request {
            edge_length,
            bounds,
            adaptivity: config.adaptivity,
            painted: painted_of(input, guides, config.density_contrast),
            quads_around: config.quads_around,
            quads_a_turn: config.quads_a_turn,
        };
        let sizer = sizing::create(sizing::Kind::Curvature);
        work.sizing = sizer.size(&work, &request)?;
        clock.lap(report, "sizing");
        // Where the quads are to be smaller than the triangles of the work
        // mesh (a thin wall, whose quads are as small as it is thick), the
        // work mesh is made again, finer there, and the sizes read again on
        // it: the quads are read off its triangles, which would otherwise
        // cut through the wall.
        let lengths: Vec<f64> = work.sizing.iter().map(|factor| WORK_EDGE_PER_QUAD * factor * edge_length).collect();
        if let Some(refinement) = preprocess::Refinement::new(&work, &lengths, triangles, REFINED_MOST * triangles) {
            recorder.begin("refinement")?;
            let finer = preprocess::Request { refinement: Some(&refinement), ..work_request };
            work = preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &finer)?;
            report.working_vertices = work.mesh.positions.len();
            report.work_slivers = preprocess::slivers(&work.mesh);
            report.feature_edges = work.feature_edges.len();
            report.guide_gaps = work.guide_gaps;
            report.tip_edges_let_go = work.tip_edges_let_go;
            recorder::show_work(recorder, &work);
            work.sizing = sizer.size(&work, &request)?;
            clock.lap(report, "refinement");
        }
        recorder::show_sizing(recorder, &work);
    }

    if let Some(guides) = guides {
        work.imposed = imposed_on(&work, guides.poles, 2.0 * edge_length);
        report.poles_imposed += work.imposed.len();
    }

    recorder.begin("cross field")?;
    let field_request = crossfield::Request { alignment: config.alignment, seed: config.seed };
    let mut field = crossfield::create(crossfield::Kind::Power).solve(&work, &field_request)?;
    clock.lap(report, "cross field");
    recorder::show_field(recorder, "cross-field", &work, &field);

    if config.singularity_reach > 0.0 {
        recorder.begin("singularities")?;
        let request = singularity::Request {
            alignment: config.alignment,
            tolerance: config.singularity_tolerance,
            reach: Some(config.singularity_reach * edge_length),
            across_lines,
        };
        field = singularity::create(singularity::Kind::PairCancellation).optimize(&work, &field, &request)?.0;
    }
    if corners == Corners::Held {
        let (locked, locks) = singularity::lock_acute_corners(&work, &field, config.alignment)?;
        if locks.found > 0 {
            recorder.record(
                "notes/lines",
                Shape::Note(&format!(
                    "acute corners of curves drawn: {} with no quarter turn, {} given one",
                    locks.found, locks.locked
                )),
            );
        }
        report.corners_held += locks.locked;
        report.acute_corners += locks.found;
        field = locked;
    }
    let (positive, negative, _) = field.singularities();
    report.singularities = (positive, negative);
    clock.lap(report, "singularities");
    recorder::show_field(recorder, "singularities", &work, &field);
    Ok(Fields { work, field, edge_length, quads })
}

/// The size of the quads a chain makes of `input` under `config`.
struct QuadSize {
    /// How many quads, and the edge of a quad of the mean size.
    quads: f64,
    edge_length: f64,
    /// The largest and the smallest edge, where sizes are asked for.
    bounds: Option<(f64, f64)>,
    /// Where sizes are asked for: the largest and the smallest edge the
    /// quads get, the quads the shape called for, and the share of the
    /// surface that called for smaller ones than the smallest.
    analysis: Option<(f64, f64, f64, f64)>,
}

/// How large the quads of `input` are under `config`: from the number asked
/// for and the area, from the edge asked for, or, sizes asked for, from the
/// quads the shape calls for between them, looked at on a work mesh of its
/// own. What both the remesh and [`Remesher::hard_edges`] read the size of
/// the quads from. That work mesh is kept ([`LOOKED_AT`]).
fn quad_size(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    recorder: &mut dyn Recorder,
) -> Result<QuadSize> {
    if !matches!(config.target, Target::SizeRange { .. }) {
        return quad_size_with(input, config, size, guides, recorder, &mut None);
    }
    let source = preprocess::source_key(input);
    let kept = LOOKED_AT.lock().unwrap_or_else(std::sync::PoisonError::into_inner).take();
    let mut looked_at = kept.filter(|(known, _)| *known == source).and_then(|(_, looked_at)| looked_at);
    let sized = quad_size_with(input, config, size, guides, recorder, &mut looked_at);
    *LOOKED_AT.lock().unwrap_or_else(std::sync::PoisonError::into_inner) = Some((source, looked_at));
    sized
}

/// The work mesh the shape was last looked at on, sizes asked for, with what
/// tells its source ([`preprocess::source_key`]): the tries of a run that
/// are done again and the next run on the same source (a live draft after
/// a change of its loops or poles) find it made, 5 s of a 26 s draft on a
/// head of 230 000 triangles. One only, as the source prepared is.
#[allow(clippy::type_complexity)]
static LOOKED_AT: Mutex<Option<(u64, Option<(Vec<u64>, WorkMesh)>)>> = Mutex::new(None);

/// [`quad_size`], where the work mesh the shape is looked at on, sizes asked
/// for, is taken from `looked_at` if it was made there for the same
/// request, and left there otherwise.
fn quad_size_with(
    input: &TriMesh,
    config: &RemeshConfig,
    size: &WorkSize,
    guides: Option<&Guides>,
    recorder: &mut dyn Recorder,
    looked_at: &mut Option<(Vec<u64>, WorkMesh)>,
) -> Result<QuadSize> {
    let area = input.surface_area();
    let (quads, edge_length, bounds) = match config.target {
        Target::QuadCount(0) => return Err(Error::InvalidParams("target quad count is zero".into())),
        Target::QuadCount(count) => (count as f64, (area / count as f64).sqrt(), None),
        Target::EdgeLength(length) if length.is_finite() && length > 0.0 => (area / (length * length), length, None),
        Target::EdgeLength(length) => {
            return Err(Error::InvalidParams(format!("edge length {length} is not positive")));
        }
        // The size is asked for: the shape is looked at first, on a work
        // mesh of its own, for the number of quads that makes. The rest is
        // then done as for that number.
        Target::SizeRange { largest, smallest } => {
            check_sizes(largest, smallest)?;
            recorder.begin("analysis")?;
            let between = (largest * smallest).sqrt();
            let triangles = ((size.per_quad * area / (between * between)) as usize).clamp(size.least, size.most);
            let request = preprocess::Request { triangles, ..sharp_request(config, between) };
            // All that the work mesh depends on besides `input`.
            let angle = |angle: Option<f64>| [angle.is_some() as u64, angle.map_or(0, f64::to_bits)];
            let mut key = vec![triangles as u64, between.to_bits()];
            key.extend(angle(request.crease_angle));
            key.extend(angle(request.edge_angle));
            if looked_at.as_ref().is_none_or(|(known, _)| *known != key) {
                *looked_at = None;
                *looked_at = Some((key, preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &request)?));
            }
            let looked_at = &looked_at.as_ref().expect("made above").1;
            let asked = sizing::Request {
                edge_length: between,
                bounds: Some((largest, smallest)),
                adaptivity: config.adaptivity,
                painted: guides.and_then(|guides| painted_of(input, guides, config.density_contrast)),
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            let demand = sizing::Demand::measure(&sizing::Curvature::default(), looked_at, &asked)?;
            let reading = sizing::Reading::between(largest, smallest);
            let wanted = demand.quads(&reading).max(1.0);
            // More than may be made: every quad larger, by as much as it takes.
            let most = (config.most_quads.max(1)) as f64;
            let larger = if wanted > most { (wanted / most).sqrt() } else { 1.0 };
            let quads = wanted.min(most);
            let analysis = (largest * larger, smallest * larger, wanted, demand.below(&reading));
            return Ok(QuadSize {
                quads,
                edge_length: (area / quads).sqrt(),
                bounds: Some((largest * larger, smallest * larger)),
                analysis: Some(analysis),
            });
        }
    };
    Ok(QuadSize { quads, edge_length, bounds, analysis: None })
}

/// What preprocessing is asked of the hard edges under `config`, for quads
/// `edge_length` long: the angles, and the size of the quads they are read
/// at. The same for the remesh and for [`Remesher::hard_edges`].
fn sharp_request(config: &RemeshConfig, edge_length: f64) -> preprocess::Request<'static> {
    preprocess::Request {
        crease_angle: config.crease_angle,
        curvature_scale: Some(edge_length),
        edge_angle: config.edge_angle,
        ..Default::default()
    }
}

/// Relaxes `mesh` on the input surface, then fits it to that surface by
/// `volume_fit` with `fitter` (see [`fitting`]). Hard edges and corners of the work mesh
/// are what its vertices snap to; the surface itself is the input. `held`
/// lists the vertices known to lie on feature lines and on corners; without
/// it they are told by distance. Returns the edges of the mesh that ended up
/// along a hard edge, those to crease with their weights, and those along a
/// guide curve.
#[allow(clippy::too_many_arguments)]
fn settle(
    mesh: &mut PolyMesh,
    input: &TriMesh,
    work: &WorkMesh,
    edge_length: f64,
    held: Option<(Vec<u32>, Vec<u32>)>,
    relaxer: &dyn Relaxer,
    volume_fit: f64,
    fitter: fitting::Kind,
    recorder: &mut dyn Recorder,
) -> Result<(Lines, Option<Features>)> {
    let constraints =
        crate::field::Constraints::from_feature_edges(&work.mesh.positions, &work.normals, &work.feature_edges);
    // A vertex belongs to a feature line when it is within a third of an
    // edge of it: of the shortest edges there are, where sizes vary.
    let finest = work.sizing.iter().copied().fold(1.0, f64::min);
    let mut guide = Features::new(&work.mesh.positions, &work.feature_edges, &constraints, 0.35 * finest * edge_length);
    if let Some((on_lines, on_corners)) = held {
        guide = guide.map(|features| features.with_members(on_lines, on_corners));
    }
    recorder.begin("relaxation")?;
    let surface = Bvh::build(input);
    relaxer.relax(mesh, &surface, guide.as_ref());
    if volume_fit > 0.0 {
        recorder.record("relaxation/quads", Shape::Polygons(mesh));
        recorder.begin("fitting")?;
        fitting::create(fitter).fit(mesh, input, &surface, guide.as_ref(), volume_fit);
    }
    let lines = lines_of(mesh, input, work, &surface, guide.as_ref());
    Ok((lines, guide))
}

/// The edges of a finished mesh along the lines of `work`, and its creases.
fn lines_of(mesh: &mut PolyMesh, input: &TriMesh, work: &WorkMesh, surface: &Bvh, guide: Option<&Features>) -> Lines {
    // A line drawn by the user is a line of edges, not a hard edge, unless
    // it was drawn as one: it is listed apart, and neither marked sharp nor
    // creased for being there.
    let mut hard_edges = guide.map_or_else(Vec::new, |features| features.edges_along(mesh));
    let (mut guide_edges, mut sharp_curve_edges, mut curve_edges) = (Vec::new(), Vec::new(), Vec::new());
    if !work.guide_edges.is_empty() {
        // Each edge along a line is of the kind of the edge of the work
        // mesh nearest to its middle: those lines are what the vertices
        // were held on, where the curves as they were drawn are only near.
        let positions = &work.mesh.positions;
        let lines: Vec<[Vec3; 3]> = work
            .feature_edges
            .iter()
            .map(|&[a, b]| [positions[a as usize], positions[b as usize]])
            .map(|[a, b]| [a, b, b])
            .collect();
        let lines = Bvh::from_triangles(lines);
        let drawn: HashSet<[u32; 2]> = work.guide_edges.iter().copied().collect();
        let sharp: HashSet<[u32; 2]> = work.sharp_guide_edges.iter().copied().collect();
        let of_the_shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
        let curve_of: HashMap<[u32; 2], u32> = work.guide_edge_curves.iter().copied().collect();
        let mut kept = Vec::with_capacity(hard_edges.len());
        for edge in hard_edges {
            let middle = 0.5 * (mesh.positions[edge[0] as usize] + mesh.positions[edge[1] as usize]);
            let nearest = lines.closest_point(middle).map(|hit| work.feature_edges[hit.triangle as usize]);
            if let Some(&curve) = nearest.and_then(|line| curve_of.get(&line)) {
                curve_edges.push((edge, curve));
            }
            match nearest {
                Some(line) if sharp.contains(&line) => {
                    sharp_curve_edges.push(edge);
                    kept.push(edge);
                }
                // A sharp edge of the shape that could be followed is as
                // hard an edge as one that had to be.
                Some(line) if of_the_shape.contains(&line) => kept.push(edge),
                Some(line) if drawn.contains(&line) => guide_edges.push(edge),
                _ => kept.push(edge),
            }
        }
        hard_edges = kept;
    }
    let creases = Creases::default().mark(mesh, input, surface, &hard_edges);
    Lines { hard_edges, creases, guide_edges, sharp_curve_edges, curve_edges }
}

/// Puts back the quads of `mesh` turned over, where that makes fewer of them
/// and every edge along a line still is one; whether it did.
fn unfold(mesh: &mut PolyMesh, input: &TriMesh, surface: &Bvh, guide: Option<&Features>) -> bool {
    let folded = crate::metrics::folded_face_list(input, surface, mesh);
    if folded.is_empty() {
        return false;
    }
    let mut other = mesh.clone();
    crate::relax::unfold(&mut other, surface, guide, &folded);
    let along = |mesh: &PolyMesh| guide.map_or_else(Vec::new, |guide| guide.edges_along(mesh));
    let now: HashSet<[u32; 2]> = along(&other).into_iter().collect();
    if crate::metrics::folded_faces(input, surface, &other) < folded.len()
        && along(mesh).iter().all(|e| now.contains(e))
    {
        *mesh = other;
        return true;
    }
    false
}

/// How many quads of `mesh` next to a curve laid on `work` are turned over.
fn turned_over(mesh: &PolyMesh, input: &TriMesh, work: &WorkMesh, edge_length: f64) -> usize {
    if work.guide_lines.is_empty() {
        return 0;
    }
    let curves = Bvh::from_triangles(work.guide_lines.iter().map(|&[a, b]| [a, b, b]).collect());
    let near = (2.0 * edge_length).powi(2);
    (crate::metrics::folded_face_list(input, &Bvh::build(input), mesh).iter())
        .filter(|&&f| {
            (mesh.faces[f as usize].iter()).any(|&v| {
                curves.closest_point(mesh.positions[v as usize]).is_some_and(|hit| hit.distance_squared <= near)
            })
        })
        .count()
}

/// Whether `mesh` loses a stretch of a hard edge of the shape, or runs along
/// one twice: what a map may do with no triangle folded over and no hard
/// edge off the grid.
fn breaks_a_hard_edge(mesh: &PolyMesh, work: &WorkMesh, edge_length: f64) -> bool {
    let key = |[a, b]: [u32; 2]| [a.min(b), a.max(b)];
    let of_the_shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().map(key).collect();
    let guides: HashSet<[u32; 2]> = work.guide_edges.iter().copied().map(key).collect();
    let lines: Vec<[Vec3; 3]> = (work.feature_edges.iter().copied().map(key))
        .filter(|edge| !guides.contains(edge) || of_the_shape.contains(edge))
        .map(|[a, b]| [a, b, b].map(|v| work.mesh.positions[v as usize]))
        .collect();
    if lines.is_empty() {
        return false;
    }
    // The vertices of a line are brought onto it, and lie on it exactly: one
    // a little off is of another line, however near.
    let on_lines = Bvh::from_triangles(lines.clone());
    let off = (1e-4 * edge_length).powi(2);
    let on = |v: u32| on_lines.closest_point(mesh.positions[v as usize]).is_some_and(|hit| hit.distance_squared <= off);
    let mut along = Features::edges_on(&on_lines, mesh);
    // Those are between two faces: the borders of the mesh are to follow
    // those of the shape as much.
    along.extend(mesh.edge_uses().into_iter().filter(|&(_, faces)| faces == 1).map(|((a, b), _)| [a, b]));
    along.retain(|&[a, b]| on(a) && on(b));
    // Twice: two edges out of a vertex along the same stretch.
    let mut ways: HashMap<u32, Vec<Vec3>> = HashMap::new();
    for &[a, b] in &along {
        let way = (mesh.positions[b as usize] - mesh.positions[a as usize]).normalize_or_zero();
        ways.entry(a).or_default().push(way);
        ways.entry(b).or_default().push(-way);
    }
    let same = 10f64.to_radians().cos();
    if ways.values().any(|ways| (1..ways.len()).any(|i| ways[..i].iter().any(|way| way.dot(ways[i]) > same))) {
        return true;
    }
    // Lost: a stretch with no edge of the mesh by it.
    let kept = Bvh::from_triangles(along.iter().map(|&[a, b]| [a, b, b].map(|v| mesh.positions[v as usize])).collect());
    let far = (0.25 * edge_length).powi(2);
    lines.iter().any(|&[a, b, _]| kept.closest_point(0.5 * (a + b)).is_none_or(|hit| hit.distance_squared > far))
}

/// The curves laid on `work` that have no edge of `mesh` with both ends on
/// them. The ends, as the middle of an edge strays from a curve that turns
/// within a quad.
fn lost_curves(mesh: &PolyMesh, work: &WorkMesh, edge_length: f64) -> Vec<u32> {
    let mut curves: HashMap<u32, Vec<[Vec3; 3]>> = HashMap::new();
    for (&[a, b], &curve) in work.guide_lines.iter().zip(&work.guide_line_curves) {
        curves.entry(curve).or_default().push([a, b, b]);
    }
    let near = (0.1 * edge_length).powi(2);
    let mut lost: Vec<u32> = curves
        .into_iter()
        .filter(|(_, segments)| {
            let curve = Bvh::from_triangles(segments.clone());
            let on: Vec<bool> = (mesh.positions.iter())
                .map(|&p| curve.closest_point(p).is_some_and(|hit| hit.distance_squared <= near))
                .collect();
            !mesh.faces.iter().any(|f| (0..f.len()).any(|k| on[f[k] as usize] && on[f[(k + 1) % f.len()] as usize]))
        })
        .map(|(curve, _)| curve)
        .collect();
    lost.sort_unstable();
    lost
}

/// The edges of a finished mesh that are worth telling apart.
struct Lines {
    /// Along a hard edge of the input.
    hard_edges: Vec<[u32; 2]>,
    /// To keep sharp under subdivision, with their weights.
    creases: Vec<Crease>,
    /// Along a guide curve that is not drawn as a hard edge.
    guide_edges: Vec<[u32; 2]>,
    /// Those of the hard edges that are along a curve drawn as one.
    sharp_curve_edges: Vec<[u32; 2]>,
    /// Each edge along a curve, guide or sharp, with the index of the curve.
    curve_edges: Vec<([u32; 2], u32)>,
}

impl Lines {
    fn into_report(self, report: &mut Report) {
        (report.hard_edges, report.creases, report.guide_edges) = (self.hard_edges, self.creases, self.guide_edges);
        (report.sharp_curve_edges, report.curve_edges) = (self.sharp_curve_edges, self.curve_edges);
    }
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

    #[test]
    fn the_box_of_a_small_piece_faces_out_and_a_flat_one_gives_one_quad() {
        use crate::mesh::primitives;
        // A cube two across, squashed to 2 by 1 by 0.5.
        let mut piece = primitives::cube(2);
        for p in &mut piece.positions {
            *p = Vec3::new(p.x, 0.5 * p.y, 0.25 * p.z);
        }
        assert!(box_of(&piece, 2.0).is_none(), "larger than a quad: no box stands for it");
        let stand_in = box_of(&piece, 3.0).unwrap();
        assert_eq!((stand_in.positions.len(), stand_in.faces.len()), (8, 6));
        // Facing out: the volume its faces enclose is that of the box.
        let volume: f64 = (stand_in.faces.iter())
            .map(|face| {
                let [a, b, c, d] = [0, 1, 2, 3].map(|k| stand_in.positions[face[k] as usize]);
                (a.dot(b.cross(c)) + a.dot(c.cross(d))) / 6.0
            })
            .sum();
        assert!((volume - 2.0 * 1.0 * 0.5).abs() < 1e-9, "volume {volume}");

        // A flat sheet facing up: the one quad it lies in, facing up.
        let sheet = primitives::plane(2);
        let stand_in = box_of(&sheet, 10.0).unwrap();
        assert_eq!((stand_in.positions.len(), stand_in.faces.len()), (4, 1));
        let [a, b, c] = [0, 1, 2].map(|k| stand_in.positions[stand_in.faces[0][k] as usize]);
        let up = sheet.area_vector(0).normalize();
        assert!((b - a).cross(c - a).normalize().dot(up) > 0.99);
    }

    #[test]
    fn only_a_large_layout_of_more_rectangles_than_quads_is_given_up() {
        // The watermill of DT-155, with and without its railings sized.
        assert!(underfed(5514, 2969.0));
        assert!(!underfed(2256, 2969.0));
        // Small layouts are quantized whatever the number: a sphere asked
        // for four quads, a small piece of a few hundred rectangles.
        assert!(!underfed(12, 4.0));
        assert!(!underfed(360, 83.0));
        assert!(!underfed(UNDERFED_LAYOUT, 10.0));
        assert!(underfed(UNDERFED_LAYOUT + 1, 10.0));
    }

    #[test]
    fn every_method_round_trips_through_its_name() {
        for &method in Method::ALL {
            assert_eq!(method.name().parse::<Method>().unwrap(), method);
            assert_eq!(create(method).method(), method);
        }
        assert!("no-such-method".parse::<Method>().is_err());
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
