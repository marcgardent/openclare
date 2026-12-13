//! The prototype's own command: the vote of the directions on a mesh, or the
//! cage built on it.
//!
//!     openclare-slices <mesh.obj> [--directions 64] [--planes 200] [--max-tilt 30]
//!                      [--drift-weight 1] [--smoothing 20] [--normal-smoothing 10] [--out votes.txt]
//!     openclare-slices <mesh.obj> --cage cage.obj [--quads 1000] [--curves rings.obj]
//!                      [--creases-out creases.txt] [--no-fit]
//!
//! The vote: prints the time of each stage and two checks, and writes, one
//! line per triangle of the mesh, the direction it voted for and the margin
//! of the vote (`x y z margin`, or `-` where no direction could vote).
//!
//! The cage: writes it, and on demand the Bézier chain of each ring as lines
//! and the creases (`a b weight`, vertices counted from 1, as the command of
//! the engine writes them).

use std::fs::File;
use std::io::{BufWriter, Write};
use std::process::ExitCode;
use std::time::Instant;

use openclare::curvature::TensorField;
use openclare::geometry::{vertex_areas, vertex_normals};
use openclare::mesh::TriMesh;
use openclare::mesh::obj::read_obj;
use openclare::mesh::obj::write_obj_poly;
use openclare_slices::{CageSettings, Edges, Slices, Vote, VoteSettings, vote};

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("openclare-slices: {message}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let mut settings = VoteSettings::default();
    let mut input = None;
    let mut out = None;
    let mut cage_out = None;
    let mut curves_out = None;
    let mut creases_out = None;
    let mut quads = 1000usize;
    let mut fit_limit = true;
    while let Some(arg) = args.next() {
        let mut value = |name: &str| args.next().ok_or_else(|| format!("{name} takes a value"));
        match arg.as_str() {
            "--directions" => settings.directions = number(&value("--directions")?)?,
            "--planes" => settings.planes = number(&value("--planes")?)?,
            "--max-tilt" => settings.max_tilt = number(&value("--max-tilt")?)?,
            "--drift-weight" => settings.drift_weight = number(&value("--drift-weight")?)?,
            "--smoothing" => settings.smoothing = number(&value("--smoothing")?)?,
            "--normal-smoothing" => settings.normal_smoothing = number(&value("--normal-smoothing")?)?,
            "--out" => out = Some(value("--out")?),
            "--cage" => cage_out = Some(value("--cage")?),
            "--curves" => curves_out = Some(value("--curves")?),
            "--creases-out" => creases_out = Some(value("--creases-out")?),
            "--quads" => quads = number(&value("--quads")?)?,
            "--no-fit" => fit_limit = false,
            _ if input.is_none() && !arg.starts_with("--") => input = Some(arg),
            _ => return Err(format!("unknown argument {arg}")),
        }
    }
    let input = input.ok_or("usage: openclare-slices <mesh.obj> [--directions N] [--planes N] [--out FILE]")?;

    let start = Instant::now();
    let mesh = read_obj(&input).map_err(|e| e.to_string())?;
    println!(
        "mesh: {} vertices, {} triangles, read in {:.2} s",
        mesh.positions.len(),
        mesh.triangles.len(),
        start.elapsed().as_secs_f64()
    );
    println!("threads: {}", rayon::current_num_threads());
    if let Some(cage_out) = cage_out {
        let chain =
            Slices { vote: settings, cage: CageSettings { fit_limit, ..CageSettings::default() }, ..Slices::default() };
        return cage(&mesh, &chain, quads, &cage_out, curves_out.as_deref(), creases_out.as_deref());
    }

    let found = vote(&mesh, &settings);
    println!(
        "slicing: {} directions x {} planes, {} contours, {} segments, {:.2} s",
        settings.directions, settings.planes, found.contours, found.segments, found.slicing_seconds
    );
    println!("voting: {:.2} s", found.voting_seconds);
    let voted = found.winner.iter().filter(|w| w.is_some()).count();
    println!(
        "triangles that voted: {voted} of {} ({:.1} %)",
        mesh.triangles.len(),
        percent(voted, mesh.triangles.len())
    );
    println!("regions (neighbouring triangles with the same direction): {}", regions(&mesh, &found));
    let mut margins: Vec<f32> =
        found.winner.iter().zip(&found.margin).filter(|(w, _)| w.is_some()).map(|(_, m)| *m).collect();
    margins.sort_by(f32::total_cmp);
    if !margins.is_empty() {
        println!("margin of the vote, median: {:.2}", margins[margins.len() / 2]);
    }
    curvature_check(&mesh, &found);

    if let Some(out) = out {
        let mut file = BufWriter::new(File::create(&out).map_err(|e| format!("{out}: {e}"))?);
        for (w, m) in found.winner.iter().zip(&found.margin) {
            match w {
                Some(w) => {
                    let d = found.directions[*w as usize];
                    writeln!(file, "{:.5} {:.5} {:.5} {:.3}", d.x, d.y, d.z, m)
                }
                None => writeln!(file, "-"),
            }
            .map_err(|e| e.to_string())?;
        }
        println!("wrote {out}");
    }
    Ok(())
}

fn number<T: std::str::FromStr>(text: &str) -> Result<T, String> {
    text.parse().map_err(|_| format!("not a number: {text}"))
}

fn percent(part: usize, whole: usize) -> f64 {
    100.0 * part as f64 / whole.max(1) as f64
}

/// Groups of neighbouring triangles that voted for the same direction.
fn regions(mesh: &TriMesh, found: &Vote) -> usize {
    let edges = Edges::build(mesh);
    let mut seen = vec![false; mesh.triangles.len()];
    let mut count = 0;
    for f in 0..mesh.triangles.len() {
        if seen[f] || found.winner[f].is_none() {
            continue;
        }
        count += 1;
        seen[f] = true;
        let mut stack = vec![f];
        while let Some(g) = stack.pop() {
            for &h in &edges.neighbors[g] {
                if !seen[h as usize] && found.winner[h as usize] == found.winner[g] {
                    seen[h as usize] = true;
                    stack.push(h as usize);
                }
            }
        }
    }
    count
}

/// A check that does not come from the slices: where the surface is a tube
/// (one principal curvature much smaller than the other), the tube runs
/// along the direction of least curvature, and the vote should find it.
/// The same count with the votes shuffled among the triangles tells what
/// chance alone would give.
fn curvature_check(mesh: &TriMesh, found: &Vote) {
    let normals = vertex_normals(mesh);
    let areas = vertex_areas(mesh);
    let mut neighbors = vec![Vec::new(); mesh.positions.len()];
    for t in &mesh.triangles {
        for k in 0..3 {
            let (a, b) = (t[k], t[(k + 1) % 3]);
            neighbors[a as usize].push(b);
            neighbors[b as usize].push(a);
        }
    }
    for list in &mut neighbors {
        list.sort_unstable();
        list.dedup();
    }
    let curvature =
        TensorField::estimate(mesh, &normals, &areas).smoothed(&neighbors, &normals, &areas, 3).principal(&normals);
    let close = 25f64.to_radians().cos();
    let tube = |v: usize| curvature.k2[v].abs() < 0.25 * curvature.k1[v].abs();
    let faces: Vec<(usize, u32)> = (0..mesh.triangles.len())
        .filter_map(|f| found.winner[f].map(|w| (f, w)))
        .filter(|&(f, _)| mesh.triangles[f].iter().all(|&v| tube(v as usize)))
        .collect();
    let agree = |pairs: &mut dyn Iterator<Item = (usize, u32)>| {
        pairs
            .filter(|&(f, w)| {
                let d = found.directions[w as usize];
                let v = mesh.triangles[f][0] as usize;
                curvature.dir2[v].dot(d).abs() >= close
            })
            .count()
    };
    let along = agree(&mut faces.iter().copied());
    // A fixed shuffle: each tube triangle paired with the vote of another.
    let stride = faces.len() / 2 + 1;
    let shuffled = agree(&mut (0..faces.len()).map(|i| (faces[i].0, faces[(i * 7919 + stride) % faces.len()].1)));
    println!(
        "tube-like triangles: {} ({:.1} %); vote within 25° of the least curvature: {:.1} % (votes shuffled: {:.1} %)",
        faces.len(),
        percent(faces.len(), mesh.triangles.len()),
        percent(along, faces.len()),
        percent(shuffled, faces.len())
    );
}

/// Builds the cage of `mesh` with about `quads` quads and writes it.
fn cage(
    mesh: &TriMesh,
    chain: &Slices,
    quads: usize,
    out: &str,
    curves_out: Option<&str>,
    creases_out: Option<&str>,
) -> Result<(), String> {
    let spacing = (mesh.surface_area() / quads.max(1) as f64).sqrt();
    let built = chain.build(mesh, spacing);
    for (stage, time) in &built.timings {
        println!("{stage}: {:.2} s", time.as_secs_f64());
    }
    let levels = &built.levels;
    let mut kinds = std::collections::BTreeMap::<(usize, usize), usize>::new();
    for piece in &levels.pieces {
        *kinds.entry((piece.lower.len(), piece.upper.len())).or_default() += 1;
    }
    println!(
        "levels: {}, rings: {}, pieces: {} (rings below, above: count {:?}), open level sets: {}, pieces lost: {}",
        levels.values.len(),
        levels.rings.len(),
        levels.pieces.len(),
        kinds,
        levels.open,
        levels.lost
    );
    let cage = &built.cage;
    let stats = cage.mesh.stats();
    println!(
        "cage: {} vertices, {} faces ({} quads), {} border edges, {} non-manifold edges, {} defects, euler {}",
        stats.vertices,
        stats.faces,
        stats.quads,
        stats.boundary_edges,
        stats.non_manifold_edges,
        cage.defects,
        stats.euler_characteristic()
    );
    println!("poles by valence: {:?}", stats.valences);
    println!(
        "junctions: {}, bridges: {}, caps: {}, creases: {}",
        cage.junctions,
        cage.bridges,
        cage.caps,
        cage.creases.len()
    );
    write_obj_poly(out, &cage.mesh).map_err(|e| e.to_string())?;
    println!("wrote {out}");
    if let Some(path) = curves_out {
        let mut file = BufWriter::new(File::create(path).map_err(|e| format!("{path}: {e}"))?);
        let mut first = 1;
        for curve in &cage.curves {
            for p in curve {
                writeln!(file, "v {} {} {}", p.x, p.y, p.z).map_err(|e| e.to_string())?;
            }
            let indices: Vec<String> = (0..curve.len()).map(|i| (first + i).to_string()).collect();
            writeln!(file, "l {} {}", indices.join(" "), first).map_err(|e| e.to_string())?;
            first += curve.len();
        }
        println!("wrote {path}");
    }
    if let Some(path) = creases_out {
        let text: String = cage.creases.iter().map(|([a, b], w)| format!("{} {} {w}\n", a + 1, b + 1)).collect();
        std::fs::write(path, text).map_err(|e| format!("{path}: {e}"))?;
        println!("wrote {path}");
    }
    Ok(())
}
