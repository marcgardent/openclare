//! The repair of whole lengths: walks on the strip network, taken one at a
//! time, that shift the turns less.

use super::flow::{self, Cost, Network};
use super::lengths::{PatchSizes, numbers};
use super::trace::work;
use super::{Report, count_quads, lattice, tubes};
use crate::tmesh::TMesh;

/// How far a set of turns is shifted in all at whole lengths: the sizes of
/// their shifts added up. A walk is judged on the lengths before it and
/// after, again and again for the same lengths before while walks are
/// turned down, and changes a few arcs only: the shifts are kept for the
/// lengths last asked about, and after a walk only the turns through the
/// arcs it changed are worked out again.
pub(super) struct Shifts<'a> {
    every: &'a [tubes::Turn],
    /// Per arc, the turns whose shift it is in.
    turns_of: Vec<Vec<usize>>,
    /// The lengths last asked about, the shift of each turn there and their
    /// sizes added up; the same for the lengths after the last walk judged.
    at: (Vec<i64>, Vec<f64>, f64),
    moved: (Vec<i64>, Vec<f64>, f64),
    /// Per turn, whether a walk changed it.
    touched: Vec<bool>,
}

impl<'a> Shifts<'a> {
    pub(super) fn new(every: &'a [tubes::Turn], arcs: usize) -> Self {
        let mut turns_of = vec![Vec::new(); arcs];
        for (index, turn) in every.iter().enumerate() {
            for &(arc, _) in &turn.shift {
                if turns_of[arc].last() != Some(&index) {
                    turns_of[arc].push(index);
                }
            }
        }
        Self {
            every,
            turns_of,
            at: (Vec::new(), Vec::new(), 0.0),
            moved: (Vec::new(), Vec::new(), 0.0),
            touched: vec![false; every.len()],
        }
    }

    /// The shift of every turn at the lengths `x`.
    pub(super) fn each(every: &[tubes::Turn], x: &[i64]) -> Vec<f64> {
        let lengths = numbers(x);
        every.iter().map(|turn| tubes::value(&turn.shift, &lengths)).collect()
    }

    pub(super) fn total(values: &[f64]) -> f64 {
        values.iter().map(|w| w.abs()).sum()
    }

    /// The turns shifted in all at the lengths `x`.
    pub(super) fn at(&mut self, x: &[i64]) -> f64 {
        if self.at.0 != x {
            if self.moved.0 == x {
                std::mem::swap(&mut self.at, &mut self.moved);
            } else {
                let values = Self::each(self.every, x);
                let total = Self::total(&values);
                self.at = (x.to_vec(), values, total);
            }
        }
        self.at.2
    }

    /// The turns shifted in all at the lengths `moved`, a walk away from `x`.
    pub(super) fn after(&mut self, x: &[i64], moved: &[i64]) -> f64 {
        self.at(x);
        let (at, values, _) = &self.at;
        let mut changed = Vec::new();
        for arc in (0..x.len()).filter(|&arc| at[arc] != moved[arc]) {
            for &turn in &self.turns_of[arc] {
                if !self.touched[turn] {
                    self.touched[turn] = true;
                    changed.push(turn);
                }
            }
        }
        let mut then = values.clone();
        let lengths = numbers(moved);
        for &turn in &changed {
            then[turn] = tubes::value(&self.every[turn].shift, &lengths);
            self.touched[turn] = false;
        }
        let total = Self::total(&then);
        self.moved = (moved.to_vec(), then, total);
        total
    }
}

/// Walks taken one at a time on `x`, guided by a lean towards less shift,
/// taken only if they shift the turns of `every` less in all, cost little
/// away from `target`, keep the number of quads within `budget` if there is
/// one (the number asked for, and how far from it is close enough) and
/// leave the structure intact; then for each turn of `held` still shifted,
/// one at a time. Each of the two is given as much as `effort`: out of work,
/// or hurried, the walks taken so far are kept.
#[allow(clippy::too_many_arguments)]
pub(super) fn repair(
    tmesh: &TMesh,
    network: &Network,
    pull: &[Vec<(f64, f64)>],
    target: &[f64],
    lower: &[i64],
    x: &mut [i64],
    every: &[tubes::Turn],
    held: &[&tubes::Turn],
    corridors: &[&tubes::Corridor],
    budget: Option<(usize, usize)>,
    sphere: &[bool],
    merging: bool,
    effort: &flow::Effort,
    report: &mut Report,
) {
    let repairing = Repairing {
        tmesh,
        network,
        pull,
        target,
        lower,
        weight: target.iter().map(|length| 1.0 / (length + 1.0)).collect(),
        corridors,
        budget,
        sizes: PatchSizes::of(tmesh),
        merging,
        effort,
    };
    let mut shifts = Shifts::new(every, x.len());
    repairing.lessen_all(x, every, &mut shifts, report);
    repairing.lessen_held(x, held, sphere, &mut shifts, report);
}

/// What the walks of a repair are taken on and judged by.
struct Repairing<'a> {
    tmesh: &'a TMesh,
    network: &'a Network,
    pull: &'a [Vec<(f64, f64)>],
    target: &'a [f64],
    lower: &'a [i64],
    weight: Vec<f64>,
    corridors: &'a [&'a tubes::Corridor],
    budget: Option<(usize, usize)>,
    sizes: PatchSizes,
    merging: bool,
    effort: &'a flow::Effort,
}

impl Repairing<'_> {
    /// The cost of the lengths away from the target, with `bias` on top.
    fn cost<'b>(&'b self, bias: &'b [f64]) -> Cost<'b> {
        Cost { target: self.target, weight: &self.weight, lower: self.lower, bias, folds: self.pull }
    }

    /// What `change` costs at `x`, without a lean.
    fn price(&self, x: &[i64], change: &[i64]) -> f64 {
        let plain = self.cost(&[]);
        change
            .iter()
            .enumerate()
            .filter(|&(_, &delta)| delta != 0)
            .map(|(arc, &delta)| plain.of(arc, x[arc] + delta) - plain.of(arc, x[arc]))
            .sum()
    }

    /// Whether the walk from `x` to `moved` may be taken whatever it
    /// shifts: it keeps to the budget and the corridors, and leaves the
    /// structure intact.
    fn sound(&self, x: &[i64], moved: &[i64]) -> bool {
        self.within(x, moved)
            && self.keeps_corridors(x, moved)
            && lattice::build(self.tmesh, moved).defects(self.tmesh, self.merging).is_empty()
    }

    /// Fewer quads shift every turn less: a walk may not take the number of
    /// quads further from the budget than it allows, or than it already is.
    fn within(&self, x: &[i64], moved: &[i64]) -> bool {
        self.budget.is_none_or(|(wanted, allowed)| {
            self.sizes.quads(moved).abs_diff(wanted) <= allowed.max(self.sizes.quads(x).abs_diff(wanted))
        })
    }

    /// A walk that takes a turn out of its corridor, of `corridors`, makes
    /// another strip go its way round, or none (DT-138): it is not taken.
    fn keeps_corridors(&self, x: &[i64], moved: &[i64]) -> bool {
        let (before, after) = (numbers(x), numbers(moved));
        self.corridors.iter().all(|corridor| corridor.room(&after).0 >= 0.0 || corridor.room(&before).0 < 0.0)
    }

    /// The walks that shift the turns of `every` less in all, with a lean
    /// on the arcs of those shifted.
    fn lessen_all(&self, x: &mut [i64], every: &[tubes::Turn], shifts: &mut Shifts, report: &mut Report) {
        let clock = crate::clock::Instant::now();
        let mut bias = vec![0.0; self.target.len()];
        for (turn, shift) in every.iter().zip(Shifts::each(every, x)) {
            if shift.abs() >= 0.5 {
                for &(arc, c) in &turn.shift {
                    bias[arc] += REPAIR_LEAN * shift.signum() * c;
                }
            }
        }
        let mut judge = |x: &[i64], change: &[i64]| self.judge_walk(shifts, x, change);
        let mut effort = self.effort.clone();
        self.network.improve_judged(x, &self.cost(&bias), 1, REPAIR_WALKS, &mut effort, &mut judge);
        report.moves += effort.moves;
        report.scans += effort.scans;
        report.bounded |= effort.is_spent();
        if std::env::var_os("OPENCLARE_DEBUG_TUBES").is_some() {
            eprintln!(
                "  repaired in {:.1} s: {} walks taken, {} turned down",
                clock.elapsed().as_secs_f64(),
                effort.moves,
                effort.misjudged
            );
        }
    }

    /// Whether the walk `change` from `x` shifts the turns less in all, at
    /// a price worth it, and is sound.
    fn judge_walk(&self, shifts: &mut Shifts, x: &[i64], change: &[i64]) -> bool {
        let moved: Vec<i64> = x.iter().zip(change).map(|(a, b)| a + b).collect();
        let now = shifts.at(x);
        let then = shifts.after(x, &moved);
        let cost = self.price(x, change);
        if std::env::var_os("OPENCLARE_DEBUG_REPAIR").is_some() {
            let size = change.iter().filter(|&&d| d != 0).count();
            let sound = self.sound(x, &moved);
            eprintln!("    walk of {size} arcs: shift {now:.1} -> {then:.1}, cost {cost:.2}, sound {sound}");
            return then < now - 0.5 && cost < REPAIR_PRICE * (now - then) && sound;
        }
        // Building the quad mesh is the dearest part of the judgement: only
        // for a walk that is taken otherwise.
        let taken = then < now - 0.5 && cost < REPAIR_PRICE * (now - then);
        if !taken {
            work::count(&work::BUILDS_SPARED);
        }
        taken && self.sound(x, &moved)
    }

    /// Then each turn held that is still shifted, one at a time: a lean on
    /// its arcs alone, a walk taken if it shifts that turn less and the
    /// others not more.
    fn lessen_held(
        &self,
        x: &mut [i64],
        held: &[&tubes::Turn],
        sphere: &[bool],
        shifts: &mut Shifts,
        report: &mut Report,
    ) {
        let clock = crate::clock::Instant::now();
        let mut effort = self.effort.clone();
        let debug_repair = std::env::var_os("OPENCLARE_DEBUG_REPAIR").is_some();
        for &turn in held {
            if effort.is_spent() {
                break;
            }
            let left = shift_of(turn, x);
            if left.abs() < 0.5 {
                continue;
            }
            if self.cannot_lessen(turn, x, left, shifts) {
                work::count(&work::ATTEMPTS_SPARED);
                continue;
            }
            let mut bias = vec![0.0; self.target.len()];
            for &(arc, c) in &turn.shift {
                bias[arc] += AIMED_LEAN * left.signum() * c;
            }
            let parity = sphere[turn.patch] && !debug_repair;
            let mut judge = |x: &[i64], change: &[i64]| self.judge_aimed(turn, parity, shifts, x, change);
            self.network.improve_judged(x, &self.cost(&bias), 1, AIMED_WALKS, &mut effort, &mut judge);
        }
        report.moves += effort.moves;
        report.scans += effort.scans;
        report.bounded |= effort.is_spent();
        if std::env::var_os("OPENCLARE_DEBUG_TUBES").is_some() {
            eprintln!(
                "  aimed in {:.1} s: {} walks taken, {} turned down, {} quads",
                clock.elapsed().as_secs_f64(),
                effort.moves,
                effort.misjudged,
                count_quads(self.tmesh, x)
            );
        }
    }

    /// Whether no walk can be taken for `turn`, shifted by `left` at `x`. A
    /// turn whose shift has its coefficients all of one sign is never
    /// shifted less than with each of its arcs at the least a walk taken
    /// may leave it: then no walk can be taken for it, and none is looked
    /// for (the research note, Remark "Sign-definite turns").
    fn cannot_lessen(&self, turn: &tubes::Turn, x: &[i64], left: f64, shifts: &mut Shifts) -> bool {
        let one_sign = turn.shift.iter().all(|&(_, c)| c > 0.0) || turn.shift.iter().all(|&(_, c)| c < 0.0);
        if !one_sign {
            return false;
        }
        // A walk taking an arc below its bound costs more than any walk
        // taken may when every arc is at or above its bound and the price
        // of one unit below is more than all the rest.
        let plain = self.cost(&[]);
        let rest: f64 = (0..x.len()).map(|arc| plain.of(arc, x[arc])).sum();
        let now = shifts.at(x);
        let bounded = x.iter().zip(self.lower).all(|(&length, &bound)| length >= bound)
            && flow::SHORTFALL - rest >= REPAIR_PRICE * now.max(1.0);
        let least: f64 =
            turn.shift.iter().map(|&(arc, c)| c.abs() * if bounded { self.lower[arc] as f64 } else { 0.0 }).sum();
        least >= left.abs()
    }

    /// Whether the walk `change` from `x` shifts `turn` less and the others
    /// not more, at a price worth it, and is sound. With `parity`, on a
    /// sphere, a turn shifted by one is closed only by a walk that changes
    /// its length along by an odd number: whole and balanced, the two add
    /// up to an even number before the walk and after (the research note,
    /// Corollary "Parity" (c)).
    fn judge_aimed(&self, turn: &tubes::Turn, parity: bool, shifts: &mut Shifts, x: &[i64], change: &[i64]) -> bool {
        let moved: Vec<i64> = x.iter().zip(change).map(|(a, b)| a + b).collect();
        if parity && shift_of(turn, x).abs() == 1.0 && !odd_along(turn, change) {
            debug_assert!(
                shift_of(turn, &moved).abs() >= 1.0,
                "a walk keeping the parity of its length along closed a turn shifted by one on a sphere"
            );
            work::count(&work::WALKS_SPARED);
            return false;
        }
        let now = shifts.at(x);
        let then = shifts.after(x, &moved);
        let cost = self.price(x, change);
        let better = shift_of(turn, &moved).abs() < shift_of(turn, x).abs() - 0.5 && then <= now;
        let sound = better && self.sound(x, &moved);
        if std::env::var_os("OPENCLARE_DEBUG_REPAIR").is_some() {
            eprintln!(
                "    aimed walk: turn {:.0} -> {:.0}, all {now:.0} -> {then:.0}, cost {cost:.2}, sound {sound}",
                shift_of(turn, x),
                shift_of(turn, &moved)
            );
        }
        better && cost < REPAIR_PRICE * (now - then).max(1.0) && sound
    }
}

/// How far `turn` is shifted at the lengths `x`.
fn shift_of(turn: &tubes::Turn, x: &[i64]) -> f64 {
    turn.shift.iter().map(|&(arc, c)| c * x[arc] as f64).sum()
}

/// Whether `change` changes the length along `turn` by an odd number.
fn odd_along(turn: &tubes::Turn, change: &[i64]) -> bool {
    turn.along.iter().map(|&(arc, c)| c as i64 * change[arc]).sum::<i64>().rem_euclid(2) == 1
}

/// The lean given to the search for turns still shifted, per unit of shift.
const REPAIR_LEAN: f64 = 0.5;

/// Most walks judged in the repair: each costs building the quad mesh.
const REPAIR_WALKS: usize = 40;

/// The lean given to the search for one turn held and still shifted, per
/// unit of its shift, and the most walks tried for it.
const AIMED_LEAN: f64 = 3.0;
const AIMED_WALKS: usize = 8;

/// Most the cost of the lengths may grow per unit of shift taken away.
const REPAIR_PRICE: f64 = 2.0;
