//! Debug output of the quantization, asked for by environment variables,
//! and the work it counts.

use super::{Kept, Report};

/// Work the statements proven in the research note spare the repair,
/// counted over the whole process for `OPENCLARE_DEBUG_WORK`.
pub(super) mod work {
    use std::sync::atomic::{AtomicUsize, Ordering};

    /// Walks of the repair turned down before the quad mesh is built.
    pub static BUILDS_SPARED: AtomicUsize = AtomicUsize::new(0);
    /// Walks aimed at one turn turned down by the parity of its length along.
    pub static WALKS_SPARED: AtomicUsize = AtomicUsize::new(0);
    /// Turns held no walk is looked for, being sign-definite at their least.
    pub static ATTEMPTS_SPARED: AtomicUsize = AtomicUsize::new(0);
    /// Strips held by the cuts that are of one sign on an arc held open:
    /// never closed, held all the same.
    pub static NEVER_CLOSED_HELD: AtomicUsize = AtomicUsize::new(0);

    pub fn count(counter: &AtomicUsize) {
        counter.fetch_add(1, Ordering::Relaxed);
    }

    pub fn summary() -> String {
        let get = |counter: &AtomicUsize| counter.load(Ordering::Relaxed);
        format!(
            "spared so far: {} quad meshes built, {} aimed walks judged, {} turns aimed at; {} strips held never closed",
            get(&BUILDS_SPARED),
            get(&WALKS_SPARED),
            get(&ATTEMPTS_SPARED),
            get(&NEVER_CLOSED_HELD)
        )
    }
}

/// Debug output of the quantization, asked for by environment variables.
pub(super) struct Trace {
    /// `OPENCLARE_DEBUG_TUBES`: the plain lengths, each way and each of its
    /// candidates.
    pub(super) tubes: bool,
    /// `OPENCLARE_DEBUG_WORK`: the work done.
    pub(super) work: bool,
    /// `OPENCLARE_DEBUG_CORRIDORS`: the turns of the lengths kept left in
    /// their corridor.
    pub(super) corridors: bool,
    /// `OPENCLARE_DEBUG_TURNS`: the turns each closed search leaves shifted.
    pub(super) turns: bool,
}

impl Trace {
    pub(super) fn from_environment() -> Self {
        let asked = |variable: &str| std::env::var_os(variable).is_some();
        Trace {
            tubes: asked("OPENCLARE_DEBUG_TUBES"),
            work: asked("OPENCLARE_DEBUG_WORK"),
            corridors: asked("OPENCLARE_DEBUG_CORRIDORS"),
            turns: asked("OPENCLARE_DEBUG_TURNS"),
        }
    }

    pub(super) fn work_done(&self, report: &Report, cpu_start: f64) {
        if self.work {
            eprintln!(
                "quantization work: {} moves, {} states scanned, cpu {:.2} s; {}",
                report.moves,
                report.scans,
                process_cpu_seconds() - cpu_start,
                work::summary()
            );
        }
    }

    pub(super) fn corridors_kept(&self, kept: &[Kept]) {
        if let Some(first) = kept.first().filter(|_| self.corridors) {
            eprintln!(
                "corridors kept: {} of {} turns held in their corridor, spirals {:.4}",
                first.in_corridor,
                first.held,
                first.spirals.unwrap_or(f64::NAN)
            );
        }
    }
}

/// Processor time used by the whole process so far, in seconds, where the
/// system tells it (for measuring the work done, whatever the load).
pub(super) fn process_cpu_seconds() -> f64 {
    let Ok(stat) = std::fs::read_to_string("/proc/self/stat") else { return 0.0 };
    // Fields after the name in parentheses: user and system time are the
    // 12th and 13th, in clock ticks.
    let fields: Vec<&str> = stat.rsplit(')').next().unwrap_or("").split_whitespace().collect();
    let ticks = |k: usize| fields.get(k).and_then(|field| field.parse::<f64>().ok()).unwrap_or(0.0);
    (ticks(11) + ticks(12)) / 100.0
}
