//! Catmull-Clark subdivision as linear maps: each point it makes, a vertex
//! of the refined mesh or a point of the limit surface, as weights on the
//! vertices of the mesh it starts from.
//!
//! The rules are those of Blender's Subdivision Surface modifier with its
//! defaults, which is what an artist gets: smooth everywhere, a border
//! subdivided as a cubic B-spline, the corners of a border smoothed with
//! it, and an edge of more than two faces kept sharp.
//!
//! A crease follows the rules of OpenSubdiv, which that modifier runs on. A
//! weight `c` is a sharpness of `10 c²`; one less is left at each step, and
//! 10 never wears off. A sharp edge is halved in its middle; a vertex on two
//! of them follows the cubic B-spline of their line, on three or more it
//! stays, on one or none it is smooth. Where less than 1 is left, the sharp
//! rule and the smooth one are mixed.
//!
//! The limit position of a vertex where only quads meet is the mask of
//! Halstead, Kass and DeRose, "Efficient, Fair Interpolation using
//! Catmull-Clark Surfaces" (SIGGRAPH 1993): for valence `n`,
//! `(n² v + 4 Σ e + Σ d) / (n (n + 5))`, over its `n` neighbours along an
//! edge `e` and the `n` corners `d` facing it across a quad. On a regular
//! grid that is the bicubic B-spline: 4/9, 1/9 and 1/36. On a border it is
//! the cubic B-spline of the border, `(a + 4 v + b) / 6`.

use std::collections::HashMap;

use crate::creases::Crease;
use crate::math::Vec3;

/// A point made of the vertices of a mesh: each with its weight. The
/// weights add up to 1 and none is negative.
pub type Stencil = Vec<(u32, f64)>;

/// Where `stencil` puts its point when the vertices are at `positions`.
pub fn apply(stencil: &Stencil, positions: &[Vec3]) -> Vec3 {
    stencil.iter().map(|&(v, w)| positions[v as usize] * w).sum()
}

/// How sharp the edges of a mesh are, by their two vertices, the lower
/// first: how many steps of subdivision each keeps its sharpness for. An
/// edge that is not in it is smooth.
#[derive(Clone, Debug, Default)]
pub struct Sharpness(HashMap<(u32, u32), f64>);

/// The sharpness of a full crease, from which it never wears off.
const FULL: f64 = 10.0;

impl Sharpness {
    /// That of edges with these crease weights.
    pub fn of(creases: &[Crease]) -> Self {
        let sharpness = |weight: f64| if weight >= 1.0 { f64::INFINITY } else { FULL * weight * weight };
        let sharp = creases.iter().filter(|&&(_, weight)| weight > 0.0);
        Self(sharp.map(|&([a, b], weight)| ((a.min(b), a.max(b)), sharpness(weight))).collect())
    }

    /// Whether an edge is sharp for a while only.
    fn wears_off(&self) -> bool {
        self.0.values().any(|sharp| sharp.is_finite())
    }
}

/// What is left of a sharpness after a step.
fn worn(sharp: f64) -> f64 {
    (sharp - 1.0).max(0.0)
}

/// One step of subdivision.
#[derive(Clone, Debug)]
pub struct Refined {
    /// The quads of the refined mesh, turning the way their face did. The
    /// quads of a face of `n` corners are `n` in a row, from its first
    /// corner on.
    pub faces: Vec<Vec<u32>>,
    /// Each vertex of the refined mesh as weights on the vertices of the
    /// mesh refined: first one for each vertex, then one for each face,
    /// then one for each edge.
    pub rows: Vec<Stencil>,
    /// For each quad of the refined mesh, the face it is part of.
    pub parent: Vec<u32>,
    /// What is left of the sharpness on the edges of the refined mesh.
    pub sharpness: Sharpness,
}

/// Subdivides the mesh of `vertices` vertices and these faces once, without
/// creases.
pub fn refine(faces: &[Vec<u32>], vertices: usize) -> Refined {
    refine_creased(faces, vertices, &Sharpness::default())
}

/// Subdivides the mesh of `vertices` vertices and these faces once.
pub fn refine_creased(faces: &[Vec<u32>], vertices: usize, sharpness: &Sharpness) -> Refined {
    let around = Around::of(faces, vertices, sharpness);
    let edges = around.edges.len();
    let face_point = |f: usize| -> Stencil {
        let corners = faces[f].len() as f64;
        faces[f].iter().map(|&v| (v, 1.0 / corners)).collect()
    };
    let vertex_point = |v: usize, role: Role| -> Stencil {
        match role {
            Role::Smooth => {
                // (n - 2)/n of the vertex, 1/n² of each neighbour and of
                // each face point around it.
                let n = around.vertex_edges[v].len() as f64;
                let mut sum = Sum::default();
                sum.add(v as u32, (n - 2.0) / n);
                for &e in &around.vertex_edges[v] {
                    sum.add(around.other_end(e, v), 1.0 / (n * n));
                }
                for &f in &around.vertex_faces[v] {
                    sum.add_all(&face_point(f as usize), 1.0 / (n * n));
                }
                sum.done()
            }
            Role::Line(a, b) => Sum::of(&[(a, 0.125), (v as u32, 0.75), (b, 0.125)]),
            Role::Corner => vec![(v as u32, 1.0)],
        }
    };
    let mut rows = Vec::with_capacity(vertices + faces.len() + edges);
    for v in 0..vertices {
        let (now, after) = (around.role(v, |sharp| sharp), around.role(v, worn));
        let row = if now == after {
            vertex_point(v, now)
        } else {
            // An edge wears off here: as much of the sharp rule as is left
            // of those that do, on the average.
            let ending: Vec<f64> = (around.vertex_edges[v].iter().map(|&e| around.sharp[e as usize]))
                .filter(|&sharp| sharp > 0.0 && worn(sharp) == 0.0)
                .collect();
            let left = ending.iter().sum::<f64>() / ending.len() as f64;
            mixed(&vertex_point(v, now), &vertex_point(v, after), left)
        };
        rows.push(row);
    }
    for f in 0..faces.len() {
        rows.push(face_point(f));
    }
    for (e, &[a, b]) in around.edges.iter().enumerate() {
        let middle = || Sum::of(&[(a, 0.5), (b, 0.5)]);
        let row = match around.edge_faces[e].as_slice() {
            // A quarter of each end and of each face point.
            &[f, g] if around.sharp[e] < 1.0 => {
                let mut sum = Sum::default();
                sum.add(a, 0.25);
                sum.add(b, 0.25);
                sum.add_all(&face_point(f as usize), 0.25);
                sum.add_all(&face_point(g as usize), 0.25);
                let smooth = sum.done();
                if around.sharp[e] > 0.0 { mixed(&middle(), &smooth, around.sharp[e]) } else { smooth }
            }
            _ => middle(),
        };
        rows.push(row);
    }

    let edge_point = |a: u32, b: u32| (vertices + faces.len()) as u32 + around.edge(a, b);
    let mut refined = Vec::new();
    let mut parent = Vec::new();
    for (f, face) in faces.iter().enumerate() {
        let n = face.len();
        for k in 0..n {
            let (before, here, after) = (face[(k + n - 1) % n], face[k], face[(k + 1) % n]);
            refined.push(vec![here, edge_point(here, after), (vertices + f) as u32, edge_point(before, here)]);
            parent.push(f as u32);
        }
    }
    let halves = sharpness.0.iter().filter(|&(_, &sharp)| worn(sharp) > 0.0).filter_map(|(&(a, b), &sharp)| {
        let middle = (vertices + faces.len()) as u32 + *around.index.get(&(a, b))?;
        Some([((a, middle), worn(sharp)), ((b, middle), worn(sharp))])
    });
    Refined { faces: refined, rows, parent, sharpness: Sharpness(halves.flatten().collect()) }
}

/// `share` of one point and the rest of another.
fn mixed(one: &Stencil, other: &Stencil, share: f64) -> Stencil {
    let mut sum = Sum::default();
    sum.add_all(one, share);
    sum.add_all(other, 1.0 - share);
    sum.done()
}

/// The steps Blender's Subdivision Surface takes before it reads the limit
/// surface, whatever its levels: its *Quality*, by default.
const QUALITY: usize = 3;

/// The mesh of `vertices` vertices and these faces subdivided `levels`
/// times, [`QUALITY`] at most, as the modifier shows it: every vertex on the
/// limit surface. What is left of a sharpness after [`QUALITY`] steps is
/// dropped there, as the modifier does ([`limit_of_quads`]).
pub fn shown(faces: &[Vec<u32>], vertices: usize, sharpness: &Sharpness, levels: usize) -> Refined {
    debug_assert!((1..=QUALITY).contains(&levels));
    let mut steps = vec![refine_creased(faces, vertices, sharpness)];
    // Once nothing wears off any more, a step changes no limit.
    while let last = &steps[steps.len() - 1]
        && (steps.len() < levels || (steps.len() < QUALITY && last.sharpness.wears_off()))
    {
        steps.push(refine_creased(&last.faces, last.rows.len(), &last.sharpness));
    }
    let last = &steps[steps.len() - 1];
    let mut rows = limit_of_quads(&last.faces, last.rows.len(), &last.sharpness);
    rows.truncate(steps[levels - 1].rows.len());
    for k in (0..steps.len()).rev() {
        rows = compose(&rows, &steps[k].rows, if k == 0 { vertices } else { steps[k - 1].rows.len() });
    }
    steps.truncate(levels);
    let parent = |p: &u32| steps[..levels - 1].iter().rev().fold(*p, |p, step| step.parent[p as usize]);
    let parent = steps[levels - 1].parent.iter().map(parent).collect();
    Refined { rows, parent, ..steps.remove(levels - 1) }
}

/// Where each vertex of the mesh goes on the limit surface, as weights on
/// the vertices of the mesh, without creases.
pub fn limit(faces: &[Vec<u32>], vertices: usize) -> Vec<Stencil> {
    if faces.iter().all(|face| face.len() == 4) {
        return limit_of_quads(faces, vertices, &Sharpness::default());
    }
    // The mask holds where quads alone meet: once refined, they do, and a
    // vertex keeps its limit through subdivision.
    let once = refine(faces, vertices);
    let finer = limit_of_quads(&once.faces, once.rows.len(), &once.sharpness);
    compose(&finer[..vertices], &once.rows, vertices)
}

/// [`limit`] of quads alone. Only the edges that never wear off are sharp;
/// but where a line of them ends on an edge that still has to wear off, the
/// vertex stays. So Blender does, measured on boxes with creases at random.
fn limit_of_quads(faces: &[Vec<u32>], vertices: usize, sharpness: &Sharpness) -> Vec<Stencil> {
    let around = Around::of(faces, vertices, sharpness);
    let role = |v: usize| {
        let sharp = || around.vertex_edges[v].iter().map(|&e| around.sharp[e as usize]).filter(|&sharp| sharp > 0.0);
        let lasting = sharp().filter(|sharp| sharp.is_infinite()).count();
        if lasting == 1 && sharp().count() > 1 {
            Role::Corner
        } else {
            around.role(v, |sharp| if sharp.is_infinite() { sharp } else { 0.0 })
        }
    };
    (0..vertices)
        .map(|v| match role(v) {
            Role::Smooth => {
                let n = around.vertex_edges[v].len() as f64;
                let scale = 1.0 / (n * (n + 5.0));
                let mut sum = Sum::default();
                sum.add(v as u32, n * n * scale);
                for &e in &around.vertex_edges[v] {
                    sum.add(around.other_end(e, v), 4.0 * scale);
                }
                for &f in &around.vertex_faces[v] {
                    let face = &faces[f as usize];
                    let k = face.iter().position(|&c| c as usize == v).unwrap();
                    sum.add(face[(k + 2) % 4], scale);
                }
                sum.done()
            }
            Role::Line(a, b) => Sum::of(&[(a, 1.0 / 6.0), (v as u32, 4.0 / 6.0), (b, 1.0 / 6.0)]),
            Role::Corner => vec![(v as u32, 1.0)],
        })
        .collect()
}

/// The rows of `outer`, which weigh vertices that `inner` makes, as
/// weights on the `vertices` vertices `inner` weighs.
pub fn compose(outer: &[Stencil], inner: &[Stencil], vertices: usize) -> Vec<Stencil> {
    let mut weights = vec![0.0; vertices];
    let mut touched = Vec::new();
    outer
        .iter()
        .map(|row| {
            for &(middle, w) in row {
                for &(v, u) in &inner[middle as usize] {
                    if weights[v as usize] == 0.0 {
                        touched.push(v);
                    }
                    weights[v as usize] += w * u;
                }
            }
            touched.sort_unstable();
            let composed = touched.iter().map(|&v| (v, std::mem::take(&mut weights[v as usize]))).collect();
            touched.clear();
            composed
        })
        .collect()
}

/// Weights gathered vertex by vertex.
#[derive(Default)]
struct Sum(HashMap<u32, f64>);

impl Sum {
    fn of(terms: &[(u32, f64)]) -> Stencil {
        let mut sum = Sum::default();
        for &(v, w) in terms {
            sum.add(v, w);
        }
        sum.done()
    }

    fn add(&mut self, v: u32, w: f64) {
        *self.0.entry(v).or_insert(0.0) += w;
    }

    fn add_all(&mut self, stencil: &Stencil, scale: f64) {
        for &(v, w) in stencil {
            self.add(v, w * scale);
        }
    }

    fn done(self) -> Stencil {
        let mut row: Stencil = self.0.into_iter().collect();
        row.sort_unstable_by_key(|&(v, _)| v);
        row
    }
}

/// What the rules do with a vertex.
#[derive(Clone, Copy, PartialEq)]
enum Role {
    /// Inside the surface, its edges and faces in one fan, one of them sharp
    /// at most.
    Smooth,
    /// On a border or on a line of sharp edges, between these two neighbours
    /// along it.
    Line(u32, u32),
    /// Kept where it is: where more than two sharp edges meet, or two
    /// fans of faces, or none.
    Corner,
}

/// The edges of a mesh and what is around each vertex.
struct Around {
    edges: Vec<[u32; 2]>,
    edge_faces: Vec<Vec<u32>>,
    /// How sharp each edge is; for ever, but between two faces.
    sharp: Vec<f64>,
    index: HashMap<(u32, u32), u32>,
    vertex_edges: Vec<Vec<u32>>,
    vertex_faces: Vec<Vec<u32>>,
}

impl Around {
    fn of(faces: &[Vec<u32>], vertices: usize, sharpness: &Sharpness) -> Self {
        let mut around = Around {
            edges: Vec::new(),
            edge_faces: Vec::new(),
            sharp: Vec::new(),
            index: HashMap::new(),
            vertex_edges: vec![Vec::new(); vertices],
            vertex_faces: vec![Vec::new(); vertices],
        };
        for (f, face) in faces.iter().enumerate() {
            for k in 0..face.len() {
                let (a, b) = (face[k], face[(k + 1) % face.len()]);
                around.vertex_faces[a as usize].push(f as u32);
                let key = (a.min(b), a.max(b));
                let e = *around.index.entry(key).or_insert_with(|| {
                    around.edges.push([key.0, key.1]);
                    around.edge_faces.push(Vec::new());
                    around.vertex_edges[a as usize].push(around.edges.len() as u32 - 1);
                    around.vertex_edges[b as usize].push(around.edges.len() as u32 - 1);
                    around.edges.len() as u32 - 1
                });
                around.edge_faces[e as usize].push(f as u32);
            }
        }
        let sharp = |(&[a, b], faces): (&[u32; 2], &Vec<u32>)| {
            if faces.len() == 2 { sharpness.0.get(&(a, b)).copied().unwrap_or(0.0) } else { f64::INFINITY }
        };
        around.sharp = around.edges.iter().zip(&around.edge_faces).map(sharp).collect();
        around
    }

    fn edge(&self, a: u32, b: u32) -> u32 {
        self.index[&(a.min(b), a.max(b))]
    }

    fn other_end(&self, e: u32, v: usize) -> u32 {
        let [a, b] = self.edges[e as usize];
        if a as usize == v { b } else { a }
    }

    /// The role of `v`, its edges as sharp as `left` says of what they are.
    fn role(&self, v: usize, left: impl Fn(f64) -> f64) -> Role {
        let edges = &self.vertex_edges[v];
        let sharp: Vec<u32> = edges.iter().copied().filter(|&e| left(self.sharp[e as usize]) > 0.0).collect();
        let on_border = edges.iter().any(|&e| self.edge_faces[e as usize].len() != 2);
        let one_fan = !edges.is_empty() && edges.len() == self.vertex_faces[v].len() + usize::from(on_border);
        match sharp.as_slice() {
            _ if !one_fan => Role::Corner,
            [] | [_] if !on_border => Role::Smooth,
            &[e, f] => Role::Line(self.other_end(e, v), self.other_end(f, v)),
            _ => Role::Corner,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mesh::primitives;

    fn weight_of(row: &Stencil, v: u32) -> f64 {
        row.iter().find(|&&(u, _)| u == v).map_or(0.0, |&(_, w)| w)
    }

    /// Where `levels` subdivisions put the first `vertices` vertices: close
    /// to the limit after enough of them.
    fn refined_positions(faces: &[Vec<u32>], positions: &[Vec3], levels: usize) -> Vec<Vec3> {
        let (mut faces, mut positions) = (faces.to_vec(), positions.to_vec());
        for _ in 0..levels {
            let once = refine(&faces, positions.len());
            positions = once.rows.iter().map(|row| apply(row, &positions)).collect();
            faces = once.faces;
        }
        positions
    }

    fn assert_limit_is_where_subdivision_goes(faces: &[Vec<u32>], positions: &[Vec3], what: &str) {
        let stencils = limit(faces, positions.len());
        let far = refined_positions(faces, positions, 7);
        for v in 0..positions.len() {
            let row = &stencils[v];
            assert!((row.iter().map(|&(_, w)| w).sum::<f64>() - 1.0).abs() < 1e-12, "{what} {v}");
            assert!(row.iter().all(|&(_, w)| w >= 0.0), "{what} {v}");
            let gap = apply(row, positions).distance(far[v]);
            assert!(gap < 1e-4, "{what}: vertex {v} has its limit {gap} from where subdivision takes it");
        }
    }

    #[test]
    fn on_a_regular_grid_the_limit_is_the_bicubic_b_spline() {
        // A torus of quads: every vertex has valence 4 and no border.
        let torus = primitives::torus_quads(2.0, 0.5, 8, 6);
        let stencils = limit(&torus.faces, torus.positions.len());
        let around = Around::of(&torus.faces, torus.positions.len(), &Sharpness::default());
        for (v, row) in stencils.iter().enumerate() {
            assert_eq!(row.len(), 9);
            assert!((weight_of(row, v as u32) - 4.0 / 9.0).abs() < 1e-15);
            for &e in &around.vertex_edges[v] {
                assert!((weight_of(row, around.other_end(e, v)) - 1.0 / 9.0).abs() < 1e-15);
            }
            let diagonal = row.iter().filter(|&&(_, w)| (w - 1.0 / 36.0).abs() < 1e-15).count();
            assert_eq!(diagonal, 4);
        }
        assert_limit_is_where_subdivision_goes(&torus.faces, &torus.positions, "torus");
    }

    #[test]
    fn the_corners_of_a_cube_go_half_way_in() {
        // Valence 3: 9/24 of the corner, 4/24 of each neighbour, 1/24 of
        // each corner across a face. The cube from -1 to 1 has its corners
        // at (±1/2, ±1/2, ±1/2) on the limit surface.
        let cube = primitives::cube_quads(1);
        assert_eq!(cube.positions.len(), 8);
        let stencils = limit(&cube.faces, 8);
        for (v, row) in stencils.iter().enumerate() {
            assert_eq!(row.len(), 7);
            assert!((weight_of(row, v as u32) - 9.0 / 24.0).abs() < 1e-15);
            let corner = cube.positions[v];
            let half = corner.abs().max_element();
            let limit_point = apply(row, &cube.positions);
            assert!((limit_point - corner * 0.5).length() < 1e-12 * half, "{limit_point:?} for {corner:?}");
        }
        assert_limit_is_where_subdivision_goes(&cube.faces, &cube.positions, "cube");
        // Finer, with valences 3 and 4 and quads of two sizes.
        let finer = primitives::cube_quads(3);
        assert_limit_is_where_subdivision_goes(&finer.faces, &finer.positions, "cube of 54 quads");
    }

    #[test]
    fn a_border_is_a_cubic_b_spline_and_its_corners_are_smoothed() {
        let plane = primitives::plane_quads(4);
        assert_limit_is_where_subdivision_goes(&plane.faces, &plane.positions, "plane");
        let stencils = limit(&plane.faces, plane.positions.len());
        let around = Around::of(&plane.faces, plane.positions.len(), &Sharpness::default());
        for v in 0..plane.positions.len() {
            if let Role::Line(a, b) = around.role(v, |sharp| sharp) {
                let mut expected = vec![(v as u32, 4.0 / 6.0), (a, 1.0 / 6.0), (b, 1.0 / 6.0)];
                expected.sort_unstable_by_key(|&(u, _)| u);
                assert_eq!(stencils[v], expected);
            }
        }
    }

    #[test]
    fn faces_other_than_quads_are_refined_first() {
        // A square pyramid: four triangles and a quad, and a pentagon
        // closing a prism.
        let pyramid = vec![vec![0, 1, 2, 3], vec![1, 0, 4], vec![2, 1, 4], vec![3, 2, 4], vec![0, 3, 4]];
        let positions = vec![
            Vec3::new(-1.0, -1.0, 0.0),
            Vec3::new(-1.0, 1.0, 0.0),
            Vec3::new(1.0, 1.0, 0.0),
            Vec3::new(1.0, -1.0, 0.0),
            Vec3::new(0.0, 0.0, 1.5),
        ];
        assert_limit_is_where_subdivision_goes(&pyramid, &positions, "pyramid");
        let ring: Vec<Vec3> = (0..5)
            .map(|k| {
                let angle = k as f64 * std::f64::consts::TAU / 5.0;
                Vec3::new(angle.cos(), angle.sin(), 0.0)
            })
            .collect();
        let mut prism: Vec<Vec3> = ring.iter().map(|&p| p - Vec3::Z).collect();
        prism.extend(ring.iter().map(|&p| p + Vec3::Z));
        let mut faces = vec![vec![4, 3, 2, 1, 0], vec![5, 6, 7, 8, 9]];
        faces.extend((0..5u32).map(|k| vec![k, (k + 1) % 5, (k + 1) % 5 + 5, k + 5]));
        assert_limit_is_where_subdivision_goes(&faces, &prism, "prism");
    }

    #[test]
    fn a_vertex_keeps_its_limit_through_subdivision() {
        let cube = primitives::cube_quads(2);
        let once = refine(&cube.faces, cube.positions.len());
        let finer: Vec<Vec3> = once.rows.iter().map(|row| apply(row, &cube.positions)).collect();
        let (coarse, fine) = (limit(&cube.faces, cube.positions.len()), limit(&once.faces, finer.len()));
        for v in 0..cube.positions.len() {
            assert!(apply(&coarse[v], &cube.positions).distance(apply(&fine[v], &finer)) < 1e-12);
        }
        // Composed, the two steps are one map.
        let composed = compose(&fine, &once.rows, cube.positions.len());
        for (row, fine_row) in composed.iter().zip(&fine) {
            assert!(apply(row, &cube.positions).distance(apply(fine_row, &finer)) < 1e-12);
        }
        assert_eq!(once.parent.len(), once.faces.len());
        assert!(once.faces.iter().all(|face| face.len() == 4));
    }

    /// A box with no two sides alike, and edges creased in full and in part:
    /// one alone at a vertex, two, and three.
    fn uneven_box() -> (Vec<Vec<u32>>, Vec<Vec3>, Vec<Crease>) {
        let corners = [
            [-1.2, -1.0, -0.9],
            [1.0, -1.1, -1.0],
            [-1.0, 1.3, -1.0],
            [1.1, 1.0, -1.2],
            [-1.0, -0.8, 1.0],
            [1.3, -1.0, 1.1],
            [-0.9, 1.0, 1.2],
            [1.0, 1.2, 0.8],
        ];
        let faces = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]];
        let creases = [
            ([0, 1], 1.0),
            ([1, 3], 1.0),
            ([3, 2], 0.7),
            ([0, 2], 1.0),
            ([0, 4], 0.3),
            ([5, 7], 0.9),
            ([6, 7], 0.5),
            ([1, 5], 0.25),
        ];
        (faces.map(Vec::from).to_vec(), corners.map(|[x, y, z]| Vec3::new(x, y, z)).to_vec(), creases.to_vec())
    }

    #[test]
    fn creases_are_those_of_blender() {
        // The box as Blender 4.5.17 and 5.3.1 show it under a Subdivision
        // Surface of one level: every vertex, to the digits it gave.
        let blender = [
            [-0.980000, -0.798333, -0.918333],
            [0.759375, -0.847917, -1.011458],
            [-0.688281, 0.873437, -1.016406],
            [0.739062, 0.704687, -1.134375],
            [-0.511667, -0.443958, 0.557396],
            [0.844554, -0.524077, 0.627623],
            [-0.451079, 0.673684, 0.601060],
            [0.728687, 0.783000, 0.828194],
            [-0.111406, -1.028229, -0.951198],
            [-1.055417, 0.100417, -0.952500],
            [0.041102, 1.015451, -1.047222],
            [0.987761, -0.070313, -1.092448],
            [-0.576520, 0.107971, 0.677487],
            [0.128001, -0.562742, 0.671683],
            [1.028243, 0.104966, 0.863200],
            [0.083550, 0.942108, 0.859404],
            [-0.824691, -0.683804, -0.003183],
            [0.862037, -0.753704, -0.026736],
            [-0.616377, 0.785976, -0.023688],
            [0.733333, 0.750000, -0.108333],
            [-0.027943, 0.038351, -1.024158],
            [0.133063, 0.128072, 0.930479],
            [0.014849, -0.911938, -0.001317],
            [0.053588, 1.033951, -0.060262],
            [-0.937307, 0.091211, 0.012076],
            [1.037688, 0.005802, -0.075738],
        ];
        let (faces, positions, creases) = uneven_box();
        let shown = shown(&faces, positions.len(), &Sharpness::of(&creases), 1);
        assert_eq!(shown.rows.len(), blender.len());
        for row in &shown.rows {
            assert!((row.iter().map(|&(_, w)| w).sum::<f64>() - 1.0).abs() < 1e-12);
            assert!(row.iter().all(|&(_, w)| w > 0.0));
            let point = apply(row, &positions);
            let gap = blender.iter().map(|&[x, y, z]| point.distance(Vec3::new(x, y, z))).fold(f64::INFINITY, f64::min);
            assert!(gap < 2e-6, "{point:?} is {gap} from any vertex of Blender's");
        }
    }

    #[test]
    fn what_is_shown_without_creases_is_the_limit_surface() {
        let (faces, positions, _) = uneven_box();
        let shown = shown(&faces, positions.len(), &Sharpness::default(), 2);
        let once = refine(&faces, positions.len());
        let twice = refine(&once.faces, once.rows.len());
        let twice_on_box = compose(&twice.rows, &once.rows, positions.len());
        let limit = compose(&limit(&twice.faces, twice.rows.len()), &twice_on_box, positions.len());
        assert_eq!(shown.faces, twice.faces);
        for (row, expected) in shown.rows.iter().zip(&limit) {
            assert!(apply(row, &positions).distance(apply(expected, &positions)) < 1e-12);
        }
        // Sixteen quads to a face, in its order.
        assert!((0..faces.len() * 16).all(|quad| shown.parent[quad] as usize == quad / 16));
    }

    #[test]
    fn full_creases_keep_a_cube_a_cube() {
        let cube = primitives::cube_quads(3);
        let hard: Vec<Crease> = (Around::of(&cube.faces, cube.positions.len(), &Sharpness::default()).edges.iter())
            .filter(|edge| edge.map(|v| cube.positions[v as usize]).iter().all(|p| on_edge(*p)))
            .filter(|&&[a, b]| on_edge(0.5 * (cube.positions[a as usize] + cube.positions[b as usize])))
            .map(|&edge| (edge, 1.0))
            .collect();
        assert_eq!(hard.len(), 36);
        let shown = shown(&cube.faces, cube.positions.len(), &Sharpness::of(&hard), 2);
        for row in &shown.rows {
            let off = (apply(row, &cube.positions).abs().max_element() - 1.0).abs();
            assert!(off < 1e-12, "{off} off the sides of the cube");
        }
    }

    /// Whether a point of the cube from -1 to 1 is on one of its edges.
    fn on_edge(p: Vec3) -> bool {
        p.abs().to_array().iter().filter(|x| (**x - 1.0).abs() < 1e-9).count() >= 2
    }
}
