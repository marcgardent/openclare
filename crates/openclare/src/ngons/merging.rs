//! The quads of the flat parts of a mesh merged into n-gons (see
//! [`FlatNgons::merge`]).

use std::collections::{BTreeMap, HashMap, HashSet};

use super::plane::Plane;
use super::{Edge, FlatNgons, Merged, key, single_loop, steps};
use crate::creases::Crease;
use crate::math::Vec3;
use crate::mesh::PolyMesh;

/// The other ends of some of the edges at each vertex.
type Ends = HashMap<u32, HashSet<u32>>;

/// The faces of a mesh as its flat parts are merged.
pub(super) struct Merging<'a> {
    settings: &'a FlatNgons,
    positions: &'a [Vec3],
    /// How far off its plane a face may be and still lie in it.
    tolerance: f64,
    faces: Vec<Vec<u32>>,
    /// The face on the left of each edge as it is walked.
    owner: HashMap<Edge, usize>,
    /// The edges walked twice the same way: they have no place in a
    /// surface, and lead to no face across.
    broken: HashSet<Edge>,
    /// The full creases.
    cut: HashSet<Edge>,
    /// Edges nothing is merged across: every crease, sharp or not, those
    /// held, and those between two groups.
    kept: HashSet<Edge>,
    /// The part of each face, and the faces of each part: what a walk
    /// reaches without crossing a full crease.
    part: Vec<usize>,
    pub(super) parts: Vec<Vec<usize>>,
    /// Whether a face has a vertex where a crease bends.
    on_a_bend: Vec<bool>,
    /// The edges at each vertex, by their other end.
    edges_at: HashMap<u32, Vec<u32>>,
    /// Those of them that are sharp whatever is merged: the full creases,
    /// and the edges with one face only.
    sharp_at: HashMap<u32, Vec<u32>>,
    alive: Vec<bool>,
    made: Vec<bool>,
    planes: Vec<Option<Plane>>,
    /// The edges merged away.
    gone: HashSet<Edge>,
}

impl<'a> Merging<'a> {
    pub(super) fn new(
        settings: &'a FlatNgons,
        mesh: &'a PolyMesh,
        creases: &[Crease],
        held: &[[u32; 2]],
        groups: &[u32],
    ) -> Self {
        let positions = &mesh.positions[..];
        let (low, high) =
            positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(lo, hi), &p| (lo.min(p), hi.max(p)));
        let faces = mesh.faces.clone();
        let mut owner: HashMap<Edge, usize> = HashMap::new();
        let mut broken: HashSet<Edge> = HashSet::new();
        for (f, face) in faces.iter().enumerate() {
            for (a, b) in steps(face) {
                if owner.insert((a, b), f).is_some() {
                    broken.insert(key(a, b));
                }
            }
        }
        let count = faces.len();
        let mut merging = Merging {
            settings,
            positions,
            tolerance: settings.flatness * (high - low).length(),
            faces,
            owner,
            broken,
            cut: creases.iter().filter(|(_, weight)| *weight >= settings.sharp).map(|&([a, b], _)| key(a, b)).collect(),
            kept: creases.iter().map(|&([a, b], _)| key(a, b)).chain(held.iter().map(|&[a, b]| key(a, b))).collect(),
            part: vec![usize::MAX; count],
            parts: Vec::new(),
            on_a_bend: Vec::new(),
            edges_at: HashMap::new(),
            sharp_at: HashMap::new(),
            alive: vec![true; count],
            made: vec![false; count],
            planes: Vec::new(),
            gone: HashSet::new(),
        };
        if !groups.is_empty() {
            merging.keep_borders_of(groups);
        }
        merging.find_parts();
        merging.planes = vec![None; merging.parts.len()];
        merging.find_bends();
        merging.find_sharp_edges();
        merging
    }

    /// The face across the edge `(a, b)`, if it has one.
    fn across(&self, (a, b): Edge) -> Option<usize> {
        if self.broken.contains(&key(a, b)) { None } else { self.owner.get(&(b, a)).copied() }
    }

    fn keep_borders_of(&mut self, groups: &[u32]) {
        let borders: Vec<Edge> = self
            .owner
            .iter()
            .filter(|&(&edge, &f)| self.across(edge).is_some_and(|g| groups[f] != groups[g]))
            .map(|(&(a, b), _)| key(a, b))
            .collect();
        self.kept.extend(borders);
    }

    fn find_parts(&mut self) {
        for seed in 0..self.faces.len() {
            if self.part[seed] != usize::MAX {
                continue;
            }
            self.part[seed] = self.parts.len();
            let mut members = vec![seed];
            let mut head = 0;
            while head < members.len() {
                let f = members[head];
                head += 1;
                for (a, b) in steps(&self.faces[f]) {
                    if self.cut.contains(&key(a, b)) {
                        continue;
                    }
                    if let Some(g) = self.across((a, b)).filter(|&g| self.part[g] == usize::MAX) {
                        self.part[g] = self.parts.len();
                        members.push(g);
                    }
                }
            }
            self.parts.push(members);
        }
    }

    /// The faces with a vertex where a crease bends: two full creases meet
    /// there, and not in a straight line.
    fn find_bends(&mut self) {
        let mut creased: HashMap<u32, Vec<u32>> = HashMap::new();
        for &(a, b) in &self.cut {
            creased.entry(a).or_default().push(b);
            creased.entry(b).or_default().push(a);
        }
        let (positions, bend) = (self.positions, self.settings.bend.to_radians());
        let bends = |v: u32| {
            creased.get(&v).is_some_and(|ends| {
                let &[a, b] = ends.as_slice() else { return false };
                let (p, q, r) = (positions[a as usize], positions[v as usize], positions[b as usize]);
                (q - p).angle_between(r - q) > bend
            })
        };
        let on_a_bend = self.faces.iter().map(|face| face.iter().any(|&v| bends(v))).collect();
        self.on_a_bend = on_a_bend;
    }

    fn find_sharp_edges(&mut self) {
        let mut edges_at: HashMap<u32, Vec<u32>> = HashMap::new();
        let mut sharp_at: HashMap<u32, Vec<u32>> = HashMap::new();
        let owner = &self.owner;
        for (&(a, b), _) in owner.iter().filter(|&(&(a, b), _)| a < b || !owner.contains_key(&(b, a))) {
            let one_face = self.across((a, b)).is_none() || !owner.contains_key(&(b, a));
            for (v, w) in [(a, b), (b, a)] {
                edges_at.entry(v).or_default().push(w);
                if one_face || self.cut.contains(&key(a, b)) {
                    sharp_at.entry(v).or_default().push(w);
                }
            }
        }
        (self.edges_at, self.sharp_at) = (edges_at, sharp_at);
    }

    /// Whether a face may be made with this outline: convex, or found to
    /// subdivide without folding. Which of its vertices are corners, where
    /// a third crease ends, depends on the faces made round it, not all
    /// known yet: it must hold with the fewest there can be, those the
    /// creases of the mesh make, and with the most, every vertex another
    /// edge is left at. `inner` are the edges this face would merge away.
    fn may_be(&self, plane: &Plane, outline: &[u32], inner: &HashSet<Edge>) -> bool {
        if plane.convex(self.positions, outline, self.settings.bend.to_radians()) {
            return true;
        }
        let n = outline.len();
        let third = |k: usize, among: &HashMap<u32, Vec<u32>>| {
            let (before, v, after) = (outline[(k + n - 1) % n], outline[k], outline[(k + 1) % n]);
            among.get(&v).is_some_and(|ends| {
                ends.iter().any(|&w| {
                    w != before && w != after && !self.gone.contains(&key(v, w)) && !inner.contains(&key(v, w))
                })
            })
        };
        // A vertex slides along the outline only if another edge ends there
        // and none that does is a crease.
        let fewest: Vec<bool> = (0..n).map(|k| third(k, &self.sharp_at) || !third(k, &self.edges_at)).collect();
        plane.subdivides(self.positions, outline, &fewest) && plane.subdivides(self.positions, outline, &vec![true; n])
    }

    /// The faces of one flat part merged: all in one face if they can be,
    /// else two at a time; then the vertices left on the line between two
    /// of the faces made are taken out.
    pub(super) fn merge_part(&mut self, part: usize) {
        let members = self.parts[part].clone();
        if members.len() < 2 {
            return;
        }
        let Some(plane) = self.settings.plane_of(self.positions, &self.faces, &members, self.tolerance) else {
            return;
        };
        self.planes[part] = Some(plane.clone());
        if !self.merge_whole(&plane, &members) {
            self.merge_by_twos(&plane, &members);
            self.drop_straight_vertices(&plane, &members);
        }
    }

    /// All of the part in one face, if its outline may be one.
    fn merge_whole(&mut self, plane: &Plane, members: &[usize]) -> bool {
        let inside = |f: usize| self.part[f] == self.part[members[0]];
        let mut outline = Vec::new();
        let mut inner: HashSet<Edge> = HashSet::new();
        let mut whole = true;
        for &f in members {
            for (a, b) in steps(&self.faces[f]) {
                match self.across((a, b)).filter(|&g| inside(g)) {
                    Some(_) => {
                        whole &= !self.kept.contains(&key(a, b));
                        inner.insert(key(a, b));
                    }
                    None => outline.push((a, b)),
                }
            }
        }
        let Some(outline) = single_loop(&outline).filter(|o| whole && self.may_be(plane, o, &inner)) else {
            return false;
        };
        for &f in &members[1..] {
            self.alive[f] = false;
        }
        self.faces[members[0]] = outline;
        self.made[members[0]] = true;
        true
    }

    /// Two faces at a time, as long as the two make a face that may be.
    fn merge_by_twos(&mut self, plane: &Plane, members: &[usize]) {
        let off_bends: Vec<usize> = members.iter().copied().filter(|&f| !self.on_a_bend[f]).collect();
        let mut changed = true;
        while changed {
            changed = false;
            for &f in &off_bends {
                while self.alive[f] {
                    let Some((g, outline)) = self.joined(plane, members, f) else { break };
                    self.join(f, g, outline);
                    changed = true;
                }
            }
        }
    }

    /// A face of the part next to `f` that `f` may be merged with, and the
    /// outline of the two.
    fn joined(&self, plane: &Plane, members: &[usize], f: usize) -> Option<(usize, Vec<u32>)> {
        let inside = |g: usize| self.part[g] == self.part[members[0]];
        let faces = &self.faces;
        steps(&faces[f]).filter(|&(a, b)| !self.kept.contains(&key(a, b))).find_map(|edge| {
            let g = self.across(edge).filter(|&g| g != f && self.alive[g] && inside(g) && !self.on_a_bend[g])?;
            let theirs: HashSet<Edge> = steps(&faces[g]).collect();
            let ours: HashSet<Edge> = steps(&faces[f]).collect();
            let shared = |&(a, b): &Edge| theirs.contains(&(b, a));
            if steps(&faces[f]).filter(shared).any(|(a, b)| self.kept.contains(&key(a, b))) {
                return None;
            }
            let around: Vec<Edge> = steps(&faces[f])
                .filter(|edge| !shared(edge))
                .chain(steps(&faces[g]).filter(|&(a, b)| !ours.contains(&(b, a))))
                .collect();
            let outline = single_loop(&around)?;
            let inner: HashSet<Edge> = steps(&faces[f]).filter(shared).map(|(a, b)| key(a, b)).collect();
            self.may_be(plane, &outline, &inner).then_some((g, outline))
        })
    }

    /// `g` merged into `f`, the two now `outline`.
    fn join(&mut self, f: usize, g: usize, outline: Vec<u32>) {
        for edge in steps(&self.faces[g]) {
            self.owner.insert(edge, f);
        }
        let merged: Vec<Edge> = steps(&self.faces[f]).filter(|&(a, b)| self.owner.get(&(b, a)) == Some(&f)).collect();
        for (a, b) in merged {
            self.owner.remove(&(a, b));
            self.owner.remove(&(b, a));
            self.gone.insert(key(a, b));
        }
        self.alive[g] = false;
        self.faces[f] = outline;
        self.made[f] = true;
    }

    /// The vertices left on the line between two of the faces made: two
    /// edges there, each with a face on either side.
    fn drop_straight_vertices(&mut self, plane: &Plane, members: &[usize]) {
        let mut around: BTreeMap<u32, Vec<Edge>> = BTreeMap::new();
        for &f in members.iter().filter(|&&f| self.alive[f]) {
            for (a, b) in steps(&self.faces[f]) {
                around.entry(a).or_default().push(key(a, b));
                around.entry(b).or_default().push(key(a, b));
            }
        }
        for (v, mut edges) in around {
            edges.sort_unstable();
            let two = edges.len() == 4 && edges[0] == edges[1] && edges[2] == edges[3] && edges[1] != edges[2];
            if !two || edges.iter().any(|edge| self.kept.contains(edge)) {
                continue;
            }
            let users: Vec<usize> =
                members.iter().copied().filter(|&f| self.alive[f] && self.faces[f].contains(&v)).collect();
            let without: Vec<Vec<u32>> =
                users.iter().map(|&f| self.faces[f].iter().copied().filter(|&corner| corner != v).collect()).collect();
            let none = HashSet::new();
            if without.iter().all(|outline| outline.len() >= 3 && self.may_be(plane, outline, &none)) {
                for (f, outline) in users.into_iter().zip(without) {
                    self.faces[f] = outline;
                }
            }
        }
    }

    /// The faces made are now all known, and so are the corners of each:
    /// every edge of a face made is a crease. A face found to fold after
    /// all sends its whole part back to the faces of `mesh`, and the others
    /// are looked at again, their corners being fewer for it.
    pub(super) fn send_back_parts_that_fold(&mut self, mesh: &PolyMesh) {
        loop {
            let (creases_at, ends_at) = self.creases_and_ends();
            let back: HashSet<usize> = (0..self.faces.len())
                .filter(|&f| self.alive[f] && self.made[f] && self.folds(f, &creases_at, &ends_at))
                .map(|f| self.part[f])
                .collect();
            if back.is_empty() {
                break;
            }
            for &f in back.iter().flat_map(|&p| &self.parts[p]) {
                self.faces[f] = mesh.faces[f].clone();
                (self.alive[f], self.made[f]) = (true, false);
            }
        }
    }

    /// At each vertex, the other ends of its creases, and of all its edges.
    fn creases_and_ends(&self) -> (Ends, Ends) {
        let mut creases_at = Ends::new();
        let mut ends_at = Ends::new();
        for (&v, ends) in &self.sharp_at {
            creases_at.entry(v).or_default().extend(ends);
        }
        for f in (0..self.faces.len()).filter(|&f| self.alive[f]) {
            for (a, b) in steps(&self.faces[f]) {
                ends_at.entry(a).or_default().insert(b);
                ends_at.entry(b).or_default().insert(a);
                if self.made[f] {
                    creases_at.entry(a).or_default().insert(b);
                    creases_at.entry(b).or_default().insert(a);
                }
            }
        }
        (creases_at, ends_at)
    }

    fn folds(&self, f: usize, creases_at: &Ends, ends_at: &Ends) -> bool {
        let (outline, plane) = (&self.faces[f], self.planes[self.part[f]].as_ref().unwrap());
        let n = outline.len();
        let corner: Vec<bool> = (0..n)
            .map(|k| {
                let (before, after) = (outline[(k + n - 1) % n], outline[(k + 1) % n]);
                let third = |among: &Ends| among[&outline[k]].iter().any(|&w| w != before && w != after);
                third(creases_at) || !third(ends_at)
            })
            .collect();
        !plane.convex(self.positions, outline, self.settings.bend.to_radians())
            && !plane.subdivides(self.positions, outline, &corner)
    }

    /// The faces left, without the vertices no face uses any more.
    pub(super) fn into_merged(self) -> Merged {
        let mut vertices = vec![u32::MAX; self.positions.len()];
        let mut merged = Merged::default();
        for f in (0..self.faces.len()).filter(|&f| self.alive[f]) {
            let face = self.faces[f]
                .iter()
                .map(|&v| {
                    if vertices[v as usize] == u32::MAX {
                        vertices[v as usize] = merged.mesh.positions.len() as u32;
                        merged.mesh.positions.push(self.positions[v as usize]);
                    }
                    vertices[v as usize]
                })
                .collect();
            merged.mesh.faces.push(face);
            merged.faces.push(f as u32);
            merged.made.push(self.made[f]);
        }
        merged.vertices = vertices;
        merged
    }
}
