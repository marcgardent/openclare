//! Borders and hard edges as cuts that are there before the race starts.
//!
//! A *wall* is an edge the quad mesh must have edges along: an open border,
//! or an edge marked as a feature of the shape. Walls are laid as traces, one
//! per straight run, between the vertices where they turn, end or meet: the
//! *corners*, which become nodes.
//!
//! Round a vertex, its walls cut the surface into sectors. In the map each
//! sector spans a whole number of quarter turns: two where a wall just runs
//! on, one at a convex corner, three or more where it turns into the surface.
//! A sector of `k` quarter turns sends out `k - 1` traces, one along each
//! grid direction strictly inside it, exactly as a singularity does all
//! round. A singularity that sits on a wall is covered by the same rule: its
//! sectors simply do not add up to four.

use super::Stretch;
use super::motorcycle::{Junction, Passage, Race, Trace, Wall};
use super::walk::{Axis, Departure, EPSILON, Map};
use crate::math::{INVALID, Vec3};

/// A wall edge seen from one of its ends.
#[derive(Clone, Copy)]
struct Spoke {
    /// The half-edge leaving the vertex along it, in the face counter-
    /// clockwise of it; `None` if that side is off the surface.
    out: Option<usize>,
    /// The half-edge arriving at the vertex along it, in the face clockwise
    /// of it; `None` if that side is off the surface.
    back: Option<usize>,
    /// The vertex at its other end.
    other: u32,
    /// Quarter turns the sector counter-clockwise of it spans in the map; 0
    /// if there is none.
    turns: usize,
    /// Quarter turns from the first spoke of the vertex to this one: what
    /// orders the arcs round the node.
    key: usize,
}

impl Spoke {
    /// One number per wall edge, whichever end it is seen from.
    fn edge(&self) -> usize {
        self.out.unwrap_or(usize::MAX).min(self.back.unwrap_or(usize::MAX))
    }
}

/// Round a vertex the surface is a fan of triangles: closed, or open on a
/// border. A vertex where two sheets of the surface merely touch has
/// several fans, and each is dealt with as a vertex of its own. The spokes
/// of a fan are listed counter-clockwise, from the border if it has one,
/// since the sectors then begin there.
struct Fan {
    vertex: usize,
    spokes: Vec<Spoke>,
    on_border: bool,
}

impl Fan {
    /// The fan whose first spoke is the wall half-edge `first`, its
    /// half-edges flagged in `listed`.
    fn round(map: &Map, is_wall: &[bool], first: usize, listed: &mut [bool]) -> Self {
        let twin = &map.topology.opposite;
        let mut fan = Self { vertex: start_of(map, first) as usize, spokes: Vec::new(), on_border: false };
        let (mut h, mut key) = (first, 0);
        loop {
            listed[h] = true;
            let (arriving, angle) = sector(map, is_wall, h);
            let turns = (angle / std::f64::consts::FRAC_PI_2).round().max(1.0) as usize;
            let back = Some(twin[h]).filter(|&t| t != INVALID).map(|t| t as usize);
            fan.spokes.push(Spoke { out: Some(h), back, other: end_of(map, h), turns, key });
            key += turns;
            let next = twin[arriving];
            if next == INVALID {
                // The far side of the border: a spoke with no sector.
                fan.on_border = true;
                fan.spokes.push(Spoke {
                    out: None,
                    back: Some(arriving),
                    other: start_of(map, arriving),
                    turns: 0,
                    key,
                });
                return fan;
            }
            if next as usize == first {
                return fan;
            }
            h = next as usize;
        }
    }

    /// A fan a wall merely runs through is no corner.
    fn runs_through(&self) -> bool {
        let around = &self.spokes;
        around.len() == 2 && around[0].turns == 2 && (self.on_border || around[1].turns == 2)
    }

    /// The quarter turns of a whole turn round the vertex. Past a border
    /// there is no surface, only room for the rim of the hole to close.
    fn full_turn(&self) -> f64 {
        let turns: usize = self.spokes.iter().map(|spoke| spoke.turns).sum();
        (turns + if self.on_border { 2 } else { 0 }) as f64
    }
}

/// The fans of the vertices on walls, and those of each vertex.
struct Fans {
    fans: Vec<Fan>,
    at: Vec<Vec<usize>>,
}

impl Fans {
    fn round_walls(map: &Map, is_wall: &[bool]) -> Self {
        let twin = &map.topology.opposite;
        let mut fans = Self { fans: Vec::new(), at: vec![Vec::new(); map.mesh.positions.len()] };
        let mut listed = vec![false; is_wall.len()];
        let walls = (0..is_wall.len()).filter(|&h| is_wall[h]);
        let from_borders = walls.clone().filter(|&h| twin[h] == INVALID);
        for first in from_borders.chain(walls) {
            if !listed[first] {
                let fan = Fan::round(map, is_wall, first, &mut listed);
                fans.at[fan.vertex].push(fans.fans.len());
                fans.fans.push(fan);
            }
        }
        fans
    }

    /// The wall edge `edge` seen from its end `vertex`: in whichever fan of
    /// that vertex holds it, and as which of its spokes.
    fn seen_from(&self, vertex: usize, edge: usize) -> (usize, usize) {
        self.at[vertex]
            .iter()
            .find_map(|&fan| {
                let found = self.fans[fan].spokes.iter().position(|candidate| candidate.edge() == edge);
                found.map(|arrival| (fan, arrival))
            })
            .expect("a wall edge is listed at both its ends")
    }

    /// A fan with no node yet and a wall edge not followed: on a closed wall
    /// without a corner.
    fn on_cornerless_wall(&self, node: &[u32], used: &[bool]) -> Option<usize> {
        (0..self.fans.len()).find(|&fan| {
            node[fan] == INVALID && self.fans[fan].spokes.iter().any(|spoke| spoke.out.is_some() && !used[spoke.edge()])
        })
    }
}

/// A wall trace on its way from a corner to the next.
struct Laying {
    id: u32,
    path: Vec<Vec3>,
    stretches: Vec<Stretch>,
    length: f64,
    /// Whether every edge so far is on a border, and on a guide curve.
    border: bool,
    guide: bool,
}

impl Race<'_> {
    /// Lays every wall as a trace and starts the traces their corners send
    /// out. `is_wall` flags half-edges, `is_guide` those of them along a
    /// guide curve; `is_singular`, vertices.
    pub(super) fn lay_walls(&mut self, is_wall: &[bool], is_guide: &[bool], is_singular: &[bool]) {
        let fans = Fans::round_walls(self.map, is_wall);
        let mut node: Vec<u32> = fans
            .fans
            .iter()
            .map(|fan| if fan.runs_through() { INVALID } else { self.new_node(fan, is_singular, true) })
            .collect();
        self.trace_walls(&fans, &mut node, is_wall.len(), is_guide, is_singular);
        self.wall_flat_chords();
        self.start_from_corners(&fans, &node);
    }

    /// A node at the vertex of `fan`, a `corner` or not.
    fn new_node(&mut self, fan: &Fan, is_singular: &[bool], corner: bool) -> u32 {
        self.outcome.junctions.push(Junction::at_wall(
            self.map.mesh.positions[fan.vertex],
            (is_singular[fan.vertex] && !fan.on_border).then_some(fan.vertex as u32),
            corner,
            fan.full_turn(),
        ));
        self.outcome.junctions.len() as u32 - 1
    }

    /// One trace per run of wall from a corner to the next; then, for each
    /// closed wall without a corner, a node on some vertex of it to hang its
    /// single arc on. A border is only ever followed with the surface on its
    /// left.
    fn trace_walls(
        &mut self,
        fans: &Fans,
        node: &mut [u32],
        half_edges: usize,
        is_guide: &[bool],
        is_singular: &[bool],
    ) {
        let mut used = vec![false; half_edges];
        let mut starts: Vec<(usize, usize)> = Vec::new();
        for index in (0..fans.fans.len()).filter(|&index| node[index] != INVALID) {
            starts.extend((0..fans.fans[index].spokes.len()).map(|spoke| (index, spoke)));
        }
        let mut pending = 0;
        loop {
            let Some(&(from, index)) = starts.get(pending) else {
                let Some(fan) = fans.on_cornerless_wall(node, &used) else { break };
                node[fan] = self.new_node(&fans.fans[fan], is_singular, false);
                starts.push((fan, 0));
                continue;
            };
            pending += 1;
            let spoke = fans.fans[from].spokes[index];
            if spoke.out.is_some() && !used[spoke.edge()] {
                let trace = self.follow_wall(fans, node, &mut used, (from, index), is_guide);
                self.outcome.traces.push(trace);
            }
        }
    }

    /// The trace of the wall that leaves fan `from` along its spoke `index`,
    /// up to the next corner; its edges flagged in `used`.
    fn follow_wall(
        &mut self,
        fans: &Fans,
        node: &[u32],
        used: &mut [bool],
        (from, index): (usize, usize),
        is_guide: &[bool],
    ) -> Trace {
        let mut laying = Laying {
            id: self.outcome.traces.len() as u32,
            path: Vec::new(),
            stretches: Vec::new(),
            length: 0.0,
            border: true,
            guide: true,
        };
        let (mut at, mut spoke) = (from, fans.fans[from].spokes[index]);
        let (there, key) = loop {
            used[spoke.edge()] = true;
            let departure = self.lay_edge(&mut laying, fans.fans[at].vertex, spoke, is_guide);
            let other = spoke.other as usize;
            let (there, arrival) = fans.seen_from(other, spoke.edge());
            if node[there] != INVALID {
                self.pass_first(other, laying.id, laying.length, departure);
                laying.path.push(self.map.mesh.positions[other]);
                break (there, fans.fans[there].spokes[arrival].key);
            }
            // No corner there: the wall has exactly one other spoke.
            (at, spoke) = (there, fans.fans[there].spokes[1 - arrival]);
        };
        Trace::wall(
            (node[from], fans.fans[from].spokes[index].key as f64),
            (node[there], key as f64),
            laying.length,
            laying.path,
            laying.stretches,
            laying.border,
            laying.guide,
        )
    }

    /// Lays the wall edge `spoke`, from `vertex`, on the trace: its stretch,
    /// the walls of its two sides, the passage at `vertex` if it is the
    /// first. Gives where the trace departs from in the map.
    fn lay_edge(&mut self, laying: &mut Laying, vertex: usize, spoke: Spoke, is_guide: &[bool]) -> Departure {
        // The trace is told from the face on its left, or from the one on
        // its right where the left is off the surface.
        let (seen_from, forward) = match spoke.out {
            Some(h) => (h, true),
            None => (spoke.back.expect("a spoke has a side"), false),
        };
        let (axis, along, _) = run(self.map, seen_from);
        let axis = if forward { axis } else { (axis + 2) % 4 };
        let corner = if forward { seen_from % 3 } else { (seen_from % 3 + 1) % 3 };
        let face = seen_from / 3;
        laying.stretches.push(Stretch {
            face: face as u32,
            start: self.map.uv[3 * face + corner],
            axis,
            length: along,
            time: laying.length,
        });
        self.pass_first(vertex, laying.id, laying.length, (face, corner, axis));
        for (half, sense) in [(spoke.out, 1.0), (spoke.back, -1.0)] {
            if let Some(half) = half {
                self.wall_side(half, sense, laying, along);
            }
        }
        laying.border &= spoke.back.is_none();
        laying.guide &= [spoke.out, spoke.back].into_iter().flatten().any(|half| is_guide[half]);
        laying.path.push(self.map.mesh.positions[vertex]);
        laying.length += along;
        (face, corner, axis)
    }

    /// The side `half` of a wall edge, as a stretch of the trace laid, which
    /// runs on it with `sense` and is `along` long in the map.
    fn wall_side(&mut self, half: usize, sense: f64, laying: &Laying, along: f64) {
        let (own_axis, own_length, astray) = run(self.map, half);
        if astray > EPSILON.max(1e-3 * own_length) {
            self.outcome.off_grid_edges += 1;
        }
        let time = if sense > 0.0 { laying.length } else { laying.length + along };
        let axis = if sense > 0.0 { own_axis } else { (own_axis + 2) % 4 };
        self.walls[half] = Some(Wall { trace: laying.id, time, sense, length: own_length, axis });
    }

    /// Notes that `trace` passes `vertex` at `time`, unless a trace passed
    /// it before.
    fn pass_first(&mut self, vertex: usize, trace: u32, time: f64, departure: Departure) {
        if self.passages[vertex].is_none() {
            self.passages[vertex] = Some(Passage { trace, time, departure });
        }
    }

    /// A triangle with two edges on the same wall, one after the other, is
    /// flat in the map: its third edge lies on the wall too. A trace that
    /// comes to that edge from the other side stops there, as on the wall
    /// itself, rather than step into a triangle with no inside.
    fn wall_flat_chords(&mut self) {
        let twin = &self.map.topology.opposite;
        for face in 0..self.map.mesh.triangles.len() {
            for k in 0..3 {
                let (first, second, chord) = (3 * face + k, 3 * face + (k + 1) % 3, 3 * face + (k + 2) % 3);
                let (Some(one), Some(other)) = (self.walls[first], self.walls[second]) else { continue };
                let beyond = twin[chord];
                if one.trace != other.trace || beyond == INVALID || self.walls[beyond as usize].is_some() {
                    continue;
                }
                // Seen from the other side the chord runs the way the two
                // edges do, from the start of the first to the end of the second.
                self.walls[beyond as usize] = Some(Wall { length: one.length + other.length, ..one });
            }
        }
    }

    /// The traces of the corners: one along each grid direction strictly
    /// inside a sector.
    fn start_from_corners(&mut self, fans: &Fans, node: &[u32]) {
        let map = self.map;
        for (index, fan) in fans.fans.iter().enumerate().filter(|&(index, _)| node[index] != INVALID) {
            for spoke in &fan.spokes {
                let Some(h) = spoke.out else { continue };
                let (axis, _, _) = run(map, h);
                for quarter in 1..spoke.turns {
                    if let Some(departure) = map.enter_from_vertex(h / 3, h % 3, (axis + quarter as Axis) % 4) {
                        self.start(node[index], (spoke.key + quarter) as f64, departure);
                    }
                }
            }
        }
    }
}

/// The sector counter-clockwise of the wall half-edge `h`, up to the next
/// wall: the half-edge arriving at the vertex along that wall, or along a
/// border, and the angle the sector spans in the map.
fn sector(map: &Map, is_wall: &[bool], h: usize) -> (usize, f64) {
    let twin = &map.topology.opposite;
    let (mut face, mut corner) = (h / 3, h % 3);
    let mut angle = 0.0;
    loop {
        angle += corner_angle(map, face, corner);
        // Counter-clockwise round the vertex is across the edge arriving at
        // it.
        let arriving = 3 * face + (corner + 2) % 3;
        if is_wall[arriving] || twin[arriving] == INVALID {
            return (arriving, angle);
        }
        (face, corner) = (twin[arriving] as usize / 3, twin[arriving] as usize % 3);
    }
}

/// The angle of the map at the corner `corner` of the triangle `face`. A
/// triangle the map lays flat has a corner of half a turn, whichever way
/// rounding tips it.
fn corner_angle(map: &Map, face: usize, corner: usize) -> f64 {
    let [a, b, c] = std::array::from_fn(|k| map.uv[3 * face + (corner + k) % 3]);
    let (to_next, to_previous) = ([b[0] - a[0], b[1] - a[1]], [c[0] - a[0], c[1] - a[1]]);
    let turn = to_next[0] * to_previous[1] - to_next[1] * to_previous[0];
    let reach = to_next[0] * to_previous[0] + to_next[1] * to_previous[1];
    let flat = turn.abs() <= 1e-9 * to_next[0].hypot(to_next[1]) * to_previous[0].hypot(to_previous[1]);
    if flat { turn.abs() } else { turn }.atan2(reach)
}

fn start_of(map: &Map, h: usize) -> u32 {
    map.mesh.triangles[h / 3][h % 3]
}

fn end_of(map: &Map, h: usize) -> u32 {
    map.mesh.triangles[h / 3][(h % 3 + 1) % 3]
}

/// The direction of a half-edge in the map, its length along that
/// direction, and how far it strays from it.
fn run(map: &Map, h: usize) -> (Axis, f64, f64) {
    let (a, b) = (map.uv[h], map.uv[3 * (h / 3) + (h % 3 + 1) % 3]);
    let d = [b[0] - a[0], b[1] - a[1]];
    let along = if d[0].abs() >= d[1].abs() { 0 } else { 1 };
    let axis = (along + if d[along] < 0.0 { 2 } else { 0 }) as Axis;
    (axis, d[along].abs(), d[1 - along].abs())
}
