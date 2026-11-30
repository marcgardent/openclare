//! Acute corners between a curve drawn and another line.
//!
//! Where a curve drawn meets a line of the shape, or another curve, at a
//! sharp angle, the field matches the arms of the two nearest each other,
//! and the corner between them gets no quarter turn: in the map the two
//! lines are then one grid line, the triangles between them fold, and the
//! curve is let go (#361). A line drawn is a constraint to keep: such a
//! corner is given a quarter turn instead. One quarter turn of index moves
//! from the tip to the vertex across the corner, and the quad there has a
//! sharp corner, which is what it takes to hold both lines.

use std::collections::HashSet;
use std::f64::consts::{FRAC_PI_2, PI};

use super::angle_field::AngleField;
use crate::crossfield::{CrossField, prepare_sized};
use crate::error::Result;
use crate::math::INVALID;
use crate::preprocess::WorkMesh;

/// What [`lock_acute_corners`] did.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Locks {
    /// Corners between two lines, one at least drawn, with no quarter turn.
    pub found: usize,
    /// Of those, the ones given one.
    pub locked: usize,
}

/// Gives a quarter turn to every corner between two lines of `work` where
/// a curve drawn is one of them and the field gives none.
pub fn lock_acute_corners(work: &WorkMesh, field: &CrossField, alignment: f64) -> Result<(CrossField, Locks)> {
    let mut locks = Locks::default();
    if work.guide_lines.is_empty() || work.feature_edges.is_empty() {
        return Ok((field.clone(), locks));
    }
    let mesh = &work.mesh;
    let key = |a: u32, b: u32| (a.min(b), a.max(b));
    let line: HashSet<(u32, u32)> = work.feature_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let shape: HashSet<(u32, u32)> = work.shape_guide_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let guide: HashSet<(u32, u32)> = work.guide_edges.iter().map(|&[a, b]| key(a, b)).collect();
    let drawn = |e: (u32, u32)| guide.contains(&e) && !shape.contains(&e);

    let (topology, frames) = prepare_sized(work)?;
    let twin = &topology.opposite;
    // One face at each vertex, to walk round it from.
    let mut corner_at = vec![u32::MAX; mesh.positions.len()];
    for (f, tri) in mesh.triangles.iter().enumerate() {
        for (k, &v) in tri.iter().enumerate() {
            corner_at[v as usize] = (3 * f + k) as u32;
        }
    }

    // Each corner to hold, as the half-edge into the tip across which the
    // quarter turn goes.
    let mut shifts: Vec<usize> = Vec::new();
    for v in 0..mesh.positions.len() as u32 {
        let start = corner_at[v as usize];
        if start == u32::MAX {
            continue;
        }
        // The faces round `v` in order, each as the half-edge leaving `v`
        // in it; a vertex on a border is passed over.
        let mut fan: Vec<usize> = Vec::new();
        let mut out = start as usize;
        let closed = loop {
            fan.push(out);
            let incoming = 3 * (out / 3) + (out % 3 + 2) % 3;
            let t = twin[incoming];
            if t == INVALID || fan.len() > 64 {
                break false;
            }
            out = t as usize;
            if out == start as usize {
                break true;
            }
        };
        if !closed {
            continue;
        }
        let end_of = |h: usize| mesh.triangles[h / 3][(h % 3 + 1) % 3];
        let lines: Vec<usize> = (0..fan.len()).filter(|&i| line.contains(&key(v, end_of(fan[i])))).collect();
        if lines.len() < 2 {
            continue;
        }
        let here = mesh.positions[v as usize];
        // Quarter turns from the arm of face `f` to the edge from `v` to `w`.
        let turns_to = |f: usize, w: u32| {
            let along = frames.angle_of(f, mesh.positions[w as usize] - here);
            ((along - field.angles[f]) / FRAC_PI_2).round() as i32
        };
        for (n, &first) in lines.iter().enumerate() {
            let last_edge = lines[(n + 1) % lines.len()];
            // The faces from line `first` to the next, counter-clockwise.
            let count = (last_edge + fan.len() - first - 1) % fan.len() + 1;
            let faces: Vec<usize> = (0..count).map(|i| fan[(first + i) % fan.len()]).collect();
            let (a, b) = (end_of(fan[first]), end_of(fan[last_edge]));
            // A curve drawn against a line of the shape: where two curves
            // drawn meet, the field is left as it is.
            if drawn(key(v, a)) == drawn(key(v, b)) {
                continue;
            }
            let mut angle = 0.0;
            let mut jumps = 0;
            for (i, &h) in faces.iter().enumerate() {
                let f = h / 3;
                let tri = mesh.triangles[f];
                let k = h % 3;
                let (p, q) = (mesh.positions[tri[(k + 1) % 3] as usize], mesh.positions[tri[(k + 2) % 3] as usize]);
                angle += (p - here).angle_between(q - here);
                if i + 1 < faces.len() {
                    jumps += field.period_jumps[3 * f + (k + 2) % 3];
                }
            }
            let (f_first, f_last) = (faces[0] / 3, faces[faces.len() - 1] / 3);
            let mut quarter = (turns_to(f_last, b) - turns_to(f_first, a) + jumps).rem_euclid(4);
            if quarter == 0 && angle > PI {
                quarter = 4;
            }
            if quarter != 0 {
                continue;
            }
            locks.found += 1;
            if faces.len() < 2 {
                continue;
            }
            // Across the corner, into `v` from a vertex on no line: the
            // quarter turn of index goes there. The one nearest the middle.
            let on_a_line = |w: u32| topology.neighbors[w as usize].iter().any(|&u| line.contains(&key(w, u)));
            let mut across: Vec<usize> = (0..faces.len() - 1)
                .filter(|&i| !on_a_line(mesh.triangles[faces[i] / 3][(faces[i] % 3 + 2) % 3]))
                .collect();
            across.sort_by_key(|&i| (2 * i + 2).abs_diff(faces.len()));
            let Some(&i) = across.first() else { continue };
            let h = faces[i];
            shifts.push(3 * (h / 3) + (h % 3 + 2) % 3);
        }
    }
    if shifts.is_empty() {
        return Ok((field.clone(), locks));
    }
    let mut angles = AngleField::new(work, &topology, &frames, field, alignment);
    for &h in &shifts {
        // One more quarter turn across `h`: the index leaves the tip, its
        // head, for the vertex across the corner.
        angles.shift(h, -1);
        locks.locked += 1;
    }
    let everything: Vec<u32> = (0..mesh.triangles.len() as u32).collect();
    angles.select(&everything, true);
    angles.solve(&everything);
    angles.select(&everything, false);
    Ok((angles.into_field(), locks))
}
