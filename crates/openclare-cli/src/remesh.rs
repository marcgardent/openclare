//! `openclare remesh`: the whole chain, from a triangle mesh and the files
//! that guide it to a quad mesh and what the run says about it.

use std::collections::{BTreeMap, BTreeSet};

use openclare::config::{Faces, Quality, RemeshConfig};
use openclare::mesh::obj;
use openclare::quantization;
use openclare::{Error, GuideCurve, Guides, ImposedPole, Method, PolyMesh, Report, TriMesh};

use crate::arguments::{Arguments, parse, unknown};

/// The options that set one setting of the configuration, with the name of
/// that setting in a configuration file.
const SETTING_OPTIONS: &[(&str, &str)] = &[
    ("--method", "method"),
    ("--quads", "quads"),
    ("--edge-length", "edge_length"),
    ("--largest", "largest_quad"),
    ("--smallest", "smallest_quad"),
    ("--most-quads", "most_quads"),
    ("--alignment", "alignment"),
    ("--singularity-reach", "singularity_reach"),
    ("--singularity-tolerance", "singularity_tolerance"),
    ("--edge-angle", "edge_angle"),
    ("--crease-angle", "crease_angle"),
    ("--adaptivity", "adaptivity"),
    ("--quads-a-turn", "quads_a_turn"),
    ("--quads-around", "quads_around"),
    ("--volume-fit", "volume_fit"),
    ("--fitter", "fitter"),
    ("--faces", "faces"),
    ("--density-contrast", "density_contrast"),
    ("--skip-pieces-under", "skip_pieces_under"),
    ("--quality", "quality"),
    ("--slow-time-limit", "slow_time_limit"),
    ("--slow-work-limit", "slow_work_limit"),
    ("--seed", "seed"),
    ("--symmetry", "symmetry"),
];

/// The environment variables that set a setting, for scripts that run the
/// same command line on every engine. (Experiment.) The options given on the
/// command line still win.
const SETTING_VARIABLES: &[(&str, &str)] =
    &[("OPENCLARE_QUALITY", "quality"), ("OPENCLARE_SLOW_WORK_LIMIT", "slow_work_limit")];

pub(crate) fn run(args: &[String]) -> Result<(), String> {
    let mut options = Options::parse(args)?;
    inject_ring_selector(&mut options.config)?;
    if let Some(name) = &options.chain {
        options.config.chain = Some(chain_named(name)?);
    }
    if options.record.is_some() && !cfg!(feature = "rerun") {
        return Err("this build cannot record: build it with `cargo build --release --features rerun`".into());
    }
    if let Some(path) = &options.save_config {
        std::fs::write(path, options.config.to_text()).map_err(|e| format!("{path}: {e}"))?;
    }
    let [input, output] = &options.paths[..] else {
        return Err("remesh takes an input and an output path".into());
    };
    let mesh = read_input(input, &options.config)?;
    let files = GuideFiles::read(&options)?;
    let start = std::time::Instant::now();
    let forms = forms_of(&options, &mesh)?;
    let (result, report) = remesh_with(&options, &mesh, forms.as_ref(), &files.guides())?;
    // By the clock: the stages of pieces meshed at the same time add up to
    // more than the time the run took.
    let seconds = start.elapsed().as_secs_f64();
    obj::write_obj_poly(output, &result).map_err(|e| format!("{output}: {e}"))?;
    tell(&report, &options, &files, output)?;
    println!("seconds  {seconds:.3}");
    Ok(())
}

/// What the command line asks of `remesh`.
struct Options {
    config: RemeshConfig,
    paths: Vec<String>,
    save_config: Option<String>,
    density: Option<String>,
    curves: Option<String>,
    groups: Option<String>,
    poles: Option<String>,
    poles_out: Option<String>,
    creases_out: Option<String>,
    record: Option<String>,
    record_still: Option<String>,
    /// The chain `--chain` names, given to the engine in place of the one
    /// the configuration says.
    chain: Option<String>,
    /// `--detail-size`, as given: a length, or a share of the diagonal of
    /// the box round the input ending in `%`.
    detail_size: Option<String>,
    notes: bool,
}

/// The options that only set a setting: each with the line it writes.
const SWITCHES: &[(&str, &str, &str)] = &[
    ("--no-close-loops", "close_loops", "false"),
    ("--draft", "draft", "true"),
    ("--merge-singularities", "merge_singularities", "true"),
    ("--no-group-lines", "group_lines", "false"),
];

impl Options {
    fn parse(args: &[String]) -> Result<Self, String> {
        let mut options = Options {
            config: starting_config(args)?,
            paths: Vec::new(),
            save_config: None,
            density: None,
            curves: None,
            groups: None,
            poles: None,
            poles_out: None,
            creases_out: None,
            record: None,
            record_still: None,
            chain: None,
            detail_size: None,
            notes: false,
        };
        let mut settings = SettingLines::from_environment();
        let mut rest = Arguments::new(args);
        while let Some(arg) = rest.next() {
            options.take(arg, &mut rest, &mut settings)?;
        }
        settings.lay_over(&mut options.config)?;
        Ok(options)
    }

    /// Takes `arg`, an option or a path, and the value it takes from
    /// `rest`; an option that sets a setting goes to `settings`.
    fn take(&mut self, arg: &str, rest: &mut Arguments, settings: &mut SettingLines) -> Result<(), String> {
        if let Some(&(_, key)) = SETTING_OPTIONS.iter().find(|(option, _)| *option == arg) {
            return settings.push(arg, key, rest.value(arg)?);
        }
        if let Some(&(_, key, value)) = SWITCHES.iter().find(|(option, ..)| *option == arg) {
            return settings.push(arg, key, value);
        }
        if let Some(path) = self.file_named(arg) {
            *path = Some(rest.owned(arg)?);
            return Ok(());
        }
        match arg {
            "--config" | "--preset" => rest.value(arg).map(drop),
            "--notes" => {
                self.notes = true;
                Ok(())
            }
            "--chain" => {
                self.chain = Some(rest.owned(arg)?);
                Ok(())
            }
            "--detail-size" => {
                self.detail_size = Some(rest.owned(arg)?);
                Ok(())
            }
            "--closing-work" => {
                let millions: f64 = rest.parsed(arg)?;
                settings.push(arg, "closing_work", &((millions.max(0.0) * 1e6) as u64).to_string())
            }
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path.to_string());
                Ok(())
            }
        }
    }

    /// Where the path given to `option` goes, if that option names a file.
    fn file_named(&mut self, option: &str) -> Option<&mut Option<String>> {
        match option {
            "--save-config" => Some(&mut self.save_config),
            "--density" => Some(&mut self.density),
            "--curves" => Some(&mut self.curves),
            "--groups" => Some(&mut self.groups),
            "--poles" => Some(&mut self.poles),
            "--poles-out" => Some(&mut self.poles_out),
            "--creases-out" => Some(&mut self.creases_out),
            "--record" => Some(&mut self.record),
            "--record-still" => Some(&mut self.record_still),
            _ => None,
        }
    }
}

/// The configuration the other options adjust: a preset or a saved file,
/// whatever its place on the command line.
fn starting_config(args: &[String]) -> Result<RemeshConfig, String> {
    let named = |name: &str| args.iter().position(|a| a == name).and_then(|i| args.get(i + 1));
    match (named("--config"), named("--preset")) {
        (Some(_), Some(_)) => Err("--config and --preset are two starting points: give one".into()),
        (Some(path), None) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            RemeshConfig::from_text(&text).map_err(|e| format!("{path}: {e}"))
        }
        (None, Some(name)) => RemeshConfig::preset(name, RemeshConfig::default().target).map_err(|e| e.to_string()),
        (None, None) => Ok(RemeshConfig::default()),
    }
}

/// Settings given outside a configuration file, written as its lines, so
/// that [`RemeshConfig::apply_text`] reads them all; each line with where it
/// comes from, to name it in an error.
#[derive(Default)]
struct SettingLines {
    lines: Vec<String>,
    origins: Vec<String>,
}

impl SettingLines {
    fn from_environment() -> Self {
        let mut settings = Self::default();
        for &(variable, key) in SETTING_VARIABLES {
            if let Some(value) = std::env::var(variable).ok().filter(|value| !value.is_empty()) {
                settings.lines.push(format!("{key} = {value}"));
                settings.origins.push(variable.to_string());
            }
        }
        settings
    }

    fn push(&mut self, origin: &str, key: &str, value: &str) -> Result<(), String> {
        if value.contains('\n') {
            return Err(format!("invalid value '{value}' for {origin}"));
        }
        self.lines.push(format!("{key} = {value}"));
        self.origins.push(origin.to_string());
        Ok(())
    }

    fn lay_over(&self, config: &mut RemeshConfig) -> Result<(), String> {
        config.apply_text(&self.lines.join("\n")).map_err(|error| match error {
            Error::Parse { line, message } => format!("{}: {message}", self.origins[line - 1]),
            other => other.to_string(),
        })
    }
}

/// Reads the mesh to remesh, and says what it is and how it will be done.
fn read_input(path: &str, config: &RemeshConfig) -> Result<TriMesh, String> {
    let mesh = obj::read_obj(path).map_err(|e| format!("{path}: {e}"))?;
    println!("input    {} vertices, {} triangles", mesh.positions.len(), mesh.triangles.len());
    openclare::quantization::slow_log(&format!("remesh {path} {:?} quality {}", config.target, config.quality));
    if config.quality == Quality::Slow {
        let work = if config.slow_work_limit > 0.0 {
            format!("{} million iterations times arcs or ", config.slow_work_limit)
        } else {
            String::new()
        };
        println!(
            "quality  slow: rings chosen by {}, each solve up to {work}{} s",
            config.ring_selector.0.name(),
            config.slow_time_limit
        );
    }
    Ok(mesh)
}

/// What the files named next to the mesh hold.
struct GuideFiles {
    density: Option<Vec<f64>>,
    curves: Vec<GuideCurve>,
    groups: Option<Vec<u32>>,
    poles: Vec<ImposedPole>,
}

impl GuideFiles {
    fn read(options: &Options) -> Result<Self, String> {
        let density = options.density.as_deref().map(read_density).transpose()?;
        if let Some(values) = &density {
            println!("density  {} painted weights, contrast {}", values.len(), options.config.density_contrast);
        }
        let curves = match &options.curves {
            Some(path) => {
                let curves = read_curves(&read_text(path)?).map_err(|e| format!("{path}: {e}"))?;
                println!("curves   {} guide curves", curves.len());
                curves
            }
            None => Vec::new(),
        };
        let groups = options.groups.as_deref().map(read_groups).transpose()?;
        if let Some(values) = &groups {
            let kinds: BTreeSet<u32> = values.iter().copied().collect();
            println!("groups   {} triangles in {} groups", values.len(), kinds.len());
        }
        let poles = match &options.poles {
            Some(path) => {
                let poles = read_poles(&read_text(path)?).map_err(|e| format!("{path}: {e}"))?;
                println!("poles    {} placed", poles.len());
                poles
            }
            None => Vec::new(),
        };
        Ok(GuideFiles { density, curves, groups, poles })
    }

    fn guides(&self) -> Guides<'_> {
        Guides {
            density: self.density.as_deref(),
            curves: &self.curves,
            groups: self.groups.as_deref(),
            lines: &[],
            held: &[],
            poles: &self.poles,
            hard: &[],
        }
    }
}

fn read_text(path: &str) -> Result<String, String> {
    std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))
}

fn read_density(path: &str) -> Result<Vec<f64>, String> {
    read_values(path, "--density")
}

fn read_groups(path: &str) -> Result<Vec<u32>, String> {
    read_values(path, "--groups")
}

/// One value per line, blank lines and lines starting with `#` left out.
fn read_values<T: std::str::FromStr>(path: &str, option: &str) -> Result<Vec<T>, String> {
    let text = read_text(path)?;
    let lines = text.lines().map(str::trim).filter(|line| !line.is_empty() && !line.starts_with('#'));
    lines.map(|line| parse(option, line)).collect::<Result<_, _>>().map_err(|e| format!("{path}: {e}"))
}

/// The forms of `mesh` at the `--detail-size` asked for, if one is: the
/// remesh is then decided on them and laid on `mesh`.
fn forms_of(options: &Options, mesh: &TriMesh) -> Result<Option<TriMesh>, String> {
    let Some(asked) = &options.detail_size else { return Ok(None) };
    let detail = match asked.strip_suffix('%') {
        Some(share) => {
            let share: f64 = parse("--detail-size", share)?;
            let (low, high) = mesh.positions.iter().fold(
                (openclare::math::Vec3::splat(f64::INFINITY), openclare::math::Vec3::splat(f64::NEG_INFINITY)),
                |(low, high), &p| (low.min(p), high.max(p)),
            );
            share / 100.0 * low.distance(high)
        }
        None => parse("--detail-size", asked)?,
    };
    if !(detail.is_finite() && detail >= 0.0) {
        return Err(format!("--detail-size: '{asked}' is not a size, 0 for none"));
    }
    if detail == 0.0 {
        return Ok(None);
    }
    let start = std::time::Instant::now();
    let forms = openclare::forms(mesh, detail, &[]).map_err(|e| e.to_string())?;
    println!(
        "forms    {} vertices, {} triangles, detail {detail:.6}, {:.3} s",
        forms.mesh.positions.len(),
        forms.mesh.triangles.len(),
        start.elapsed().as_secs_f64()
    );
    Ok(Some(forms.mesh))
}

fn remesh_with(
    options: &Options,
    mesh: &TriMesh,
    forms: Option<&TriMesh>,
    guides: &Guides,
) -> Result<(PolyMesh, Report), String> {
    let config = &options.config;
    match &options.record {
        Some(path) => remesh_recorded(path, options.record_still.as_deref(), config, mesh, forms, guides),
        None if options.notes => chain(config, mesh, forms, guides, &mut Notes),
        None => chain(config, mesh, forms, guides, &mut openclare::Silent),
    }
}

/// The chain of `config` on `mesh`, decided on `forms` if given.
fn chain(
    config: &RemeshConfig,
    mesh: &TriMesh,
    forms: Option<&TriMesh>,
    guides: &Guides,
    recorder: &mut dyn openclare::Recorder,
) -> Result<(PolyMesh, Report), String> {
    match forms {
        Some(forms) => config.remesh_on_forms(mesh, forms, guides, recorder),
        None => config.remesh_recorded(mesh, guides, recorder),
    }
    .map_err(|e| e.to_string())
}

/// Says how the run went, and writes the files asked for beside the output.
fn tell(report: &Report, options: &Options, files: &GuideFiles, output: &str) -> Result<(), String> {
    tell_fields(report);
    tell_output(report);
    if files.groups.is_some() {
        tell_groups(report, output)?;
    }
    if options.config.method == Method::Triangles {
        println!("crossing {} triangles cut through another one", report.crossing_faces);
    }
    if !files.curves.is_empty() {
        tell_curves(report, &files.curves);
    }
    if report.turned_over > 0 {
        println!("folds    {} quad(s) turned over next to a curve", report.turned_over);
    }
    if report.tip_edges_let_go > 0 {
        println!("lines    {} edges of lines let go round acute tips", report.tip_edges_let_go);
    }
    if !files.poles.is_empty() {
        tell_poles(report, files.poles.len());
    }
    if let Some(path) = &options.poles_out {
        write_poles(report, path)?;
    }
    if options.config.faces == Faces::Ngons {
        println!("flat     {} faces made of the quads of flat parts", report.merged_faces);
    }
    if let Some(path) = &options.creases_out {
        write_creases(report, path)?;
    }
    tell_sizes(report);
    tell_pieces(report);
    tell_valences_and_timings(report);
    Ok(())
}

fn tell_fields(report: &Report) {
    println!(
        "fields   {} samples, {} levels, {} feature edges, singularities +{} / -{}",
        report.working_vertices,
        report.hierarchy_levels,
        report.feature_edges,
        report.singularities.0,
        report.singularities.1,
    );
    println!(
        "work     {} slivers (smallest angle under {} deg), {} of them flat",
        report.work_slivers.thin,
        openclare::preprocess::SLIVER_ANGLE,
        report.work_slivers.flat,
    );
}

fn tell_output(report: &Report) {
    let stats = &report.stats;
    println!(
        "output   {} vertices, {} faces ({} quads, {} triangles, {} n-gons), edge length {:.4}",
        stats.vertices, stats.faces, stats.quads, stats.triangles, stats.ngons, report.edge_length,
    );
    println!(
        "quality  {} irregular vertices, {} boundary edges, {} non-manifold edges, {} open loops, {} map inversions",
        stats.irregular_vertices,
        stats.boundary_edges,
        stats.non_manifold_edges,
        report.open_loops,
        report.map_inversions,
    );
    if report.welded_vertices + report.edges_taken_apart > 0 {
        println!(
            "mended   the input had defects: {} vertices of torn borders welded, {} edges with more than two faces taken apart",
            report.welded_vertices, report.edges_taken_apart
        );
    }
}

/// Says how the faces fall in the groups, and writes the group of each face
/// next to the output, as `<output>.groups`.
fn tell_groups(report: &Report, output: &str) -> Result<(), String> {
    let mut faces: BTreeMap<u32, usize> = BTreeMap::new();
    for &group in &report.face_groups {
        *faces.entry(group).or_default() += 1;
    }
    let counts: Vec<String> = faces.iter().map(|(group, count)| format!("{group}:{count}")).collect();
    println!(
        "groups   {} edges along their borders, {} faces across a border; faces in each  {}",
        report.guide_edges.len(),
        report.faces_across_groups,
        counts.join("  ")
    );
    if report.guides_let_go > 0 {
        println!("         the borders could not be kept as lines of edges on {} piece(s)", report.guides_let_go);
        tell_line_causes(report);
    }
    if let Some(path) = output.strip_suffix(".obj") {
        let lines: Vec<String> = report.face_groups.iter().map(u32::to_string).collect();
        let path = format!("{path}.groups");
        std::fs::write(&path, lines.join("\n") + "\n").map_err(|e| format!("{path}: {e}"))?;
        println!("         written: {path}, the group of each face");
    }
    Ok(())
}

fn tell_curves(report: &Report, curves: &[GuideCurve]) {
    println!("guides   {} edges along the guide curves, {} breaks", report.guide_edges.len(), report.guide_gaps);
    if curves.iter().any(|curve| curve.sharp) {
        println!("         {} hard edges along the curves drawn as sharp", report.sharp_curve_edges.len());
    }
    if report.guides_let_go > 0 {
        println!("         could not be kept as lines of edges on {} piece(s)", report.guides_let_go);
        tell_line_causes(report);
    }
}

fn tell_line_causes(report: &Report) {
    for (cause, count) in &report.line_causes {
        println!("           {count} x {cause}");
    }
}

fn tell_poles(report: &Report, placed: usize) {
    let answered = report.poles.iter().filter(|pole| pole.imposed.is_some()).count();
    println!(
        "poles    {} of {} placed laid on the surface; {} poles in all, {} answering a placed one",
        report.poles_imposed,
        placed,
        report.poles.len(),
        answered
    );
}

/// Writes the poles of the result, in the form `--poles` reads.
fn write_poles(report: &Report, path: &str) -> Result<(), String> {
    let lines: String = report
        .poles
        .iter()
        .map(|pole| format!("{} {} {} {}\n", pole.position.x, pole.position.y, pole.position.z, pole.valence))
        .collect();
    std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    println!("         written: {path}, {} poles", report.poles.len());
    Ok(())
}

/// Writes the edges to keep sharp under subdivision: two vertices, numbered
/// as in the output, and a weight.
fn write_creases(report: &Report, path: &str) -> Result<(), String> {
    let lines: String =
        report.creases.iter().map(|([a, b], weight)| format!("{} {} {weight}\n", a + 1, b + 1)).collect();
    std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    println!("         written: {path}, {} creases", report.creases.len());
    Ok(())
}

fn tell_sizes(report: &Report) {
    if report.quads_wanted > 0.0 {
        println!(
            "sizes    quads from {:.4} to {:.4}: the shape calls for {:.0} of them; {:.1} % of it would call for smaller",
            report.smallest_edge,
            report.largest_edge,
            report.quads_wanted,
            100.0 * report.below_smallest
        );
    }
}

fn tell_pieces(report: &Report) {
    if report.pieces > 1 {
        println!(
            "pieces   {} separate pieces, {} through the integer-grid chain, {} not meshed, {} left out as too small",
            report.pieces, report.pieces_fell_back, report.pieces_failed, report.pieces_skipped
        );
    } else if report.fell_back {
        println!("note     the integer-grid chain did the job");
    }
    if report.pieces_boxed > 0 {
        println!(
            "boxed    {} piece(s) smaller than a quad that could not be meshed: their bounding boxes stand for them",
            report.pieces_boxed
        );
    }
    if report.thin_pieces > 0 {
        println!(
            "thin     {} piece(s) thin all along, given {} quads of the others to keep their shape",
            report.thin_pieces, report.quads_for_thin_pieces
        );
    }
    for (cause, count) in &report.fallback_causes {
        println!("         {count} x {cause}");
    }
    if report.off_the_plane > 0 {
        println!(
            "symmetry {} vertices put on the plane from more than half a quad away: the line on it was let \
             go, and the half is cut across its quads",
            report.off_the_plane
        );
    }
}

fn tell_valences_and_timings(report: &Report) {
    let valences: Vec<String> = report.stats.valences.iter().map(|(v, n)| format!("{v}:{n}")).collect();
    println!("valence  {}", valences.join("  "));
    let timings: Vec<String> =
        report.timings.iter().map(|(stage, t)| format!("{stage} {:.0} ms", t.as_secs_f64() * 1e3)).collect();
    let summed = if report.pieces > 1 { " (summed over the pieces)" } else { "" };
    println!("timing   {}{summed}", timings.join(", "));
}

/// Guide curves from text: one point per line as `x y z`; a blank line ends
/// a curve; a line `closed` says the curve it is in joins its first point,
/// a line `sharp` that the edges along it are hard edges of the result. A
/// curve of a single point is an error: it goes nowhere.
fn read_curves(text: &str) -> Result<Vec<GuideCurve>, String> {
    let mut curves = vec![GuideCurve::default()];
    // The line each curve has its last point on.
    let mut last_line = vec![0];
    for (number, line) in text.lines().enumerate() {
        let line = line.trim();
        let current = curves.last_mut().expect("never empty");
        if line.is_empty() {
            if !current.points.is_empty() {
                curves.push(GuideCurve::default());
                last_line.push(0);
            }
        } else if line == "closed" {
            current.closed = true;
        } else if line == "sharp" {
            current.sharp = true;
        } else if line == "free" {
            current.free = true;
        } else if !line.starts_with('#') {
            let numbers: Vec<f64> = line
                .split_whitespace()
                .map(str::parse)
                .collect::<Result<_, _>>()
                .map_err(|_| format!("line {}: '{line}' is not a point", number + 1))?;
            let [x, y, z] = numbers[..] else {
                return Err(format!("line {}: a point is three numbers", number + 1));
            };
            current.points.push(openclare::math::Vec3::new(x, y, z));
            *last_line.last_mut().expect("never empty") = number + 1;
        }
    }
    if let Some(alone) = curves.iter().position(|curve| curve.points.len() == 1) {
        return Err(format!("line {}: a curve of a single point", last_line[alone]));
    }
    curves.retain(|curve| !curve.points.is_empty());
    Ok(curves)
}

/// Poles from text: one per line as `x y z valence`, the valence 3 or 5.
fn read_poles(text: &str) -> Result<Vec<ImposedPole>, String> {
    let lines = text.lines().map(str::trim).enumerate().filter(|(_, line)| !line.is_empty() && !line.starts_with('#'));
    lines
        .map(|(number, line)| {
            let numbers: Vec<f64> = line
                .split_whitespace()
                .map(str::parse)
                .collect::<Result<_, _>>()
                .map_err(|_| format!("line {}: '{line}' is not a pole", number + 1))?;
            match numbers[..] {
                [x, y, z, valence] if valence == 3.0 || valence == 5.0 => {
                    Ok(ImposedPole { position: openclare::math::Vec3::new(x, y, z), valence: valence as u8 })
                }
                _ => Err(format!("line {}: a pole is x y z and a valence of 3 or 5", number + 1)),
            }
        })
        .collect()
}

/// The recorder that prints what the stages remark on, and keeps nothing
/// else: why a piece went to the other chain, what the map folded on.
struct Notes;

impl openclare::recorder::Recorder for Notes {
    fn record(&mut self, path: &str, shape: openclare::recorder::Shape<'_>) {
        if let openclare::recorder::Shape::Note(text) = shape {
            println!("note     {}: {text}", path.strip_prefix("notes/").unwrap_or(path));
        }
    }
}

/// Runs the chain while recording what its stages make to the file at
/// `path`. The recording is kept even if the chain fails: that is when it
/// is most worth a look.
#[cfg(feature = "rerun")]
fn remesh_recorded(
    path: &str,
    still: Option<&str>,
    config: &RemeshConfig,
    mesh: &openclare::TriMesh,
    forms: Option<&openclare::TriMesh>,
    guides: &Guides,
) -> Result<(openclare::PolyMesh, openclare::Report), String> {
    let mut recorder = match still {
        Some(stage) => openclare_rerun::RerunRecorder::create_still(std::path::Path::new(path), stage)?,
        None => openclare_rerun::RerunRecorder::create(std::path::Path::new(path))?,
    };
    let done = chain(config, mesh, forms, guides, &mut recorder);
    recorder.finish()?;
    println!("recorded {path}");
    done
}

#[cfg(not(feature = "rerun"))]
fn remesh_recorded(
    _: &str,
    _: Option<&str>,
    _: &RemeshConfig,
    _: &openclare::TriMesh,
    _: Option<&openclare::TriMesh>,
    _: &Guides,
) -> Result<(openclare::PolyMesh, openclare::Report), String> {
    Err("this build cannot record".into())
}

/// The exact solver of the slow quality, handed to the engine, which has
/// none of its own.
#[cfg(feature = "highs")]
fn inject_ring_selector(config: &mut RemeshConfig) -> Result<(), String> {
    if config.quality == Quality::Slow {
        config.ring_selector = quantization::Selector::new(openclare_highs::HighsSelector::default());
    }
    Ok(())
}

#[cfg(not(feature = "highs"))]
fn inject_ring_selector(config: &mut RemeshConfig) -> Result<(), String> {
    if config.quality == Quality::Slow {
        return Err("this build has no exact solver for --quality slow: build it with the `highs` feature".into());
    }
    Ok(())
}

/// The chain named `name`, built outside the engine and handed to it.
fn chain_named(name: &str) -> Result<openclare::remesher::Chain, String> {
    match name {
        #[cfg(feature = "slices")]
        openclare_slices::NAME => Ok(openclare::remesher::Chain::new(openclare_slices::Slices::default())),
        #[cfg(not(feature = "slices"))]
        "slices" => Err("this build has no chain by slices: build it with the `slices` feature".into()),
        other => Err(format!("--chain: no chain named '{other}' (slices)")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn options(line: &str) -> Result<Options, String> {
        let args: Vec<String> = line.split_whitespace().map(String::from).collect();
        Options::parse(&args)
    }

    #[test]
    fn the_options_set_what_a_configuration_file_sets() {
        let given = options(
            "in.obj out.obj --preset hard-surface --quads 4000 --alignment 0.3 --crease-angle none \
             --symmetry x --seed 7 --no-close-loops --merge-singularities --no-group-lines --closing-work 2.5",
        )
        .unwrap();
        let mut expected = RemeshConfig::preset("hard-surface", RemeshConfig::default().target).unwrap();
        expected
            .apply_text(
                "quads = 4000\nalignment = 0.3\ncrease_angle = none\nsymmetry = x\nseed = 7\n\
                 close_loops = false\nmerge_singularities = true\ngroup_lines = false\nclosing_work = 2500000\n",
            )
            .unwrap();
        assert_eq!(given.config, expected);
        assert_eq!(given.paths, ["in.obj", "out.obj"]);
    }

    #[test]
    fn every_setting_option_names_a_setting_of_the_file() {
        for (option, key) in SETTING_OPTIONS {
            let error = RemeshConfig::default().apply_text(&format!("{key} = ?")).unwrap_err().to_string();
            assert!(!error.contains("unknown setting"), "{option}: {error}");
        }
    }

    #[test]
    fn a_wrong_value_is_reported_with_its_option() {
        let error = options("in.obj out.obj --alignment much").err().unwrap();
        assert!(error.starts_with("--alignment: "), "{error}");
        let error = options("in.obj out.obj --smallest 0.1 --largest 1").err().unwrap();
        assert!(error.starts_with("--smallest: "), "{error}");
        assert!(options("in.obj out.obj --quads").err().unwrap().contains("--quads expects a value"));
        assert!(options("in.obj out.obj --config a --preset organic").is_err());
    }

    #[test]
    fn a_curve_of_one_point_is_an_error() {
        let error = read_curves("0 0 0\n1 0 0\n\n# alone\n2 0 0\nclosed\n").unwrap_err();
        assert_eq!(error, "line 5: a curve of a single point");
        let curves = read_curves("\n0 0 0\n1 0 0\n\n\nsharp\n\n").unwrap();
        assert_eq!(curves.len(), 1);
        assert!(read_curves("").unwrap().is_empty());
    }

    #[test]
    fn a_detail_size_that_is_no_size_is_an_error() {
        let mesh = openclare::mesh::primitives::cube(2);
        for asked in ["-0.1", "-5%", "nan", "inf"] {
            let error = forms_of(&options(&format!("a b --detail-size {asked}")).unwrap(), &mesh).unwrap_err();
            assert!(error.contains(asked), "{error}");
        }
        assert!(forms_of(&options("a b --detail-size 0").unwrap(), &mesh).unwrap().is_none());
    }

    #[test]
    fn chain_names_the_chain_handed_to_the_engine() {
        assert_eq!(options("in.obj out.obj --chain slices").unwrap().chain.as_deref(), Some("slices"));
        assert!(chain_named("nothing").unwrap_err().contains("no chain named"));
        #[cfg(feature = "slices")]
        assert_eq!(chain_named("slices").unwrap().0.name(), "slices");
    }
}
