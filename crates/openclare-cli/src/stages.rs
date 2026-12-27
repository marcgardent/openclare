//! One stage of the chain at a time: `preprocess`, `field`, `parametrize`, `tmesh` and `quantize`.

use openclare::crossfield::{self, CrossField, FaceFrames};
use openclare::math::{Vec3, tangent_frame};
use openclare::mesh::{Topology, obj};
use openclare::metrics::measure;
use openclare::parametrization;
use openclare::preprocess::{self, WorkMesh};
use openclare::quantization;
use openclare::singularity;
use openclare::tmesh::{NodeKind, Patch, TMesh};
use openclare::{PolyMesh, TriMesh};

use crate::arguments::{Arguments, CommandLine, unknown};

/// What the command line asks of `preprocess`.
struct PreprocessOptions<'a> {
    request: preprocess::Request<'static>,
    kind: preprocess::Kind,
    paths: Vec<&'a str>,
}

impl Default for PreprocessOptions<'_> {
    fn default() -> Self {
        Self { request: Default::default(), kind: preprocess::Kind::Isotropic, paths: Vec::new() }
    }
}

impl<'a> CommandLine<'a> for PreprocessOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--kind" => rest.kind(arg).map(|kind| self.kind = kind),
            "--triangles" => rest.parsed(arg).map(|n| self.request.triangles = n),
            "--crease-angle" => rest.parsed(arg).map(|angle| self.request.crease_angle = Some(angle)),
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

pub(crate) fn preprocess_command(args: &[String]) -> Result<(), String> {
    let options = PreprocessOptions::read(args)?;
    let [input, output] = options.paths[..] else {
        return Err("preprocess takes an input and an output path".into());
    };

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let before = preprocess::quality(&source);
    let start = std::time::Instant::now();
    let work = preprocess::create(options.kind).preprocess(&source, &options.request).map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();
    obj::write_obj_tri(output, &work.mesh).map_err(|e| format!("{output}: {e}"))?;
    print_preprocessed(&source, &work, &before, seconds);
    Ok(())
}

/// The work mesh against its source: shape of the triangles, topology,
/// distance, features.
fn print_preprocessed(source: &TriMesh, work: &WorkMesh, before: &preprocess::Quality, seconds: f64) {
    let after = preprocess::quality(&work.mesh);
    let as_polygons = PolyMesh {
        positions: work.mesh.positions.clone(),
        faces: work.mesh.triangles.iter().map(|t| t.to_vec()).collect(),
    };
    let m = measure(source, &as_polygons, None);
    println!("triangles    {} -> {}", source.triangles.len(), work.mesh.triangles.len());
    println!(
        "min angle    mean {:.1} -> {:.1} deg, 1st percentile {:.1} -> {:.1} deg",
        before.min_angle_mean, after.min_angle_mean, before.min_angle_p01, after.min_angle_p01,
    );
    println!("edge ratio   {:.1} -> {:.1}", before.edge_ratio, after.edge_ratio);
    println!(
        "topology     {} boundary edges (source {}), {} components (source {}), {} non-manifold edges",
        m.boundary_edges, m.source_boundary_edges, m.components, m.source_components, m.non_manifold_edges,
    );
    println!("fidelity     Hausdorff {:.5}, mean {:.6} (of the bounding diagonal)", m.hausdorff, m.mean_distance);
    let confident = work.confidence.iter().filter(|&&c| c > 0.4).count();
    println!(
        "features     {} feature edges, curvature directions trusted on {:.0} % of the vertices",
        work.feature_edges.len(),
        100.0 * confident as f64 / work.confidence.len().max(1) as f64,
    );
    println!("seconds      {seconds:.3}");
}

/// What the command line asks of `field`.
struct FieldOptions<'a> {
    work: preprocess::Request<'static>,
    field: crossfield::Request,
    kind: crossfield::Kind,
    crosses: Option<&'a str>,
    quads: Option<usize>,
    simplify: Option<f64>,
    tolerance: f64,
    paths: Vec<&'a str>,
}

impl Default for FieldOptions<'_> {
    fn default() -> Self {
        Self {
            work: preprocess::Request { triangles: 50_000, ..Default::default() },
            field: crossfield::Request::default(),
            kind: crossfield::Kind::Power,
            crosses: None,
            quads: None,
            simplify: None,
            tolerance: singularity::Request::default().tolerance,
            paths: Vec::new(),
        }
    }
}

impl<'a> CommandLine<'a> for FieldOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--kind" => rest.kind(arg).map(|kind| self.kind = kind),
            "--triangles" => rest.parsed(arg).map(|n| self.work.triangles = n),
            "--alignment" => rest.parsed(arg).map(|weight| self.field.alignment = weight),
            "--scale" => rest.parsed(arg).map(|scale| self.work.curvature_scale = Some(scale)),
            "--quads" => rest.parsed(arg).map(|n| self.quads = Some(n)),
            "--crease-angle" => rest.parsed(arg).map(|angle| self.work.crease_angle = Some(angle)),
            "--crosses" => rest.value(arg).map(|path| self.crosses = Some(path)),
            "--simplify" => rest.parsed(arg).map(|edges| self.simplify = Some(edges)),
            "--tolerance" => rest.parsed(arg).map(|tolerance| self.tolerance = tolerance),
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

/// What cancelling pairs of singularities did: the report, the alignment
/// before, and the seconds it took.
struct Simplification {
    report: singularity::Report,
    alignment_before: Option<f64>,
    seconds: f64,
}

pub(crate) fn field_command(args: &[String]) -> Result<(), String> {
    let mut options = FieldOptions::read(args)?;
    let [input] = options.paths[..] else {
        return Err("field takes one input path".into());
    };

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    if let Some(quads) = options.quads.filter(|&n| n > 0) {
        options.work.curvature_scale = Some((source.surface_area() / quads as f64).sqrt());
    }
    let work = preprocess::create(preprocess::Kind::Isotropic)
        .preprocess(&source, &options.work)
        .map_err(|e| e.to_string())?;
    let start = std::time::Instant::now();
    let mut field = crossfield::create(options.kind).solve(&work, &options.field).map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();
    let simplification = match options.simplify {
        Some(quad_edges) => Some(simplify(&work, &mut field, &options, quad_edges)?),
        None => None,
    };

    let frames = FaceFrames::build(&work.mesh, &Topology::build(&work.mesh));
    print_field(&work, &frames, &field, seconds);
    if let Some(simplification) = simplification {
        print_simplification(&simplification);
    }
    if let Some(path) = options.crosses {
        obj::write_obj_poly(path, &field_as_crosses(&work, &frames, &field)).map_err(|e| format!("{path}: {e}"))?;
    }
    Ok(())
}

/// Cancels the pairs of singularities of `field` closer than `quad_edges`
/// quad edges.
fn simplify(
    work: &WorkMesh,
    field: &mut CrossField,
    options: &FieldOptions,
    quad_edges: f64,
) -> Result<Simplification, String> {
    let quad_edge = options.work.curvature_scale.ok_or("--simplify needs --quads or --scale")?;
    let optimizer = singularity::create(singularity::Kind::PairCancellation);
    let request = singularity::Request {
        alignment: options.field.alignment,
        tolerance: options.tolerance,
        reach: Some(quad_edges * quad_edge),
        ..Default::default()
    };
    let start = std::time::Instant::now();
    let (simplified, report) = optimizer.optimize(work, field, &request).map_err(|e| e.to_string())?;
    let frames = FaceFrames::build(&work.mesh, &Topology::build(&work.mesh));
    let alignment_before = crossfield::alignment_error(work, &frames, field);
    *field = simplified;
    Ok(Simplification { report, alignment_before, seconds: start.elapsed().as_secs_f64() })
}

fn print_field(work: &WorkMesh, frames: &FaceFrames, field: &CrossField, seconds: f64) {
    let (positive, negative, other) = field.singularities();
    println!("work mesh      {} triangles, {} feature edges", work.mesh.triangles.len(), work.feature_edges.len());
    println!("singularities  {} (+1/4: {positive}, -1/4: {negative}, other: {other})", positive + negative + other);
    println!("total index    {} quarter turns", field.total_index());
    match crossfield::alignment_error(work, frames, field) {
        Some(error) => println!("alignment      {error:.2} deg (0 perfect, 22.5 random)"),
        None => println!("alignment      n/a"),
    }
    println!("seconds        {seconds:.3}");
}

fn print_simplification(simplification: &Simplification) {
    let Simplification { report, alignment_before, seconds } = simplification;
    println!(
        "simplified     {} -> {} singularities ({} pairs cancelled of {} tried, {} split), alignment was {}, {seconds:.3} s",
        report.singularities_before,
        report.singularities_after,
        report.cancelled,
        report.tried,
        report.split,
        alignment_before.map_or("n/a".into(), |a| format!("{a:.2} deg")),
    );
}

/// The field drawn as geometry, for a viewer: a small cross on a sample of
/// the faces, a triangle on every +1/4 singularity and a pentagon on every
/// other one.
fn field_as_crosses(
    work: &preprocess::WorkMesh,
    frames: &crossfield::FaceFrames,
    field: &crossfield::CrossField,
) -> PolyMesh {
    let mesh = &work.mesh;
    let step = (mesh.triangles.len() / 6000).max(1);
    let arm = 0.45 * (step as f64 * mesh.surface_area() / mesh.triangles.len() as f64).sqrt();
    let mut out = PolyMesh::default();
    let mut polygon = |corners: &[Vec3]| {
        let first = out.positions.len() as u32;
        out.positions.extend_from_slice(corners);
        out.faces.push((first..first + corners.len() as u32).collect());
    };

    for f in (0..mesh.triangles.len()).step_by(step) {
        let [a, b, c] = mesh.corners(f);
        let center = (a + b + c) / 3.0 + frames.normal[f] * (0.02 * arm);
        let along = field.direction(frames, f) * arm;
        let across = frames.normal[f].cross(along);
        // Both arms wound the same way, facing out of the surface.
        for (long, thin) in [(along, across * 0.06), (across, along * -0.06)] {
            polygon(&[center - long - thin, center + long - thin, center + long + thin, center - long + thin]);
        }
    }
    for (v, &index) in field.indices.iter().enumerate() {
        if index == 0 {
            continue;
        }
        let sides = if index == 1 { 3 } else { 5 };
        let (s, t) = tangent_frame(work.normals[v]);
        let center = mesh.positions[v] + work.normals[v] * (0.05 * arm);
        let corners: Vec<Vec3> = (0..sides)
            .map(|k| {
                let angle = std::f64::consts::TAU * k as f64 / sides as f64;
                center + (s * angle.cos() + t * angle.sin()) * (1.6 * arm)
            })
            .collect();
        polygon(&corners);
    }
    out
}

/// The options of the stages up to the map, which `parametrize`, `tmesh`
/// and `quantize` share.
struct ChainOptions {
    quads: Option<usize>,
    work: preprocess::Request<'static>,
    field: crossfield::Request,
    simplify: Option<f64>,
    rounds: usize,
}

impl Default for ChainOptions {
    fn default() -> Self {
        Self {
            quads: None,
            work: preprocess::Request { triangles: 50_000, ..Default::default() },
            field: crossfield::Request::default(),
            simplify: None,
            rounds: 40,
        }
    }
}

impl ChainOptions {
    /// Takes `arg` if it is one of these options. Returns whether it was.
    fn take(&mut self, arg: &str, rest: &mut Arguments) -> Result<bool, String> {
        let taken = match arg {
            "--quads" => rest.parsed(arg).map(|n| self.quads = Some(n)),
            "--triangles" => rest.parsed(arg).map(|n| self.work.triangles = n),
            "--alignment" => rest.parsed(arg).map(|weight| self.field.alignment = weight),
            "--simplify" => rest.parsed(arg).map(|edges| self.simplify = Some(edges)),
            "--crease-angle" => rest.parsed(arg).map(|angle| self.work.crease_angle = Some(angle)),
            "--rounds" => rest.parsed(arg).map(|rounds| self.rounds = rounds),
            _ => return Ok(false),
        };
        taken.map(|()| true)
    }

    /// The work mesh of `source` and its cross field for quads of
    /// `edge_length`, the pairs of singularities closer than `--simplify`
    /// quad edges cancelled.
    fn field(&mut self, source: &TriMesh, edge_length: f64) -> Result<(WorkMesh, CrossField), String> {
        self.work.curvature_scale = Some(edge_length);
        let work = preprocess::create(preprocess::Kind::Isotropic)
            .preprocess(source, &self.work)
            .map_err(|e| e.to_string())?;
        let mut field =
            crossfield::create(crossfield::Kind::Power).solve(&work, &self.field).map_err(|e| e.to_string())?;
        if let Some(quad_edges) = self.simplify {
            let options = singularity::Request {
                alignment: self.field.alignment,
                reach: Some(quad_edges * edge_length),
                ..Default::default()
            };
            field = singularity::create(singularity::Kind::PairCancellation)
                .optimize(&work, &field, &options)
                .map_err(|e| e.to_string())?
                .0;
        }
        Ok((work, field))
    }

    /// The request of the map, for quads of `edge_length`.
    fn map_request(&self, edge_length: f64) -> parametrization::Request {
        parametrization::Request { edge_length, stiffening_rounds: self.rounds, draft: false, stop: Default::default() }
    }
}

/// What the command line asks of `parametrize`.
struct ParametrizeOptions<'a> {
    chain: ChainOptions,
    kind: parametrization::Kind,
    paths: Vec<&'a str>,
}

impl Default for ParametrizeOptions<'_> {
    fn default() -> Self {
        Self { chain: ChainOptions::default(), kind: parametrization::Kind::Seamless, paths: Vec::new() }
    }
}

impl<'a> CommandLine<'a> for ParametrizeOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        if self.chain.take(arg, rest)? {
            return Ok(());
        }
        match arg {
            "--kind" => rest.kind(arg).map(|kind| self.kind = kind),
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

pub(crate) fn parametrize_command(args: &[String]) -> Result<(), String> {
    let mut options = ParametrizeOptions::read(args)?;
    let [input] = options.paths[..] else {
        return Err("parametrize takes one input path".into());
    };
    let quads = options.chain.quads.filter(|&n| n > 0).ok_or("parametrize needs --quads")?;

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let edge_length = (source.surface_area() / quads as f64).sqrt();
    let (work, field) = options.chain.field(&source, edge_length)?;
    let (positive, negative, other) = field.singularities();

    let start = std::time::Instant::now();
    let request = options.chain.map_request(edge_length);
    let map = parametrization::create(options.kind).parametrize(&work, &field, &request).map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();

    let report = &map.report;
    println!("work mesh      {} triangles, {} singularities", work.mesh.triangles.len(), positive + negative + other);
    println!("cut            {} seam edges, {} vertices once cut open", report.seam_edges, report.wedges);
    println!(
        "inverted       {} after {} stiffening rounds ({} at first, {} before the last series)",
        report.flipped, report.rounds, report.flipped_first, report.flipped_before_stiffening
    );
    println!("distortion     mean {:.4}, worst stretch {:.2}", report.distortion_mean, report.stretch_max);
    println!("conditions     worst mismatch {:.2e}, {} whole numbers imposed", report.seam_error, report.integers);
    println!("seconds        {seconds:.3}");
    Ok(())
}

/// What the stages up to the T-mesh are run with.
#[derive(Default)]
struct LayoutOptions {
    input: Option<String>,
    chain: ChainOptions,
}

impl LayoutOptions {
    /// Takes `arg` if it is one of these options or the input path.
    /// Returns whether it was.
    fn take(&mut self, arg: &str, rest: &mut Arguments) -> Result<bool, String> {
        if self.chain.take(arg, rest)? {
            return Ok(true);
        }
        match arg {
            flag if flag.starts_with("--") => return Ok(false),
            path if self.input.is_none() => self.input = Some(path.to_string()),
            _ => return Err("expected a single input path".into()),
        }
        Ok(true)
    }

    /// Runs the chain up to the T-mesh. Returns it with the size of the
    /// work mesh, whether the map kept feature edges on grid lines, the
    /// number of quads asked for, and the seconds the tracing took.
    fn build(mut self) -> Result<Layout, String> {
        let input = self.input.ok_or("expected an input path")?;
        let quads = self.chain.quads.filter(|&n| n > 0).ok_or("--quads is required")?;
        let source = obj::read_obj(&input).map_err(|e| format!("{input}: {e}"))?;
        let edge_length = (source.surface_area() / quads as f64).sqrt();
        let (work, field) = self.chain.field(&source, edge_length)?;
        let map = parametrization::create(parametrization::Kind::Seamless)
            .parametrize(&work, &field, &self.chain.map_request(edge_length))
            .map_err(|e| e.to_string())?;

        let start = std::time::Instant::now();
        let tmesh = TMesh::trace(&work, &field, &map, 20.0 * (quads as f64).sqrt());
        Ok(Layout {
            tmesh,
            triangles: work.mesh.triangles.len(),
            features_off_grid: map.report.features_off_grid,
            quads,
            seconds: start.elapsed().as_secs_f64(),
        })
    }
}

struct Layout {
    tmesh: TMesh,
    triangles: usize,
    features_off_grid: bool,
    quads: usize,
    seconds: f64,
}

/// What the command line asks of `tmesh`.
#[derive(Default)]
struct TMeshOptions {
    layout: LayoutOptions,
    traces: Option<String>,
    json: bool,
}

impl<'a> CommandLine<'a> for TMeshOptions {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        if self.layout.take(arg, rest)? {
            return Ok(());
        }
        match arg {
            "--traces" => rest.owned(arg).map(|path| self.traces = Some(path)),
            "--json" => {
                self.json = true;
                Ok(())
            }
            flag => unknown(flag),
        }
    }
}

pub(crate) fn tmesh_command(args: &[String]) -> Result<(), String> {
    let options = TMeshOptions::read(args)?;
    let layout = options.layout.build()?;
    if options.json {
        print_tmesh_json(&layout);
    } else {
        print_tmesh_text(&layout);
    }
    if let Some(path) = options.traces {
        write_traces(&path, &layout.tmesh)?;
    }
    Ok(())
}

fn print_tmesh_json(layout: &Layout) {
    let report = &layout.tmesh.report;
    println!(
        "{{\"triangles\": {}, \"map_inversions\": {}, \"features_off_grid\": {}, \"off_grid_edges\": {}, \
         \"singularities\": {}, \"traces\": {}, \"lost_traces\": {}, \"overlaps\": {}, \"nodes\": {}, \
         \"t_junctions\": {}, \"arcs\": {}, \"patches\": {}, \"rectangles\": {}, \"side_mismatch\": {:e}, \
         \"area_error\": {:e}, \"euler\": {}, \"surface_euler\": {}, \"longest_trace\": {}, \
         \"short_arcs\": {}, \"thin_patches\": {}, \"valid\": {}, \"seconds\": {}}}",
        layout.triangles,
        report.map_inversions,
        layout.features_off_grid,
        report.off_grid_edges,
        report.singularities,
        report.traces,
        report.lost_traces,
        report.overlaps,
        report.nodes,
        report.t_junctions,
        report.arcs,
        report.patches,
        report.rectangles,
        report.side_mismatch,
        report.area_error,
        report.euler,
        report.surface_euler,
        report.longest_trace,
        report.short_arcs,
        report.thin_patches,
        report.is_valid(),
        layout.seconds
    );
}

fn print_tmesh_text(layout: &Layout) {
    let report = &layout.tmesh.report;
    println!(
        "work mesh      {} triangles, {} inverted in the map, {} border or hard edges off the grid lines",
        layout.triangles, report.map_inversions, report.off_grid_edges
    );
    println!(
        "traces         {} from {} singularities, {} lost, {} overlapping, longest {:.1} quad edges",
        report.traces, report.singularities, report.lost_traces, report.overlaps, report.longest_trace
    );
    println!("graph          {} nodes ({} T-junctions), {} arcs", report.nodes, report.t_junctions, report.arcs);
    println!(
        "patches        {} of which {} rectangles; opposite sides differ by {:.2e} at most",
        report.patches, report.rectangles, report.side_mismatch
    );
    println!(
        "checks         area off by {:.2e}; nodes - arcs + patches = {} (surface: {}); {}",
        report.area_error,
        report.euler,
        report.surface_euler,
        if report.is_valid() { "valid" } else { "NOT VALID" }
    );
    println!("to quantize    {} arcs and {} patches under half a quad edge", report.short_arcs, report.thin_patches);
    for patch in layout.tmesh.patches.iter().filter(|patch| patch.sides.is_none()).take(5) {
        println!("not a rectangle {}", rim(&layout.tmesh, patch));
    }
    println!("seconds        {:.3}", layout.seconds);
}

/// What is wrong with a patch that is no rectangle: the angles round its
/// rim, in quarter turns, the kind of node at each, and a star where the
/// rim runs along a border or a hard edge.
fn rim(tmesh: &TMesh, patch: &Patch) -> String {
    let corners: Vec<String> = patch
        .boundary
        .iter()
        .zip(&patch.angles)
        .map(|(&half, angle)| {
            let arc = &tmesh.arcs[half as usize / 2];
            let kind = match tmesh.nodes[arc.nodes[1 - half as usize % 2] as usize].kind {
                NodeKind::Singularity { .. } => "s",
                NodeKind::Corner => "c",
                NodeKind::Junction => "j",
            };
            format!("{angle}{kind}{}", if arc.feature { "*" } else { "" })
        })
        .collect();
    corners.join(" ")
}

/// Writes the traces as OBJ lines.
fn write_traces(path: &str, tmesh: &TMesh) -> Result<(), String> {
    let mut text = String::new();
    let mut count = 0;
    for trace in tmesh.traces.iter().map(|trace| &trace.points) {
        for p in trace {
            text.push_str(&format!("v {} {} {}\n", p.x, p.y, p.z));
        }
        let indices: Vec<String> = (count + 1..=count + trace.len()).map(|i| i.to_string()).collect();
        text.push_str(&format!("l {}\n", indices.join(" ")));
        count += trace.len();
    }
    std::fs::write(path, text).map_err(|e| format!("{path}: {e}"))
}

/// What the command line asks of `quantize`.
#[derive(Default)]
struct QuantizeOptions {
    layout: LayoutOptions,
    request: quantization::Request,
    json: bool,
    exact_scale: bool,
}

impl<'a> CommandLine<'a> for QuantizeOptions {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        if self.layout.take(arg, rest)? {
            return Ok(());
        }
        match arg {
            "--tolerance" => rest.parsed(arg).map(|tolerance| self.request.tolerance = tolerance),
            "--keep-scale" => {
                self.exact_scale = true;
                Ok(())
            }
            "--merge-singularities" => {
                self.request.merge_singularities = true;
                Ok(())
            }
            "--json" => {
                self.json = true;
                Ok(())
            }
            flag => unknown(flag),
        }
    }
}

pub(crate) fn quantize_command(args: &[String]) -> Result<(), String> {
    let experiment = quantization::Experiment::from_env().map_err(|e| e.to_string())?;
    let mut options = QuantizeOptions::read(args)?;
    options.request.experiment = experiment;
    let Layout { tmesh, quads, .. } = options.layout.build()?;
    if !tmesh.report.is_valid() {
        return Err("the T-mesh is not a valid partition into rectangles".into());
    }
    options.request.quads = (!options.exact_scale).then_some(quads);

    let start = std::time::Instant::now();
    let quantized = quantization::create(quantization::Kind::WalkCancelling)
        .quantize(&tmesh, &options.request)
        .map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();

    let report = &quantized.report;
    if options.json {
        print_quantized_json(report, tmesh.patches.len(), quads, seconds);
    } else {
        print_quantized_text(report, tmesh.patches.len(), quads, seconds);
    }
    Ok(())
}

fn print_quantized_json(report: &quantization::Report, patches: usize, quads: usize, seconds: f64) {
    println!(
        "{{\"arcs\": {}, \"patches\": {}, \"target\": {}, \"quads\": {}, \"budget_error\": {}, \"scale\": {}, \
         \"zero_arcs\": {}, \"collapsed_patches\": {}, \"held_arcs\": {}, \"deviation_mean\": {}, \
         \"deviation_max\": {}, \"balanced\": {}, \"separated\": {}, \"moves\": {}, \"seconds\": {}}}",
        report.arcs,
        patches,
        quads,
        report.quads,
        report.budget_error.map_or("null".to_string(), |error| error.to_string()),
        report.scale,
        report.zero_arcs,
        report.collapsed_patches,
        report.held_arcs,
        report.deviation_mean,
        report.deviation_max,
        report.balanced,
        report.separated,
        report.moves,
        seconds
    );
}

fn print_quantized_text(report: &quantization::Report, patches: usize, quads: usize, seconds: f64) {
    println!("t-mesh         {} arcs, {} patches", report.arcs, patches);
    match report.budget_error {
        Some(error) => println!(
            "quads          {} for {} asked ({:+.1} %), real lengths scaled by {:.3}",
            report.quads,
            quads,
            100.0 * error * if report.quads < quads { -1.0 } else { 1.0 },
            report.scale
        ),
        None => println!("quads          {} at the scale of the T-mesh ({} asked)", report.quads, quads),
    }
    println!(
        "closed up      {} arcs of length zero, {} patches without area; {} arcs held open",
        report.zero_arcs, report.collapsed_patches, report.held_arcs
    );
    println!(
        "deviation      mean {:.3}, worst {:.2} quad edges from the scaled real lengths",
        report.deviation_mean, report.deviation_max
    );
    println!(
        "checks         opposite sides {}; structure {}",
        if report.balanced { "equal" } else { "NOT EQUAL" },
        if report.separated { "intact" } else { "NOT INTACT" }
    );
    println!("seconds        {seconds:.3} ({} improving moves)", report.moves);
}
