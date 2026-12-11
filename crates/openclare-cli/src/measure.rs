//! `openclare measure`, `detail` and `layout`: measures of a quad mesh.

use openclare::mesh::obj;
use openclare::metrics::{DETAIL_SAMPLES, LoopKind, Metrics, layout, level_detail, measure_with_creases};

use crate::arguments::{Arguments, CommandLine, unknown};
use crate::{print_reflection, read_creases};

pub(crate) fn layout_command(args: &[String]) -> Result<(), String> {
    let [quads] = args else {
        return Err("layout takes the mesh to read".into());
    };
    let mesh = obj::read_obj_poly(quads).map_err(|e| format!("{quads}: {e}"))?;
    let layout = layout(&mesh);
    let list = |items: Vec<String>| items.join(", ");
    let poles = list(layout.poles.iter().map(|(v, valence)| format!("[{v}, {valence}]")).collect());
    let edges = |kind: LoopKind| match &layout.edges {
        Some(edges) => {
            let pairs = edges.iter().filter(|(_, k)| *k == kind).map(|([a, b], _)| format!("{a}, {b}")).collect();
            format!("[{}]", list(pairs))
        }
        None => "null".into(),
    };
    let loops = layout.loops.map_or("null".into(), |[closed, spiral, open, border]| {
        format!("{{\"closed\": {closed}, \"spiral\": {spiral}, \"open\": {open}, \"border\": {border}}}")
    });
    println!(
        "{{\"poles\": [{poles}], \"loops\": {loops}, \"closed\": {}, \"spiral\": {}, \"open\": {}, \"border\": {}}}",
        edges(LoopKind::Closed),
        edges(LoopKind::Spiral),
        edges(LoopKind::Open),
        edges(LoopKind::Border),
    );
    Ok(())
}

/// What the command line asks of `measure`.
#[derive(Default)]
struct MeasureOptions<'a> {
    target: Option<usize>,
    creases: Option<&'a str>,
    json: bool,
    paths: Vec<&'a str>,
}

impl<'a> CommandLine<'a> for MeasureOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--target" => rest.parsed(arg).map(|target| self.target = Some(target)),
            "--creases" => rest.value(arg).map(|path| self.creases = Some(path)),
            "--json" => {
                self.json = true;
                Ok(())
            }
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

pub(crate) fn measure_command(args: &[String]) -> Result<(), String> {
    let options = MeasureOptions::read(args)?;
    let [source, quads] = options.paths[..] else {
        return Err("measure takes the source mesh and the mesh to measure".into());
    };
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mesh = obj::read_obj_poly(quads).map_err(|e| format!("{quads}: {e}"))?;
    let creases = match options.creases {
        Some(path) => Some(read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?),
        None => None,
    };
    let m = measure_with_creases(&source, &mesh, options.target, creases.as_deref());
    if options.json {
        println!("{}", m.to_json());
    } else {
        print_measures(&m);
    }
    Ok(())
}

fn print_measures(m: &Metrics) {
    let optional = |value: Option<String>| value.unwrap_or_else(|| "n/a".into());
    println!("validity     {}", if m.is_valid() { "ok" } else { "FAILED" });
    println!(
        "             {} faces ({} quads), {} non-manifold edges, {} misoriented, {} inverted, {} degenerate",
        m.faces, m.quads, m.non_manifold_edges, m.misoriented_edges, m.inverted_faces, m.degenerate_faces,
    );
    println!(
        "             {} boundary edges (source {}), {} components (source {})",
        m.boundary_edges, m.source_boundary_edges, m.components, m.source_components,
    );
    println!(
        "             {} inner vertices of valence 2, {} of valence over 6",
        m.valence_2_vertices, m.valence_over_6_vertices,
    );
    println!(
        "irregular    {} vertices, topological minimum {}, excess {}",
        m.irregular_vertices,
        optional(m.topological_minimum.map(|n| n.to_string())),
        optional(m.irregular_excess().map(|n| n.to_string())),
    );
    println!("structure    {} base complex patches", optional(m.base_complex_patches.map(|n| n.to_string())));
    println!("alignment    {}", optional(m.alignment.map(|a| format!("{a:.2} deg (0 perfect, 22.5 random)"))));
    println!(
        "quad shape   angle deviation {:.2} deg mean, {:.2} p95; aspect {:.3} mean, {:.3} p95; area variation {:.3}",
        m.angle_deviation_mean, m.angle_deviation_p95, m.aspect_mean, m.aspect_p95, m.area_variation,
    );
    println!("fidelity     Hausdorff {:.5}, mean {:.6} (of the bounding diagonal)", m.hausdorff, m.mean_distance);
    println!(
        "volume       {} of the source; thin parts ({:.1} % of the source): {}",
        optional(m.volume_ratio.map(|ratio| format!("{:.1} %", 100.0 * ratio))),
        100.0 * m.thin_share,
        optional(m.thin_distance.map(|distance| format!("{distance:.3} quad edges away on average"))),
    );
    println!(
        "             {} quads round those that are not sheets (median), {} round all but a twentieth",
        optional(m.thin_quads_around.map(|n| format!("{n:.1}"))),
        optional(m.thin_quads_around_low.map(|n| format!("{n:.1}"))),
    );
    println!(
        "sharp edges  {:.1} quad edges in {} chains; {}",
        m.feature_edges_length,
        m.feature_chains,
        optional(m.feature_edges_kept.map(|kept| format!("{:.1} % kept", 100.0 * kept))),
    );
    println!("budget       {}", optional(m.budget_error.map(|e| format!("{:.1} % off target", 100.0 * e))));
    print_reflection(&m.reflection);
}

/// What the command line asks of `detail`.
struct DetailOptions<'a> {
    samples: usize,
    seed: u64,
    json: bool,
    paths: Vec<&'a str>,
}

impl Default for DetailOptions<'_> {
    fn default() -> Self {
        Self { samples: DETAIL_SAMPLES, seed: 1, json: false, paths: Vec::new() }
    }
}

impl<'a> CommandLine<'a> for DetailOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--samples" => rest.parsed(arg).map(|samples| self.samples = samples),
            "--seed" => rest.parsed(arg).map(|seed| self.seed = seed),
            "--json" => {
                self.json = true;
                Ok(())
            }
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

pub(crate) fn detail_command(args: &[String]) -> Result<(), String> {
    let options = DetailOptions::read(args)?;
    let [source, level] = options.paths[..] else {
        return Err("detail takes the source mesh and the level to measure".into());
    };
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mesh = obj::read_obj_poly(level).map_err(|e| format!("{level}: {e}"))?;
    let detail = level_detail(&source, &mesh, options.samples, options.seed);
    if options.json {
        println!("{}", detail.to_json());
        return Ok(());
    }
    println!(
        "missing      p99 {:.4} %, p99.9 {:.4} %, median {:.4} % of the diagonal, from {} points on the source",
        detail.missing_p99, detail.missing_p999, detail.missing_p50, detail.samples
    );
    println!(
        "stretched    {} edges over 4 times the median ({:.4} % of the diagonal), longest {:.1} times",
        detail.stretched, detail.median_edge, detail.longest_over_median
    );
    Ok(())
}
