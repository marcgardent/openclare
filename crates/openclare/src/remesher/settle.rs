use std::collections::{HashMap, HashSet};

use crate::creases::{Crease, Creases};
use crate::error::Result;
use crate::fitting;
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::Report;
use crate::preprocess::WorkMesh;
use crate::recorder::{Recorder, Shape};
use crate::relax::{Features, Relaxer};
use crate::spatial::Bvh;

/// Relaxes `mesh` on the input surface, then fits it to that surface by
/// `volume_fit` with `fitter` (see [`fitting`]). Hard edges and corners of the work mesh
/// are what its vertices snap to; the surface itself is the input. `held`
/// lists the vertices known to lie on feature lines and on corners; without
/// it they are told by distance. Returns the edges of the mesh that ended up
/// along a hard edge, those to crease with their weights, and those along a
/// guide curve.
#[allow(clippy::too_many_arguments)]
pub(super) fn settle(
    mesh: &mut PolyMesh,
    input: &TriMesh,
    work: &WorkMesh,
    edge_length: f64,
    held: Option<(Vec<u32>, Vec<u32>)>,
    relaxer: &dyn Relaxer,
    volume_fit: f64,
    fitter: fitting::Kind,
    recorder: &mut dyn Recorder,
) -> Result<(Lines, Option<Features>)> {
    let constraints =
        crate::field::Constraints::from_feature_edges(&work.mesh.positions, &work.normals, &work.feature_edges);
    // A vertex belongs to a feature line when it is within a third of an
    // edge of it: of the shortest edges there are, where sizes vary.
    let finest = work.sizing.iter().copied().fold(1.0, f64::min);
    let mut guide = Features::new(&work.mesh.positions, &work.feature_edges, &constraints, 0.35 * finest * edge_length);
    if let Some((on_lines, on_corners)) = held {
        guide = guide.map(|features| features.with_members(on_lines, on_corners));
    }
    recorder.begin("relaxation")?;
    let surface = Bvh::build(input);
    relaxer.relax(mesh, &surface, guide.as_ref());
    // The mesh and its creases are a pair: a mesh fitted to be subdivided
    // keeps the creases it was fitted with.
    let subdivided = fitted_subdivided(volume_fit, fitter);
    let lines_of = |mesh: &mut PolyMesh| lines_of(mesh, input, work, &surface, guide.as_ref(), subdivided);
    let mut before = subdivided.then(|| lines_of(mesh));
    if volume_fit > 0.0 {
        recorder.record("relaxation/quads", Shape::Polygons(mesh));
        recorder.begin("fitting")?;
        let fitter = fitting::create(fitter);
        let fit = |mesh: &mut PolyMesh, creases: &[Crease]| {
            fitter.fit(mesh, input, &surface, guide.as_ref(), creases, volume_fit);
        };
        if let Some(lines) = &mut before {
            // Weights short of a full crease come and go along a line of
            // edges that runs beside a hard edge, not on it, and each stretch
            // that has one stands out once subdivided. They are read on the
            // mesh once fitted, whose vertices are off the surface there:
            // then it is fitted again with them.
            lines.creases.retain(|&(_, weight)| weight >= 1.0);
            let full: Vec<[u32; 2]> = lines.creases.iter().map(|&(edge, _)| edge).collect();
            let mut fitted = mesh.clone();
            fit(&mut fitted, &lines.creases);
            lines.creases = Creases::default().mark(&fitted, input, &surface, &full);
            if lines.creases.len() == full.len() {
                *mesh = fitted;
            } else {
                fit(mesh, &lines.creases);
            }
        } else {
            fit(mesh, &[]);
        }
    }
    let lines = before.unwrap_or_else(|| lines_of(mesh));
    Ok((lines, guide))
}

/// Whether the mesh is fitted for the surface it is subdivided into, which
/// depends on its creases.
pub(super) fn fitted_subdivided(volume_fit: f64, fitter: fitting::Kind) -> bool {
    volume_fit > 0.0 && fitter == fitting::Kind::LimitSurface
}

/// How far the middle of an edge of the work mesh may be from a hard edge it
/// lies along, as a share of its length: the lines are laid in stretches
/// about as long, which cut across the bends.
const ALONG: f64 = 0.1;

/// The feature edges of `work` that lie along one of the edges `hard`.
pub(super) fn found_among(work: &WorkMesh, hard: &[[Vec3; 2]]) -> Vec<[u32; 2]> {
    if hard.is_empty() {
        return Vec::new();
    }
    let hard = Bvh::from_triangles(hard.iter().map(|&[a, b]| [a, b, b]).collect());
    let along = |&[a, b]: &[u32; 2]| {
        let [a, b] = [a, b].map(|v| work.mesh.positions[v as usize]);
        hard.closest_point_where(0.5 * (a + b), ALONG * a.distance(b), |_| true).is_some()
    };
    work.feature_edges.iter().copied().filter(along).collect()
}

/// The edges of a finished mesh along the lines of `work`, and its creases:
/// `subdivided`, those of a mesh fitted for them, where every hard edge is
/// a full crease, those the host found ([`crate::Guides::hard`]) too.
pub(super) fn lines_of(
    mesh: &mut PolyMesh,
    input: &TriMesh,
    work: &WorkMesh,
    surface: &Bvh,
    guide: Option<&Features>,
    subdivided: bool,
) -> Lines {
    // A line drawn by the user is a line of edges, not a hard edge, unless
    // it was drawn as one: it is listed apart, and neither marked sharp nor
    // creased for being there.
    let mut hard_edges = guide.map_or_else(Vec::new, |features| features.edges_along(mesh));
    let (mut guide_edges, mut sharp_curve_edges, mut curve_edges) = (Vec::new(), Vec::new(), Vec::new());
    let mut found_edges = Vec::new();
    if !work.guide_edges.is_empty() {
        // Each edge along a line is of the kind of the edge of the work
        // mesh nearest to its middle: those lines are what the vertices
        // were held on, where the curves as they were drawn are only near.
        let positions = &work.mesh.positions;
        let lines: Vec<[Vec3; 3]> = work
            .feature_edges
            .iter()
            .map(|&[a, b]| [positions[a as usize], positions[b as usize]])
            .map(|[a, b]| [a, b, b])
            .collect();
        let lines = Bvh::from_triangles(lines);
        let drawn: HashSet<[u32; 2]> = work.guide_edges.iter().copied().collect();
        let sharp: HashSet<[u32; 2]> = work.sharp_guide_edges.iter().copied().collect();
        let found: HashSet<[u32; 2]> = work.found_edges.iter().copied().collect();
        let of_the_shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().collect();
        let curve_of: HashMap<[u32; 2], u32> = work.guide_edge_curves.iter().copied().collect();
        let mut kept = Vec::with_capacity(hard_edges.len());
        for edge in hard_edges {
            let middle = 0.5 * (mesh.positions[edge[0] as usize] + mesh.positions[edge[1] as usize]);
            let nearest = lines.closest_point(middle).map(|hit| work.feature_edges[hit.triangle as usize]);
            if let Some(&curve) = nearest.and_then(|line| curve_of.get(&line)) {
                curve_edges.push((edge, curve));
            }
            if nearest.is_some_and(|line| found.contains(&line)) {
                found_edges.push(edge);
            }
            match nearest {
                Some(line) if sharp.contains(&line) => {
                    sharp_curve_edges.push(edge);
                    kept.push(edge);
                }
                // A sharp edge of the shape that could be followed is as
                // hard an edge as one that had to be.
                Some(line) if of_the_shape.contains(&line) => kept.push(edge),
                Some(line) if drawn.contains(&line) => guide_edges.push(edge),
                _ => kept.push(edge),
            }
        }
        hard_edges = kept;
    }
    let mut full = hard_edges.clone();
    if subdivided {
        full.extend(found_edges);
    }
    let creases = Creases::default().mark(mesh, input, surface, &full);
    Lines { hard_edges, creases, guide_edges, sharp_curve_edges, curve_edges }
}

/// Puts back the quads of `mesh` turned over, where that makes fewer of them
/// and every edge along a line still is one; whether it did.
pub(super) fn unfold(mesh: &mut PolyMesh, input: &TriMesh, surface: &Bvh, guide: Option<&Features>) -> bool {
    let folded = crate::metrics::folded_face_list(input, surface, mesh);
    if folded.is_empty() {
        return false;
    }
    let mut other = mesh.clone();
    crate::relax::unfold(&mut other, surface, guide, &folded);
    let along = |mesh: &PolyMesh| guide.map_or_else(Vec::new, |guide| guide.edges_along(mesh));
    let now: HashSet<[u32; 2]> = along(&other).into_iter().collect();
    if crate::metrics::folded_faces(input, surface, &other) < folded.len()
        && along(mesh).iter().all(|e| now.contains(e))
    {
        *mesh = other;
        return true;
    }
    false
}

/// How many quads of `mesh` next to a curve laid on `work` are turned over.
pub(super) fn turned_over(mesh: &PolyMesh, input: &TriMesh, work: &WorkMesh, edge_length: f64) -> usize {
    if work.guide_lines.is_empty() {
        return 0;
    }
    let curves = Bvh::from_triangles(work.guide_lines.iter().map(|&[a, b]| [a, b, b]).collect());
    let near = (2.0 * edge_length).powi(2);
    (crate::metrics::folded_face_list(input, &Bvh::build(input), mesh).iter())
        .filter(|&&f| {
            (mesh.faces[f as usize].iter()).any(|&v| {
                curves.closest_point(mesh.positions[v as usize]).is_some_and(|hit| hit.distance_squared <= near)
            })
        })
        .count()
}

/// Whether `mesh` loses a stretch of a hard edge of the shape, or runs along
/// one twice: what a map may do with no triangle folded over and no hard
/// edge off the grid.
pub(super) fn breaks_a_hard_edge(mesh: &PolyMesh, work: &WorkMesh, edge_length: f64) -> bool {
    let key = |[a, b]: [u32; 2]| [a.min(b), a.max(b)];
    let of_the_shape: HashSet<[u32; 2]> = work.shape_guide_edges.iter().copied().map(key).collect();
    let guides: HashSet<[u32; 2]> = work.guide_edges.iter().copied().map(key).collect();
    let lines: Vec<[Vec3; 3]> = (work.feature_edges.iter().copied().map(key))
        .filter(|edge| !guides.contains(edge) || of_the_shape.contains(edge))
        .map(|[a, b]| [a, b, b].map(|v| work.mesh.positions[v as usize]))
        .collect();
    if lines.is_empty() {
        return false;
    }
    // The vertices of a line are brought onto it, and lie on it exactly: one
    // a little off is of another line, however near.
    let on_lines = Bvh::from_triangles(lines.clone());
    let off = (1e-4 * edge_length).powi(2);
    let on = |v: u32| on_lines.closest_point(mesh.positions[v as usize]).is_some_and(|hit| hit.distance_squared <= off);
    let mut along = Features::edges_on(&on_lines, mesh);
    // Those are between two faces: the borders of the mesh are to follow
    // those of the shape as much.
    along.extend(mesh.edge_uses().into_iter().filter(|&(_, faces)| faces == 1).map(|((a, b), _)| [a, b]));
    along.retain(|&[a, b]| on(a) && on(b));
    // Twice: two edges out of a vertex along the same stretch.
    let mut ways: HashMap<u32, Vec<Vec3>> = HashMap::new();
    for &[a, b] in &along {
        let way = (mesh.positions[b as usize] - mesh.positions[a as usize]).normalize_or_zero();
        ways.entry(a).or_default().push(way);
        ways.entry(b).or_default().push(-way);
    }
    let same = 10f64.to_radians().cos();
    if ways.values().any(|ways| (1..ways.len()).any(|i| ways[..i].iter().any(|way| way.dot(ways[i]) > same))) {
        return true;
    }
    // Lost: a stretch with no edge of the mesh by it.
    let kept = Bvh::from_triangles(along.iter().map(|&[a, b]| [a, b, b].map(|v| mesh.positions[v as usize])).collect());
    let far = (0.25 * edge_length).powi(2);
    lines.iter().any(|&[a, b, _]| kept.closest_point(0.5 * (a + b)).is_none_or(|hit| hit.distance_squared > far))
}

/// The curves laid on `work` that have no edge of `mesh` with both ends on
/// them. The ends, as the middle of an edge strays from a curve that turns
/// within a quad.
pub(super) fn lost_curves(mesh: &PolyMesh, work: &WorkMesh, edge_length: f64) -> Vec<u32> {
    let mut curves: HashMap<u32, Vec<[Vec3; 3]>> = HashMap::new();
    for (&[a, b], &curve) in work.guide_lines.iter().zip(&work.guide_line_curves) {
        curves.entry(curve).or_default().push([a, b, b]);
    }
    let near = (0.1 * edge_length).powi(2);
    let mut lost: Vec<u32> = curves
        .into_iter()
        .filter(|(_, segments)| {
            let curve = Bvh::from_triangles(segments.clone());
            let on: Vec<bool> = (mesh.positions.iter())
                .map(|&p| curve.closest_point(p).is_some_and(|hit| hit.distance_squared <= near))
                .collect();
            !mesh.faces.iter().any(|f| (0..f.len()).any(|k| on[f[k] as usize] && on[f[(k + 1) % f.len()] as usize]))
        })
        .map(|(curve, _)| curve)
        .collect();
    lost.sort_unstable();
    lost
}

/// The edges of a finished mesh that are worth telling apart.
pub(super) struct Lines {
    /// Along a hard edge of the input.
    hard_edges: Vec<[u32; 2]>,
    /// To keep sharp under subdivision, with their weights.
    creases: Vec<Crease>,
    /// Along a guide curve that is not drawn as a hard edge.
    guide_edges: Vec<[u32; 2]>,
    /// Those of the hard edges that are along a curve drawn as one.
    sharp_curve_edges: Vec<[u32; 2]>,
    /// Each edge along a curve, guide or sharp, with the index of the curve.
    curve_edges: Vec<([u32; 2], u32)>,
}

impl Lines {
    /// These lines with the creases of `before`, those the mesh was fitted
    /// with, but for the edges that run along a line only now.
    pub(super) fn with_creases_of(self, before: &Lines) -> Self {
        let along: HashSet<[u32; 2]> =
            self.hard_edges.iter().chain(self.curve_edges.iter().map(|(edge, _)| edge)).copied().collect();
        let full = |crease: &Crease| crease.1 == 1.0 && along.contains(&crease.0);
        let mut creases: Vec<Crease> = self.creases.iter().copied().filter(full).collect();
        let marked: HashSet<[u32; 2]> = creases.iter().map(|&(edge, _)| edge).collect();
        creases.extend(before.creases.iter().filter(|(edge, _)| !marked.contains(edge)));
        creases.sort_unstable_by_key(|&(edge, _)| edge);
        Self { creases, ..self }
    }

    pub(super) fn into_report(self, report: &mut Report) {
        (report.hard_edges, report.creases, report.guide_edges) = (self.hard_edges, self.creases, self.guide_edges);
        (report.sharp_curve_edges, report.curve_edges) = (self.sharp_curve_edges, self.curve_edges);
    }
}
