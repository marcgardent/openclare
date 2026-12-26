//! The flat parts one face can stand for, taken out of the input before
//! the chain and put back as one face each (see [`FlatNgons::open`]).

use std::collections::{BTreeMap, HashMap, HashSet};

use super::plane::Plane;
use super::{Edge, FlatNgons, key, single_loop, steps};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};

/// What lies across an edge of the outline of a [`Lid`]: what is left of
/// the input.
const LEFT: usize = usize::MAX;

/// A flat part of the input taken out of it before the chain: its plane,
/// its outline as the input has it (vertices of the input, and where they
/// are), what lies across each edge of it, from each vertex to the next,
/// another lid or what is left of the input, and the group of its
/// triangles.
#[derive(Clone, Debug)]
pub(super) struct Lid {
    plane: Plane,
    outline: Vec<u32>,
    places: Vec<Vec3>,
    beside: Vec<usize>,
    group: u32,
}

/// An input with flat parts taken out (see [`FlatNgons::open`]).
#[derive(Clone, Debug)]
pub struct Opened {
    /// What is left of the input, open where the parts were: nothing at
    /// all for a shape made of such parts only, a cube.
    pub mesh: TriMesh,
    /// The vertex and the triangle of the input each of those of `mesh`
    /// was.
    pub vertices: Vec<u32>,
    pub triangles: Vec<u32>,
    pub(super) lids: Vec<Lid>,
    /// Whether the input came with groups: each face made is of one.
    grouped: bool,
    tolerance: f64,
    bend: f64,
}

impl FlatNgons {
    /// `input` without those of its flat parts that one face can stand
    /// for, so that the chain does not mesh them at all: the quads round a
    /// cylinder are then those its side calls for, not those its caps can
    /// take, and a cube needs no chain. Such a part lies in one plane and
    /// has for its outline one convex loop of edges folded by more than
    /// `angle` degrees. `None` if there is none.
    pub fn open(&self, input: &TriMesh, angle: f64, groups: Option<&[u32]>) -> Option<Opened> {
        let (low, high) =
            input.positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(lo, hi), &p| (lo.min(p), hi.max(p)));
        let finder = PartFinder::new(self, input, angle, groups, self.flatness * (high - low).length());
        let (part, mut lids) = finder.parts();
        finder.leave_in_sheets(&mut lids, &part);
        let mut opened = Opened::without(input, lids, &part, finder.tolerance, self.bend.to_radians())?;
        opened.grouped = groups.is_some();
        Some(opened)
    }
}

/// What finds the flat parts of an input (see [`FlatNgons::open`]).
struct PartFinder<'a> {
    settings: &'a FlatNgons,
    input: &'a TriMesh,
    groups: Option<&'a [u32]>,
    /// The way each triangle faces.
    facing: Vec<Vec3>,
    /// The triangle each half-edge is in, and the edges with more than two.
    owner: HashMap<Edge, usize>,
    broken: HashSet<Edge>,
    /// The cosine of the least fold of an outline.
    folded_below: f64,
    /// How far off its plane a part may lie.
    tolerance: f64,
}

/// A region of the input grown from a triangle up to the edges that fold.
struct Region {
    members: Vec<usize>,
    outline: Vec<Edge>,
    /// Whether no edge of it is a border.
    closed: bool,
}

impl<'a> PartFinder<'a> {
    fn new(settings: &'a FlatNgons, input: &'a TriMesh, angle: f64, groups: Option<&'a [u32]>, tolerance: f64) -> Self {
        let facing = (0..input.triangles.len()).map(|t| input.area_vector(t).normalize_or_zero()).collect();
        let mut owner: HashMap<Edge, usize> = HashMap::new();
        let mut broken: HashSet<Edge> = HashSet::new();
        for (t, triangle) in input.triangles.iter().enumerate() {
            for (a, b) in steps(triangle) {
                if owner.insert((a, b), t).is_some() {
                    broken.insert(key(a, b));
                }
            }
        }
        Self { settings, input, groups, facing, owner, broken, folded_below: angle.to_radians().cos(), tolerance }
    }

    /// The triangle across an edge.
    fn across(&self, (a, b): Edge) -> Option<usize> {
        self.owner.get(&(b, a)).copied().filter(|_| !self.broken.contains(&key(a, b)))
    }

    /// Whether the surface folds between two triangles.
    fn folded(&self, t: usize, u: usize) -> bool {
        self.facing[t].dot(self.facing[u]) < self.folded_below
    }

    /// The part of each triangle, and the lid of each part that one face
    /// can stand for.
    fn parts(&self) -> (Vec<usize>, Vec<Option<Lid>>) {
        let mut part = vec![usize::MAX; self.input.triangles.len()];
        let mut lids: Vec<Option<Lid>> = Vec::new();
        for seed in 0..self.input.triangles.len() {
            if part[seed] == usize::MAX {
                let region = self.grow(seed, &mut part, lids.len());
                lids.push(self.lid(&region));
            }
        }
        (part, lids)
    }

    /// The region round `seed`, its triangles numbered `label` in `part`.
    fn grow(&self, seed: usize, part: &mut [usize], label: usize) -> Region {
        part[seed] = label;
        let mut region = Region { members: vec![seed], outline: Vec::new(), closed: true };
        let mut head = 0;
        while head < region.members.len() {
            let t = region.members[head];
            head += 1;
            for edge in steps(&self.input.triangles[t]) {
                match self.across(edge) {
                    None => region.closed = false,
                    Some(u) if self.folded(t, u) => region.outline.push(edge),
                    Some(u) if part[u] == usize::MAX => {
                        part[u] = label;
                        region.members.push(u);
                    }
                    Some(_) => {}
                }
            }
        }
        region
    }

    /// The lid of `region`, if one face can stand for it: closed, flat, of
    /// one group, with one convex loop for its outline.
    fn lid(&self, region: &Region) -> Option<Lid> {
        let (input, members) = (self.input, &region.members);
        let normal = members.iter().map(|&t| input.area_vector(t)).sum::<Vec3>().try_normalize()?;
        let corners = || members.iter().flat_map(|&t| input.corners(t));
        let plane = Plane::new(corners().sum::<Vec3>() / (3 * members.len()) as f64, normal);
        let flat = corners().all(|p| plane.off(p) <= self.tolerance)
            && members.iter().all(|&t| self.facing[t].dot(normal) > 0.0);
        let group = self.groups.map_or(0, |groups| groups[members[0]]);
        let one_group = self.groups.is_none_or(|groups| members.iter().all(|&t| groups[t] == group));
        let outline = single_loop(&region.outline)?;
        let convex = plane.convex(&input.positions, &outline, self.settings.bend.to_radians());
        (region.closed && flat && one_group && convex).then(|| {
            let places = outline.iter().map(|&v| input.positions[v as usize]).collect();
            Lid { plane, outline, places, beside: Vec::new(), group }
        })
    }

    /// What lies across each edge of each outline. Two parts back to back,
    /// with all of their outline in common, are a sheet with no inside:
    /// left in.
    fn leave_in_sheets(&self, lids: &mut [Option<Lid>], part: &[usize]) {
        for l in 0..lids.len() {
            let Some(outline) = lids[l].as_ref().map(|lid| lid.outline.clone()) else { continue };
            let beside: Vec<usize> = steps(&outline).map(|(a, b)| part[self.owner[&(b, a)]]).collect();
            if beside.iter().all(|&other| other == beside[0]) && lids[beside[0]].is_some() {
                lids[l] = None;
                continue;
            }
            lids[l].as_mut().unwrap().beside = beside;
        }
    }
}

impl Opened {
    /// `input` without the parts that have a lid, the lids numbered among
    /// themselves; `None` if none has.
    fn without(input: &TriMesh, lids: Vec<Option<Lid>>, part: &[usize], tolerance: f64, bend: f64) -> Option<Self> {
        let mut number = vec![LEFT; lids.len()];
        let mut kept = 0;
        for (l, _) in lids.iter().enumerate().filter(|(_, lid)| lid.is_some()) {
            number[l] = kept;
            kept += 1;
        }
        if kept == 0 {
            return None;
        }
        let out: Vec<bool> = lids.iter().map(Option::is_some).collect();
        let mut opened = Opened {
            mesh: TriMesh::default(),
            vertices: Vec::new(),
            triangles: Vec::new(),
            lids: lids.into_iter().flatten().collect(),
            grouped: false,
            tolerance,
            bend,
        };
        for lid in &mut opened.lids {
            for other in &mut lid.beside {
                *other = number[*other];
            }
        }
        let mut became = vec![u32::MAX; input.positions.len()];
        for (t, triangle) in input.triangles.iter().enumerate().filter(|&(t, _)| !out[part[t]]) {
            opened.mesh.triangles.push(triangle.map(|v| {
                if became[v as usize] == u32::MAX {
                    became[v as usize] = opened.mesh.positions.len() as u32;
                    opened.mesh.positions.push(input.positions[v as usize]);
                    opened.vertices.push(v);
                }
                became[v as usize]
            }));
            opened.triangles.push(t as u32);
        }
        Some(opened)
    }

    /// `mesh`, made by the chain from what was left of the input, with one
    /// face on each of the parts taken out. Along what was left, a face
    /// takes the vertices of the border the chain made there. Between two
    /// parts taken out the edge is straight, and has no vertex but its two
    /// ends: where the neighbour of a part changes, a vertex of the border
    /// if the chain made one there, one of the input otherwise. What
    /// `report` says of the mesh is said of the result. `None` if a face
    /// cannot be made so, flat and convex: the mesh is then not to be
    /// used.
    pub(crate) fn close(&self, mesh: PolyMesh, report: &mut crate::pipeline::Report) -> Option<PolyMesh> {
        let mut closing = Closing::new(self, mesh)?;
        let mut creased: HashSet<Edge> = HashSet::new();
        for lid in &self.lids {
            let face = closing.face_on(lid)?;
            if !closing.is_sound(lid, &face) {
                return None;
            }
            for (a, b) in steps(&face) {
                if creased.insert(key(a, b)) {
                    report.creases.push(([a, b], 1.0));
                    report.hard_edges.push([a, b]);
                }
            }
            if self.grouped {
                report.face_groups.push(lid.group);
            }
            closing.mesh.faces.push(face);
        }
        let stats = closing.mesh.stats();
        if stats.non_manifold_edges > 0 {
            return None;
        }
        report.merged_faces += self.lids.len();
        report.stats = stats;
        Some(closing.mesh)
    }

    /// The ends of the stretches of each outline: where what lies across
    /// changes, with its place and whether what is left is on one side.
    fn stretch_ends(&self) -> BTreeMap<u32, (Vec3, bool)> {
        let mut ends: BTreeMap<u32, (Vec3, bool)> = BTreeMap::new();
        for lid in &self.lids {
            let n = lid.outline.len();
            for k in (0..n).filter(|&k| lid.beside[k] != lid.beside[(k + n - 1) % n]) {
                let left = lid.beside[k] == LEFT || lid.beside[(k + n - 1) % n] == LEFT;
                ends.entry(lid.outline[k]).or_insert((lid.places[k], false)).1 |= left;
            }
        }
        ends
    }
}

impl Lid {
    /// Whether `p`, brought into the plane of the lid, is inside its
    /// outline.
    fn surrounds(&self, p: Vec3) -> bool {
        let n = self.places.len();
        let p = self.plane.flat(p);
        (0..n).all(|k| {
            let (a, b) = (self.plane.flat(self.places[k]), self.plane.flat(self.places[(k + 1) % n]));
            (b.0 - a.0) * (p.1 - a.1) - (b.1 - a.1) * (p.0 - a.0) >= 0.0
        })
    }
}

/// The faces of the parts taken out being put back on the mesh the chain
/// made (see [`Opened::close`]).
struct Closing<'a> {
    opened: &'a Opened,
    mesh: PolyMesh,
    /// The border of the mesh, walked the other way: as the faces that
    /// close it turn.
    after: BTreeMap<u32, Vec<u32>>,
    /// The vertex of the mesh at each end of a stretch of an outline, and
    /// all of them.
    ends: HashMap<u32, u32>,
    is_end: HashSet<u32>,
    /// The whole borders, for the outlines with what is left all round
    /// them, and those a face was put on.
    borders: Vec<Vec<u32>>,
    taken: Vec<bool>,
}

impl<'a> Closing<'a> {
    /// `None` if the end of a stretch on what is left has no vertex of the
    /// border near it, or shares one with another.
    fn new(opened: &'a Opened, mut mesh: PolyMesh) -> Option<Self> {
        let after = border_after(&mesh);
        let ends = end_vertices(opened, &mut mesh, &after)?;
        let is_end = ends.values().copied().collect();
        let borders = whole_borders(&after);
        let taken = vec![false; borders.len()];
        Some(Self { opened, mesh, after, ends, is_end, borders, taken })
    }

    /// The face on `lid`: a whole border if no stretch of its outline ends
    /// on a vertex of the mesh, otherwise from end to end.
    fn face_on(&mut self, lid: &Lid) -> Option<Vec<u32>> {
        let stops: Vec<usize> = (0..lid.outline.len()).filter(|&k| self.ends.contains_key(&lid.outline[k])).collect();
        if stops.is_empty() { self.border_inside(lid) } else { self.face_through(lid, &stops) }
    }

    /// The one border not yet taken in the plane of `lid` whose middle is
    /// inside its outline.
    fn border_inside(&mut self, lid: &Lid) -> Option<Vec<u32>> {
        let fits = |border: &Vec<u32>| {
            let middle = border.iter().map(|&v| self.mesh.positions[v as usize]).sum::<Vec3>();
            border.iter().all(|&v| self.in_plane(lid, v)) && lid.surrounds(middle / border.len() as f64)
        };
        let mut fitting = (0..self.borders.len()).filter(|&b| fits(&self.borders[b]));
        let (b, None) = (fitting.next()?, fitting.next()) else { return None };
        if std::mem::replace(&mut self.taken[b], true) {
            return None;
        }
        Some(self.borders[b].clone())
    }

    /// The face on `lid` from the end of each stretch to the next, `stops`
    /// the places of these ends on its outline: straight across a part
    /// taken out, along the border of what is left.
    fn face_through(&self, lid: &Lid, stops: &[usize]) -> Option<Vec<u32>> {
        let mut face = Vec::new();
        for (i, &k) in stops.iter().enumerate() {
            let (from, to) = (self.ends[&lid.outline[k]], self.ends[&lid.outline[stops[(i + 1) % stops.len()]]]);
            face.push(from);
            if lid.beside[k] == LEFT {
                face.extend(self.run_along_border(lid, from, to)?);
            }
        }
        Some(face)
    }

    /// The vertices of the border of what is left from `from` to the next
    /// end `to`, both left out; `None` if the border forks, or leaves the
    /// plane of `lid`, or meets another end on the way.
    fn run_along_border(&self, lid: &Lid, from: u32, to: u32) -> Option<Vec<u32>> {
        self.after.get(&from)?.iter().find_map(|&first| {
            let mut run = Vec::new();
            let mut at = first;
            while at != to {
                if self.is_end.contains(&at) || !self.in_plane(lid, at) || run.len() > self.after.len() {
                    return None;
                }
                run.push(at);
                at = match self.after.get(&at).map(Vec::as_slice) {
                    Some(&[next]) => next,
                    _ => return None,
                };
            }
            Some(run)
        })
    }

    fn in_plane(&self, lid: &Lid, v: u32) -> bool {
        lid.plane.off(self.mesh.positions[v as usize]) <= self.opened.tolerance
    }

    /// Whether `face` can be put on `lid`: no vertex twice, convex, or found
    /// to subdivide without folding, whether the vertices the chain made on
    /// it slide along the outline or not.
    fn is_sound(&self, lid: &Lid, face: &[u32]) -> bool {
        let positions = &self.mesh.positions;
        let once: HashSet<u32> = face.iter().copied().collect();
        let stops: Vec<bool> = face.iter().map(|v| self.is_end.contains(v)).collect();
        let sound = lid.plane.convex(positions, face, self.opened.bend)
            || (lid.plane.subdivides(positions, face, &stops)
                && lid.plane.subdivides(positions, face, &vec![true; face.len()]));
        face.len() >= 3 && once.len() == face.len() && sound
    }
}

/// The border of `mesh`, walked the other way: the vertices after each.
fn border_after(mesh: &PolyMesh) -> BTreeMap<u32, Vec<u32>> {
    let walked: HashSet<Edge> = mesh.faces.iter().flat_map(|face| steps(face)).collect();
    let mut after: BTreeMap<u32, Vec<u32>> = BTreeMap::new();
    for &(a, b) in walked.iter().filter(|&&(a, b)| !walked.contains(&(b, a))) {
        after.entry(b).or_default().push(a);
    }
    after
}

/// The vertex of `mesh` at each end of a stretch of an outline of
/// `opened`: on what is left, the nearest of the border `after`, if it is
/// near and no other end has it; elsewhere a vertex of the input, added to
/// `mesh`.
fn end_vertices(opened: &Opened, mesh: &mut PolyMesh, after: &BTreeMap<u32, Vec<u32>>) -> Option<HashMap<u32, u32>> {
    let mut ends: HashMap<u32, u32> = HashMap::new();
    let mut used: HashSet<u32> = HashSet::new();
    for (&v, &(place, left)) in &opened.stretch_ends() {
        let vertex = if left {
            let far = |v: u32| mesh.positions[v as usize].distance_squared(place);
            let nearest = after.keys().copied().min_by(|&a, &b| far(a).total_cmp(&far(b)))?;
            if mesh.positions[nearest as usize].distance(place) > 10.0 * opened.tolerance || !used.insert(nearest) {
                return None;
            }
            nearest
        } else {
            mesh.positions.push(place);
            (mesh.positions.len() - 1) as u32
        };
        ends.insert(v, vertex);
    }
    Some(ends)
}

/// The borders that go round with no fork, each once.
fn whole_borders(after: &BTreeMap<u32, Vec<u32>>) -> Vec<Vec<u32>> {
    let mut borders: Vec<Vec<u32>> = Vec::new();
    let mut seen: HashSet<u32> = HashSet::new();
    for (&start, next) in after {
        if next.len() != 1 || seen.contains(&start) {
            continue;
        }
        let border = walk_border(after, start, next[0]);
        if steps(&border).all(|(a, b)| after[&a].contains(&b)) {
            seen.extend(&border);
            borders.push(border);
        }
    }
    borders
}

/// The border from `start`, then `next`, until it comes back to `start` or
/// forks.
fn walk_border(after: &BTreeMap<u32, Vec<u32>>, start: u32, next: u32) -> Vec<u32> {
    let mut border = vec![start];
    let mut at = next;
    while at != start && border.len() <= after.len() {
        border.push(at);
        at = match after.get(&at).map(Vec::as_slice) {
            Some(&[next]) => next,
            _ => start,
        };
    }
    border
}
