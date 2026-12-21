//! The forms of a mesh at a size of detail (`openclare::forms`): what is
//! smaller than the detail is smoothed out, what is larger stays, and each
//! vertex knows where it lands on the source.

use std::collections::HashMap;

use openclare::math::Rng;
use openclare::mesh::primitives;
use openclare::{TriMesh, forms};

/// A unit sphere whose vertices are moved in and out at random by 2 %: the
/// grain of a sculpt, far smaller than the sphere.
fn grainy_sphere() -> TriMesh {
    let mut sphere = primitives::icosphere(5);
    let mut random = Rng::new(7);
    for p in &mut sphere.positions {
        *p *= 1.0 + 0.04 * (random.next_f64() - 0.5);
    }
    sphere
}

/// The mean distance of the vertices from the centre, and how much it
/// varies: the root mean square of the distances off that mean.
fn radii(mesh: &TriMesh) -> (f64, f64) {
    let count = mesh.positions.len() as f64;
    let mean = mesh.positions.iter().map(|p| p.length()).sum::<f64>() / count;
    let squares: f64 = mesh.positions.iter().map(|p| (p.length() - mean).powi(2)).sum();
    (mean, (squares / count).sqrt())
}

#[test]
fn the_grain_goes_and_the_sphere_stays() {
    let source = grainy_sphere();
    let made = forms(&source, 0.2, &[]).unwrap();
    let (_, before) = radii(&source);
    let (mean, after) = radii(&made.mesh);
    assert!(after < 0.3 * before, "the grain stays: {before} before, {after} after");
    // The sphere keeps its size: the vertices fit the planes of the faces,
    // they are not drawn in as heat draws them.
    assert!((mean - 1.0).abs() < 0.01, "mean radius {mean}");
    // Edges of about a third of the detail.
    assert!(made.mesh.triangles.len() < source.triangles.len());
}

#[test]
fn each_vertex_lands_on_the_source() {
    let source = grainy_sphere();
    let made = forms(&source, 0.2, &[]).unwrap();
    assert_eq!(made.on_source.len(), made.mesh.positions.len());
    for (p, on) in made.mesh.positions.iter().zip(&made.on_source) {
        // On the grainy sphere, which is within 2 % of the unit sphere,
        // and near the vertex it was found from.
        assert!((on.length() - 1.0).abs() < 0.021, "{on:?} is off the source");
        assert!((*on - *p).length() < 0.05, "{on:?} is far from {p:?}");
    }
}

#[test]
fn a_detail_of_zero_gives_the_source() {
    let source = primitives::cube(4);
    let made = forms(&source, 0.0, &[]).unwrap();
    assert_eq!(made.mesh.triangles.len(), source.triangles.len());
    assert_eq!(made.on_source, made.mesh.positions);
}

#[test]
fn an_open_border_stays_flat_and_in_place() {
    // A flat square with a bump smaller than the detail: the bump goes,
    // the border slides along itself, and nothing leaves the plane.
    let mut plane = primitives::plane(40);
    for p in &mut plane.positions {
        let r = (p.x * p.x + p.y * p.y).sqrt();
        if r < 0.1 {
            p.z = 0.05 * (1.0 - r / 0.1);
        }
    }
    let made = forms(&plane, 0.3, &[]).unwrap();
    let highest = made.mesh.positions.iter().map(|p| p.z.abs()).fold(0.0, f64::max);
    assert!(highest < 0.01, "the bump stays {highest} high");
    // The border spreads along itself: its sides stay where they were, its
    // corners round off within the detail; nothing leaves the square.
    for p in &made.mesh.positions {
        assert!(p.x.abs() <= 1.0 + 1e-9 && p.y.abs() <= 1.0 + 1e-9, "{p:?} left the square");
    }
    let mid_side = made
        .mesh
        .positions
        .iter()
        .filter(|p| p.x.abs().max(p.y.abs()) > 1.0 - 1e-6 && p.x.abs().min(p.y.abs()) < 0.5)
        .count();
    assert!(mid_side >= 8, "{mid_side} vertices on the middles of the sides");
    let corner = made.mesh.positions.iter().map(|p| p.x.abs().min(p.y.abs())).fold(0.0, f64::max);
    assert!(corner > 1.0 - 0.3, "the corners go deeper than the detail: {corner}");
}

#[test]
fn the_edges_of_a_cube_stay_sharp() {
    // A cube of side 2 in fine triangles, with a grain of 1 % of its side:
    // at a detail of a tenth of its side, the grain goes, its twelve edges
    // stay, sharper than the angle of a hard edge all along, each one fold.
    let mut cube = primitives::cube(32);
    let mut random = Rng::new(11);
    for p in &mut cube.positions {
        *p += openclare::math::Vec3::new(random.next_f64(), random.next_f64(), random.next_f64()) * 0.02 - 0.01;
    }
    let made = forms(&cube, 0.2, &[]).unwrap().mesh;
    let mut faces_of: HashMap<(u32, u32), Vec<usize>> = HashMap::new();
    for (f, t) in made.triangles.iter().enumerate() {
        for k in 0..3 {
            let (a, b) = (t[k], t[(k + 1) % 3]);
            faces_of.entry((a.min(b), a.max(b))).or_default().push(f);
        }
    }
    let mut sharp_length = 0.0;
    for (&(a, b), faces) in &faces_of {
        if let [f, g] = faces[..] {
            let (n, m) = (made.area_vector(f).normalize(), made.area_vector(g).normalize());
            if n.dot(m) < 30f64.to_radians().cos() {
                let (p, q) = (made.positions[a as usize], made.positions[b as usize]);
                let middle = (p + q) * 0.5;
                // On an edge of the cube: two of its coordinates near ±1.
                let near = [middle.x, middle.y, middle.z].iter().filter(|c| (c.abs() - 1.0).abs() < 0.1).count();
                assert!(near >= 2, "a sharp edge at {middle:?}, off the edges of the cube");
                sharp_length += (q - p).length();
            }
        }
    }
    assert!(sharp_length > 0.9 * 24.0, "only {sharp_length} of the 24 of the edges of the cube are sharp");
    // One fold along each edge, not two side by side.
    assert!(sharp_length < 1.05 * 24.0, "{sharp_length} of sharp edges along the 24 of the cube: some fold twice");
    // No triangle turned back on its neighbour.
    for faces in faces_of.values() {
        if let [f, g] = faces[..] {
            let (n, m) = (made.area_vector(f).normalize(), made.area_vector(g).normalize());
            assert!(n.dot(m) > -0.17, "two triangles folded onto each other");
        }
    }
}

#[test]
fn a_cube_of_twelve_triangles_is_its_own_forms() {
    // Its faces are larger than the detail: none can carry a detail smaller,
    // and the forms are the cube as it is.
    let cube = primitives::cube(1);
    let held = vec![true; cube.positions.len()];
    let made = forms(&cube, 0.1, &held).unwrap().mesh;
    assert_eq!(made.triangles.len(), cube.triangles.len());
    let mut kept: Vec<_> = made.positions.iter().map(|p| [p.x, p.y, p.z]).collect();
    let mut given: Vec<_> = cube.positions.iter().map(|p| [p.x, p.y, p.z]).collect();
    kept.sort_by(|a, b| a.partial_cmp(b).unwrap());
    given.sort_by(|a, b| a.partial_cmp(b).unwrap());
    assert_eq!(kept, given);
}

#[test]
fn the_vertices_held_stay_where_they_are() {
    // A grainy sphere, its half below the equator held: those vertices come
    // out where they were, and the grain of the other half goes.
    let mut source = primitives::icosphere(5);
    let mut random = Rng::new(5);
    for p in &mut source.positions {
        *p *= 1.0 + 0.01 * (random.next_f64() - 0.5);
    }
    let held: Vec<bool> = source.positions.iter().map(|p| p.z < 0.0).collect();
    let made = forms(&source, 0.2, &held).unwrap().mesh;
    let before: std::collections::HashSet<[u64; 3]> = source
        .positions
        .iter()
        .zip(&held)
        .filter(|(_, h)| **h)
        .map(|(p, _)| [p.x.to_bits(), p.y.to_bits(), p.z.to_bits()])
        .collect();
    let after: std::collections::HashSet<[u64; 3]> =
        made.positions.iter().map(|p| [p.x.to_bits(), p.y.to_bits(), p.z.to_bits()]).collect();
    assert!(before.is_subset(&after), "{} of {} held vertices moved", before.difference(&after).count(), before.len());
    let spread = |positions: Vec<f64>| {
        let mean = positions.iter().sum::<f64>() / positions.len() as f64;
        (positions.iter().map(|r| (r - mean).powi(2)).sum::<f64>() / positions.len() as f64).sqrt()
    };
    let top = |mesh: &TriMesh| spread(mesh.positions.iter().filter(|p| p.z > 0.3).map(|p| p.length()).collect());
    assert!(top(&made) < 0.3 * top(&source), "the grain stays above: {} of {}", top(&made), top(&source));
}

#[test]
fn a_remesh_decided_on_the_forms_lies_on_the_source() {
    // The grain of the sphere read on the source turns the rows and puts
    // poles where it will; on its forms, the sphere is a sphere. Whichever
    // the quads are decided on, they lie on the source.
    use openclare::spatial::Bvh;
    use openclare::{Guides, RemeshConfig, Silent, Target};
    let source = grainy_sphere();
    let made = forms(&source, 0.2, &[]).unwrap();
    let config = RemeshConfig::for_organic(Target::QuadCount(400));
    let (direct, direct_report) = config.remesh(&source).unwrap();
    let (on_forms, report) = config.remesh_on_forms(&source, &made.mesh, &Guides::default(), &mut Silent).unwrap();
    let surface = Bvh::build(&source);
    for &p in &on_forms.positions {
        let off = surface.closest_point(p).unwrap().distance_squared.sqrt();
        assert!(off < 1e-9, "a vertex {off} off the source");
    }
    let (direct_poles, poles) = (direct_report.stats.irregular_vertices, report.stats.irregular_vertices);
    eprintln!(
        "poles: {direct_poles} on the source, {poles} on its forms; quads {} and {}",
        direct.faces.len(),
        on_forms.faces.len()
    );
    assert!(poles <= direct_poles, "{poles} poles on the forms, {direct_poles} on the source");
}

#[test]
fn a_clean_cube_and_a_clean_sphere_are_their_own_forms() {
    // No grain, on flat faces, hard edges, corners or a curve a quadric
    // fits: the forms are the source as it is.
    for source in [primitives::cube(32), primitives::icosphere(5)] {
        let made = forms(&source, 0.2, &[]).unwrap();
        // Its own triangles, its vertices welded where they meet.
        assert_eq!(made.mesh.triangles.len(), source.triangles.len());
        for p in &made.mesh.positions {
            assert!(source.positions.contains(p), "{p:?} is not a vertex of the source");
        }
    }
}

#[test]
fn the_forms_keep_within_the_grain() {
    // A cube grainy on its top half only, by ±0.01 along each axis: no
    // vertex of the forms farther from the source than the grain is thick,
    // and the bottom half, clean, where it is.
    let mut cube = primitives::cube(32);
    let mut random = Rng::new(5);
    for p in &mut cube.positions {
        if p.z > 0.0 {
            *p += openclare::math::Vec3::new(random.next_f64(), random.next_f64(), random.next_f64()) * 0.02 - 0.01;
        }
    }
    let made = forms(&cube, 0.2, &[]).unwrap();
    for (p, on) in made.mesh.positions.iter().zip(&made.on_source) {
        let off = p.distance(*on);
        assert!(off < 0.06, "{p:?} is {off} off the source");
        if p.z < -0.2 {
            assert!(off < 1e-9, "{p:?} is {off} off the clean half");
        }
    }
}
