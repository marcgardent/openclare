//! How many quads along each edge: near its length over the size, under
//! what makes every patch fillable. Round a disk the number is even; on
//! the opposite sides of a four-sided disk it is equal; round a six-sided
//! disk it is even on its even sides and on its odd sides; a disk of two
//! sides or fewer has at least four, a side of three, five or six sides at
//! least two. The two borders of a ring have the same number, since each
//! row goes all the way round: the mean of their lengths, made even when a
//! disk next to it needs it.
//!
//! Equal sides are made so by adding quads to the shorter side. An odd
//! patch is then made even by a strip of quads added across the patches
//! from it to another odd patch, or to a region no patch fills: across a
//! four-sided disk the strip adds one to each of two opposite sides, so
//! that they stay equal, and across a ring one to each of its borders.

use std::collections::{HashMap, VecDeque};

use super::faces::{Faces, Verdict};
use super::graph::Graph;

/// Rounds of adding quads to shorter sides, for each four-sided patch.
const ROUNDS: usize = 64;
/// Strips tried at most from one patch.
const STRIPS: usize = 8;

/// What a patch asks of its numbers, by its number of sides.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Kind {
    /// Four sides: opposite sides equal.
    Grid,
    /// Fewer than four, or five: an even number round it.
    Even,
    /// Six: even on its even sides and on its odd sides.
    Six,
    /// A border of a ring: as many as on the other.
    Ring,
    /// More than six, or not a patch: nothing.
    Free,
}

impl Kind {
    /// What walk `w` asks of its numbers.
    pub fn of(faces: &Faces, w: usize) -> Self {
        match faces.verdict(w) {
            Verdict::Disk => match faces.faces[w].corners.len() {
                4 => Kind::Grid,
                0..=3 | 5 => Kind::Even,
                6 => Kind::Six,
                _ => Kind::Free,
            },
            Verdict::Ring => Kind::Ring,
            _ => Kind::Free,
        }
    }

    /// The parity class of side `side`.
    fn class(self, side: usize) -> usize {
        if self == Kind::Six { side % 2 } else { 0 }
    }
}

/// A walk as the numbers see it: its kind and its sides, as edges; a
/// border of a ring is one side, and has the other border as partner.
struct Constrained {
    kind: Kind,
    sides: Vec<Vec<u32>>,
    partner: usize,
}

struct Solver<'a> {
    numbers: Vec<u32>,
    targets: Vec<f64>,
    patches: Vec<Constrained>,
    faces: &'a Faces,
    /// The side of each (face, edge) on the border of a patch.
    side_of: HashMap<(u32, u32), usize>,
}

/// The number of quads along each edge of `graph`.
pub(super) fn solve(graph: &Graph, faces: &Faces, size: f64) -> Vec<u32> {
    let targets: Vec<f64> = graph.edges.iter().map(|edge| edge.length() / size).collect();
    let mut solver = Solver {
        numbers: targets.iter().map(|&target| (target.round() as u32).max(1)).collect(),
        targets,
        patches: Vec::new(),
        faces,
        side_of: HashMap::new(),
    };
    for (f, face) in faces.faces.iter().enumerate() {
        let kind = Kind::of(faces, f);
        let sides: Vec<Vec<u32>> = if kind == Kind::Ring {
            vec![face.half_edges.iter().map(|half| half / 2).collect()]
        } else {
            face.sides().into_iter().map(|side| side.into_iter().map(|half| half / 2).collect()).collect()
        };
        for (s, side) in sides.iter().enumerate() {
            for &edge in side {
                solver.side_of.insert((f as u32, edge), s);
            }
        }
        let walks = &faces.regions[face.region as usize].walks;
        let partner = walks.iter().map(|&w| w as usize).find(|&w| w != f).unwrap_or(f);
        solver.patches.push(Constrained { kind, sides, partner });
    }
    solver.rings();
    solver.least();
    solver.equal();
    solver.even();
    solver.numbers
}

impl Solver<'_> {
    fn sum(&self, side: &[u32]) -> u32 {
        side.iter().map(|&edge| self.numbers[edge as usize]).sum()
    }

    /// One more quad on the edge of `side` furthest under its length.
    fn add_to(&mut self, side: &[u32]) {
        let edge = side
            .iter()
            .copied()
            .max_by(|&a, &b| {
                let under = |e: u32| self.targets[e as usize] - self.numbers[e as usize] as f64;
                under(a).total_cmp(&under(b))
            })
            .expect("a side has an edge");
        self.numbers[edge as usize] += 1;
    }

    /// The two borders of each ring given the mean of their lengths, at
    /// least four, made even when a disk next to the ring needs an even
    /// number round it.
    fn rings(&mut self) {
        for p in 0..self.patches.len() {
            let partner = self.patches[p].partner;
            if self.patches[p].kind != Kind::Ring || partner <= p {
                continue;
            }
            let (a, b) = (self.patches[p].sides[0].clone(), self.patches[partner].sides[0].clone());
            let length = |side: &[u32]| side.iter().map(|&e| self.targets[e as usize]).sum::<f64>();
            let mean = 0.5 * (length(&a) + length(&b));
            let even = a.iter().chain(&b).any(|&edge| {
                let (left, right) = (self.faces.face_of[2 * edge as usize], self.faces.face_of[2 * edge as usize + 1]);
                [left, right].into_iter().any(|f| matches!(self.patches[f as usize].kind, Kind::Even | Kind::Six))
            });
            let number = if even { 2 * (0.5 * mean).round() as u32 } else { mean.round() as u32 }.max(4);
            self.share(&a, number);
            self.share(&b, number);
        }
    }

    /// `total` quads shared along the edges of `side` by their lengths, at
    /// least one each.
    fn share(&mut self, side: &[u32], total: u32) {
        let length: f64 = side.iter().map(|&e| self.targets[e as usize]).sum();
        for &edge in side {
            let share = if length > 0.0 { self.targets[edge as usize] / length } else { 1.0 / side.len() as f64 };
            self.numbers[edge as usize] = ((share * total as f64).floor() as u32).max(1);
        }
        while self.sum(side) < total {
            self.add_to(side);
        }
    }

    /// At least four quads round a patch of two sides or fewer, two along a
    /// side of three, five or six.
    fn least(&mut self) {
        for p in 0..self.patches.len() {
            let (kind, count) = (self.patches[p].kind, self.patches[p].sides.len());
            if kind == Kind::Even && count <= 2 {
                let all: Vec<u32> = self.patches[p].sides.concat();
                while self.sum(&all) < 4 {
                    self.add_to(&all);
                }
            } else if kind == Kind::Even || kind == Kind::Six {
                for s in 0..count {
                    let side = self.patches[p].sides[s].clone();
                    while self.sum(&side) < 2 {
                        self.add_to(&side);
                    }
                }
            }
        }
    }

    /// Opposite sides of four-sided disks and the two borders of rings made
    /// equal, by adding to the shorter, until nothing changes.
    fn equal(&mut self) {
        let grids = self.patches.iter().filter(|patch| matches!(patch.kind, Kind::Grid | Kind::Ring)).count();
        for _ in 0..ROUNDS * grids.max(1) {
            let mut changed = false;
            for p in 0..self.patches.len() {
                let pairs: Vec<(Vec<u32>, Vec<u32>)> = match self.patches[p].kind {
                    Kind::Grid => [(0, 2), (1, 3)]
                        .into_iter()
                        .map(|(a, b)| (self.patches[p].sides[a].clone(), self.patches[p].sides[b].clone()))
                        .collect(),
                    Kind::Ring if self.patches[p].partner > p => {
                        let partner = self.patches[p].partner;
                        vec![(self.patches[p].sides[0].clone(), self.patches[partner].sides[0].clone())]
                    }
                    _ => continue,
                };
                for (a, b) in pairs {
                    match self.sum(&a).cmp(&self.sum(&b)) {
                        std::cmp::Ordering::Less => self.add_to(&a),
                        std::cmp::Ordering::Greater => self.add_to(&b),
                        std::cmp::Ordering::Equal => continue,
                    }
                    changed = true;
                }
            }
            if !changed {
                return;
            }
        }
    }

    /// The classes of patch `p` with an odd number of quads.
    fn odd(&self, p: usize) -> Vec<usize> {
        let patch = &self.patches[p];
        let classes = match patch.kind {
            Kind::Even => 1,
            Kind::Six => 2,
            _ => 0,
        };
        (0..classes)
            .filter(|&class| {
                let total: u32 = (0..patch.sides.len())
                    .filter(|&s| patch.kind.class(s) == class)
                    .map(|s| self.sum(&patch.sides[s]))
                    .sum();
                total % 2 == 1
            })
            .collect()
    }

    /// Every odd patch made even by a strip, where one can be laid.
    fn even(&mut self) {
        for p in 0..self.patches.len() {
            for _ in 0..STRIPS {
                let Some(&class) = self.odd(p).first() else { break };
                let Some(strip) = self.strip(p, class) else { break };
                for edge in strip {
                    self.numbers[edge as usize] += 1;
                }
            }
        }
    }

    /// The face across `edge` from `face`.
    fn across(&self, edge: u32, face: u32) -> u32 {
        let (left, right) = (self.faces.face_of[2 * edge as usize], self.faces.face_of[2 * edge as usize + 1]);
        if left == face { right } else { left }
    }

    /// The shortest strip from class `class` of patch `p` to another odd
    /// patch or to a free region: the edges to add a quad to.
    fn strip(&self, p: usize, class: usize) -> Option<Vec<u32>> {
        let patch = &self.patches[p];
        let mut parent: HashMap<u32, Option<u32>> = HashMap::new();
        let mut queue = VecDeque::new();
        for (_, side) in patch.sides.iter().enumerate().filter(|(s, _)| patch.kind.class(*s) == class) {
            for &edge in side {
                if parent.insert(edge, None).is_none() {
                    queue.push_back((edge, p as u32));
                }
            }
        }
        while let Some((edge, from)) = queue.pop_front() {
            let other = self.across(edge, from);
            let Some(next) = self.onward(edge, other, p) else {
                return Some(self.path(&parent, edge));
            };
            for following in next {
                if let std::collections::hash_map::Entry::Vacant(slot) = parent.entry(following) {
                    slot.insert(Some(edge));
                    queue.push_back((following, other));
                }
            }
        }
        None
    }

    /// Where a strip that comes into `face` through `edge` goes on: none
    /// when it can end there (a free region, or an odd class of a patch
    /// other than where it began), else the edges it may leave by.
    fn onward(&self, edge: u32, face: u32, start: usize) -> Option<Vec<u32>> {
        let patch = &self.patches[face as usize];
        if patch.kind == Kind::Free {
            return None;
        }
        let side = self.side_of[&(face, edge)];
        match patch.kind {
            Kind::Free => None,
            Kind::Grid => Some(patch.sides[(side + 2) % 4].clone()),
            Kind::Ring => Some(self.patches[patch.partner].sides[0].clone()),
            kind => {
                let class = kind.class(side);
                if face as usize != start && self.odd(face as usize).contains(&class) {
                    return None;
                }
                Some(
                    (0..patch.sides.len())
                        .filter(|&s| kind.class(s) == class)
                        .flat_map(|s| patch.sides[s].iter().copied())
                        .filter(|&other| other != edge)
                        .collect(),
                )
            }
        }
    }

    fn path(&self, parent: &HashMap<u32, Option<u32>>, mut edge: u32) -> Vec<u32> {
        let mut path = vec![edge];
        while let Some(&Some(before)) = parent.get(&edge) {
            path.push(before);
            edge = before;
        }
        path
    }
}
