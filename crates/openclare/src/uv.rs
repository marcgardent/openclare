//! Texture coordinates that come with a quad mesh for free: its own grid.
//!
//! A quad mesh is, almost everywhere, a piece of squared paper. Laying a
//! quad on a unit square and unfolding its neighbours next to it, edge by
//! edge, gives every corner a place on a whole-number grid, with no
//! stretching at all: this is the map the chain worked in, read back from
//! the mesh it made. Round an irregular vertex the paper does not close up,
//! and somewhere the unfolding has to be cut.
//!
//! Two layers come out of it, one pair of coordinates per corner of each
//! face, face after face:
//!
//! - the **grid**: one unfolding per connected piece, each quad a unit
//!   square. Stripes and checkers drawn with it follow the edges across the
//!   whole surface, but parts of it land on top of each other: it is for
//!   patterns that repeat, not for painting.
//! - the **atlas**: the same unfolding, stopped wherever it would land on
//!   ground already taken and started again from there. Each island is a
//!   patch of squares that covers nothing else, and the islands are packed
//!   into the unit square: this one can be painted on. Its cuts are the
//!   seams.
//!
//! In both, a quad takes the same room whatever its size on the surface:
//! where quads are smaller, the texture is finer.

use std::collections::{HashMap, HashSet, VecDeque};

use rayon::prelude::*;

use crate::mesh::PolyMesh;
use crate::threads::pooled;

/// What [`unfold`] gives.
#[derive(Clone, Debug, Default)]
pub struct Layers {
    /// Per corner, in whole numbers of quads.
    pub grid: Vec<[f64; 2]>,
    /// Per corner, within the unit square.
    pub atlas: Vec<[f64; 2]>,
    /// Edges, as their two vertices, where the atlas is cut.
    pub seams: Vec<[u32; 2]>,
    /// How many islands the atlas has.
    pub islands: usize,
}

/// The corners of a unit cell, counter-clockwise from its origin.
const CORNERS: [[i64; 2]; 4] = [[0, 0], [1, 0], [1, 1], [0, 1]];
/// The cell across each side of a cell, side `s` running from corner `s`.
const ACROSS: [[i64; 2]; 4] = [[0, -1], [1, 0], [0, 1], [-1, 0]];
/// About how many islands it takes to cross the atlas: an island reaches no
/// farther from where it started than its share of that.
const ISLANDS_ACROSS: f64 = 6.0;
/// However small the mesh, an island may reach this many quads: a mesh of
/// a few hundred quads is not worth cutting up.
const MIN_REACH: i64 = 16;
/// Room left round the atlas, in quads.
const MARGIN: f64 = 0.5;
/// How many lines of the sheet the islands are packed on go to a quad.
/// Between two islands there is always one of them: a quarter of a quad,
/// six texels in an image of 2048 for a mesh of 3000 quads.
const FINER: usize = 4;
/// Fewest quads of an island that is tried all four ways round.
const TURNED_FROM: usize = 8;

/// Where a quad sits in an unfolding: its cell, and which of the cell's
/// corners its first corner is.
#[derive(Clone, Copy, PartialEq, Eq)]
struct Place {
    cell: [i64; 2],
    turn: usize,
}

impl Place {
    fn corner(self, k: usize) -> [i64; 2] {
        let [x, y] = CORNERS[(k + self.turn) % 4];
        [self.cell[0] + x, self.cell[1] + y]
    }

    /// Where the quad across edge `k` (from corner `k` to the next) sits, if
    /// that edge is its own edge `j`.
    fn across(self, k: usize, j: usize) -> Place {
        let side = (k + self.turn) % 4;
        let [dx, dy] = ACROSS[side];
        Place { cell: [self.cell[0] + dx, self.cell[1] + dy], turn: (side + 2 + 4 - j) % 4 }
    }
}

/// Unfolds `mesh` into its two layers of texture coordinates.
pub fn unfold(mesh: &PolyMesh) -> Layers {
    let quads = QuadEdges::of(mesh);
    let first_corner: Vec<usize> = mesh
        .faces
        .iter()
        .scan(0, |next, face| {
            let first = *next;
            *next += face.len();
            Some(first)
        })
        .collect();
    let grid = grid_layer(&quads, &first_corner);
    let islands = Islands::grow(&quads);
    let atlas = islands.atlas_layer(&first_corner, &islands.pack());
    let seams = islands.seams(&quads);
    Layers { grid, atlas, seams, islands: islands.boxes.len() }
}

/// The edges of the quads of a mesh: which face has the edge from `a` to
/// `b`, and as which of its edges.
struct QuadEdges<'a> {
    mesh: &'a PolyMesh,
    edge_of: HashMap<(u32, u32), (usize, usize)>,
}

impl<'a> QuadEdges<'a> {
    fn of(mesh: &'a PolyMesh) -> Self {
        let mut edge_of: HashMap<(u32, u32), (usize, usize)> = HashMap::new();
        for (f, face) in mesh.faces.iter().enumerate().filter(|(_, face)| face.len() == 4) {
            for k in 0..4 {
                edge_of.insert((face[k], face[(k + 1) % 4]), (f, k));
            }
        }
        QuadEdges { mesh, edge_of }
    }

    /// The quad across edge `k` of quad `f`, and which of its edges that is.
    fn neighbour(&self, f: usize, k: usize) -> Option<(usize, usize)> {
        let face = &self.mesh.faces[f];
        self.edge_of.get(&(face[(k + 1) % 4], face[k])).copied()
    }
}

/// The grid: every quad placed once, by the first to reach it, each piece
/// from zero up, so that numbers stay small.
fn grid_layer(quads: &QuadEdges, first_corner: &[usize]) -> Vec<[f64; 2]> {
    let mesh = quads.mesh;
    let mut placed: Vec<Option<Place>> = vec![None; mesh.faces.len()];
    for seed in (0..mesh.faces.len()).filter(|&f| mesh.faces[f].len() == 4) {
        if placed[seed].is_some() {
            continue;
        }
        placed[seed] = Some(Place { cell: [0, 0], turn: 0 });
        let mut queue = VecDeque::from([seed]);
        while let Some(f) = queue.pop_front() {
            let place = placed[f].expect("queued once placed");
            for k in 0..4 {
                if let Some((g, j)) = quads.neighbour(f, k)
                    && placed[g].is_none()
                {
                    placed[g] = Some(place.across(k, j));
                    queue.push_back(g);
                }
            }
        }
    }
    let mut lowest: HashMap<usize, [i64; 2]> = HashMap::new();
    let piece = pieces_of(mesh, &quads.edge_of);
    for (f, place) in placed.iter().enumerate() {
        if let Some(place) = place {
            let low = lowest.entry(piece[f]).or_insert(place.cell);
            *low = [low[0].min(place.cell[0]), low[1].min(place.cell[1])];
        }
    }
    let corners: usize = mesh.faces.iter().map(Vec::len).sum();
    let mut grid = vec![[0.0; 2]; corners];
    for (f, place) in placed.iter().enumerate() {
        match place {
            Some(place) => {
                let low = lowest[&piece[f]];
                for k in 0..4 {
                    let [x, y] = place.corner(k);
                    grid[first_corner[f] + k] = [(x - low[0]) as f64, (y - low[1]) as f64];
                }
            }
            None => lay_polygon(&mut grid[first_corner[f]..][..mesh.faces[f].len()], [0.0, 0.0], 1.0),
        }
    }
    grid
}

/// The islands of the atlas: each face, the island it is in and its place
/// there, and the cells each island spans.
struct Islands<'a> {
    mesh: &'a PolyMesh,
    island_of: Vec<usize>,
    place_in: Vec<Place>,
    /// Per island, its lowest and highest cells: `[x, y, x, y]`.
    boxes: Vec<[i64; 4]>,
}

/// Where the islands went on the sheet: the corner of each, how many
/// quarters it was turned, and how wide the sheet is, margins included, in
/// quads.
struct Packing {
    corner_of: Vec<[f64; 2]>,
    quarter_of: Vec<usize>,
    extent: f64,
}

impl<'a> Islands<'a> {
    /// Islands that never land on ground already taken, and that stay
    /// within a square of their own. Left to itself an unfolding sprawls (a
    /// cube opens into one long strip of six faces), and sprawling islands
    /// leave most of an atlas empty.
    fn grow(quads: &QuadEdges<'a>) -> Self {
        let mesh = quads.mesh;
        let count = mesh.faces.iter().filter(|face| face.len() == 4).count();
        let reach = (((count as f64).sqrt() / ISLANDS_ACROSS).round() as i64).max(MIN_REACH);
        let mut islands = Islands {
            mesh,
            island_of: vec![usize::MAX; mesh.faces.len()],
            place_in: vec![Place { cell: [0, 0], turn: 0 }; mesh.faces.len()],
            boxes: Vec::new(),
        };
        for seed in 0..mesh.faces.len() {
            if islands.island_of[seed] != usize::MAX {
                continue;
            }
            let island = islands.boxes.len();
            islands.island_of[seed] = island;
            let bounds = if mesh.faces[seed].len() == 4 { islands.grow_from(quads, seed, reach) } else { [0; 4] };
            islands.boxes.push(bounds);
        }
        islands
    }

    /// Grows the island of the quad `seed` from it, no farther than `reach`
    /// cells; returns its bounds.
    fn grow_from(&mut self, quads: &QuadEdges, seed: usize, reach: i64) -> [i64; 4] {
        let (mesh, island) = (self.mesh, self.island_of[seed]);
        let mut bounds = [0, 0, 0, 0];
        let mut taken: HashSet<[i64; 2]> = HashSet::from([[0, 0]]);
        // Which vertex of the mesh sits at each corner of the paper. One
        // place, one vertex: two quads side by side on the paper are then
        // side by side on the surface, and four round a corner of the paper
        // are round one vertex. Without it a quad can land next to one it
        // has nothing to do with, round an irregular vertex say, with no
        // room between them; and what is painted or baked there is read by
        // both along the edge they seem to share.
        let mut vertex_at: HashMap<[i64; 2], u32> = HashMap::new();
        for k in 0..4 {
            vertex_at.insert(self.place_in[seed].corner(k), mesh.faces[seed][k]);
        }
        let mut queue = VecDeque::from([seed]);
        while let Some(f) = queue.pop_front() {
            let place = self.place_in[f];
            for k in 0..4 {
                let Some((g, j)) = quads.neighbour(f, k) else { continue };
                let there = place.across(k, j);
                let within = there.cell.iter().all(|c| c.abs() <= reach);
                let agrees =
                    (0..4).all(|c| vertex_at.get(&there.corner(c)).is_none_or(|&vertex| vertex == mesh.faces[g][c]));
                if self.island_of[g] == usize::MAX && within && agrees && taken.insert(there.cell) {
                    for c in 0..4 {
                        vertex_at.insert(there.corner(c), mesh.faces[g][c]);
                    }
                    self.island_of[g] = island;
                    self.place_in[g] = there;
                    let [x, y] = there.cell;
                    bounds = [bounds[0].min(x), bounds[1].min(y), bounds[2].max(x), bounds[3].max(y)];
                    queue.push_back(g);
                }
            }
        }
        bounds
    }

    /// How many cells an island spans each way.
    fn size_of(&self, island: usize) -> [usize; 2] {
        let bounds = self.boxes[island];
        [(bounds[2] - bounds[0] + 1) as usize, (bounds[3] - bounds[1] + 1) as usize]
    }

    /// Fits the islands into one sheet of squared paper; see [`Sheet`].
    fn pack(&self) -> Packing {
        let mut cells_of: Vec<Vec<[usize; 2]>> = vec![Vec::new(); self.boxes.len()];
        for f in 0..self.mesh.faces.len() {
            let (island, low) = (self.island_of[f], self.boxes[self.island_of[f]]);
            let cell = self.place_in[f].cell;
            cells_of[island].push([(cell[0] - low[0]) as usize, (cell[1] - low[1]) as usize]);
        }
        let shapes = Shapes { sizes: (0..self.boxes.len()).map(|island| self.size_of(island)).collect(), cells_of };
        let total: usize = FINER * FINER * shapes.cells_of.iter().map(Vec::len).sum::<usize>();
        let widest = (0..self.boxes.len())
            .map(|island| {
                (0..shapes.ways_of(island)).map(|quarter| shapes.width_of(island, quarter)).min().unwrap_or(0)
            })
            .max()
            .unwrap_or(FINER);
        let mut order: Vec<usize> = (0..self.boxes.len()).collect();
        order.sort_by(|&a, &b| shapes.cells_of[b].len().cmp(&shapes.cells_of[a].len()).then(a.cmp(&b)));
        // How wide a sheet packs best is not known beforehand: a few are
        // tried, each on a thread of its own (a model in thousands of pieces
        // has thousands of islands to place, five times over), and the one
        // that ends up nearest to a square is kept.
        let sheets =
            [1.05, 1.2, 1.35, 1.5, 1.7].map(|room: f64| ((room * total as f64).sqrt().ceil() as usize).max(widest));
        let pack = |sheet: usize| Sheet::new(sheet).pack(&shapes, &order);
        let packed: Vec<(Vec<[usize; 3]>, usize)> = if crate::threads::limit().is_some() {
            pooled(|| sheets.par_iter().map(|&sheet| pack(sheet)).collect())
        } else {
            std::thread::scope(|scope| {
                let pack = &pack;
                let trials: Vec<_> = sheets.iter().map(|&sheet| scope.spawn(move || pack(sheet))).collect();
                trials.into_iter().map(|trial| trial.join().expect("an atlas packed without a panic")).collect()
            })
        };
        let (corner_of, side) = packed.into_iter().min_by_key(|&(_, side)| side).expect("there are widths to try");
        Packing {
            // Half a cell of margin round the sheet.
            extent: side as f64 / FINER as f64 + 2.0 * MARGIN,
            quarter_of: corner_of.iter().map(|c| c[2]).collect(),
            corner_of: corner_of
                .iter()
                .map(|c| [c[0] as f64 / FINER as f64 + MARGIN, c[1] as f64 / FINER as f64 + MARGIN])
                .collect(),
        }
    }

    /// The atlas: each face where its island was packed.
    fn atlas_layer(&self, first_corner: &[usize], packing: &Packing) -> Vec<[f64; 2]> {
        let extent = packing.extent;
        let corners: usize = self.mesh.faces.iter().map(Vec::len).sum();
        let mut atlas = vec![[0.0; 2]; corners];
        for (f, face) in self.mesh.faces.iter().enumerate() {
            let (island, low) = (self.island_of[f], self.boxes[self.island_of[f]]);
            let origin = packing.corner_of[island];
            if face.len() == 4 {
                let [wide, high] = self.size_of(island).map(|cells| cells as f64);
                for k in 0..4 {
                    let [x, y] = self.place_in[f].corner(k);
                    // A corner of the paper turns as the cells do.
                    let (x, y) = ((x - low[0]) as f64, (y - low[1]) as f64);
                    let [x, y] = match packing.quarter_of[island] {
                        0 => [x, y],
                        1 => [high - y, x],
                        2 => [wide - x, high - y],
                        _ => [y, wide - x],
                    };
                    atlas[first_corner[f] + k] = [(origin[0] + x) / extent, (origin[1] + y) / extent];
                }
            } else {
                let slot = &mut atlas[first_corner[f]..][..face.len()];
                lay_polygon(slot, [origin[0] / extent, origin[1] / extent], 1.0 / extent);
            }
        }
        atlas
    }

    /// The seams: the edges whose two sides do not meet in the atlas.
    fn seams(&self, quads: &QuadEdges) -> Vec<[u32; 2]> {
        let edge_of = &quads.edge_of;
        let mut seams = Vec::new();
        for (&(a, b), &(f, k)) in edge_of {
            if a < b || !edge_of.contains_key(&(b, a)) {
                let Some((g, j)) = quads.neighbour(f, k) else { continue };
                let meets = self.island_of[f] == self.island_of[g]
                    && self.place_in[f].corner(k) == self.place_in[g].corner((j + 1) % 4)
                    && self.place_in[f].corner((k + 1) % 4) == self.place_in[g].corner(j);
                if !meets && a < b {
                    seams.push([a, b]);
                } else if !meets && !edge_of.contains_key(&(b, a)) {
                    seams.push([b, a]);
                }
            }
        }
        seams.sort_unstable();
        seams.dedup();
        seams
    }
}

/// The shapes of the islands: how many cells each spans each way, and its
/// cells from its lowest corner.
struct Shapes {
    sizes: Vec<[usize; 2]>,
    cells_of: Vec<Vec<[usize; 2]>>,
}

impl Shapes {
    /// How many ways round an island is tried. A few quads are not worth
    /// turning: there are thousands of such islands on a model in many
    /// pieces, and they fit anywhere.
    fn ways_of(&self, island: usize) -> usize {
        if self.cells_of[island].len() < TURNED_FROM { 1 } else { 4 }
    }

    /// How many lines of the sheet an island takes across, turned by
    /// `quarter`.
    fn width_of(&self, island: usize, quarter: usize) -> usize {
        FINER * self.sizes[island][quarter % 2]
    }

    /// The cells of an island turned by `quarter`: turned by a quarter it
    /// is as good an island, and often fits where it did not.
    fn turned(&self, island: usize, quarter: usize) -> Vec<[usize; 2]> {
        let [wide, high] = self.sizes[island];
        self.cells_of[island]
            .iter()
            .map(|&[x, y]| match quarter {
                0 => [x, y],
                1 => [high - 1 - y, x],
                2 => [wide - 1 - x, high - 1 - y],
                _ => [y, wide - 1 - x],
            })
            .collect()
    }
}

/// Packing: the islands are fitted into one sheet of squared paper, the
/// largest first, each at the first place where none of its cells is taken
/// or touches one that is. They are odd shapes, and boxes round them would
/// leave most of the sheet empty. The sheet is ruled finer than the quads,
/// [`FINER`] lines to a quad, and an island may sit on any of them: the room
/// kept between two islands is one such line, a fraction of a quad, where a
/// whole quad between them was most of what an atlas of few large islands
/// lost.
struct Sheet {
    width: usize,
    /// Rows of the sheet, added as needed: true where a square is taken or
    /// is next to one that is.
    closed: Vec<Vec<bool>>,
    /// How many squares of each row are still free: a row with fewer than a
    /// quad takes is passed over without being looked at.
    free_in: Vec<usize>,
    /// Rows before it are full, and not worth looking at again.
    first_free_row: usize,
    /// Where the last island of each shape went: nothing is ever given
    /// back, so the next one of that shape has no place before it. A model
    /// in thousands of pieces has thousands of islands of one quad.
    last_of: HashMap<Vec<[usize; 2]>, [usize; 2]>,
}

impl Sheet {
    fn new(width: usize) -> Self {
        Sheet { width, closed: Vec::new(), free_in: Vec::new(), first_free_row: 0, last_of: HashMap::new() }
    }

    /// The islands placed in `order`: the corner and the quarter turn of
    /// each, and the side of the sheet.
    fn pack(mut self, shapes: &Shapes, order: &[usize]) -> (Vec<[usize; 3]>, usize) {
        let mut corner_of = vec![[0usize; 3]; shapes.sizes.len()];
        for &island in order {
            let ([x, y], quarter, cells) = self.place_of(shapes, island);
            corner_of[island] = [x, y, quarter];
            self.take(x, y, &cells);
        }
        (corner_of, self.width.max(self.closed.len().saturating_sub(1)).max(FINER))
    }

    /// The first place that takes the island, each way round it is tried; the
    /// lowest of them, then the leftmost, is where it goes. The sheet is wide
    /// enough for one of them at least.
    fn place_of(&mut self, shapes: &Shapes, island: usize) -> ([usize; 2], usize, Vec<[usize; 2]>) {
        let mut best: Option<([usize; 2], usize, Vec<[usize; 2]>)> = None;
        for quarter in 0..shapes.ways_of(island) {
            let width = shapes.width_of(island, quarter);
            if width > self.width {
                continue;
            }
            let cells = shapes.turned(island, quarter);
            // No lower than the best found so far is worth looking at.
            let last_row = best.as_ref().map_or(usize::MAX, |(at, _, _)| at[1]);
            let Some([x, y]) = self.first_fit(&cells, width, last_row) else { continue };
            self.last_of.insert(cells.clone(), [x, y]);
            if best.as_ref().is_none_or(|(at, _, _)| (y, x) < (at[1], at[0])) {
                best = Some(([x, y], quarter, cells));
            }
        }
        best.expect("a row past the last one is always free")
    }

    /// The first place, row by row, where `cells` fit, no lower than
    /// `last_row`.
    fn first_fit(&self, cells: &[[usize; 2]], width: usize, last_row: usize) -> Option<[usize; 2]> {
        let [from_x, from_y] = self.last_of.get(cells).copied().unwrap_or([0, 0]);
        for y in from_y.max(self.first_free_row)..=last_row {
            if self.free_in.get(y).is_some_and(|&free| free < FINER) {
                continue;
            }
            for x in (if y == from_y { from_x } else { 0 })..=self.width - width {
                if self.fits(cells, x, y) {
                    return Some([x, y]);
                }
            }
        }
        None
    }

    fn fits(&self, cells: &[[usize; 2]], x: usize, y: usize) -> bool {
        cells.iter().all(|&[cx, cy]| {
            (0..FINER).all(|dy| {
                self.closed.get(y + FINER * cy + dy).is_none_or(|row| {
                    let from = x + FINER * cx;
                    !row[from..from + FINER].contains(&true)
                })
            })
        })
    }

    /// Takes the squares of `cells` at `(x, y)`, and those next to them.
    fn take(&mut self, x: usize, y: usize, cells: &[[usize; 2]]) {
        for &[cx, cy] in cells {
            let (at_x, at_y) = (x + FINER * cx, y + FINER * cy);
            while self.closed.len() < at_y + FINER + 1 {
                self.closed.push(vec![false; self.width]);
                self.free_in.push(self.width);
            }
            for at in at_y.saturating_sub(1)..=at_y + FINER {
                for taken in &mut self.closed[at][at_x.saturating_sub(1)..=(at_x + FINER).min(self.width - 1)] {
                    self.free_in[at] -= !*taken as usize;
                    *taken = true;
                }
            }
        }
        while self.free_in.get(self.first_free_row).is_some_and(|&free| free < FINER) {
            self.first_free_row += 1;
        }
    }
}

/// A face that is not a quad, as a regular polygon inside a cell of side
/// `side` at `origin`.
fn lay_polygon(slot: &mut [[f64; 2]], origin: [f64; 2], side: f64) {
    let count = slot.len();
    for (k, uv) in slot.iter_mut().enumerate() {
        let turn = std::f64::consts::TAU * k as f64 / count as f64;
        *uv = [origin[0] + side * (0.5 + 0.5 * turn.cos()), origin[1] + side * (0.5 + 0.5 * turn.sin())];
    }
}

/// The connected piece each face belongs to, through the edges quads share.
fn pieces_of(mesh: &PolyMesh, edge_of: &HashMap<(u32, u32), (usize, usize)>) -> Vec<usize> {
    let mut piece = vec![usize::MAX; mesh.faces.len()];
    for seed in 0..mesh.faces.len() {
        if piece[seed] != usize::MAX {
            continue;
        }
        piece[seed] = seed;
        let mut stack = vec![seed];
        while let Some(f) = stack.pop() {
            let face = &mesh.faces[f];
            if face.len() != 4 {
                continue;
            }
            for k in 0..4 {
                if let Some(&(g, _)) = edge_of.get(&(face[(k + 1) % 4], face[k]))
                    && piece[g] == usize::MAX
                {
                    piece[g] = seed;
                    stack.push(g);
                }
            }
        }
    }
    piece
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::Vec3;
    use crate::mesh::primitives;

    /// Twice the signed area of a quad of the layer.
    fn turn_of(uv: &[[f64; 2]]) -> f64 {
        (0..4)
            .map(|k| {
                let (a, b) = (uv[k], uv[(k + 1) % 4]);
                a[0] * b[1] - a[1] * b[0]
            })
            .sum()
    }

    #[test]
    fn every_quad_is_a_unit_square_of_the_grid() {
        for mesh in [primitives::cube_quads(5), primitives::torus_quads(1.0, 0.4, 12, 8), primitives::plane_quads(6)] {
            let layers = unfold(&mesh);
            assert_eq!(layers.grid.len(), 4 * mesh.faces.len());
            for quad in layers.grid.chunks_exact(4) {
                assert!((turn_of(quad) - 2.0).abs() < 1e-12, "{quad:?}");
                assert!(quad.iter().flatten().all(|&c| c >= 0.0 && c == c.round()));
            }
        }
    }

    #[test]
    fn a_flat_grid_is_one_island_without_a_seam() {
        let mesh = primitives::plane_quads(6);
        let layers = unfold(&mesh);
        assert_eq!((layers.islands, layers.seams.len()), (1, 0));
        // Neighbours in the mesh are neighbours in the grid: each vertex has
        // one place.
        let mut place: HashMap<u32, [f64; 2]> = HashMap::new();
        for (corner, &v) in mesh.faces.iter().flatten().enumerate() {
            assert_eq!(*place.entry(v).or_insert(layers.grid[corner]), layers.grid[corner]);
        }
    }

    #[test]
    fn the_islands_of_the_atlas_cover_nothing_twice() {
        for (name, mesh) in [
            ("cube", primitives::cube_quads(5)),
            ("torus", primitives::torus_quads(1.0, 0.4, 12, 8)),
            ("plane", primitives::plane_quads(6)),
        ] {
            let layers = unfold(&mesh);
            assert!(layers.atlas.iter().flatten().all(|&c| (0.0..=1.0).contains(&c)), "{name}");
            // Every quad is a square of the same size, the right way round,
            // and no two have the same middle.
            let side = (0.5 * turn_of(&layers.atlas[..4])).sqrt();
            let mut middles = HashSet::new();
            for quad in layers.atlas.chunks_exact(4) {
                assert!((0.5 * turn_of(quad) - side * side).abs() < 1e-12, "{name}");
                let middle =
                    [0, 1].map(|c| (quad.iter().map(|uv| uv[c]).sum::<f64>() / 4.0 / side * 2.0).round() as i64);
                assert!(middles.insert(middle), "{name}: two quads on the same square");
            }
            // The squares fill a fair share of the atlas.
            assert!(mesh.faces.len() as f64 * side * side > 0.3, "{name}: {} islands", layers.islands);
        }
    }

    #[test]
    fn one_place_of_the_atlas_is_one_vertex_of_the_mesh() {
        // A ball of quads has eight vertices where three quads meet: the
        // paper cannot lie flat round them, and must not close up on itself
        // with a quad next to one it does not touch.
        let ball = {
            let mut mesh = primitives::cube_quads(6);
            for p in &mut mesh.positions {
                *p = p.normalize();
            }
            mesh
        };
        // Blocks in a cross with one on top: vertices of five and six quads
        // along its inner edges, round which an unfolding comes back on
        // itself.
        let cross = primitives::blocks_quads(&[[0, 0, 0], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1]], 5);
        let shapes = [
            ("cube", primitives::cube_quads(5)),
            ("ball", ball),
            ("torus", primitives::torus_quads(1.0, 0.4, 12, 8)),
            ("cross", cross),
        ];
        for (name, mesh) in shapes {
            let layers = unfold(&mesh);
            let side = (0.5 * turn_of(&layers.atlas[..4])).sqrt();
            let mut vertex_at: HashMap<[i64; 2], u32> = HashMap::new();
            let vertices = mesh.faces.iter().flatten();
            for (uv, &vertex) in layers.atlas.iter().zip(vertices) {
                // Corners are on the lines the islands are packed on.
                let place = [0, 1].map(|c| (FINER as f64 * uv[c] / side).round() as i64);
                let there = *vertex_at.entry(place).or_insert(vertex);
                assert_eq!(there, vertex, "{name}: two vertices at one place of the atlas");
            }
        }
    }

    #[test]
    fn a_strip_of_a_few_quads_fits_either_way_round() {
        // The unfolding starts from the first corner of the first quad: a
        // strip runs along the sheet or up it, as that quad is turned.
        for count in 1..=12u32 {
            for first in 0..4 {
                let positions = (0..=count).flat_map(|x| [0.0, 1.0].map(|y| Vec3::new(x as f64, y, 0.0))).collect();
                let faces = (0..count).map(|x| [2 * x, 2 * x + 2, 2 * x + 3, 2 * x + 1]);
                let mesh = PolyMesh {
                    positions,
                    faces: faces.map(|quad| (0..4).map(|k| quad[(first + k) % 4]).collect()).collect(),
                };
                let layers = unfold(&mesh);
                assert_eq!((layers.islands, layers.seams.len()), (1, 0), "{count} quads from corner {first}");
                assert!(layers.atlas.iter().flatten().all(|&c| (0.0..=1.0).contains(&c)));
            }
        }
    }

    #[test]
    fn a_closed_shape_has_to_be_cut_somewhere() {
        let cube = unfold(&primitives::cube_quads(5));
        assert!(!cube.seams.is_empty());
        // A torus of 12 by 8 quads opens along one loop each way, at least.
        let torus = unfold(&primitives::torus_quads(1.0, 0.4, 12, 8));
        assert_eq!(torus.islands, 1);
        assert!(torus.seams.len() >= 12 + 8, "{} seams", torus.seams.len());
    }

    #[test]
    fn faces_that_are_not_quads_get_a_place_too() {
        let mut mesh = primitives::plane_quads(2);
        let (a, b, c) = (mesh.positions.len() as u32, mesh.positions.len() as u32 + 1, mesh.positions.len() as u32 + 2);
        mesh.positions.extend([Vec3::X * 5.0, Vec3::X * 6.0, Vec3::Y * 5.0]);
        mesh.faces.push(vec![a, b, c]);
        let layers = unfold(&mesh);
        assert_eq!(layers.grid.len(), 4 * 4 + 3);
        assert_eq!(layers.islands, 2);
        assert!(layers.atlas.iter().flatten().all(|&c| (0.0..=1.0).contains(&c)));
    }
}
