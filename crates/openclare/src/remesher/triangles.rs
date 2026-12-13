use std::collections::{HashMap, HashSet};

use crate::config::RemeshConfig;
use crate::creases::Creases;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::{Report, Target};
use crate::preprocess::{self, HardEdges, WorkMesh};
use crate::recorder::{self, Recorder, Shape, Silent};
use crate::sizing;
use crate::spatial::Bvh;

use super::hard_edges::HardEdgeFinder;
use super::poles::group_borders;
use super::sizes::{QuadSize, WorkSize, painted_of, quad_size, sharp_request};
use super::{Guides, Method, Remesher, Stopwatch};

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
    fn name(&self) -> &str {
        Method::Triangles.name()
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
        let mut work = preprocess::create(preprocess::Kind::Isotropic).preprocess(input, &request)?;
        let painted = painted_of(input, guides, config.density_contrast);
        if config.adaptivity > 0.0 || painted.is_some() || config.quads_around > 0.0 || bounds.is_some() {
            recorder.begin("sizing")?;
            let asked = sizing::Request {
                edge_length,
                bounds,
                adaptivity: config.adaptivity,
                painted,
                quads_around: config.quads_around,
                quads_a_turn: config.quads_a_turn,
            };
            work = self.sized(input, &work, request, &asked)?;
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
        let surface = Bvh::build(input);
        tell_edges(&work, &mesh, input, &surface, &mut report);
        if let Some(groups) = guides.groups {
            report.face_groups = groups_of(&work, &surface, groups);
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

impl Triangles {
    /// The work mesh `request` makes of `input`, with smaller triangles
    /// where the shape asks for them, as many in all as asked: the sizes
    /// are read on `work`, the mesh of one size, a coarser one is made for
    /// the number to come out right once it is made finer where they are
    /// smaller, and the sizes read again on it for that.
    fn sized(
        &self,
        input: &TriMesh,
        work: &WorkMesh,
        request: preprocess::Request,
        asked: &sizing::Request,
    ) -> Result<WorkMesh> {
        let preprocessor = preprocess::create(preprocess::Kind::Isotropic);
        let sizer = sizing::create(sizing::Kind::Curvature);
        let triangles = request.triangles;
        let factors = sizer.size(work, asked)?;
        let area: f64 = work.areas.iter().sum();
        let more: f64 = factors.iter().zip(&work.areas).map(|(f, a)| a / f.powi(2)).sum::<f64>() / area;
        let most = (self.refined_most * triangles as f64) as usize;
        // The coarser mesh of `coarse` triangles, made finer where the sizes
        // read on it ask for it.
        let refined = |coarse: usize| -> Result<WorkMesh> {
            let coarse = preprocess::Request { triangles: coarse, ..request };
            let base = preprocessor.preprocess(input, &coarse)?;
            let lengths: Vec<f64> = sizer.size(&base, asked)?.iter().map(|f| f * asked.edge_length).collect();
            match preprocess::Refinement::new(&base, &lengths, coarse.triangles, most) {
                Some(refinement) => {
                    preprocessor.preprocess(input, &preprocess::Request { refinement: Some(&refinement), ..coarse })
                }
                None => Ok(base),
            }
        };
        let coarser = ((triangles as f64 / more.max(1.0)) as usize).max(self.min_triangles);
        let work = refined(coarser)?;
        // Made finer only where the sizes are below those of the coarser
        // mesh, never coarser: the number may come out off. The coarser mesh
        // is made again, at the scale that puts it right.
        let made = work.mesh.triangles.len() as f64;
        if (made / triangles as f64 - 1.0).abs() <= COUNT_SLACK {
            return Ok(work);
        }
        refined(((coarser as f64 * triangles as f64 / made) as usize).max(self.min_triangles))
    }
}

/// What the edges of the work mesh, the triangles of `mesh`, are said to be
/// in `report`: those it says of them are said of the result as it is.
fn tell_edges(work: &WorkMesh, mesh: &PolyMesh, input: &TriMesh, surface: &Bvh, report: &mut Report) {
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
    report.creases = Creases::default().mark(mesh, input, surface, &hard_edges);
    report.hard_edges = hard_edges;
}

/// Each triangle of the work mesh, of the group of the input under its
/// middle.
fn groups_of(work: &WorkMesh, surface: &Bvh, groups: &[u32]) -> Vec<u32> {
    work.mesh
        .triangles
        .iter()
        .map(|t| {
            let middle = t.iter().map(|&v| work.mesh.positions[v as usize]).sum::<Vec3>() / 3.0;
            surface.closest_point(middle).map_or(0, |hit| groups[hit.triangle as usize])
        })
        .collect()
}
