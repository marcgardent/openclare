use std::process::ExitCode;

use openclare::config::{PRESETS, Quality, RemeshConfig};
use openclare::crossfield;
use openclare::math::{Vec3, tangent_frame};
use openclare::mesh::{Topology, obj, primitives};
use openclare::metrics::{DETAIL_SAMPLES, LoopKind, layout, level_detail, measure, measure_with_creases};
use openclare::parametrization;
use openclare::preprocess;
use openclare::quantization;
use openclare::reflection::Kind as Fault;
use openclare::singularity;
use openclare::tmesh::TMesh;
use openclare::{Guides, PolyMesh, Target, TriMesh};

const USAGE: &str = "\
openclare - field-aligned automatic quad retopology

USAGE:
    openclare remesh <input.obj> <output.obj> [options]
    openclare presets
    openclare measure <source.obj> <quads.obj> [--target <N>] [--creases <FILE>] [--json]
    openclare detail <source.obj> <level.obj> [--samples <N>] [--seed <S>] [--json]
    openclare level <source.obj> <level.obj> <output.obj> [--creases <FILE>] [--settings <TEXT>] [--status <FILE>] [--json]
    openclare repair <cage.obj> <output.obj> [options]
    openclare layout <quads.obj>
    openclare analyse <input.obj> [--preset <NAME>] [--quads <N> | --largest <L>]
    openclare preprocess <input.obj> <output.obj> [options]
    openclare field <input.obj> [options]
    openclare parametrize <input.obj> --quads <N> [options]
    openclare tmesh <input.obj> --quads <N> [options]
    openclare quantize <input.obj> --quads <N> [options]
    openclare primitive <torus|sphere|cube|plane|lblock|cylinder> <output.obj> [detail]

OPTIONS (remesh):
    --preset <NAME>              start from a shipped preset (see `openclare presets`; default organic)
    --config <FILE>              start from a saved configuration instead
    --save-config <FILE>         write the configuration used, to reuse it as a preset
    --quads <N>                  target number of quads (default 2000)
    --edge-length <L>            target edge length, instead of a number of quads
    --largest <L>                edge of the largest quads, instead of a number of quads: the shape says where
                                 smaller ones are called for, and the number of quads is what that makes
    --smallest <L>               edge of the smallest quads, after --largest (an eighth of it if not given)
    --most-quads <N>             with --largest: the most quads made; where the shape calls for more, every
                                 quad is made larger (default 200000)
    --method <NAME>              remeshing chain: quad-layout, integer-grid or instant-meshes
    --alignment <A>              pull of the edges towards curvature directions
    --singularity-reach <R>      cancel opposite singularities closer than R quad edges
    --singularity-tolerance <T>  what such a cancellation may cost
    --crease-angle <DEG|none>    follow input edges sharper than this dihedral angle
    --adaptivity <A>             with --quads: 0 for quads of one size, up to 1 for quads as small as the shape bends
    --quads-a-turn <N>           with --largest: quads that go round a cylinder, whatever its radius (0: do not look
                                 at how the surface bends)
    --quads-around <N>           fewest quads round a thin part, so that it keeps its volume (0: do not look at thickness)
    --volume-fit <F>             0 leaves every vertex on the surface; 1 moves them off it for the mesh to keep the volume
    --fitter <NAME>              what keeps the volume: least-squares, the faces of the mesh (default), or
                                 limit-surface, the surface a Catmull-Clark subdivision of the mesh converges to
    --density <FILE>             painted density: one weight per input vertex, one per line, from 0 (least dense) to 1 (most)
    --density-contrast <F>       how many times denser a weight of 1 is than a weight of 0 (default 4)
    --curves <FILE>              guide curves, lines for the quad mesh to have edges along: one point per line
                                 as x y z; a blank line starts another curve; a line saying closed closes one,
                                 a line saying sharp makes the edges along one hard edges of the result, a line
                                 saying free lets the quads go their way where they cannot follow it. Without
                                 it a curve is locked: hard edges give way to it, and if it still cannot be
                                 followed nothing is made
    --poles <FILE>               poles placed by hand: one per line as x y z valence (3 or 5); the quad mesh has
                                 a vertex of that valence there and places the others it needs freely
    --poles-out <FILE>           writes the poles of the result, in the form --poles reads
    --faces <quads|ngons>        ngons: the flat parts cut off by full creases come out as convex faces of many
                                 sides instead of quads, for a mesh with fewer faces that subdivides the same
                                 once the creases of --creases-out are set on it (default quads; experimental)
    --creases-out <FILE>         writes the edges to keep sharp when the result is subdivided, one per line as
                                 two vertices, numbered as in the output, and a weight from 0 to 1
    --groups <FILE>              a group for each input triangle (its material, say), one whole number per line:
                                 the quad mesh has a line of edges where two groups meet, and the group of each
                                 of its faces is written next to it, as <output>.groups
    --skip-pieces-under <Q>      leave out the separate pieces whose share of the quads is below Q (default 0: keep all)
    --no-close-loops             leave the lines of quads round a part as the lengths make them, helices or not
    --draft                      a run that ends soon: the first layout is kept, or the integer-grid chain takes
                                 over at once and rounds its map in a few batches, instead of the layout done again
                                 on other work meshes or without its lines where the map folds or lets go of a line
    --closing-work <W>           most states the closing of the loops of a piece may scan, in millions, its other
                                 draws included; past it, the lengths closed within it or the plain ones (default
                                 0: the engine's own bounds)
    --merge-singularities        let a 3 and a 5 (singularities whose valences add up to 3, 4 or 5) merge
                                 across a strip of no width instead of holding it one quad wide (experimental)
    --quality <standard|slow>    slow: after the engine, an exact solver (HiGHS) chooses which loops to close
                                 together, in three rounds; kept only where it makes fewer spirals. Seconds to
                                 minutes more per piece (default standard)
    --slow-work-limit <W>        with --quality slow: work each solve may do, in millions of simplex iterations times
                                 arcs (default 15: up to about 100 s on a 2017 desktop processor); it does not
                                 depend on the load, so a slow run gives the same mesh each time. 0: the time
                                 limit alone
    --slow-time-limit <S>        with --quality slow: seconds each solve may take at most, a bound for safety
                                 (default 300); where it stops a solve, the result depends on the load
    --notes                      print what the stages remark on: why a piece went to the other chain, what the
                                 map folded on, how many guide lines were let go
    --record-still <STAGE>       with --record: keep that one stage (map, layout, cross-field...), out of time,
                                 which is what a picture of it is taken from
    --record <FILE.rrd>          record what each stage makes, to open in the Rerun viewer
                                 (needs a build with `--features rerun`)
    --seed <N>                   random seed
    --symmetry <x|y|z|none>      the plane through the origin across that axis is a plane of symmetry: the quads
                                 come out the same on both sides of it

OPTIONS (preprocess):
    --kind <NAME>          isotropic (default) or passthrough
    --triangles <N>        size of the work mesh (default 100000)
    --crease-angle <DEG>   keep input edges sharper than this dihedral angle

OPTIONS (field):
    --kind <NAME>          power (default) or extrinsic
    --triangles <N>        size of the work mesh (default 50000)
    --alignment <A>        pull towards curvature directions (default 0.05, 0 to ignore)
    --quads <N>            read curvature at the scale of a mesh of N quads
    --scale <L>            length over which curvature is read (default: work mesh edge)
    --crease-angle <DEG>   treat input edges sharper than this as hard constraints
    --simplify <R>         cancel opposite singularities closer than R quad edges (needs --quads)
    --tolerance <T>        what a cancellation may cost (default 1)
    --crosses <out.obj>    write the field as small crosses, singularities as markers

OPTIONS (parametrize):
    --quads <N>            number of quads the map is scaled for (required)
    --triangles <N>        size of the work mesh (default 50000)
    --alignment <A>        pull of the field towards curvature (default 0.05)
    --simplify <R>         cancel opposite singularities closer than R quad edges
    --crease-angle <DEG>   treat input edges sharper than this as hard constraints
    --rounds <N>           most stiffening rounds against inverted triangles (default 40)
    --kind <NAME>          seamless (default) or integer-grid

OPTIONS (tmesh):
    --quads <N>            number of quads the map is scaled for (required)
    --triangles <N>        size of the work mesh (default 50000)
    --alignment <A>        pull of the field towards curvature (default 0.05)
    --simplify <R>         cancel opposite singularities closer than R quad edges
    --crease-angle <DEG>   treat input edges sharper than this as hard constraints
    --rounds <N>           most stiffening rounds against inverted triangles (default 40)
    --traces <out.obj>     write the cuts as lines on the surface
    --json                 print the report as one JSON object

OPTIONS (quantize): those of tmesh up to --rounds, and
    --tolerance <T>        how close to the number of quads is close enough (default 0.02)
    --keep-scale           keep the scale of the T-mesh instead of aiming for the number of quads
    --merge-singularities  let singularities merge where their valences add up to 3, 4 or 5
    --json                 print the report as one JSON object

OPTIONS (measure):
    --target <N>           face count that was asked for
    --creases <FILE>       the creases the mesh is to be subdivided with, as remesh --creases-out writes
                           them; an OBJ carries none, and without them only the borders are sharp to the
                           reflection check
    --json                 print the metrics as one JSON object

OPTIONS (detail): what a subdivision level misses of its source, and its stretched edges (PRO #6):
the distance from points spread on the source by area to the level, its 99th and 99.9th percentiles and
median in % of the diagonal of the source's bounding box; the edges longer than 4 times the median edge
    --samples <N>          points spread on the source (default 60000)
    --seed <S>             seed of those points (default 1)
    --json                 print the measures as one JSON object

OPTIONS (level): a subdivision level placed on its source, each vertex along its normal onto the side
of the source that faces its way, no farther than its reach, faces that fold, tilt or stretch put back (the
guarded projection of the Multires, PRO #6); the output keeps the vertices and faces of the level
    --creases <FILE>       the creased edges of the level, one 'a b weight' line each, vertices from 1
                           (as remesh --creases-out writes them); a vertex inside a creased line goes to
                           the hard edges of the source
    --settings <TEXT>      'key = value' lines or ';' between them: reach (shares of the shortest edge,
                           default 1), far (the same, straight along the normal, 8), stretch (times
                           an edge may grow, 4), hug (an edge grown more is kept when its middle is this share of its
                           length before from the source, 0.5; 0: never), tilt (degrees a face may turn, 180: any), crease_angle (degrees, 30),
                           samples (points of the measure, 60000; 0 measures nothing), seed (1)
    --status <FILE>        writes what became of each vertex, one number a line: 0 moved, 1 on a hard
                           edge, 2 stopped by the reach, 3 nothing found, 4 taken back, 5 held
    --json                 print the report as one JSON object

OPTIONS (repair): the reflection repair of a cage, in place: vertices moved, creases proposed,
every vertex, edge and face kept; each repair kept only if the reflection check scores better
    --creases <FILE>       the creases the cage is subdivided with, as remesh --creases-out writes them
    --bound <F>            how far a vertex may move, as a share of the shortest of its edges (default 0.1)
    --crease-fold <DEG>    fold between two faces from which an edge is a sharp edge of the shape, where
                           a crease may be proposed (default 30)
    --apply-creases        set the proposed creases: written with the others by --creases-out
    --creases-out <FILE>   writes the creases of the result, in the same form
    --json                 print the report as one JSON object

layout prints, as one JSON object, what measure counts of the poles and edge
loops, for a viewer to draw them: \"poles\", [vertex, valence] for each
irregular vertex off the borders, and \"closed\", \"spiral\", \"open\" (stops
at an irregular vertex) and \"border\", the edges of the loops of each kind
as a flat list of vertex pairs, and \"loops\", how many loops of each kind;
null unless the mesh is a consistently oriented manifold. Vertices are
numbered from 0.
";

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match run(&args) {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("error: {message}\n\n{USAGE}");
            ExitCode::FAILURE
        }
    }
}

fn run(args: &[String]) -> Result<(), String> {
    match args.first().map(String::as_str) {
        Some("remesh") => remesh(&args[1..]),
        Some("presets") => {
            for preset in PRESETS {
                println!("{:14} {}", preset.name, preset.summary);
            }
            Ok(())
        }
        Some("measure") => measure_command(&args[1..]),
        Some("detail") => detail_command(&args[1..]),
        Some("level") => level_command(&args[1..]),
        Some("layout") => layout_command(&args[1..]),
        Some("repair") => repair_command(&args[1..]),
        Some("analyse") => analyse_command(&args[1..]),
        Some("preprocess") => preprocess_command(&args[1..]),
        Some("field") => field_command(&args[1..]),
        Some("parametrize") => parametrize_command(&args[1..]),
        Some("tmesh") => tmesh_command(&args[1..]),
        Some("quantize") => quantize_command(&args[1..]),
        Some("primitive") => primitive(&args[1..]),
        Some("-h" | "--help") => {
            print!("{USAGE}");
            Ok(())
        }
        _ => Err("expected a subcommand".into()),
    }
}

/// What a shape calls for, and how many quads that makes for a range of
/// smallest quads: what the add-on is to show while its sliders move. The
/// sizes proposed are for the largest quad asked for, or for a number of
/// quads (2000 when neither is given, as `remesh`).
fn analyse_command(args: &[String]) -> Result<(), String> {
    let input = args.first().ok_or("analyse takes a mesh")?;
    let (mut preset, mut largest, mut quads) = ("organic".to_string(), None, None);
    let mut rest = args[1..].iter();
    while let Some(arg) = rest.next() {
        let mut value = || rest.next().ok_or(format!("{arg} takes a value"));
        match arg.as_str() {
            "--preset" => preset = value()?.clone(),
            "--largest" => largest = Some(value()?.parse::<f64>().map_err(|_| "--largest takes a length".to_string())?),
            "--quads" => quads = Some(value()?.parse::<f64>().map_err(|_| "--quads takes a number".to_string())?),
            other => return Err(format!("unknown option '{other}'")),
        }
    }
    let mesh = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let config = RemeshConfig::preset(&preset, Target::QuadCount(1)).map_err(|e| e.to_string())?;
    let started = std::time::Instant::now();
    let analysis = openclare::Analysis::of(&mesh, &Default::default(), &config).map_err(|e| e.to_string())?;
    println!("analysis {:.2} s, once", started.elapsed().as_secs_f64());
    let (largest, smallest) = match (largest, quads) {
        (Some(_), Some(_)) => return Err("analyse takes --largest or --quads, not both".into()),
        (Some(largest), None) => {
            if !(largest.is_finite() && largest > 0.0) {
                return Err(format!("--largest {largest} is not a length"));
            }
            (largest, analysis.smallest_for(largest))
        }
        (None, quads) => {
            let quads = quads.unwrap_or(2000.0);
            analysis.proposal_for(quads).ok_or(format!("--quads {quads} is not a number of quads"))?
        }
    };
    println!(
        "proposal quads from {smallest:.6} to {largest:.6}: {:.0} quads, {:.1} % of the surface would call for smaller",
        analysis.quads(largest, smallest),
        100.0 * analysis.below(largest, smallest)
    );
    let (thin, served) = analysis.thin(largest, smallest);
    println!(
        "thin     {:.1} % of the surface asks for quads smaller than the largest to go round it; {:.1} % of that gets \
         {} round",
        100.0 * thin,
        100.0 * served,
        config.quads_around
    );
    println!("largest  {largest:.6}; for a smallest of:");
    let started = std::time::Instant::now();
    let steps = [1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 32.0];
    for over in steps {
        let smallest = largest / over;
        println!(
            "         {smallest:>9.4} (1/{over:<4}) {:>8.0} quads, {:>5.1} % of the surface would call for smaller",
            analysis.quads(largest, smallest),
            100.0 * analysis.below(largest, smallest)
        );
    }
    println!("each     {:.1} ms", 1000.0 * started.elapsed().as_secs_f64() / steps.len() as f64);
    Ok(())
}

fn primitive(args: &[String]) -> Result<(), String> {
    let (shape, output, detail) = match args {
        [shape, output] => (shape, output, None),
        [shape, output, detail] => (shape, output, Some(parse::<u32>("detail", detail)?)),
        _ => return Err("primitive takes a shape, an output path and optionally a level of detail".into()),
    };
    let mesh: TriMesh = match shape.as_str() {
        "torus" => primitives::torus(1.0, 0.4, 2 * detail.unwrap_or(48), detail.unwrap_or(48)),
        "sphere" => primitives::icosphere(detail.unwrap_or(4)),
        "cube" => primitives::cube(detail.unwrap_or(16)),
        "plane" => primitives::plane(detail.unwrap_or(24)),
        "lblock" => primitives::l_block(detail.unwrap_or(12)),
        "cylinder" => primitives::cylinder(detail.unwrap_or(16)),
        other => return Err(format!("unknown primitive '{other}'")),
    };
    obj::write_obj_tri(output, &mesh).map_err(|e| e.to_string())
}

/// Guide curves from text: one point per line as `x y z`; a blank line ends
/// a curve; a line `closed` says the curve it is in joins its first point,
/// a line `sharp` that the edges along it are hard edges of the result.
fn read_curves(text: &str) -> Result<Vec<openclare::GuideCurve>, String> {
    let mut curves = vec![openclare::GuideCurve::default()];
    for (number, line) in text.lines().enumerate() {
        let line = line.trim();
        let current = curves.last_mut().expect("never empty");
        if line.is_empty() {
            if !current.points.is_empty() {
                curves.push(openclare::GuideCurve::default());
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
        }
    }
    curves.retain(|curve| curve.points.len() >= 2);
    Ok(curves)
}

/// Poles from text: one per line as `x y z valence`, the valence 3 or 5.
fn read_poles(text: &str) -> Result<Vec<openclare::ImposedPole>, String> {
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
                    Ok(openclare::ImposedPole { position: openclare::math::Vec3::new(x, y, z), valence: valence as u8 })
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
    guides: &Guides,
) -> Result<(openclare::PolyMesh, openclare::Report), String> {
    let mut recorder = match still {
        Some(stage) => openclare_rerun::RerunRecorder::create_still(std::path::Path::new(path), stage)?,
        None => openclare_rerun::RerunRecorder::create(std::path::Path::new(path))?,
    };
    let done = config.remesh_recorded(mesh, guides, &mut recorder).map_err(|e| e.to_string());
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

fn parse<T: std::str::FromStr>(name: &str, text: &str) -> Result<T, String> {
    text.parse().map_err(|_| format!("invalid value '{text}' for {name}"))
}

fn remesh(args: &[String]) -> Result<(), String> {
    // A preset or a saved file is the starting point, whatever its place on
    // the command line; the other options then adjust it.
    let named = |name: &str| args.iter().position(|a| a == name).and_then(|i| args.get(i + 1));
    let mut config = match (named("--config"), named("--preset")) {
        (Some(_), Some(_)) => return Err("--config and --preset are two starting points: give one".into()),
        (Some(path), None) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            RemeshConfig::from_text(&text).map_err(|e| format!("{path}: {e}"))?
        }
        (None, Some(name)) => RemeshConfig::preset(name, RemeshConfig::default().target).map_err(|e| e.to_string())?,
        (None, None) => RemeshConfig::default(),
    };

    // (Experiment.) The quality and the work limit of its solves from the
    // environment, for scripts that run the same command line on every
    // engine; the options given on the command line still win.
    if let Some(quality) = std::env::var("OPENCLARE_QUALITY").ok().filter(|value| !value.is_empty()) {
        config.quality = quality.parse().map_err(|e: openclare::Error| format!("OPENCLARE_QUALITY: {e}"))?;
    }
    if let Some(work) = std::env::var("OPENCLARE_SLOW_WORK_LIMIT").ok().filter(|value| !value.is_empty()) {
        config.slow_work_limit = parse("OPENCLARE_SLOW_WORK_LIMIT", &work)?;
    }

    let (mut save, mut density_path, mut record_path) = (None, None, None::<String>);
    let mut notes = false;
    let mut record_still = None::<String>;
    let mut curves_path = None::<String>;
    let mut groups_path = None::<String>;
    let mut poles_path = None::<String>;
    let mut poles_out = None::<String>;
    let mut creases_out = None::<String>;
    let mut paths = Vec::new();
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = |name: &str| args.next().ok_or(format!("{name} expects a value"));
        match arg.as_str() {
            "--config" | "--preset" => drop(value(arg)?),
            "--save-config" => save = Some(value(arg)?.clone()),
            "--method" => config.method = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--quads" => config.target = Target::QuadCount(parse(arg, value(arg)?)?),
            "--edge-length" => config.target = Target::EdgeLength(parse(arg, value(arg)?)?),
            "--largest" => {
                let largest: f64 = parse(arg, value(arg)?)?;
                config.target = Target::SizeRange { largest, smallest: largest / 8.0 };
            }
            "--smallest" => match config.target {
                Target::SizeRange { largest, .. } => {
                    config.target = Target::SizeRange { largest, smallest: parse(arg, value(arg)?)? };
                }
                _ => return Err("--smallest comes after --largest".into()),
            },
            "--most-quads" => config.most_quads = parse(arg, value(arg)?)?,
            "--alignment" => config.alignment = parse(arg, value(arg)?)?,
            "--singularity-reach" => config.singularity_reach = parse(arg, value(arg)?)?,
            "--singularity-tolerance" => config.singularity_tolerance = parse(arg, value(arg)?)?,
            "--edge-angle" => config.edge_angle = Some(parse(arg, value(arg)?)?),
            "--crease-angle" => {
                let text = value(arg)?;
                config.crease_angle = if text == "none" { None } else { Some(parse(arg, text)?) };
            }
            "--adaptivity" => config.adaptivity = parse(arg, value(arg)?)?,
            "--quads-a-turn" => config.quads_a_turn = parse(arg, value(arg)?)?,
            "--quads-around" => config.quads_around = parse(arg, value(arg)?)?,
            "--volume-fit" => config.volume_fit = parse(arg, value(arg)?)?,
            "--fitter" => config.fitter = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--density" => density_path = Some(value(arg)?.clone()),
            "--curves" => curves_path = Some(value(arg)?.clone()),
            "--groups" => groups_path = Some(value(arg)?.clone()),
            "--poles" => poles_path = Some(value(arg)?.clone()),
            "--poles-out" => poles_out = Some(value(arg)?.clone()),
            "--creases-out" => creases_out = Some(value(arg)?.clone()),
            "--faces" => config.faces = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--density-contrast" => config.density_contrast = parse(arg, value(arg)?)?,
            "--skip-pieces-under" => config.skip_pieces_under = parse(arg, value(arg)?)?,
            "--no-close-loops" => config.close_loops = false,
            "--draft" => config.draft = true,
            "--closing-work" => {
                let millions: f64 = parse(arg, value(arg)?)?;
                config.closing_work = (millions.max(0.0) * 1e6) as u64;
            }
            "--merge-singularities" => config.merge_singularities = true,
            "--quality" => config.quality = value(arg)?.parse().map_err(|e: openclare::Error| e.to_string())?,
            "--slow-time-limit" => config.slow_time_limit = parse(arg, value(arg)?)?,
            "--slow-work-limit" => config.slow_work_limit = parse(arg, value(arg)?)?,
            "--record" => record_path = Some(value(arg)?.clone()),
            "--record-still" => record_still = Some(value(arg)?.clone()),
            "--notes" => notes = true,
            "--seed" => config.seed = parse(arg, value(arg)?)?,
            "--symmetry" => {
                let text = value(arg)?;
                config.symmetry = if text == "none" {
                    None
                } else {
                    Some(text.parse().map_err(|e: openclare::Error| e.to_string())?)
                };
            }
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    config.validate().map_err(|e| e.to_string())?;
    inject_ring_selector(&mut config)?;
    if record_path.is_some() && !cfg!(feature = "rerun") {
        return Err("this build cannot record: build it with `cargo build --release --features rerun`".into());
    }
    if let Some(path) = save {
        std::fs::write(&path, config.to_text()).map_err(|e| format!("{path}: {e}"))?;
    }
    let [input, output] = paths[..] else {
        return Err("remesh takes an input and an output path".into());
    };

    let mesh = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    println!("input    {} vertices, {} triangles", mesh.positions.len(), mesh.triangles.len());
    openclare::quantization::slow_log(&format!("remesh {input} {:?} quality {}", config.target, config.quality));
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

    let density = match &density_path {
        Some(path) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            let lines = text.lines().map(str::trim).filter(|line| !line.is_empty() && !line.starts_with('#'));
            let values: Vec<f64> = lines
                .map(|line| parse("--density", line))
                .collect::<Result<_, _>>()
                .map_err(|e| format!("{path}: {e}"))?;
            println!("density  {} painted weights, contrast {}", values.len(), config.density_contrast);
            Some(values)
        }
        None => None,
    };
    let curves = match &curves_path {
        Some(path) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            let curves = read_curves(&text).map_err(|e| format!("{path}: {e}"))?;
            println!("curves   {} guide curves", curves.len());
            curves
        }
        None => Vec::new(),
    };
    let groups = match &groups_path {
        Some(path) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            let lines = text.lines().map(str::trim).filter(|line| !line.is_empty() && !line.starts_with('#'));
            let values: Vec<u32> = lines
                .map(|line| parse("--groups", line))
                .collect::<Result<_, _>>()
                .map_err(|e| format!("{path}: {e}"))?;
            let kinds: std::collections::BTreeSet<u32> = values.iter().copied().collect();
            println!("groups   {} triangles in {} groups", values.len(), kinds.len());
            Some(values)
        }
        None => None,
    };
    let poles = match &poles_path {
        Some(path) => {
            let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
            let poles = read_poles(&text).map_err(|e| format!("{path}: {e}"))?;
            println!("poles    {} placed", poles.len());
            poles
        }
        None => Vec::new(),
    };
    let guides = Guides {
        density: density.as_deref(),
        curves: &curves,
        groups: groups.as_deref(),
        lines: &[],
        held: &[],
        poles: &poles,
    };
    let start = std::time::Instant::now();
    let (result, report) = match &record_path {
        Some(path) => remesh_recorded(path, record_still.as_deref(), &config, &mesh, &guides)?,
        None if notes => config.remesh_recorded(&mesh, &guides, &mut Notes).map_err(|e| e.to_string())?,
        None => config.remesh_guided(&mesh, &guides).map_err(|e| e.to_string())?,
    };
    // By the clock: the stages of pieces meshed at the same time add up to
    // more than the time the run took.
    let seconds = start.elapsed().as_secs_f64();
    obj::write_obj_poly(output, &result).map_err(|e| format!("{output}: {e}"))?;

    let stats = &report.stats;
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
    if groups.is_some() {
        let mut faces: std::collections::BTreeMap<u32, usize> = std::collections::BTreeMap::new();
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
            for (cause, count) in &report.line_causes {
                println!("           {count} x {cause}");
            }
        }
        if let Some(path) = output.strip_suffix(".obj") {
            let lines: Vec<String> = report.face_groups.iter().map(u32::to_string).collect();
            let path = format!("{path}.groups");
            std::fs::write(&path, lines.join("\n") + "\n").map_err(|e| format!("{path}: {e}"))?;
            println!("         written: {path}, the group of each face");
        }
    }
    if config.method == openclare::Method::Triangles {
        println!("crossing {} triangles cut through another one", report.crossing_faces);
    }
    if !curves.is_empty() {
        println!("guides   {} edges along the guide curves, {} breaks", report.guide_edges.len(), report.guide_gaps);
        if curves.iter().any(|curve| curve.sharp) {
            println!("         {} hard edges along the curves drawn as sharp", report.sharp_curve_edges.len());
        }
        if report.guides_let_go > 0 {
            println!("         could not be kept as lines of edges on {} piece(s)", report.guides_let_go);
            for (cause, count) in &report.line_causes {
                println!("           {count} x {cause}");
            }
        }
    }
    if report.turned_over > 0 {
        println!("folds    {} quad(s) turned over next to a curve", report.turned_over);
    }
    if report.tip_edges_let_go > 0 {
        println!("lines    {} edges of lines let go round acute tips", report.tip_edges_let_go);
    }
    if !poles.is_empty() {
        let answered = report.poles.iter().filter(|pole| pole.imposed.is_some()).count();
        println!(
            "poles    {} of {} placed laid on the surface; {} poles in all, {} answering a placed one",
            report.poles_imposed,
            poles.len(),
            report.poles.len(),
            answered
        );
    }
    if let Some(path) = &poles_out {
        let lines: String = report
            .poles
            .iter()
            .map(|pole| format!("{} {} {} {}\n", pole.position.x, pole.position.y, pole.position.z, pole.valence))
            .collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
        println!("         written: {path}, {} poles", report.poles.len());
    }
    if config.faces == openclare::config::Faces::Ngons {
        println!("flat     {} faces made of the quads of flat parts", report.merged_faces);
    }
    if let Some(path) = &creases_out {
        let lines: String =
            report.creases.iter().map(|([a, b], weight)| format!("{} {} {weight}\n", a + 1, b + 1)).collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
        println!("         written: {path}, {} creases", report.creases.len());
    }
    if report.quads_wanted > 0.0 {
        println!(
            "sizes    quads from {:.4} to {:.4}: the shape calls for {:.0} of them; {:.1} % of it would call for smaller",
            report.smallest_edge,
            report.largest_edge,
            report.quads_wanted,
            100.0 * report.below_smallest
        );
    }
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
    let valences: Vec<String> = stats.valences.iter().map(|(v, n)| format!("{v}:{n}")).collect();
    println!("valence  {}", valences.join("  "));
    let timings: Vec<String> =
        report.timings.iter().map(|(stage, t)| format!("{stage} {:.0} ms", t.as_secs_f64() * 1e3)).collect();
    let summed = if report.pieces > 1 { " (summed over the pieces)" } else { "" };
    println!("timing   {}{summed}", timings.join(", "));
    println!("seconds  {seconds:.3}");
    Ok(())
}

fn layout_command(args: &[String]) -> Result<(), String> {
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

fn measure_command(args: &[String]) -> Result<(), String> {
    let (mut target, mut json, mut paths) = (None, false, Vec::new());
    let mut creases = None::<&String>;
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--target" => target = Some(parse(arg, args.next().ok_or("--target expects a value")?)?),
            "--creases" => creases = Some(args.next().ok_or("--creases expects a value")?),
            "--json" => json = true,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [source, quads] = paths[..] else {
        return Err("measure takes the source mesh and the mesh to measure".into());
    };
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mesh = obj::read_obj_poly(quads).map_err(|e| format!("{quads}: {e}"))?;
    let creases = match creases {
        Some(path) => Some(read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?),
        None => None,
    };
    let m = measure_with_creases(&source, &mesh, target, creases.as_deref());
    if json {
        println!("{}", m.to_json());
        return Ok(());
    }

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
    Ok(())
}

fn detail_command(args: &[String]) -> Result<(), String> {
    let (mut samples, mut seed, mut json, mut paths) = (DETAIL_SAMPLES, 1u64, false, Vec::new());
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = || args.next().ok_or(format!("{arg} expects a value"));
        match arg.as_str() {
            "--samples" => samples = parse(arg, value()?)?,
            "--seed" => seed = parse(arg, value()?)?,
            "--json" => json = true,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [source, level] = paths[..] else {
        return Err("detail takes the source mesh and the level to measure".into());
    };
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mesh = obj::read_obj_poly(level).map_err(|e| format!("{level}: {e}"))?;
    let detail = level_detail(&source, &mesh, samples, seed);
    if json {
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

fn level_command(args: &[String]) -> Result<(), String> {
    let (mut creases, mut settings, mut status, mut json, mut paths) = (None, String::new(), None, false, Vec::new());
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = || args.next().ok_or(format!("{arg} expects a value"));
        match arg.as_str() {
            "--creases" => creases = Some(value()?.clone()),
            "--settings" => settings = value()?.clone(),
            "--status" => status = Some(value()?.clone()),
            "--json" => json = true,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [source, level, output] = paths[..] else {
        return Err("level takes the source mesh, the level to place and the output".into());
    };
    let settings: openclare::level::Settings = settings.parse().map_err(|e: openclare::Error| e.to_string())?;
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mut mesh = obj::read_obj_poly(level).map_err(|e| format!("{level}: {e}"))?;
    let creases = match &creases {
        Some(path) => read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?,
        None => Vec::new(),
    };
    let placed = openclare::level::place(&mesh, &creases, &source, &settings).map_err(|e| e.to_string())?;
    if let Some(path) = &status {
        let lines: String = placed.status.iter().map(|&s| format!("{}\n", s as u8)).collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    }
    if json {
        println!("{}", placed.to_json());
    } else {
        print!("{}", placed.report());
    }
    mesh.positions = placed.positions;
    obj::write_obj_poly(output, &mesh).map_err(|e| e.to_string())
}

/// The reflection check of `measure`, kind by kind.
fn print_reflection(score: &openclare::reflection::Score) {
    let of = |kind: Fault| score.of(kind);
    let angles = |kind: Fault, what: &str| {
        let s = of(kind);
        match (s.worst, s.median) {
            (Some(worst), Some(median)) => format!("{} {what}, worst {worst:.1} deg, median {median:.1}", s.count),
            _ => format!("0 {what}"),
        }
    };
    let shares = |kind: Fault, what: &str| {
        let s = of(kind);
        match s.worst {
            Some(worst) => format!("{} {what} (smallest corner triangle {worst:.3} of the mean)", s.count),
            None => format!("0 {what}"),
        }
    };
    match score.creases {
        Some(n) => println!("reflection   on the cage, under Catmull-Clark, with {n} creases (sharp from 0.999)"),
        None => println!("reflection   on the cage, under Catmull-Clark, with no crease given: only borders are sharp"),
    }
    println!("             {}; {}", angles(Fault::Pinch, "pinched faces"), angles(Fault::NotFlat, "faces not flat"));
    println!("             {} poles, {}", score.poles, angles(Fault::CurvedPole, "on a curved zone"),);
    println!(
        "             {}, {}, {} degenerate",
        shares(Fault::Folded, "folded faces"),
        shares(Fault::Thin, "thin faces"),
        of(Fault::Degenerate).count,
    );
}

/// The reflection repair of a cage (`openclare::reflection::repair`): the
/// cage moved in place, the scores before and after, kind by kind.
fn repair_command(args: &[String]) -> Result<(), String> {
    use openclare::reflection::repair::{Reason, RepairSettings, repair};

    let mut settings = RepairSettings::default();
    let (mut creases, mut creases_out, mut apply, mut json, mut paths) = (None, None, false, false, Vec::new());
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = || args.next().ok_or(format!("{arg} expects a value"));
        match arg.as_str() {
            "--creases" => creases = Some(value()?.clone()),
            "--creases-out" => creases_out = Some(value()?.clone()),
            "--bound" => settings.bound = parse(arg, value()?)?,
            "--crease-fold" => settings.crease_fold = parse(arg, value()?)?,
            "--apply-creases" => apply = true,
            "--json" => json = true,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [input, output] = paths[..] else {
        return Err("repair takes a cage and the file to write".into());
    };
    let mut mesh = obj::read_obj_poly(input).map_err(|e| format!("{input}: {e}"))?;
    let given = match &creases {
        Some(path) => read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?,
        None => Vec::new(),
    };
    let repaired = repair(&mesh, &given, None, &settings);
    mesh.positions = repaired.positions.clone();
    obj::write_obj_poly(output, &mesh).map_err(|e| format!("{output}: {e}"))?;
    let mut written = given.clone();
    if apply {
        written.extend(repaired.creases.iter().map(|c| (c.edge, 1.0)));
    }
    if let Some(path) = &creases_out {
        let lines: String = written.iter().map(|([a, b], weight)| format!("{} {} {weight}\n", a + 1, b + 1)).collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    }
    let reasons: Vec<(Reason, usize)> = Reason::ALL
        .iter()
        .map(|&reason| (reason, repaired.left.iter().filter(|l| l.reason == reason).count()))
        .collect();
    if json {
        let optional = |value: Option<f64>| value.map_or("null".to_string(), |v| v.to_string());
        let score = |score: &openclare::reflection::Score| {
            let kinds: Vec<String> = Fault::ALL
                .iter()
                .map(|&kind| {
                    let s = score.of(kind);
                    format!(
                        "\"{}\": {{\"count\": {}, \"worst\": {}, \"median\": {}}}",
                        kind.name(),
                        s.count,
                        optional(s.worst),
                        optional(s.median)
                    )
                })
                .collect();
            format!("{{\"poles\": {}, {}}}", score.poles, kinds.join(", "))
        };
        let left: Vec<String> = reasons.iter().map(|(reason, n)| format!("\"{}\": {n}", reason.name())).collect();
        println!(
            "{{\"before\": {}, \"after\": {}, \"with_creases\": {}, \"moved\": {}, \"largest_displacement\": {}, \
             \"largest_share\": {}, \"repairs\": {}, \"passes\": {}, \"creases_proposed\": {}, \"left\": {{{}}}}}",
            score(&repaired.before),
            score(&repaired.after),
            score(&repaired.with_creases),
            repaired.moved,
            repaired.largest_displacement,
            repaired.largest_share,
            repaired.repairs,
            repaired.passes,
            repaired.creases.len(),
            left.join(", ")
        );
        return Ok(());
    }
    println!("repair   on the cage, under Catmull-Clark: angles measured on the cage, not on its subdivision");
    println!("         {:12} {:>14} {:>14} {:>14}", "", "before", "after", "with creases");
    for kind in Fault::ALL {
        let cell = |score: &openclare::reflection::Score| {
            let s = score.of(kind);
            match s.worst {
                Some(worst) if kind.is_angle() => format!("{} (worst {worst:.1})", s.count),
                Some(worst) => format!("{} (worst {worst:.3})", s.count),
                None => "0".to_string(),
            }
        };
        println!(
            "         {:12} {:>14} {:>14} {:>14}",
            kind.name(),
            cell(&repaired.before),
            cell(&repaired.after),
            cell(&repaired.with_creases)
        );
    }
    println!(
        "moved    {} vertices by {} repairs in {} passes; the furthest by {:.6} ({:.3} of its shortest edge; bound {})",
        repaired.moved,
        repaired.repairs,
        repaired.passes,
        repaired.largest_displacement,
        repaired.largest_share,
        settings.bound
    );
    println!(
        "creases  {} proposed on edges folding by {} degrees or more{}",
        repaired.creases.len(),
        settings.crease_fold,
        if apply { ", set" } else { ", not set (--apply-creases sets them)" }
    );
    let left: Vec<String> =
        reasons.iter().filter(|(_, n)| *n > 0).map(|(reason, n)| format!("{n} {}", reason.name())).collect();
    println!(
        "left     {} faults: {}",
        repaired.left.len(),
        if left.is_empty() { "none".into() } else { left.join(", ") }
    );
    println!("         written: {output}");
    if let Some(path) = &creases_out {
        println!("         written: {path}, {} creases", written.len());
    }
    Ok(())
}

/// The creases in the form remesh --creases-out writes them: one edge per
/// line, two vertices numbered from 1 and a weight.
fn read_creases(path: &str, vertices: usize) -> Result<Vec<openclare::creases::Crease>, String> {
    let text = std::fs::read_to_string(path).map_err(|e| e.to_string())?;
    let mut creases = Vec::new();
    for (line, content) in text.lines().enumerate() {
        let fields: Vec<&str> = content.split_whitespace().collect();
        if fields.is_empty() {
            continue;
        }
        let error = || format!("line {}: expected two vertices from 1 to {vertices} and a weight", line + 1);
        let [a, b, weight] = fields[..] else { return Err(error()) };
        let vertex = |text: &str| {
            text.parse::<usize>().ok().filter(|v| (1..=vertices).contains(v)).map(|v| v as u32 - 1).ok_or_else(error)
        };
        creases.push(([vertex(a)?, vertex(b)?], weight.parse::<f64>().map_err(|_| error())?));
    }
    Ok(creases)
}

fn preprocess_command(args: &[String]) -> Result<(), String> {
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

fn field_command(args: &[String]) -> Result<(), String> {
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

fn parametrize_command(args: &[String]) -> Result<(), String> {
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

fn tmesh_command(args: &[String]) -> Result<(), String> {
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

fn quantize_command(args: &[String]) -> Result<(), String> {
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
