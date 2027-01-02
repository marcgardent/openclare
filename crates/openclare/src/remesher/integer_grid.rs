use crate::config::RemeshConfig;
use crate::error::Result;
use crate::extract::{extract_faces, grid::graph_from_parametrization};
use crate::mesh::{PolyMesh, TriMesh};
use crate::parametrization;
use crate::pipeline::Report;
use crate::preprocess::HardEdges;
use crate::recorder::{Recorder, Shape};
use crate::relax;
use crate::stop::Stop;

use super::hard_edges::HardEdgeFinder;
use super::piece::Corners;
use super::settle::settle;
use super::sizes::{Fields, WorkSize, fields, sharp_request};
use super::{Guides, Method, Remesher, Stopwatch};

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
    fn name(&self) -> &str {
        Method::IntegerGrid.name()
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
        let size = WorkSize {
            per_quad: self.triangles_per_quad,
            least: self.min_triangles,
            most: self.max_triangles,
            stop: Stop::default(),
        };
        // Its extraction counts on quads of one size: no sizing.
        let Fields { work, field, edge_length, .. } =
            fields(input, config, &size, None, true, Corners::Free, 0.0, &mut report, &mut clock, recorder)?;

        recorder.begin("parametrization")?;
        let map_request = parametrization::Request {
            edge_length,
            stiffening_rounds: self.stiffening_rounds,
            draft: config.drafting(),
            stop: Stop::default(),
        };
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

        let relaxer = relax::create_with(relax::Kind::Laplacian, self.relax_iterations);
        settle(
            &mut mesh,
            input,
            &work,
            edge_length,
            None,
            relaxer.as_ref(),
            config.volume_fit,
            config.fitter,
            recorder,
        )?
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
        let size = WorkSize {
            per_quad: self.triangles_per_quad,
            least: self.min_triangles,
            most: self.max_triangles,
            stop: Stop::default(),
        };
        let edge_length = whole.edge_length(input, config, &size, None)?;
        whole.hard_edges(input, &sharp_request(config, edge_length))
    }
}

/// Hands the job to the integer-grid chain, and says so in the report.
pub(super) fn fall_back(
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
