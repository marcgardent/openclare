mod analyse;
mod arguments;
mod level;
mod measure;
mod primitive;
mod remesh;
mod repair;
mod stages;

use std::process::ExitCode;

use openclare::config::PRESETS;
use openclare::reflection::Kind as Fault;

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
    --chain slices               a prototype chain instead: a cage for a subdivision surface, its loops along
                                 the rings planes cut across the shape, creased on their corners (write them
                                 with --creases-out)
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
    --detail-size <L>            the remesh decided on the forms of the input, its details smaller than L smoothed
                                 out (a length, or a share of the diagonal of the box round it, as 0.5%): the
                                 sizes from the shape and the directions of the rows read there, no hard edge
                                 found by its angle, the quads laid on the input (0: on the input itself)
    --faces <quads|ngons>        ngons: the flat parts cut off by full creases come out as convex faces of many
                                 sides instead of quads, for a mesh with fewer faces that subdivides the same
                                 once the creases of --creases-out are set on it (default quads; experimental)
    --creases-out <FILE>         writes the edges to keep sharp when the result is subdivided, one per line as
                                 two vertices, numbered as in the output, and a weight from 0 to 1
    --groups <FILE>              a group for each input triangle (its material, say), one whole number per line:
                                 the quad mesh has a line of edges where two groups meet, and the group of each
                                 of its faces is written next to it, as <output>.groups
    --no-group-lines             the group of each face alone, with no line of edges where two groups meet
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
    --seed <N>                   another draw of the engine's random choices, for another layout of the quads
                                 (default 1); two seeds may give the same mesh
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
            eprintln!("error: {message}\n\n'openclare --help' lists the commands and their options.");
            ExitCode::FAILURE
        }
    }
}

/// A subcommand: what follows its name on the command line, to run.
type Command = fn(&[String]) -> Result<(), String>;

/// The subcommands, by name.
const COMMANDS: &[(&str, Command)] = &[
    ("remesh", remesh::run),
    ("presets", presets_command),
    ("measure", measure::measure_command),
    ("detail", measure::detail_command),
    ("level", level::level_command),
    ("layout", measure::layout_command),
    ("repair", repair::repair_command),
    ("analyse", analyse::analyse_command),
    ("preprocess", stages::preprocess_command),
    ("field", stages::field_command),
    ("parametrize", stages::parametrize_command),
    ("tmesh", stages::tmesh_command),
    ("quantize", stages::quantize_command),
    ("primitive", primitive::primitive),
    ("-h", help_command),
    ("--help", help_command),
];

fn run(args: &[String]) -> Result<(), String> {
    let name = args.first().map(String::as_str);
    match COMMANDS.iter().find(|&&(command, _)| Some(command) == name) {
        Some((_, command)) => command(&args[1..]),
        None => Err("expected a subcommand".into()),
    }
}

fn presets_command(_: &[String]) -> Result<(), String> {
    for preset in PRESETS {
        println!("{:14} {}", preset.name, preset.summary);
    }
    Ok(())
}

fn help_command(_: &[String]) -> Result<(), String> {
    print!("{USAGE}");
    Ok(())
}

/// The reflection check of `measure`, kind by kind.
pub(crate) fn print_reflection(score: &openclare::reflection::Score) {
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

/// The creases in the form remesh --creases-out writes them: one edge per
/// line, two vertices numbered from 1 and a weight.
pub(crate) fn read_creases(path: &str, vertices: usize) -> Result<Vec<openclare::creases::Crease>, String> {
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
