//! `openclare repair`: the reflection repair of a cage.

use openclare::creases::Crease;
use openclare::mesh::obj;
use openclare::reflection::Kind as Fault;
use openclare::reflection::Score;
use openclare::reflection::repair::{Reason, RepairSettings, Repaired, repair};

use crate::arguments::{Arguments, CommandLine, unknown};
use crate::read_creases;

/// What the command line asks of `repair`.
#[derive(Default)]
struct RepairOptions<'a> {
    settings: RepairSettings,
    creases: Option<&'a str>,
    creases_out: Option<&'a str>,
    apply: bool,
    json: bool,
    paths: Vec<&'a str>,
}

impl<'a> CommandLine<'a> for RepairOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--creases" => rest.value(arg).map(|path| self.creases = Some(path)),
            "--creases-out" => rest.value(arg).map(|path| self.creases_out = Some(path)),
            "--bound" => rest.parsed(arg).map(|bound| self.settings.bound = bound),
            "--crease-fold" => rest.parsed(arg).map(|fold| self.settings.crease_fold = fold),
            "--apply-creases" => {
                self.apply = true;
                Ok(())
            }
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

/// The reflection repair of a cage (`openclare::reflection::repair`): the
/// cage moved in place, the scores before and after, kind by kind.
pub(crate) fn repair_command(args: &[String]) -> Result<(), String> {
    let options = RepairOptions::read(args)?;
    let [input, output] = options.paths[..] else {
        return Err("repair takes a cage and the file to write".into());
    };
    let mut mesh = obj::read_obj_poly(input).map_err(|e| format!("{input}: {e}"))?;
    let given = match options.creases {
        Some(path) => read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?,
        None => Vec::new(),
    };
    let repaired = repair(&mesh, &given, None, &options.settings);
    mesh.positions = repaired.positions.clone();
    obj::write_obj_poly(output, &mesh).map_err(|e| format!("{output}: {e}"))?;
    let mut written = given;
    if options.apply {
        written.extend(repaired.creases.iter().map(|c| (c.edge, 1.0)));
    }
    if let Some(path) = options.creases_out {
        write_creases(path, &written)?;
    }
    let reasons: Vec<(Reason, usize)> = Reason::ALL
        .iter()
        .map(|&reason| (reason, repaired.left.iter().filter(|l| l.reason == reason).count()))
        .collect();
    if options.json {
        print_json(&repaired, &reasons);
    } else {
        print_text(&repaired, &reasons, &options, output, written.len());
    }
    Ok(())
}

/// Writes `creases` in the form `--creases` reads.
fn write_creases(path: &str, creases: &[Crease]) -> Result<(), String> {
    let lines: String = creases.iter().map(|([a, b], weight)| format!("{} {} {weight}\n", a + 1, b + 1)).collect();
    std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))
}

fn print_json(repaired: &Repaired, reasons: &[(Reason, usize)]) {
    let left: Vec<String> = reasons.iter().map(|(reason, n)| format!("\"{}\": {n}", reason.name())).collect();
    println!(
        "{{\"before\": {}, \"after\": {}, \"with_creases\": {}, \"moved\": {}, \"largest_displacement\": {}, \
         \"largest_share\": {}, \"repairs\": {}, \"passes\": {}, \"creases_proposed\": {}, \"left\": {{{}}}}}",
        score_json(&repaired.before),
        score_json(&repaired.after),
        score_json(&repaired.with_creases),
        repaired.moved,
        repaired.largest_displacement,
        repaired.largest_share,
        repaired.repairs,
        repaired.passes,
        repaired.creases.len(),
        left.join(", ")
    );
}

/// A score as JSON: its poles, and the count, worst and median of each kind.
fn score_json(score: &Score) -> String {
    let optional = |value: Option<f64>| value.map_or("null".to_string(), |v| v.to_string());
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
}

fn print_text(repaired: &Repaired, reasons: &[(Reason, usize)], options: &RepairOptions, output: &str, creases: usize) {
    println!("repair   on the cage, under Catmull-Clark: angles measured on the cage, not on its subdivision");
    println!("         {:12} {:>14} {:>14} {:>14}", "", "before", "after", "with creases");
    for kind in Fault::ALL {
        println!(
            "         {:12} {:>14} {:>14} {:>14}",
            kind.name(),
            score_cell(&repaired.before, kind),
            score_cell(&repaired.after, kind),
            score_cell(&repaired.with_creases, kind)
        );
    }
    println!(
        "moved    {} vertices by {} repairs in {} passes; the furthest by {:.6} ({:.3} of its shortest edge; bound {})",
        repaired.moved,
        repaired.repairs,
        repaired.passes,
        repaired.largest_displacement,
        repaired.largest_share,
        options.settings.bound
    );
    println!(
        "creases  {} proposed on edges folding by {} degrees or more{}",
        repaired.creases.len(),
        options.settings.crease_fold,
        if options.apply { ", set" } else { ", not set (--apply-creases sets them)" }
    );
    let left: Vec<String> =
        reasons.iter().filter(|(_, n)| *n > 0).map(|(reason, n)| format!("{n} {}", reason.name())).collect();
    println!(
        "left     {} faults: {}",
        repaired.left.len(),
        if left.is_empty() { "none".into() } else { left.join(", ") }
    );
    println!("         written: {output}");
    if let Some(path) = options.creases_out {
        println!("         written: {path}, {creases} creases");
    }
}

/// One cell of the table: how many faults of `kind`, and the worst.
fn score_cell(score: &Score, kind: Fault) -> String {
    let s = score.of(kind);
    match s.worst {
        Some(worst) if kind.is_angle() => format!("{} (worst {worst:.1})", s.count),
        Some(worst) => format!("{} (worst {worst:.3})", s.count),
        None => "0".to_string(),
    }
}
