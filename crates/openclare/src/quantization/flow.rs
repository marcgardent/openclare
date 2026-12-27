//! Whole numbers on the arcs of a strip network, as close to given targets
//! as the network allows.
//!
//! The network is that of the quad strips to come. A strip crosses a
//! rectangle from one side to the opposite one, so the numbers on the arcs
//! of two opposite sides must add up to the same: a *station* is one such
//! pair of sides, and each arc is tied at either end to one side of a
//! station (or to nothing, on an open border, where strips simply end).
//! Strips have no direction, which makes this a flow in a *bidirected*
//! graph: the problem Heistermann et al. 2023 call minimum-deviation flow.
//!
//! This solver is the approximate one. It starts from a balanced assignment
//! and improves it by walks along which arcs are alternately raised and
//! lowered so that every station stays balanced: through a station from one
//! side to the other, two arcs move the same way; turning back on the same
//! side, they move opposite ways. A closed walk that lowers the cost is
//! applied, until none is found. Walks are searched as negative cycles in a
//! graph of (arc, raise or lower, end reached), with the cost of each move
//! taken alone, so a walk that needs the same arc twice can be misjudged:
//! the result is a local optimum, usually the global one on small cases.

/// Which side of which station an arc end is tied to: `2 * station + side`.
pub(super) type Side = u32;

pub(super) struct Network {
    /// Per arc, the side each of its two ends is tied to; `None` for an end
    /// on an open border.
    ends: Vec<[Option<Side>; 2]>,
    /// Per side, the arc ends tied to it.
    tied: Vec<Vec<(u32, u8)>>,
    /// Arc ends tied to nothing.
    loose: Vec<(u32, u8)>,
    /// Per state, the states reachable in one move from it, in the order
    /// [`Network::for_each_next`] visits them: those of state `s` are
    /// `next[next_start[s]..next_start[s + 1]]`.
    next_start: Vec<u32>,
    next: Vec<u32>,
    /// Per state, the states it is reached from in one move, listed the same
    /// way.
    before_start: Vec<u32>,
    before: Vec<u32>,
}

/// What an assignment costs: per arc, `weight * (x - target)^2`, plus a
/// prohibitive price for every unit below `lower`.
pub(super) struct Cost<'a> {
    pub target: &'a [f64],
    pub weight: &'a [f64],
    pub lower: &'a [i64],
    /// Per arc, a price per unit of its length on top (none if empty): a
    /// lean given to the search.
    pub bias: &'a [f64],
    /// Per arc (none if empty), places along it, as shares of its length,
    /// where a vertex is wanted, and how much: the price of missing one is
    /// that times the square of how far off the nearest vertex is, at the
    /// weight of the arc.
    pub folds: &'a [Vec<(f64, f64)>],
}

/// Price of one unit below a lower bound: more than any walk could save.
pub(super) const SHORTFALL: f64 = 1.0e7;

/// How much a vertex off a place it is wanted at costs, against the same
/// distance off the target.
pub(super) const FOLD_PULL: f64 = 4.0;

/// Cost differences below this are rounding noise.
const NOISE: f64 = 1.0e-9;

impl Cost<'_> {
    pub fn of(&self, arc: usize, x: i64) -> f64 {
        if x < 0 {
            return f64::INFINITY;
        }
        let off = x as f64 - self.target[arc];
        let missing = (self.lower[arc] - x).max(0) as f64;
        let folds: f64 = self.folds.get(arc).map_or(0.0, |folds| {
            folds
                .iter()
                .map(|&(share, strength)| {
                    let at = share * x as f64;
                    strength * (at - at.round()).powi(2)
                })
                .sum()
        });
        self.weight[arc] * (off * off + FOLD_PULL * folds)
            + SHORTFALL * missing * missing
            + self.bias.get(arc).map_or(0.0, |b| b * x as f64)
    }

    #[cfg(test)]
    pub fn total(&self, x: &[i64]) -> f64 {
        x.iter().enumerate().map(|(arc, &value)| self.of(arc, value)).sum()
    }
}

#[derive(Clone, Debug, PartialEq)]
pub(super) struct Effort {
    /// Walks applied.
    pub moves: usize,
    /// Walks found that turned out not to lower the cost.
    pub misjudged: usize,
    /// States looked at in the searches for walks: the work done, whatever
    /// the load of the machine.
    pub scans: u64,
    /// The most of them: past it, a search finds nothing more. The lengths
    /// stay balanced, only less good than they could be.
    pub most: u64,
    /// Whether each walk is searched afresh, from every state again, or from
    /// where the search for the one before stopped: a quarter of the states
    /// to look at on the ogre at 3,000 quads. The walks found are not the
    /// same, nor are the lengths; their cost is, on the whole.
    pub afresh: bool,
    /// Once set, the effort is spent too (see [`crate::hurry`]).
    pub hurry: crate::hurry::Hurry,
    /// Offered the lengths after each move (see [`super::glimpse`]).
    pub glimpse: super::glimpse::Glimpse,
}

impl Effort {
    /// An effort of at most `most` states looked at.
    pub fn at_most(most: u64) -> Self {
        Self {
            moves: 0,
            misjudged: 0,
            scans: 0,
            most,
            afresh: true,
            hurry: Default::default(),
            glimpse: Default::default(),
        }
    }

    /// Whether it ran out: what was found is not all there is to find.
    pub fn is_spent(&self) -> bool {
        self.scans >= self.most || self.hurry.is_set()
    }
}

impl Network {
    pub fn new(ends: Vec<[Option<Side>; 2]>) -> Self {
        let sides = ends.iter().flatten().flatten().map(|&side| side as usize + 1).max().unwrap_or(0);
        // Sides come in pairs: make room for the partner of the last one.
        let mut tied = vec![Vec::new(); sides + sides % 2];
        let mut loose = Vec::new();
        for (arc, pair) in ends.iter().enumerate() {
            for (end, side) in pair.iter().enumerate() {
                match side {
                    Some(side) => tied[*side as usize].push((arc as u32, end as u8)),
                    None => loose.push((arc as u32, end as u8)),
                }
            }
        }
        let mut network = Self {
            ends,
            tied,
            loose,
            next_start: Vec::new(),
            next: Vec::new(),
            before_start: Vec::new(),
            before: Vec::new(),
        };
        // The moves listed once for all: the searches go through them again
        // and again.
        let hub = 4 * network.arcs();
        let (mut next_start, mut next) = (Vec::with_capacity(hub + 2), Vec::new());
        for state in 0..=hub {
            next_start.push(next.len() as u32);
            network.for_each_next(state, |to| next.push(to as u32));
        }
        next_start.push(next.len() as u32);
        (network.before_start, network.before) = turned_round(&next_start, &next);
        (network.next_start, network.next) = (next_start, next);
        network
    }

    /// The states `state` is reached from in one move.
    fn before(&self, state: usize) -> &[u32] {
        &self.before[self.before_start[state] as usize..self.before_start[state + 1] as usize]
    }

    /// The states reachable in one move from `state`, as listed in `new`.
    fn next_of(&self, state: usize) -> &[u32] {
        &self.next[self.next_start[state] as usize..self.next_start[state + 1] as usize]
    }

    pub fn arcs(&self) -> usize {
        self.ends.len()
    }

    /// Whether the two sides of every station carry the same total.
    pub fn is_balanced(&self, x: &[i64]) -> bool {
        self.tied.chunks(2).all(|pair| {
            let total = |side: &Vec<(u32, u8)>| side.iter().map(|&(arc, _)| x[arc as usize]).sum::<i64>();
            total(&pair[0]) == total(&pair[1])
        })
    }

    /// Improves the balanced assignment `x` until no walk lowers its cost, or
    /// `effort` is spent; gives back the effort made.
    pub fn improve(&self, x: &mut [i64], cost: &Cost, mut effort: Effort) -> Effort {
        let largest = cost.target.iter().fold(1.0f64, |a, &b| a.max(b));
        // Big steps first: most of the way is covered in few moves.
        let mut step = 1i64 << (largest.log2().floor() as u32).min(40);
        while step >= 1 {
            self.improve_by(x, cost, step, &mut effort);
            step /= 2;
        }
        effort
    }

    /// The state of a walk: it has just moved `arc` (up if `raise`) and
    /// stands at its end `end`.
    fn state(arc: u32, raise: bool, end: u8) -> usize {
        4 * arc as usize + 2 * raise as usize + end as usize
    }

    fn improve_by(&self, x: &mut [i64], cost: &Cost, step: i64, effort: &mut Effort) {
        self.improve_judged(x, cost, step, usize::MAX, effort, &mut |x: &[i64], change: &[i64]| {
            let saved: f64 = change
                .iter()
                .enumerate()
                .filter(|&(_, &delta)| delta != 0)
                .map(|(arc, &delta)| cost.of(arc, x[arc] + delta) - cost.of(arc, x[arc]))
                .sum();
            saved < -NOISE
        });
    }

    /// Walks of `step` found with `cost` as the guide, each applied if
    /// `judge` (given the lengths and the change) says it helps, until no
    /// walk is left that it would take or `limit` walks have been judged.
    pub fn improve_judged(
        &self,
        x: &mut [i64],
        cost: &Cost,
        step: i64,
        limit: usize,
        effort: &mut Effort,
        judge: &mut dyn FnMut(&[i64], &[i64]) -> bool,
    ) {
        let start = effort.moves + effort.misjudged;
        let hub = 4 * self.arcs();
        // Moves that were tried in a walk and found wanting, set aside so
        // that the search does not come back to the same walk forever.
        let mut barred = vec![false; hub + 1];
        // What it costs to enter each state: the change on its arc. Kept
        // from one walk to the next, only the arcs a walk moved are priced
        // again.
        let mut entry = vec![0.0; hub + 1];
        let price = |entry: &mut [f64], barred: &[bool], x: &[i64], arc: usize| {
            let now = cost.of(arc, x[arc]);
            for raise in [false, true] {
                let moved = cost.of(arc, x[arc] + if raise { step } else { -step }) - now;
                for end in 0..2 {
                    let state = Self::state(arc as u32, raise, end);
                    entry[state] = if barred[state] { f64::INFINITY } else { moved };
                }
            }
        };
        for arc in 0..self.arcs() {
            price(&mut entry, &barred, x, arc);
        }
        let mut search = Search::new(&entry);
        let mut change = vec![0i64; self.arcs()];
        loop {
            if effort.moves + effort.misjudged - start >= limit {
                return;
            }
            let Some(walk) = self.negative_walk(effort, &mut search) else { return };

            for &state in walk.iter().filter(|&&state| state != hub) {
                change[state / 4] += if state / 2 % 2 == 1 { step } else { -step };
            }
            if judge(x, &change) {
                for (arc, delta) in change.iter_mut().enumerate() {
                    if *delta != 0 {
                        x[arc] += *delta;
                        price(&mut entry, &barred, x, arc);
                        for state in 4 * arc..4 * arc + 4 {
                            search.reprice(self, state, entry[state]);
                        }
                    }
                }
                effort.moves += 1;
                effort.glimpse.offer(x);
            } else {
                // Judged on single moves, it looked better than it is. Bar
                // its most expensive move and look again.
                let worst =
                    walk.iter().copied().filter(|&state| state != hub).max_by(|&a, &b| entry[a].total_cmp(&entry[b]));
                effort.misjudged += 1;
                match worst {
                    Some(state) => {
                        barred[state] = true;
                        entry[state] = f64::INFINITY;
                        search.reprice(self, state, f64::INFINITY);
                    }
                    None => return,
                }
            }
            change.fill(0);
        }
    }

    /// The states reachable in one move from `state`, each one a way of
    /// keeping the station just reached balanced.
    fn for_each_next(&self, state: usize, mut visit: impl FnMut(usize)) {
        let hub = 4 * self.arcs();
        if state == hub {
            // From outside the surface, a strip may come in at any border.
            for &(arc, end) in &self.loose {
                visit(Self::state(arc, false, 1 - end));
                visit(Self::state(arc, true, 1 - end));
            }
            return;
        }
        let (arc, raise, end) = ((state / 4) as u32, state / 2 % 2 == 1, (state % 2) as u8);
        let Some(side) = self.ends[arc as usize][end as usize] else {
            visit(hub);
            return;
        };
        // On through the station: the arc taken on the far side moves the
        // same way. Back on the same side: it moves the other way.
        for (through, raise) in [(side ^ 1, raise), (side, !raise)] {
            for &(next, from) in &self.tied[through as usize] {
                if (next, from) != (arc, end) {
                    visit(Self::state(next, raise, 1 - from));
                }
            }
        }
    }

    /// A closed walk whose entry costs add up to less than zero, if there is
    /// one that the search finds (Bellman-Ford from everywhere at once),
    /// afresh or going on from where the search before stopped, as `effort`
    /// says. None once it is spent.
    fn negative_walk(&self, effort: &mut Effort, search: &mut Search) -> Option<Vec<usize>> {
        if search.over {
            search.start_over();
        }
        search.over = effort.afresh;
        let Search { reach, previous, active, next_active, queued, seen, searches, .. } = search;
        for _ in 0..=reach.len() {
            if active.is_empty() || effort.is_spent() {
                return None;
            }
            effort.scans += active.len() as u64;
            for &state in active.iter() {
                queued[state as usize] = false;
            }
            for &state in active.iter() {
                let base = reach[state as usize].0;
                for &next in self.next_of(state as usize) {
                    let (distance, entry) = &mut reach[next as usize];
                    let candidate = base + *entry;
                    if candidate < *distance - NOISE {
                        *distance = candidate;
                        previous[next as usize] = state;
                        if !queued[next as usize] {
                            queued[next as usize] = true;
                            next_active.push(next);
                        }
                    }
                }
            }
            active.clear();
            std::mem::swap(active, next_active);
            if let Some(walk) = cycle_among(previous, active, seen, searches) {
                // Distances through an arc below its bound are so large that
                // the noise in them would hide what is left to find.
                let cost: f64 = walk.iter().map(|&state| reach[state].1).sum();
                search.over |= cost < -0.5 * SHORTFALL;
                return Some(walk);
            }
        }
        None
    }
}

/// What a search for a negative walk works in, kept from one search to the
/// next. Where the walk taken changed no cost, what was found stays true:
/// the next search can go on from there.
struct Search {
    /// Per state, its distance and what it costs to enter it, side by side
    /// as the search reads them together.
    reach: Vec<(f64, f64)>,
    /// Per state, the one the search came from, [`NONE`] if none yet; and
    /// the states to look from in this pass and the next one, each `queued`.
    previous: Vec<u32>,
    active: Vec<u32>,
    next_active: Vec<u32>,
    queued: Vec<bool>,
    /// Which search for a cycle saw each state last, counted over all of
    /// them: no clearing between passes, nor between searches.
    seen: Vec<u64>,
    searches: u64,
    /// Whether the next search forgets all this and starts over.
    over: bool,
}

impl Search {
    /// A search from every state, entered at the costs of `entry`.
    fn new(entry: &[f64]) -> Self {
        let states = entry.len();
        Self {
            reach: entry.iter().map(|&entry| (0.0, entry)).collect(),
            previous: vec![NONE; states],
            active: (0..states as u32).collect(),
            next_active: Vec::with_capacity(states),
            queued: vec![true; states],
            seen: vec![0; states],
            searches: 0,
            over: false,
        }
    }

    /// Forgets all that was found, the costs aside.
    fn start_over(&mut self) {
        let states = self.reach.len() as u32;
        self.reach.iter_mut().for_each(|(distance, _)| *distance = 0.0);
        self.previous.fill(NONE);
        self.queued.fill(true);
        self.active.clear();
        self.active.extend(0..states);
    }

    /// `state` now costs `entry` to enter. The distances found stay the
    /// lengths of walks or more, but the last step to `state` is no longer
    /// one of them; and where it got cheaper, what leads to it is looked at
    /// again.
    fn reprice(&mut self, network: &Network, state: usize, entry: f64) {
        let old = std::mem::replace(&mut self.reach[state].1, entry);
        if entry == old {
            return;
        }
        self.previous[state] = NONE;
        if entry < old {
            for &before in network.before(state) {
                if !self.queued[before as usize] {
                    self.queued[before as usize] = true;
                    self.active.push(before);
                }
            }
        }
    }
}

/// The lists `next` (those of state `s` at `start[s]..start[s + 1]`) turned
/// round: per state, the states that list it, in order.
fn turned_round(start: &[u32], next: &[u32]) -> (Vec<u32>, Vec<u32>) {
    let states = start.len() - 1;
    let mut before_start = vec![0u32; states + 1];
    for &to in next {
        before_start[to as usize + 1] += 1;
    }
    for state in 0..states {
        before_start[state + 1] += before_start[state];
    }
    let mut at = before_start.clone();
    let mut before = vec![0u32; next.len()];
    for from in 0..states {
        for &to in &next[start[from] as usize..start[from + 1] as usize] {
            before[at[to as usize] as usize] = from as u32;
            at[to as usize] += 1;
        }
    }
    (before_start, before)
}

/// A cycle in the `previous` links, looked for from the states in `from`.
/// `seen` holds, per state, the number of the last search that reached it,
/// and `searches` how many there have been: those of earlier calls count as
/// not seen.
fn cycle_among(previous: &[u32], from: &[u32], seen: &mut [u64], searches: &mut u64) -> Option<Vec<usize>> {
    let first = *searches + 1;
    for &start in from {
        *searches += 1;
        let search = *searches;
        let mut state = start;
        while state != NONE && seen[state as usize] < first {
            seen[state as usize] = search;
            state = previous[state as usize];
        }
        if state != NONE && seen[state as usize] == search {
            // Came back onto this very search: `state` is on a cycle.
            let mut walk = vec![state as usize];
            let mut at = previous[state as usize];
            while at != state {
                walk.push(at as usize);
                at = previous[at as usize];
            }
            return Some(walk);
        }
    }
    None
}

/// No state: where a search has not come from anywhere yet.
const NONE: u32 = u32::MAX;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::Rng;

    /// Best balanced assignment with every arc in `0..=top`, by trying all.
    fn brute_force(network: &Network, cost: &Cost, top: i64) -> f64 {
        let arcs = network.arcs();
        let mut x = vec![0i64; arcs];
        let mut best = f64::INFINITY;
        loop {
            if network.is_balanced(&x) {
                best = best.min(cost.total(&x));
            }
            let mut at = 0;
            while at < arcs && x[at] == top {
                x[at] = 0;
                at += 1;
            }
            if at == arcs {
                return best;
            }
            x[at] += 1;
        }
    }

    fn solve(network: &Network, cost: &Cost) -> Vec<i64> {
        let mut x = vec![0; network.arcs()];
        network.improve(&mut x, cost, Effort::at_most(u64::MAX));
        assert!(network.is_balanced(&x));
        x
    }

    #[test]
    fn a_ring_of_stations_takes_one_number_all_round() {
        // Three stations in a ring: arc i runs from the far side of station
        // i to the near side of station i + 1.
        let network = Network::new(vec![[Some(1), Some(2)], [Some(3), Some(4)], [Some(5), Some(0)]]);
        let (target, weight, lower) = ([2.6, 3.4, 2.9], [1.0; 3], [0; 3]);
        let x = solve(&network, &Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] });
        assert_eq!(x, [3, 3, 3]);
    }

    #[test]
    fn a_lower_bound_is_met_whatever_the_targets_say() {
        let network = Network::new(vec![[Some(1), Some(2)], [Some(3), Some(4)], [Some(5), Some(0)]]);
        let (target, weight) = ([0.2, 0.1, 0.3], [1.0; 3]);
        let free = solve(&network, &Cost { target: &target, weight: &weight, lower: &[0; 3], bias: &[], folds: &[] });
        assert_eq!(free, [0, 0, 0]);
        let held =
            solve(&network, &Cost { target: &target, weight: &weight, lower: &[0, 1, 0], bias: &[], folds: &[] });
        assert_eq!(held, [1, 1, 1]);
    }

    #[test]
    fn a_search_stops_at_its_bound_with_balanced_lengths() {
        let mut rng = Rng::new(11);
        let ends: Vec<[Option<Side>; 2]> =
            (0..60).map(|_| std::array::from_fn(|_| Some((rng.next_f64() * 20.0) as u32))).collect();
        let network = Network::new(ends);
        let target: Vec<f64> = (0..60).map(|_| 9.0 * rng.next_f64()).collect();
        let (weight, lower) = ([1.0; 60], [0; 60]);
        let cost = Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] };
        let mut whole = vec![0; 60];
        let full = network.improve(&mut whole, &cost, Effort::at_most(u64::MAX));
        assert!(!full.is_spent());
        for most in [0, 1, full.scans / 2] {
            let mut x = vec![0; 60];
            let effort = network.improve(&mut x, &cost, Effort::at_most(most));
            assert!(effort.is_spent());
            // One round of the search more at most: every state once.
            assert!(effort.scans <= most + 241, "{} of {most}", effort.scans);
            assert!(network.is_balanced(&x));
            assert!(cost.total(&x) <= cost.total(&vec![0; 60]) + 1e-9);
        }
        let mut again = vec![0; 60];
        assert_eq!(network.improve(&mut again, &cost, Effort::at_most(full.scans + 1)).scans, full.scans);
        assert_eq!(again, whole);
    }

    #[test]
    fn the_moves_listed_are_those_visited_in_the_same_order() {
        let mut rng = Rng::new(5);
        let ends: Vec<[Option<Side>; 2]> = (0..40)
            .map(|_| {
                std::array::from_fn(|_| {
                    let pick = (rng.next_f64() * 13.0) as u32;
                    (pick < 12).then_some(pick)
                })
            })
            .collect();
        let network = Network::new(ends);
        for state in 0..=4 * network.arcs() {
            let mut visited = Vec::new();
            network.for_each_next(state, |next| visited.push(next as u32));
            assert_eq!(network.next_of(state), visited.as_slice(), "state {state}");
        }
    }

    /// Forty arcs tied at random to twelve sides, some to a border.
    fn random_network(rng: &mut Rng) -> Network {
        let side = |rng: &mut Rng| {
            let pick = (rng.next_f64() * 13.0) as u32;
            (pick < 12).then_some(pick)
        };
        Network::new((0..40).map(|_| std::array::from_fn(|_| side(rng))).collect())
    }

    #[test]
    fn the_states_before_are_those_that_lead_there() {
        let network = random_network(&mut Rng::new(5));
        let states = 4 * network.arcs() + 1;
        for state in 0..states {
            let before: Vec<u32> =
                (0..states as u32).filter(|&from| network.next_of(from as usize).contains(&(state as u32))).collect();
            assert_eq!(network.before(state), before.as_slice(), "state {state}");
        }
    }

    #[test]
    fn a_search_going_on_finds_a_walk_whenever_one_started_over_does() {
        // Costs that change a few at a time, up and down, or are barred, as
        // the walks taken change them; the walks there are come and go.
        let mut rng = Rng::new(3);
        let (mut walks, mut none) = (0, 0);
        for _ in 0..20 {
            let network = random_network(&mut rng);
            let draw = |rng: &mut Rng| 10.0 * rng.next_f64() - 0.8;
            let mut entry: Vec<f64> = (0..=4 * network.arcs()).map(|_| draw(&mut rng)).collect();
            let mut going_on = Search::new(&entry);
            for _ in 0..60 {
                let mut effort = Effort { afresh: false, ..Effort::at_most(u64::MAX) };
                let found = network.negative_walk(&mut effort, &mut going_on);
                let over = network.negative_walk(&mut Effort::at_most(u64::MAX), &mut Search::new(&entry));
                assert_eq!(found.is_some(), over.is_some());
                let mut repriced: Vec<usize> = (0..4).map(|_| (rng.next_f64() * entry.len() as f64) as usize).collect();
                match found {
                    Some(walk) => {
                        walks += 1;
                        assert!(walk.iter().map(|&state| entry[state]).sum::<f64>() < 0.0);
                        // Listed from its end: each state is reached from
                        // the next one.
                        for (k, &state) in walk.iter().enumerate() {
                            let from = walk[(k + 1) % walk.len()];
                            assert!(network.next_of(from).contains(&(state as u32)));
                        }
                        repriced.push(walk[0]);
                    }
                    None => none += 1,
                }
                for state in repriced {
                    entry[state] = if rng.next_f64() < 0.1 { f64::INFINITY } else { draw(&mut rng) };
                    going_on.reprice(&network, state, entry[state]);
                }
            }
        }
        assert!(walks > 200 && none > 200, "{walks} walks, {none} times none");
    }

    #[test]
    fn going_on_takes_less_work_for_lengths_as_good() {
        let mut rng = Rng::new(17);
        let (mut scans, mut totals) = ([0; 2], [0.0; 2]);
        for _ in 0..20 {
            let ends = (0..300).map(|_| std::array::from_fn(|_| Some((rng.next_f64() * 200.0) as u32))).collect();
            let network = Network::new(ends);
            let target: Vec<f64> = (0..300).map(|_| 9.0 * rng.next_f64()).collect();
            let (weight, lower) = ([1.0; 300], [0; 300]);
            let cost = Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] };
            for (k, afresh) in [true, false].into_iter().enumerate() {
                let mut x = vec![0; 300];
                scans[k] += network.improve(&mut x, &cost, Effort { afresh, ..Effort::at_most(u64::MAX) }).scans;
                assert!(network.is_balanced(&x));
                totals[k] += cost.total(&x);
            }
        }
        println!("scans {scans:?}, costs {totals:?}");
        assert!(2 * scans[1] < scans[0], "{scans:?}");
        assert!((totals[1] / totals[0] - 1.0).abs() < 0.02, "{totals:?}");
    }

    #[test]
    fn strips_end_on_open_borders() {
        // One station between two border arcs, as across a sheet: the two
        // arcs carry the same number, anything else being free.
        let network = Network::new(vec![[None, Some(0)], [Some(1), None]]);
        let (target, weight, lower) = ([4.4, 4.9], [1.0; 2], [0; 2]);
        let x = solve(&network, &Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] });
        assert_eq!(x, [5, 5]);
    }

    #[test]
    fn a_side_split_in_two_shares_out_its_total() {
        // One side of the station carries arc 0, the other arcs 1 and 2
        // (a T-junction); all three end on borders.
        let network = Network::new(vec![[None, Some(0)], [Some(1), None], [Some(1), None]]);
        let (target, weight, lower) = ([5.2, 1.7, 3.5], [1.0; 3], [0; 3]);
        let x = solve(&network, &Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] });
        assert_eq!(x[0], x[1] + x[2]);
        assert_eq!(x, [5, 2, 3]);
    }

    #[test]
    fn small_random_networks_are_solved_to_the_optimum() {
        let mut rng = Rng::new(7);
        let (mut solved, mut total) = (0, 0);
        for _ in 0..60 {
            // Three stations, seven arcs tied at random, some to a border.
            let stations = 3;
            let ends: Vec<[Option<Side>; 2]> = (0..7)
                .map(|_| {
                    std::array::from_fn(|_| {
                        let pick = (rng.next_f64() * (2 * stations + 1) as f64) as u32;
                        (pick < 2 * stations).then_some(pick)
                    })
                })
                .collect();
            let network = Network::new(ends);
            let target: Vec<f64> = (0..7).map(|_| 3.0 * rng.next_f64()).collect();
            let weight: Vec<f64> = (0..7).map(|_| 0.5 + rng.next_f64()).collect();
            let lower = vec![0; 7];
            let cost = Cost { target: &target, weight: &weight, lower: &lower, bias: &[], folds: &[] };
            let x = solve(&network, &cost);
            let best = brute_force(&network, &cost, 5);
            total += 1;
            if cost.total(&x) <= best + 1e-9 {
                solved += 1;
            }
        }
        // A local search: nearly always the optimum, not provably always.
        println!("optimum found on {solved} of {total} networks");
        assert!(solved * 10 >= total * 9, "{solved} of {total}");
    }
}
