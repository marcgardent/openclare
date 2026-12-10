//! One stage of the chain at a time: `preprocess`, `field`, `parametrize`, `tmesh` and `quantize`.

use openclare::PolyMesh;
use openclare::crossfield;
use openclare::math::{Vec3, tangent_frame};
use openclare::mesh::{Topology, obj};
use openclare::metrics::measure;
use openclare::parametrization;
use openclare::preprocess;
use openclare::quantization;
use openclare::singularity;
use openclare::tmesh::TMesh;

use crate::parse;

pub(crate) fn preprocess_command(args: &[String]) -> Result<(), String> {
    let mut request = preprocess::Request::default();
    let mut kind = preprocess::Kind::Isotropic;
    let mut paths = Vec::new();
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = |name: &str| args.next().ok_or(format!("{name} expects a value"));
        match arg.as_str() {
            "--kind" => kind = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--triangles" => request.triangles = parse(arg, value(arg)?)?,
            "--crease-angle" => request.crease_angle = Some(parse(arg, value(arg)?)?),
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [input, output] = paths[..] else {
        return Err("preprocess takes an input and an output path".into());
    };

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let before = preprocess::quality(&source);
    let start = std::time::Instant::now();
    let work = preprocess::create(kind).preprocess(&source, &request).map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();
    obj::write_obj_tri(output, &work.mesh).map_err(|e| format!("{output}: {e}"))?;

    let after = preprocess::quality(&work.mesh);
    let as_polygons = PolyMesh {
        positions: work.mesh.positions.clone(),
        faces: work.mesh.triangles.iter().map(|t| t.to_vec()).collect(),
    };
    let m = measure(&source, &as_polygons, None);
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
    Ok(())
}

pub(crate) fn field_command(args: &[String]) -> Result<(), String> {
    let mut work_request = preprocess::Request { triangles: 50_000, ..Default::default() };
    let mut request = crossfield::Request::default();
    let mut kind = crossfield::Kind::Power;
    let (mut crosses, mut quads, mut paths) = (None, None::<usize>, Vec::new());
    let (mut simplify, mut tolerance) = (None::<f64>, singularity::Request::default().tolerance);
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = |name: &str| args.next().ok_or(format!("{name} expects a value"));
        match arg.as_str() {
            "--kind" => kind = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--triangles" => work_request.triangles = parse(arg, value(arg)?)?,
            "--alignment" => request.alignment = parse(arg, value(arg)?)?,
            "--scale" => work_request.curvature_scale = Some(parse(arg, value(arg)?)?),
            "--quads" => quads = Some(parse(arg, value(arg)?)?),
            "--crease-angle" => work_request.crease_angle = Some(parse(arg, value(arg)?)?),
            "--crosses" => crosses = Some(value(arg)?.clone()),
            "--simplify" => simplify = Some(parse(arg, value(arg)?)?),
            "--tolerance" => tolerance = parse(arg, value(arg)?)?,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [input] = paths[..] else {
        return Err("field takes one input path".into());
    };

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    if let Some(quads) = quads.filter(|&n| n > 0) {
        work_request.curvature_scale = Some((source.surface_area() / quads as f64).sqrt());
    }
    let work = preprocess::create(preprocess::Kind::Isotropic)
        .preprocess(&source, &work_request)
        .map_err(|e| e.to_string())?;
    let start = std::time::Instant::now();
    let mut field = crossfield::create(kind).solve(&work, &request).map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();

    let mut simplification = None;
    if let Some(quad_edges) = simplify {
        let quad_edge = work_request.curvature_scale.ok_or("--simplify needs --quads or --scale")?;
        let optimizer = singularity::create(singularity::Kind::PairCancellation);
        let options = singularity::Request {
            alignment: request.alignment,
            tolerance,
            reach: Some(quad_edges * quad_edge),
            ..Default::default()
        };
        let start = std::time::Instant::now();
        let (simplified, report) = optimizer.optimize(&work, &field, &options).map_err(|e| e.to_string())?;
        let frames = crossfield::FaceFrames::build(&work.mesh, &Topology::build(&work.mesh));
        let before = crossfield::alignment_error(&work, &frames, &field);
        simplification = Some((report, before, start.elapsed().as_secs_f64()));
        field = simplified;
    }

    let frames = crossfield::FaceFrames::build(&work.mesh, &Topology::build(&work.mesh));
    let (positive, negative, other) = field.singularities();
    println!("work mesh      {} triangles, {} feature edges", work.mesh.triangles.len(), work.feature_edges.len());
    println!("singularities  {} (+1/4: {positive}, -1/4: {negative}, other: {other})", positive + negative + other);
    println!("total index    {} quarter turns", field.total_index());
    match crossfield::alignment_error(&work, &frames, &field) {
        Some(error) => println!("alignment      {error:.2} deg (0 perfect, 22.5 random)"),
        None => println!("alignment      n/a"),
    }
    println!("seconds        {seconds:.3}");
    if let Some((report, alignment_before, seconds)) = simplification {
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

    if let Some(path) = crosses {
        obj::write_obj_poly(&path, &field_as_crosses(&work, &frames, &field)).map_err(|e| format!("{path}: {e}"))?;
    }
    Ok(())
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

pub(crate) fn parametrize_command(args: &[String]) -> Result<(), String> {
    let mut work_request = preprocess::Request { triangles: 50_000, ..Default::default() };
    let mut field_request = crossfield::Request::default();
    let (mut quads, mut simplify, mut rounds, mut paths) = (None::<usize>, None::<f64>, 40usize, Vec::new());
    let mut kind = parametrization::Kind::Seamless;
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = |name: &str| args.next().ok_or(format!("{name} expects a value"));
        match arg.as_str() {
            "--quads" => quads = Some(parse(arg, value(arg)?)?),
            "--triangles" => work_request.triangles = parse(arg, value(arg)?)?,
            "--alignment" => field_request.alignment = parse(arg, value(arg)?)?,
            "--simplify" => simplify = Some(parse(arg, value(arg)?)?),
            "--crease-angle" => work_request.crease_angle = Some(parse(arg, value(arg)?)?),
            "--rounds" => rounds = parse(arg, value(arg)?)?,
            "--kind" => kind = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [input] = paths[..] else {
        return Err("parametrize takes one input path".into());
    };
    let quads = quads.filter(|&n| n > 0).ok_or("parametrize needs --quads")?;

    let source = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let edge_length = (source.surface_area() / quads as f64).sqrt();
    work_request.curvature_scale = Some(edge_length);
    let work = preprocess::create(preprocess::Kind::Isotropic)
        .preprocess(&source, &work_request)
        .map_err(|e| e.to_string())?;
    let mut field =
        crossfield::create(crossfield::Kind::Power).solve(&work, &field_request).map_err(|e| e.to_string())?;
    if let Some(quad_edges) = simplify {
        let options = singularity::Request {
            alignment: field_request.alignment,
            reach: Some(quad_edges * edge_length),
            ..Default::default()
        };
        field = singularity::create(singularity::Kind::PairCancellation)
            .optimize(&work, &field, &options)
            .map_err(|e| e.to_string())?
            .0;
    }
    let (positive, negative, other) = field.singularities();

    let start = std::time::Instant::now();
    let request = parametrization::Request { edge_length, stiffening_rounds: rounds, draft: false };
    let map = parametrization::create(kind).parametrize(&work, &field, &request).map_err(|e| e.to_string())?;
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
struct LayoutOptions {
    input: Option<String>,
    quads: Option<usize>,
    work: preprocess::Request<'static>,
    field: crossfield::Request,
    simplify: Option<f64>,
    rounds: usize,
}

impl LayoutOptions {
    fn new() -> Self {
        Self {
            input: None,
            quads: None,
            work: preprocess::Request { triangles: 50_000, ..Default::default() },
            field: crossfield::Request::default(),
            simplify: None,
            rounds: 40,
        }
    }

    /// Takes `arg` if it is one of these options. Returns whether it was.
    fn take(&mut self, arg: &str, args: &mut std::slice::Iter<String>) -> Result<bool, String> {
        let mut value = || args.next().ok_or(format!("{arg} expects a value"));
        match arg {
            "--quads" => self.quads = Some(parse(arg, value()?)?),
            "--triangles" => self.work.triangles = parse(arg, value()?)?,
            "--alignment" => self.field.alignment = parse(arg, value()?)?,
            "--simplify" => self.simplify = Some(parse(arg, value()?)?),
            "--crease-angle" => self.work.crease_angle = Some(parse(arg, value()?)?),
            "--rounds" => self.rounds = parse(arg, value()?)?,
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
        let quads = self.quads.filter(|&n| n > 0).ok_or("--quads is required")?;
        let source = obj::read_obj(&input).map_err(|e| format!("{input}: {e}"))?;
        let edge_length = (source.surface_area() / quads as f64).sqrt();
        self.work.curvature_scale = Some(edge_length);
        let work = preprocess::create(preprocess::Kind::Isotropic)
            .preprocess(&source, &self.work)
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
        let request = parametrization::Request { edge_length, stiffening_rounds: self.rounds, draft: false };
        let map = parametrization::create(parametrization::Kind::Seamless)
            .parametrize(&work, &field, &request)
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

pub(crate) fn tmesh_command(args: &[String]) -> Result<(), String> {
    let mut options = LayoutOptions::new();
    let (mut traces_path, mut json) = (None, false);
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        if options.take(arg, &mut args)? {
            continue;
        }
        match arg.as_str() {
            "--traces" => traces_path = Some(args.next().ok_or("--traces expects a value")?.clone()),
            "--json" => json = true,
            flag => return Err(format!("unknown option '{flag}'")),
        }
    }
    let Layout { tmesh, triangles, features_off_grid, seconds, .. } = options.build()?;

    let report = &tmesh.report;
    if json {
        println!(
            "{{\"triangles\": {}, \"map_inversions\": {}, \"features_off_grid\": {}, \"off_grid_edges\": {}, \
             \"singularities\": {}, \"traces\": {}, \"lost_traces\": {}, \"overlaps\": {}, \"nodes\": {}, \
             \"t_junctions\": {}, \"arcs\": {}, \"patches\": {}, \"rectangles\": {}, \"side_mismatch\": {:e}, \
             \"area_error\": {:e}, \"euler\": {}, \"surface_euler\": {}, \"longest_trace\": {}, \
             \"short_arcs\": {}, \"thin_patches\": {}, \"valid\": {}, \"seconds\": {}}}",
            triangles,
            report.map_inversions,
            features_off_grid,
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
            seconds
        );
    } else {
        println!(
            "work mesh      {} triangles, {} inverted in the map, {} border or hard edges off the grid lines",
            triangles, report.map_inversions, report.off_grid_edges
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
        println!(
            "to quantize    {} arcs and {} patches under half a quad edge",
            report.short_arcs, report.thin_patches
        );
        // What is wrong with the patches that are no rectangles: the angles
        // round their rim, in quarter turns, the kind of node at each, and a
        // star where the rim runs along a border or a hard edge.
        for patch in tmesh.patches.iter().filter(|patch| patch.sides.is_none()).take(5) {
            let rim: Vec<String> = patch
                .boundary
                .iter()
                .zip(&patch.angles)
                .map(|(&half, angle)| {
                    let arc = &tmesh.arcs[half as usize / 2];
                    let kind = match tmesh.nodes[arc.nodes[1 - half as usize % 2] as usize].kind {
                        openclare::tmesh::NodeKind::Singularity { .. } => "s",
                        openclare::tmesh::NodeKind::Corner => "c",
                        openclare::tmesh::NodeKind::Junction => "j",
                    };
                    format!("{angle}{kind}{}", if arc.feature { "*" } else { "" })
                })
                .collect();
            println!("not a rectangle {}", rim.join(" "));
        }
        println!("seconds        {seconds:.3}");
    }

    if let Some(path) = traces_path {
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
        std::fs::write(&path, text).map_err(|e| format!("{path}: {e}"))?;
    }
    Ok(())
}

pub(crate) fn quantize_command(args: &[String]) -> Result<(), String> {
    let mut options = LayoutOptions::new();
    let experiment = quantization::Experiment::from_env().map_err(|e| e.to_string())?;
    let mut request = quantization::Request { experiment, ..Default::default() };
    let (mut json, mut exact_scale) = (false, false);
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        if options.take(arg, &mut args)? {
            continue;
        }
        match arg.as_str() {
            "--tolerance" => request.tolerance = parse(arg, args.next().ok_or("--tolerance expects a value")?)?,
            "--keep-scale" => exact_scale = true,
            "--merge-singularities" => request.merge_singularities = true,
            "--json" => json = true,
            flag => return Err(format!("unknown option '{flag}'")),
        }
    }
    let Layout { tmesh, quads, .. } = options.build()?;
    if !tmesh.report.is_valid() {
        return Err("the T-mesh is not a valid partition into rectangles".into());
    }
    request.quads = (!exact_scale).then_some(quads);

    let start = std::time::Instant::now();
    let quantized = quantization::create(quantization::Kind::WalkCancelling)
        .quantize(&tmesh, &request)
        .map_err(|e| e.to_string())?;
    let seconds = start.elapsed().as_secs_f64();

    let report = &quantized.report;
    if json {
        println!(
            "{{\"arcs\": {}, \"patches\": {}, \"target\": {}, \"quads\": {}, \"budget_error\": {}, \"scale\": {}, \
             \"zero_arcs\": {}, \"collapsed_patches\": {}, \"held_arcs\": {}, \"deviation_mean\": {}, \
             \"deviation_max\": {}, \"balanced\": {}, \"separated\": {}, \"moves\": {}, \"seconds\": {}}}",
            report.arcs,
            tmesh.patches.len(),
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
    } else {
        println!("t-mesh         {} arcs, {} patches", report.arcs, tmesh.patches.len());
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
    Ok(())
}
