//! The normal map: which way the detailed surface faces, texel by texel,
//! told in the frame of the plainer one.
//!
//! The source is found as for the height. Its normal there is written in the
//! frame a renderer reads it back in: the normal of the target, its tangent,
//! and the bitangent made of the two, each blended between the corners of
//! the triangle and, as MikkTSpace has it, not brought back to length 1. The
//! map is what gives the normal of the source once multiplied by that frame,
//! so its inverse is what is applied here.

use super::{Laid, Place, Probe, Target, Texture, check, for_each};
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::TriMesh;
use crate::spatial::Bvh;
use crate::tangents::{Tangent, tangents};

/// The most readings a side of a texel may be smoothed over.
pub const MOST_SAMPLES: usize = 8;

/// How the target is shaded: the normal and the tangent of each corner of
/// each of its triangles, hard edges and all.
#[derive(Clone, Copy, Debug)]
pub struct Shading<'a> {
    pub normals: &'a [[Vec3; 3]],
    /// Those of MikkTSpace on the triangles if not given.
    pub tangents: Option<&'a [[Tangent; 3]]>,
}

/// Which way the green of the map looks.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Green {
    /// The way v grows, up the image: OpenGL, Blender, Unity.
    #[default]
    Up,
    /// Down the image: DirectX, Unreal.
    Down,
}

/// The normals of the source in the frame of the target, texel by texel.
#[derive(Clone, Debug, Default)]
pub struct NormalMap {
    pub width: usize,
    pub height: usize,
    /// Row after row from the bottom: red, green and blue from 0 to 1, half
    /// standing for 0, so that (0.5, 0.5, 1) is the normal of the target.
    /// Not numbers where no face of the target lies and the padding did not
    /// reach.
    pub colours: Vec<[f32; 3]>,
    /// Texels under a face of the target.
    pub covered: usize,
    /// Of those, the texels where the source was not found along the normal
    /// within the reach: its nearest point that faces the way the target
    /// does was taken instead, or the normal of the target if none is within
    /// the reach.
    pub astray: usize,
}

/// Bakes the normals of `source` into a texture of `width` by `height`
/// texels for `target`, shaded as `shading` says. `source_normals` are those
/// of the corners of each triangle of the source: all three that of the
/// triangle where it is shaded flat.
///
/// The source is looked for along the normals of the vertices of the target,
/// no farther than `reach`: these have no jump at a hard edge, along which
/// nothing is then left out. The texels within `padding` of a face go on
/// from it, as those of a height do.
///
/// Each texel is read `samples` times a side, evenly over it, and holds the
/// mean: 1 reads it once, at its centre. Detail finer than a texel is then
/// smoothed instead of one point of it being picked.
#[allow(clippy::too_many_arguments)]
pub fn normal_map(
    target: &Target,
    shading: &Shading,
    source: &TriMesh,
    source_normals: &[[Vec3; 3]],
    width: usize,
    height: usize,
    reach: f64,
    padding: usize,
    green: Green,
    samples: usize,
) -> Result<NormalMap> {
    check(target, source, width, height, reach)?;
    if !(1..=MOST_SAMPLES).contains(&samples) {
        return Err(Error::InvalidParams(format!("{samples} readings a side of a texel, of 1 to {MOST_SAMPLES}")));
    }
    let (faces, source_faces) = (target.triangles.len(), source.triangles.len());
    let tangents_given = shading.tangents.map_or(faces, <[_]>::len);
    if shading.normals.len() != faces || tangents_given != faces || source_normals.len() != source_faces {
        return Err(Error::InvalidParams(format!(
            "corner normals for {} triangles and tangents for {tangents_given} of the {faces} of the target, \
             corner normals for {} triangles of the {source_faces} of the source",
            shading.normals.len(),
            source_normals.len()
        )));
    }
    let made;
    let tangents = match shading.tangents {
        Some(given) => given,
        None => {
            made = tangents(target.positions, target.triangles, shading.normals, target.uvs);
            &made
        }
    };
    let texture = Texture { width, height };
    let (places, inside) = texture.places(target, padding);
    let surface = Bvh::build(source);
    let probe = Probe { target, surface: &surface, reach };
    let reader = Reader { probe, normals: shading.normals, tangents, source, source_normals };
    let read = if samples == 1 {
        for_each(&places, |place| reader.read(place))
    } else {
        let spread = Spread::new(texture, target, &places[..inside], samples);
        for_each(&places, |place| reader.smoothed(place, &spread))
    };

    let mut colours = vec![[f32::NAN; 3]; width * height];
    for (place, (normal, _)) in places.iter().zip(&read) {
        let up = if green == Green::Down { -normal.y } else { normal.y };
        colours[place.texel] = [normal.x, up, normal.z].map(|part| (0.5 + 0.5 * part) as f32);
    }
    let astray = read[..inside].iter().filter(|(_, lost)| *lost).count();
    Ok(NormalMap { width, height, colours, covered: inside, astray })
}

/// What reads the normals of the source from the target.
struct Reader<'a> {
    probe: Probe<'a>,
    normals: &'a [[Vec3; 3]],
    tangents: &'a [[Tangent; 3]],
    source: &'a TriMesh,
    source_normals: &'a [[Vec3; 3]],
}

/// Where the readings of a smoothed map fall.
struct Spread {
    texture: Texture,
    samples: usize,
    /// Each triangle of the target as it lies in the texture.
    laid: Vec<Option<Laid>>,
    /// For each texel, where in `lists` the faces over it are, if more than
    /// the face its centre is under may be.
    of_texel: Vec<u32>,
    lists: Vec<Vec<u32>>,
}

impl Spread {
    fn new(texture: Texture, target: &Target, covered: &[Place], samples: usize) -> Self {
        let laid: Vec<Option<Laid>> = target.uvs.iter().map(|uvs| Laid::new(uvs, texture)).collect();
        let mut of_texel = vec![u32::MAX; texture.width * texture.height];
        let mut lists = Vec::new();
        for place in covered {
            let (column, row) = ((place.texel % texture.width) as f64, (place.texel / texture.width) as f64);
            let corners = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.0, 1.0]];
            let whole = laid[place.triangle as usize]
                .as_ref()
                .is_some_and(|own| corners.iter().all(|[x, y]| own.holds([column + x, row + y])));
            if !whole {
                of_texel[place.texel] = lists.len() as u32;
                lists.push(Vec::new());
            }
        }
        for (triangle, each) in laid.iter().enumerate() {
            let Some(each) = each else { continue };
            for (texel, _) in each.texels(0.0, texture) {
                if let Some(list) = lists.get_mut(of_texel[texel] as usize) {
                    list.push(triangle as u32);
                }
            }
        }
        Self { texture, samples, laid, of_texel, lists }
    }

    /// The points of `texel` read, in texels.
    fn points(&self, texel: usize) -> impl Iterator<Item = [f64; 2]> {
        let (column, row) = ((texel % self.texture.width) as f64, (texel / self.texture.width) as f64);
        let step = move |k: usize| (k as f64 + 0.5) / self.samples as f64;
        (0..self.samples * self.samples).map(move |k| [column + step(k % self.samples), row + step(k / self.samples)])
    }

    /// What is read at the point `q` of the texel of `place`: none where no
    /// face of the target is under it. Past an edge, it goes on from the face
    /// of `place`, as its centre does.
    fn reading(&self, place: &Place, q: [f64; 2]) -> Option<Place> {
        let laid = |triangle: u32| self.laid[triangle as usize].as_ref().filter(|laid| laid.holds(q));
        let inside = |triangle: u32| laid(triangle).map(|laid| (triangle, laid.shares(q)));
        let found = match self.lists.get(self.of_texel[place.texel] as usize) {
            Some(faces) if place.past.is_none() => faces.iter().find_map(|&t| inside(t)),
            _ => inside(place.triangle),
        };
        if let Some((triangle, weights)) = found {
            return Some(Place { texel: place.texel, triangle, weights, past: None });
        }
        place.past?;
        let own = self.laid[place.triangle as usize].as_ref()?;
        let (away, on_edge) = own.nearest_on_outline(q);
        Some(Place { weights: own.shares(q), past: Some((own.shares(on_edge), away)), ..*place })
    }
}

impl Reader<'_> {
    /// The mean of the normals read over the texel of `place`, and whether
    /// the source went astray for more than half of them.
    fn smoothed(&self, place: &Place, spread: &Spread) -> (Vec3, bool) {
        let (mut sum, mut read, mut lost) = (Vec3::ZERO, 0, 0);
        for reading in spread.points(place.texel).filter_map(|q| spread.reading(place, q)) {
            let (normal, astray) = self.read(&reading);
            sum += normal;
            read += 1;
            lost += usize::from(astray);
        }
        // A face too thin to hold a point read, or normals that cancel.
        match sum.try_normalize() {
            Some(mean) => (mean, 2 * lost > read),
            None => self.read(place),
        }
    }

    /// The normal written at `place`, in the frame of the target, and
    /// whether the source went astray.
    fn read(&self, place: &Place) -> (Vec3, bool) {
        let (at, inside) = place.read_at();
        let (normal, lost) = self.at(place.triangle, at);
        let onward = inside.map_or(normal, |inside| normal * 2.0 - self.at(place.triangle, inside).0);
        // Too much of a turn over a texel to go on with.
        (if onward.z > 0.0 { onward.normalize() } else { normal }, lost)
    }

    fn at(&self, triangle: u32, weights: [f64; 2]) -> (Vec3, bool) {
        let (point, direction) = self.probe.on_target(triangle, weights);
        if direction == Vec3::ZERO {
            return (Vec3::Z, true);
        }
        let met = self.probe.along(point, direction).map(|(away, t)| (point + direction * away, t));
        let Some((on_source, t)) = met.or_else(|| self.nearest(point, direction)) else { return (Vec3::Z, true) };
        (self.told(triangle, weights, self.source_normal(t, on_source)), met.is_none())
    }

    /// The point of the source nearest to `point` that faces `direction`,
    /// within the reach.
    fn nearest(&self, point: Vec3, direction: Vec3) -> Option<(Vec3, u32)> {
        let surface = self.probe.surface;
        let facing = |t: u32| surface.area_vector(t).dot(direction) > 0.0;
        surface.closest_point_where(point, self.probe.reach, facing).map(|hit| (hit.point, hit.triangle))
    }

    /// The normal of the source at the point `p` of its triangle `t`.
    fn source_normal(&self, t: u32, p: Vec3) -> Vec3 {
        let [a, b, c] = self.source.corners(t as usize);
        let across = (b - a).cross(c - a);
        let whole = across.length_squared();
        let (of_b, of_c) = ((p - a).cross(c - a).dot(across) / whole, (b - a).cross(p - a).dot(across) / whole);
        let [at_a, at_b, at_c] = self.source_normals[t as usize];
        (at_a * (1.0 - of_b - of_c) + at_b * of_b + at_c * of_c)
            .try_normalize()
            .unwrap_or_else(|| across.normalize_or_zero())
    }

    /// The direction `n` told in the frame of the target at a point of
    /// `triangle`: how much of its tangent, bitangent and normal it is.
    fn told(&self, triangle: u32, [of_a, of_b]: [f64; 2], n: Vec3) -> Vec3 {
        let shares = [of_a, of_b, 1.0 - of_a - of_b];
        let (normals, tangents) = (&self.normals[triangle as usize], &self.tangents[triangle as usize]);
        let blend = |of: [Vec3; 3]| of[0] * shares[0] + of[1] * shares[1] + of[2] * shares[2];
        let (normal, tangent) = (blend(*normals), blend(tangents.map(|t| t.along)));
        let bitangent = normal.cross(tangent) * tangents[0].sign;
        // The inverse of the frame, up to a length the end takes away.
        let volume = tangent.dot(bitangent.cross(normal));
        let parts =
            Vec3::new(n.dot(bitangent.cross(normal)), n.dot(normal.cross(tangent)), n.dot(tangent.cross(bitangent)));
        (parts * volume.signum()).try_normalize().unwrap_or(Vec3::Z)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::geometry::vertex_normals;
    use crate::mesh::primitives;

    const SIZE: usize = 16;

    /// A target with all that shades it, its corners' normals those of its
    /// vertices unless changed.
    struct Low {
        mesh: TriMesh,
        directions: Vec<Vec3>,
        normals: Vec<[Vec3; 3]>,
        uvs: Vec<[[f64; 2]; 3]>,
    }

    impl Low {
        fn new(mesh: TriMesh, uv: impl Fn(Vec3) -> [f64; 2]) -> Self {
            let directions = vertex_normals(&mesh);
            let normals = mesh.triangles.iter().map(|tri| tri.map(|v| directions[v as usize])).collect();
            let uvs = mesh.triangles.iter().map(|tri| tri.map(|v| uv(mesh.positions[v as usize]))).collect();
            Self { mesh, directions, normals, uvs }
        }

        fn target(&self) -> Target<'_> {
            Target {
                positions: &self.mesh.positions,
                normals: &self.directions,
                triangles: &self.mesh.triangles,
                uvs: &self.uvs,
            }
        }

        fn tangents(&self) -> Vec<[Tangent; 3]> {
            tangents(&self.mesh.positions, &self.mesh.triangles, &self.normals, &self.uvs)
        }

        fn bake_as(&self, source: &TriMesh, normals: &[[Vec3; 3]], padding: usize, green: Green) -> NormalMap {
            let shading = Shading { normals: &self.normals, tangents: None };
            normal_map(&self.target(), &shading, source, normals, SIZE, SIZE, 0.5, padding, green, 1).unwrap()
        }

        /// From a source shaded flat.
        fn bake(&self, source: &TriMesh) -> NormalMap {
            self.bake_as(source, &flat(source), 0, Green::Up)
        }
    }

    /// The normal of each triangle, at its three corners.
    fn flat(mesh: &TriMesh) -> Vec<[Vec3; 3]> {
        (0..mesh.triangles.len()).map(|t| [mesh.area_vector(t).normalize(); 3]).collect()
    }

    /// The square from 0 to 1 in x and y, at the height `z(x, y)`.
    fn sheet(z: impl Fn(f64, f64) -> f64) -> TriMesh {
        let positions = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)].map(|(x, y)| Vec3::new(x, y, z(x, y)));
        TriMesh { positions: positions.to_vec(), triangles: vec![[0, 1, 2], [0, 2, 3]] }
    }

    fn turned_over(mut mesh: TriMesh) -> TriMesh {
        mesh.triangles.iter_mut().for_each(|tri| tri.swap(1, 2));
        mesh
    }

    fn together(one: &TriMesh, other: &TriMesh) -> TriMesh {
        let first = one.positions.len() as u32;
        let mut mesh = one.clone();
        mesh.positions.extend(&other.positions);
        mesh.triangles.extend(other.triangles.iter().map(|tri| tri.map(|v| v + first)));
        mesh
    }

    fn square() -> Low {
        Low::new(sheet(|_, _| 0.0), |p| [p.x, p.y])
    }

    /// The colour of the direction `n`.
    fn colour(n: Vec3) -> [f32; 3] {
        n.normalize().to_array().map(|part| (0.5 + 0.5 * part) as f32)
    }

    fn near(found: [f32; 3], expected: [f32; 3]) -> bool {
        found.iter().zip(expected).all(|(one, other)| (one - other).abs() < 1e-5)
    }

    fn all_are(map: &NormalMap, expected: [f32; 3]) {
        assert_eq!(map.covered, SIZE * SIZE);
        for (texel, &found) in map.colours.iter().enumerate() {
            assert!(near(found, expected), "texel {texel}: {found:?} for {expected:?}");
        }
    }

    #[test]
    fn a_source_that_faces_as_the_target_does_gives_the_flat_colour() {
        for height in [0.2, 0.0, -0.2] {
            let map = square().bake(&sheet(|_, _| height));
            all_are(&map, [0.5, 0.5, 1.0]);
            assert_eq!(map.astray, 0);
        }
    }

    #[test]
    fn a_tilted_source_gives_its_normal_red_along_u_and_green_up_v() {
        let slope = sheet(|x, y| 0.3 * x - 0.1 * y);
        let map = square().bake(&slope);
        all_are(&map, colour(Vec3::new(-0.3, 0.1, 1.0)));
        // Leaning towards smaller x and greater y: little red, more green.
        assert!(map.colours[0][0] < 0.5 && map.colours[0][1] > 0.5);
    }

    #[test]
    fn green_down_is_the_other_way_up_and_nothing_else_changes() {
        let slope = sheet(|x, y| 0.3 * x - 0.1 * y);
        let map = square().bake_as(&slope, &flat(&slope), 0, Green::Down);
        all_are(&map, colour(Vec3::new(-0.3, -0.1, 1.0)));
    }

    #[test]
    fn the_normal_is_told_the_way_the_texture_lies() {
        let slope = sheet(|x, y| 0.3 * x - 0.1 * y);
        // How the texture is laid, and the directions of space in which u
        // and v grow.
        type Laid = fn(Vec3) -> [f64; 2];
        let lays: [(Laid, Vec3, Vec3); 4] = [
            (|p| [1.0 - p.x, p.y], -Vec3::X, Vec3::Y),
            (|p| [p.x, 1.0 - p.y], Vec3::X, -Vec3::Y),
            (|p| [p.y, 1.0 - p.x], Vec3::Y, -Vec3::X),
            (|p| [1.0 - p.x, 1.0 - p.y], -Vec3::X, -Vec3::Y),
        ];
        for (uv, u, v) in lays {
            let n = Vec3::new(-0.3, 0.1, 1.0);
            all_are(&Low::new(sheet(|_, _| 0.0), uv).bake(&slope), colour(Vec3::new(n.dot(u), n.dot(v), n.z)));
        }
    }

    #[test]
    fn a_mirrored_island_beside_one_that_is_not_has_its_red_the_other_way() {
        // Two halves of the square that share the edge between them, each on
        // its half of the image, u growing from that edge on both.
        let mut low = Low::new(primitives::plane(2), |_| [0.0; 2]);
        low.mesh.positions.iter_mut().for_each(|p| *p = (*p + Vec3::new(1.0, 1.0, 0.0)) * 0.5);
        low.uvs = (0..low.mesh.triangles.len())
            .map(|t| {
                let corners = low.mesh.corners(t);
                let left = corners.iter().map(|p| p.x).sum::<f64>() < 1.5;
                corners.map(|p| if left { [0.5 - p.x, p.y] } else { [p.x, p.y] })
            })
            .collect();
        let map = low.bake(&sheet(|x, y| 0.3 * x - 0.1 * y));
        assert_eq!(map.covered, SIZE * SIZE);
        for (texel, &found) in map.colours.iter().enumerate() {
            let red = if texel % SIZE < SIZE / 2 { 0.3 } else { -0.3 };
            assert!(near(found, colour(Vec3::new(red, 0.1, 1.0))), "texel {texel}: {found:?}");
        }
    }

    #[test]
    fn the_other_side_of_a_thin_part_is_not_the_one_read() {
        let slope = sheet(|x, _| 0.2 + 0.1 * x);
        for other_side in [0.05, -0.05] {
            let map = square().bake(&together(&turned_over(sheet(|_, _| other_side)), &slope));
            all_are(&map, colour(Vec3::new(-0.1, 0.0, 1.0)));
            assert_eq!(map.astray, 0);
        }
    }

    #[test]
    fn the_source_is_read_as_it_is_shaded() {
        // A flat sheet whose normals lean by as much as x says.
        let source = sheet(|_, _| 0.1);
        let lean = |x: f64| Vec3::new(x, 0.0, 1.0);
        let normals: Vec<[Vec3; 3]> =
            source.triangles.iter().map(|tri| tri.map(|v| lean(source.positions[v as usize].x))).collect();
        let map = square().bake_as(&source, &normals, 0, Green::Up);
        for (texel, &found) in map.colours.iter().enumerate() {
            let expected = colour(lean((texel % SIZE) as f64 / SIZE as f64 + 0.5 / SIZE as f64));
            assert!(near(found, expected), "texel {texel}: {found:?} for {expected:?}");
        }
    }

    /// A roof: two squares that meet at a right angle over x = 0.5, each on
    /// its half of the image.
    fn roof() -> Low {
        let along = |x: f64, z: f64| [Vec3::new(x, 0.0, z), Vec3::new(x, 1.0, z)];
        let positions = [along(0.0, 0.0), along(0.5, 0.5), along(1.0, 0.0)].concat();
        let triangles = vec![[0, 2, 3], [0, 3, 1], [2, 4, 5], [2, 5, 3]];
        Low::new(TriMesh { positions, triangles }, |p| [p.x, p.y])
    }

    #[test]
    fn beside_a_hard_edge_each_side_is_told_from_its_own_normal() {
        let mut low = roof();
        let source = low.mesh.clone();
        // Hard: each side as it is, up to the edge, though the vertices
        // there have the normal between the two.
        low.normals = flat(&source);
        let map = low.bake(&source);
        all_are(&map, [0.5, 0.5, 1.0]);
        assert_eq!(map.astray, 0);
        // Smooth: the map then has to bring the normals back to the sides.
        let smooth = roof().bake(&source);
        let beside_the_edge = smooth.colours[SIZE / 2 - 1];
        assert!(beside_the_edge[0] < 0.3, "{beside_the_edge:?}");
    }

    #[test]
    fn read_back_in_the_frame_of_the_target_the_map_gives_the_normals_of_the_source() {
        // A coarse ball unfolded by its angles, and a fine one round it.
        let low = Low::new(primitives::icosphere(1), |p| [0.5 + 0.4 * p.x, 0.5 + 0.35 * p.y + 0.1 * p.x]);
        // Seen from above: what is under the equator is left out.
        let above: Vec<usize> =
            (0..low.mesh.triangles.len()).filter(|&t| low.mesh.corners(t).iter().all(|p| p.z > -0.01)).collect();
        let low = Low {
            normals: above.iter().map(|&t| low.normals[t]).collect(),
            uvs: above.iter().map(|&t| low.uvs[t]).collect(),
            mesh: TriMesh {
                positions: low.mesh.positions.clone(),
                triangles: above.iter().map(|&t| low.mesh.triangles[t]).collect(),
            },
            directions: low.directions,
        };
        let source = primitives::icosphere(5);
        let normals: Vec<[Vec3; 3]> =
            source.triangles.iter().map(|tri| tri.map(|v| source.positions[v as usize].normalize())).collect();
        let map = low.bake_as(&source, &normals, 0, Green::Up);
        let tangents = low.tangents();
        let target = low.target();
        let (places, _) = Texture { width: SIZE, height: SIZE }.places(&target, 0);
        assert!(places.len() > 60, "{} texels", places.len());
        assert_eq!((map.covered, map.astray), (places.len(), 0));
        for place in &places {
            let (t, [a, b]) = (place.triangle as usize, place.weights);
            let blend = |of: [Vec3; 3]| of[0] * a + of[1] * b + of[2] * (1.0 - a - b);
            let (normal, tangent) = (blend(low.normals[t]), blend(tangents[t].map(|t| t.along)));
            let bitangent = normal.cross(tangent) * tangents[t][0].sign;
            let [red, green, blue] = map.colours[place.texel].map(|part| 2.0 * part as f64 - 1.0);
            let shown = (tangent * red + bitangent * green + normal * blue).normalize();
            // On a ball the normal is the way to the point, and the source
            // was met along that of the target.
            let point = blend(low.mesh.triangles[t].map(|v| low.mesh.positions[v as usize]));
            let way = normal.normalize();
            let away = -point.dot(way) + (point.dot(way).powi(2) - point.length_squared() + 1.0).sqrt();
            let expected = (point + way * away).normalize();
            assert!(shown.angle_between(expected) < 2e-3, "{shown} for {expected}");
        }
    }

    #[test]
    fn the_frame_blended_between_the_corners_is_not_brought_back_to_length_1() {
        // Normals that lean apart by 90 degrees from one side to the other:
        // half way, their mean is 0.7 long.
        let mut low = square();
        for (normals, tri) in low.normals.iter_mut().zip(&low.mesh.triangles) {
            *normals = tri.map(|v| Vec3::new(low.mesh.positions[v as usize].x * 2.0 - 1.0, 0.0, 1.0).normalize());
        }
        let given = vec![[Tangent { along: Vec3::X, sign: 1.0 }; 3]; 2];
        let n = Vec3::new(0.3, -0.2, 1.0).normalize();
        let (source, shading) = (sheet(|_, _| 0.1), Shading { normals: &low.normals, tangents: Some(&given) });
        let map = normal_map(&low.target(), &shading, &source, &[[n; 3]; 2], SIZE, SIZE, 0.5, 0, Green::Up, 1).unwrap();
        for (texel, colour) in map.colours.iter().enumerate() {
            let x = ((texel % SIZE) as f64 + 0.5) / SIZE as f64;
            let normal = Vec3::new(2.0 * x - 1.0, 0.0, 1.0) * 0.5f64.sqrt();
            let [red, green, blue] = colour.map(|part| 2.0 * part as f64 - 1.0);
            let shown = (Vec3::X * red + normal.cross(Vec3::X) * green + normal * blue).normalize();
            assert!(shown.angle_between(n) < 1e-5, "texel {texel}: {shown} for {n}");
        }
    }

    #[test]
    fn past_the_edge_of_an_island_the_normals_go_on_and_meet_on_the_edge() {
        // The texture on the left half of the image, the normals leaning
        // more and more towards that edge.
        let mut low = square();
        low.uvs.iter_mut().flatten().for_each(|uv| uv[0] *= 0.5);
        let source = sheet(|_, _| 0.1);
        let lean = |x: f64| Vec3::new(0.2 * x, 0.0, 1.0);
        let normals: Vec<[Vec3; 3]> =
            source.triangles.iter().map(|tri| tri.map(|v| lean(source.positions[v as usize].x))).collect();
        let map = low.bake_as(&source, &normals, 2, Green::Up);
        assert_eq!(map.covered, SIZE * SIZE / 2);
        let on_the_edge = colour(lean(1.0))[0];
        for row in map.colours.chunks_exact(SIZE) {
            let between = 0.5 * (row[7][0] + row[8][0]);
            assert!((between - on_the_edge).abs() < 1e-3, "{between} on the edge for {on_the_edge}");
            assert!(row[8][0] > on_the_edge && row[9][0] > on_the_edge);
            assert!(row[10..].iter().flatten().all(|part| part.is_nan()));
            // Each a direction, of length 1.
            for texel in &row[..10] {
                let length: f32 = texel.iter().map(|part| (2.0 * part - 1.0).powi(2)).sum();
                assert!((length - 1.0).abs() < 1e-4, "{texel:?}");
            }
        }
    }

    #[test]
    fn past_an_edge_beside_a_sharp_turn_the_normal_is_that_of_the_edge() {
        // Upright a texel inside, leaning by 80 degrees on the edge: gone on
        // with, the normal would look into the target.
        let mut low = square();
        low.uvs.iter_mut().flatten().for_each(|uv| uv[0] *= 0.5);
        let outer = Vec3::new(0.985, 0.0, 0.174);
        let (mut left, mut rim) = (sheet(|_, _| 0.1), sheet(|_, _| 0.1));
        left.positions.iter_mut().filter(|p| p.x > 0.5).for_each(|p| p.x = 0.95);
        rim.positions.iter_mut().filter(|p| p.x < 0.5).for_each(|p| p.x = 0.95);
        let normals = [[Vec3::Z; 3], [Vec3::Z; 3], [outer; 3], [outer; 3]];
        let map = low.bake_as(&together(&left, &rim), &normals, 1, Green::Up);
        for row in map.colours.chunks_exact(SIZE) {
            assert!((row[8][0] - colour(outer)[0]).abs() < 1e-3 && row[8][2] > 0.5, "{:?}", row[8]);
        }
    }

    #[test]
    fn where_nothing_is_met_the_nearest_point_that_faces_the_same_way_is_read() {
        // The source stops half way, and leans; its other side goes on.
        let mut source = sheet(|_, _| 0.1);
        source.positions.iter_mut().filter(|p| p.x > 0.5).for_each(|p| p.x = 0.5);
        let map = square().bake(&together(&source, &turned_over(sheet(|_, _| 0.05))));
        all_are(&map, [0.5, 0.5, 1.0]);
        assert_eq!(map.astray, SIZE * SIZE / 2);
        // Out of reach, the target is left as it is, not read from afar.
        let far = square().bake(&sheet(|x, _| 2.0 + 0.3 * x));
        all_are(&far, [0.5, 0.5, 1.0]);
        assert_eq!(far.astray, SIZE * SIZE);
    }

    #[test]
    fn where_nothing_is_met_what_leans_away_is_read_as_it_is() {
        let mut source = sheet(|_, _| 0.0);
        source.positions.iter_mut().for_each(|p| {
            p.x *= 0.7;
            p.z = 0.1 + 0.4 * p.x;
        });
        let map = square().bake(&source);
        all_are(&map, colour(Vec3::new(-0.4, 0.0, 1.0)));
        assert!(map.astray > 0 && map.astray < map.covered);
    }

    #[test]
    fn the_tangents_given_are_those_written_in() {
        let low = square();
        let slope = sheet(|x, y| 0.3 * x - 0.1 * y);
        let bake = |given: &[[Tangent; 3]]| {
            let shading = Shading { normals: &low.normals, tangents: Some(given) };
            normal_map(&low.target(), &shading, &slope, &flat(&slope), SIZE, SIZE, 0.5, 0, Green::Up, 1).unwrap()
        };
        all_are(&bake(&low.tangents()), colour(Vec3::new(-0.3, 0.1, 1.0)));
        // u along y: v then grows along -x, or along x if mirrored.
        let along_y = |sign: f64| vec![[Tangent { along: Vec3::Y, sign }; 3]; 2];
        all_are(&bake(&along_y(1.0)), colour(Vec3::new(0.1, 0.3, 1.0)));
        all_are(&bake(&along_y(-1.0)), colour(Vec3::new(0.1, -0.3, 1.0)));
    }

    #[test]
    fn a_target_without_a_normal_is_left_as_it_is_and_counted() {
        let mut low = square();
        low.directions = vec![Vec3::ZERO; 4];
        let map = low.bake(&sheet(|x, _| 0.3 * x));
        all_are(&map, [0.5, 0.5, 1.0]);
        assert_eq!(map.astray, map.covered);
    }

    /// A sheet in ridges finer than a texel of the map, shaded flat.
    fn ridges() -> TriMesh {
        let strips = 200;
        let at =
            |i: usize, y: f64| Vec3::new(i as f64 / strips as f64, y, if i.is_multiple_of(2) { 0.1 } else { 0.103 });
        let positions = (0..=strips).flat_map(|i| [at(i, 0.0), at(i, 1.0)]).collect();
        let triangles =
            (0..strips as u32).flat_map(|i| [[2 * i, 2 * i + 2, 2 * i + 3], [2 * i, 2 * i + 3, 2 * i + 1]]).collect();
        TriMesh { positions, triangles }
    }

    fn smoothed(low: &Low, source: &TriMesh, size: usize, padding: usize, samples: usize) -> NormalMap {
        let shading = Shading { normals: &low.normals, tangents: None };
        let normals = flat(source);
        normal_map(&low.target(), &shading, source, &normals, size, size, 0.5, padding, Green::Up, samples).unwrap()
    }

    #[test]
    fn a_smoothed_texel_is_the_mean_of_those_of_a_map_that_many_times_as_wide() {
        // Two triangles that cover part of the image, their shared edge and
        // their outline running across texels.
        let mut low = square();
        low.uvs.iter_mut().flatten().for_each(|uv| *uv = [0.11 + 0.71 * uv[0], 0.07 + 0.83 * uv[1]]);
        let source = ridges();
        let size = SIZE;
        for samples in [2, 3, 4] {
            let (map, fine) =
                (smoothed(&low, &source, size, 0, samples), smoothed(&low, &source, size * samples, 0, 1));
            assert_eq!(map.covered, smoothed(&low, &source, size, 0, 1).covered);
            for (texel, &found) in map.colours.iter().enumerate() {
                if found[0].is_nan() {
                    continue;
                }
                let (column, row) = (texel % size * samples, texel / size * samples);
                let sum: Vec3 = (0..samples * samples)
                    .map(|k| fine.colours[(row + k / samples) * size * samples + column + k % samples])
                    .filter(|colour| !colour[0].is_nan())
                    .map(|colour| Vec3::from_array(colour.map(|part| 2.0 * part as f64 - 1.0)))
                    .sum();
                assert!(near(found, colour(sum)), "{samples}, texel {texel}: {found:?} for {:?}", colour(sum));
            }
        }
    }

    #[test]
    fn detail_finer_than_a_texel_is_smoothed() {
        let low = square();
        let source = ridges();
        let apart = |map: &NormalMap| {
            let reds = || map.colours.iter().map(|colour| colour[0]);
            reds().fold(f32::MIN, f32::max) - reds().fold(f32::MAX, f32::min)
        };
        let (once, often) = (smoothed(&low, &source, SIZE, 0, 1), smoothed(&low, &source, SIZE, 0, 8));
        assert!(apart(&once) > 0.3, "{}", apart(&once));
        assert!(apart(&often) < 0.3 * apart(&once), "{} of {}", apart(&often), apart(&once));
        assert_eq!((often.covered, often.astray), (once.covered, 0));
    }

    #[test]
    fn a_smoothed_map_goes_on_past_the_islands_as_one_read_once() {
        let mut low = square();
        low.uvs.iter_mut().flatten().for_each(|uv| uv[0] *= 0.5);
        let source = sheet(|x, y| 0.3 * x - 0.1 * y);
        let (once, often) = (smoothed(&low, &source, SIZE, 2, 1), smoothed(&low, &source, SIZE, 2, 4));
        // Where nothing is finer than a texel, smoothing changes nothing.
        for (texel, (&one, &other)) in once.colours.iter().zip(&often.colours).enumerate() {
            assert!(one[0].is_nan() == other[0].is_nan(), "texel {texel}");
            assert!(one[0].is_nan() || near(one, other), "texel {texel}: {other:?} for {one:?}");
        }
    }

    #[test]
    fn what_cannot_be_baked_is_refused() {
        let low = square();
        let source = sheet(|_, _| 0.1);
        let normals = flat(&source);
        let bake = |shading: &Shading, normals: &[[Vec3; 3]], width: usize| {
            normal_map(&low.target(), shading, &source, normals, width, SIZE, 0.5, 0, Green::Up, 1)
        };
        let shading = Shading { normals: &low.normals, tangents: None };
        assert!(bake(&shading, &normals, SIZE).is_ok());
        assert!(bake(&shading, &normals, 0).is_err());
        for samples in [0, MOST_SAMPLES + 1] {
            let map = normal_map(&low.target(), &shading, &source, &normals, SIZE, SIZE, 0.5, 0, Green::Up, samples);
            assert!(map.is_err(), "{samples}");
        }
        assert!(bake(&shading, &normals[..1], SIZE).is_err());
        assert!(bake(&Shading { normals: &low.normals[..1], ..shading }, &normals, SIZE).is_err());
        let tangents = low.tangents();
        assert!(bake(&Shading { tangents: Some(&tangents[..1]), ..shading }, &normals, SIZE).is_err());
    }
}
