//! The ways round a part of the T-mesh that the closing holds, and what
//! is proven of them, checked in debug builds.

use super::flow::Network;
use super::tubes;
use crate::tmesh::TMesh;

/// The ways round a part of `tmesh`, from these places along the sides of
/// its rectangles: every one short enough to go round one part (none is to
/// be shifted by the lengths), and those of them the real lengths shift.
pub(super) fn turns_of(
    tmesh: &TMesh,
    real: &[f64],
    offsets: &[f64],
    lean: f64,
    longest: f64,
) -> (Vec<tubes::Turn>, Vec<tubes::Turn>) {
    let area: f64 = tmesh.patches.iter().filter_map(|patch| patch.sides).map(|sides| sides[0] * sides[1]).sum();
    let side = area.sqrt().max(1.0);
    let found = tubes::turns(tmesh, 4, offsets, longest * side);
    let (mut every, mut held) = (Vec::new(), Vec::new());
    let mut same_way: std::collections::HashSet<Vec<(usize, i64)>> = std::collections::HashSet::new();
    let mut same_ring = std::collections::HashSet::new();
    let debug = std::env::var_os("OPENCLARE_DEBUG_TURNS").is_some();
    for turn in found {
        let shift = tubes::value(&turn.shift, real);
        if debug {
            let first = tmesh.patches[turn.patch].boundary[0] as usize / 2;
            let at = tmesh.nodes[tmesh.arcs[first].nodes[0] as usize].position;
            eprintln!(
                "turn: round {:7.1} shift {:+7.2} lean {:.3} at ({:+.3}, {:+.3}, {:+.3}){}",
                turn.around,
                shift,
                shift.abs() / turn.around,
                at.x,
                at.y,
                at.z,
                if turn.around > longest * side {
                    " too long"
                } else if shift.abs() > lean * turn.around {
                    " leans too much"
                } else {
                    ""
                }
            );
        }
        if turn.around > longest * side || shift.abs() > lean * turn.around {
            continue;
        }
        let key: Vec<(usize, i64)> = turn.shift.iter().map(|&(arc, c)| (arc, c.round() as i64)).collect();
        if !same_way.insert(key) {
            continue;
        }
        // The same ring found again, from another rectangle or the other
        // way round, has the same shift up to its sign; two rings that merely
        // shift as much (a left and a right limb) are both held (DT-065).
        if shift.abs() > TURN_SHIFT && same_ring.insert(ring(&turn.shift)) {
            held.push(turn.clone());
        }
        every.push(turn);
    }
    (every, held)
}

/// A shift as a key that is the same for the shift taken the other way:
/// its whole coefficients, the first made positive.
pub(super) fn ring(shift: &tubes::Expression) -> Vec<(usize, i64)> {
    let sign = shift.first().map_or(1.0, |&(_, c)| c.signum());
    shift.iter().map(|&(arc, c)| (arc, (sign * c).round() as i64)).collect()
}

/// Prints where each turn of `every` that `x` leaves shifted starts, and
/// how far it was shifted by the real lengths.
pub(super) fn debug_turns(
    tmesh: &TMesh,
    every: &[tubes::Turn],
    x: &[i64],
    real: &[f64],
    scale: f64,
    held: &[&tubes::Turn],
) {
    let lengths: Vec<f64> = x.iter().map(|&length| length as f64).collect();
    for turn in every {
        let left = tubes::value(&turn.shift, &lengths);
        if left.abs() < 0.5 {
            continue;
        }
        let first = tmesh.patches[turn.patch].boundary[0] as usize / 2;
        let at = tmesh.nodes[tmesh.arcs[first].nodes[0] as usize].position;
        let kept = held.iter().any(|h| std::ptr::eq(*h, turn) || h.shift == turn.shift);
        eprintln!(
            "  shifted {:+3.0}: round {:6.1} real shift {:+6.2} at ({:+.3}, {:+.3}, {:+.3}){}",
            left,
            scale * turn.around,
            scale * tubes::value(&turn.shift, real),
            at.x,
            at.y,
            at.z,
            if kept { " held" } else { "" }
        );
    }
}

/// In builds with debug assertions, what is proven of `turns` at the whole
/// lengths `x`, which balance every rectangle: their parity on the pieces
/// that are spheres (`sphere`, per rectangle) and, if they were `walked` at
/// `x`, their length along. A break is a bug: it panics, saying where.
pub(super) fn check_turns(
    tmesh: &TMesh,
    network: &Network,
    turns: &[tubes::Turn],
    sphere: &[bool],
    x: &[i64],
    walked: bool,
) {
    if !cfg!(debug_assertions) {
        return;
    }
    assert!(network.is_balanced(x), "whole lengths that do not balance every rectangle");
    let lengths: Vec<f64> = x.iter().map(|&length| length as f64).collect();
    let broken = tubes::broken_by(turns, sphere, &lengths, walked);
    if !broken.is_empty() {
        let at = |patch: usize| {
            let first = tmesh.patches[patch].boundary[0] as usize / 2;
            tmesh.nodes[tmesh.arcs[first].nodes[0] as usize].position
        };
        let first = &turns[broken[0].0];
        panic!(
            "a proven statement on turns breaks on a T-mesh of {} rectangles and {} arcs, first at ({:+.3}, {:+.3}, {:+.3}): {}",
            tmesh.patches.len(),
            tmesh.arcs.len(),
            at(first.patch).x,
            at(first.patch).y,
            at(first.patch).z,
            broken.iter().map(|(_, what)| what.as_str()).collect::<Vec<_>>().join("; ")
        );
    }
}

/// A way round that comes back more than this beside itself, in quad edges,
/// and no more than a share of its way round (beyond, it goes round
/// singularities rather than a part), is held to come back onto itself.
const TURN_SHIFT: f64 = 0.05;
