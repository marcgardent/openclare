//! `openclare analyse`: what a shape calls for, for the sliders of the add-on.

use openclare::Target;
use openclare::config::RemeshConfig;
use openclare::mesh::obj;

/// What the command line asks of `analyse`.
struct AnalyseOptions<'a> {
    input: &'a str,
    preset: &'a str,
    largest: Option<f64>,
    quads: Option<f64>,
}

impl<'a> AnalyseOptions<'a> {
    fn read(args: &'a [String]) -> Result<Self, String> {
        let input = args.first().ok_or("analyse takes a mesh")?;
        let mut options = Self { input, preset: "organic", largest: None, quads: None };
        let mut rest = args[1..].iter();
        while let Some(arg) = rest.next() {
            let mut value = || rest.next().ok_or(format!("{arg} takes a value"));
            match arg.as_str() {
                "--preset" => options.preset = value()?,
                "--largest" => options.largest = Some(value()?.parse().map_err(|_| "--largest takes a length")?),
                "--quads" => options.quads = Some(value()?.parse().map_err(|_| "--quads takes a number")?),
                other => return Err(format!("unknown option '{other}'")),
            }
        }
        Ok(options)
    }

    /// The largest and smallest quads to propose: for the largest asked
    /// for, or for a number of quads (2000 when neither is given).
    fn sizes(&self, analysis: &openclare::Analysis) -> Result<(f64, f64), String> {
        match (self.largest, self.quads) {
            (Some(_), Some(_)) => Err("analyse takes --largest or --quads, not both".into()),
            (Some(largest), None) if !(largest.is_finite() && largest > 0.0) => {
                Err(format!("--largest {largest} is not a length"))
            }
            (Some(largest), None) => Ok((largest, analysis.smallest_for(largest))),
            (None, quads) => {
                let quads = quads.unwrap_or(2000.0);
                analysis.proposal_for(quads).ok_or(format!("--quads {quads} is not a number of quads"))
            }
        }
    }
}

/// What a shape calls for, and how many quads that makes for a range of
/// smallest quads: what the add-on is to show while its sliders move. The
/// sizes proposed are for the largest quad asked for, or for a number of
/// quads (2000 when neither is given, as `remesh`).
pub(crate) fn analyse_command(args: &[String]) -> Result<(), String> {
    let options = AnalyseOptions::read(args)?;
    let input = options.input;
    let mesh = obj::read_obj(input).map_err(|e| format!("{input}: {e}"))?;
    let config = RemeshConfig::preset(options.preset, Target::QuadCount(1)).map_err(|e| e.to_string())?;
    let started = std::time::Instant::now();
    let analysis = openclare::Analysis::of(&mesh, &Default::default(), &config).map_err(|e| e.to_string())?;
    println!("analysis {:.2} s, once", started.elapsed().as_secs_f64());
    let (largest, smallest) = options.sizes(&analysis)?;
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
    print_steps(&analysis, largest);
    Ok(())
}

/// How many quads, and how much of the surface would call for smaller, for
/// a range of smallest quads under `largest`.
fn print_steps(analysis: &openclare::Analysis, largest: f64) {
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
}
