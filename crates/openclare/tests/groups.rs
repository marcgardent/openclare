//! Groups of triangles (materials, say): the quad mesh has a line of edges
//! where two of them meet, and says which group each of its faces lies in.
//! And the mending of the input that comes first.

use openclare::config::Faces;
use openclare::math::Vec3;
use openclare::mesh::{Topology, primitives};
use openclare::metrics::measure;
use openclare::preprocess::{self, Kind};
use openclare::remesher::Method;
use openclare::symmetry::Axis;
use openclare::{Guides, PolyMesh, RemeshConfig, Target, TriMesh};

/// The group of each triangle of `mesh`: 1 where `inside` says so of its
/// middle, 0 elsewhere.
fn groups_of(mesh: &TriMesh, inside: impl Fn(Vec3) -> bool) -> Vec<u32> {
    (0..mesh.triangles.len()).map(|f| inside(mesh.corners(f).iter().sum::<Vec3>() / 3.0) as u32).collect()
}

#[test]
fn a_line_of_edges_runs_where_two_groups_meet() {
    // A flat sheet whose left third is of another material: the border is a
    // straight line of edges of the sheet, off the middle.
    let source = primitives::plane(24);
    let (low, high) =
        source.positions.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(lo, hi), p| (lo.min(p.x), hi.max(p.x)));
    let border = low + (high - low) * 8.0 / 24.0;
    let groups = groups_of(&source, |p| p.x < border);
    let config = RemeshConfig { adaptivity: 0.0, ..RemeshConfig::for_organic(Target::QuadCount(400)) };
    let (mesh, report) =
        config.remesh_guided(&source, &Guides { groups: Some(&groups), ..Default::default() }).unwrap();
    assert!(measure(&source, &mesh, Some(400)).is_valid());
    assert!(!report.fell_back && report.guides_let_go == 0);

    // The edges along the border run the whole height of the sheet, on it.
    assert!(report.guide_edges.len() >= 15, "{} edges along the border", report.guide_edges.len());
    for &[a, b] in &report.guide_edges {
        for v in [a, b] {
            assert!(
                (mesh.positions[v as usize].x - border).abs() < 1e-6,
                "vertex {v} at {:?}",
                mesh.positions[v as usize]
            );
        }
    }
    // No face straddles the border, and each says which side it is on.
    assert_eq!(report.face_groups.len(), mesh.faces.len());
    for (face, &group) in mesh.faces.iter().zip(&report.face_groups) {
        let xs: Vec<f64> = face.iter().map(|&v| mesh.positions[v as usize].x).collect();
        let left = xs.iter().all(|&x| x <= border + 1e-6);
        let right = xs.iter().all(|&x| x >= border - 1e-6);
        assert!(left || right, "a face from {xs:?} straddles the border at {border}");
        assert_eq!(group, left as u32);
    }
    // Without groups, nothing of the sort.
    let (_, free) = config.remesh_guided(&source, &Guides::default()).unwrap();
    assert!(free.guide_edges.is_empty() && free.face_groups.is_empty());
    // As many groups as triangles, or none.
    assert!(config.remesh_guided(&source, &Guides { groups: Some(&groups[1..]), ..Default::default() }).is_err());
}

/// The group of each face of `mesh` is that of the side of `border`, across
/// x, its middle lies on; but for those whose middle is next to it.
fn assert_each_face_is_of_its_side(mesh: &PolyMesh, groups: &[u32], border: f64) {
    assert_eq!(groups.len(), mesh.faces.len());
    for (face, &group) in mesh.faces.iter().zip(groups) {
        let x = face.iter().map(|&v| mesh.positions[v as usize].x).sum::<f64>() / face.len() as f64;
        if (x - border).abs() > 0.05 {
            assert_eq!(group, (x < border) as u32, "a face at x = {x:.2}");
        }
    }
}

#[test]
fn without_group_lines_each_face_still_has_its_group() {
    let ball = primitives::icosphere(4);
    let border = 0.3;
    let groups = groups_of(&ball, |p| p.x < border);
    let guides = Guides { groups: Some(&groups), ..Default::default() };
    let quads = RemeshConfig { group_lines: false, ..RemeshConfig::for_organic(Target::QuadCount(600)) };
    // On both sides of a plane of symmetry too, though the groups are not
    // the same on both.
    let symmetric = RemeshConfig { symmetry: Some(Axis::X), ..quads.clone() };
    let triangles = RemeshConfig { method: Method::Triangles, ..quads.clone() };
    for config in [quads.clone(), symmetric, triangles] {
        let (mesh, report) = config.remesh_guided(&ball, &guides).unwrap();
        // The line down the plane of symmetry is one of its own.
        let along = if config.symmetry.is_some() { 0 } else { report.guide_edges.len() };
        assert_eq!(along, 0, "edges along a border");
        assert_each_face_is_of_its_side(&mesh, &report.face_groups, border);
    }
    // The faces are those of a ball of one group: the groups change nothing.
    let (free, _) = quads.remesh_guided(&ball, &Guides::default()).unwrap();
    let (mesh, _) = quads.remesh_guided(&ball, &guides).unwrap();
    assert_eq!((free.positions, free.faces), (mesh.positions, mesh.faces));
}

#[test]
fn a_shape_of_flat_parts_alone_has_its_groups() {
    // A cube as six faces of many sides, which no chain meshes: each still
    // says its group.
    let cube = primitives::cube(4);
    let groups = groups_of(&cube, |p| p.x < -0.99 * cube.positions.iter().fold(0.0, |most: f64, p| most.max(p.x)));
    assert!(groups.contains(&1));
    let config = RemeshConfig { faces: Faces::Ngons, ..RemeshConfig::for_hard_surface(Target::QuadCount(300)) };
    let (mesh, report) = config.remesh_guided(&cube, &Guides { groups: Some(&groups), ..Default::default() }).unwrap();
    assert_eq!((mesh.faces.len(), report.face_groups.len()), (6, 6));
    assert_eq!(report.face_groups.iter().sum::<u32>(), 1);
}

#[test]
fn borders_torn_apart_are_stitched() {
    // A ball written the way some formats do, every triangle with three
    // vertices of its own: one piece again once stitched, and closed.
    let ball = primitives::icosphere(3);
    let mut torn = TriMesh::default();
    for f in 0..ball.triangles.len() {
        let first = torn.positions.len() as u32;
        torn.positions.extend(ball.corners(f));
        torn.triangles.push([first, first + 1, first + 2]);
    }
    assert_eq!(torn.pieces().len(), ball.triangles.len());
    let mended = torn.stitched().expect("a torn mesh is mended");
    assert_eq!((mended.welded, mended.taken_apart), (torn.positions.len() - ball.positions.len(), 0));
    let (stitched, vertex_was, triangle_was) = (mended.mesh, mended.vertex_was, mended.triangle_was);
    assert_eq!(stitched.pieces().len(), 1);
    assert_eq!(stitched.positions.len(), ball.positions.len());
    assert_eq!(stitched.triangles.len(), ball.triangles.len());
    assert!((0..stitched.triangles.len() as u32).eq(triangle_was.iter().copied()));
    for (v, &was) in vertex_was.iter().enumerate() {
        assert_eq!(stitched.positions[v], torn.positions[was as usize]);
    }
    // A mesh that is whole has nothing to mend.
    assert!(ball.stitched().is_none());

    // And the remesher takes the torn ball as the ball it is.
    let config = RemeshConfig::for_organic(Target::QuadCount(300));
    let (mesh, report) = config.remesh_guided(&torn, &Guides::default()).unwrap();
    assert_eq!(report.pieces, 1);
    assert_eq!((report.welded_vertices, report.edges_taken_apart), (torn.positions.len() - ball.positions.len(), 0));
    assert!(measure(&ball, &mesh, Some(300)).is_valid());
    // The ball itself has no defect, and is not touched.
    let (_, untouched) = config.remesh_guided(&ball, &Guides::default()).unwrap();
    assert_eq!((untouched.welded_vertices, untouched.edges_taken_apart), (0, 0));
}

#[test]
fn torn_sheets_that_meet_along_a_line_are_whole_once_stitched() {
    // Three sheets of 4 by 4 squares that meet along one line, two of them
    // in one plane, written with three vertices to each triangle: the two
    // go straight on through the line, the third ends on it, and none is
    // left torn next to it.
    let mut torn = TriMesh::default();
    for (k, out) in [Vec3::X, Vec3::Y, -Vec3::X].into_iter().enumerate() {
        let at = |i: u32, j: u32| out * i as f64 + Vec3::Z * j as f64;
        for (i, j) in (0..16).map(|cell| (cell / 4, cell % 4)) {
            let corners = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)];
            for mut corner in [[0, 1, 2], [0, 2, 3]] {
                if k == 2 {
                    corner.swap(1, 2);
                }
                let first = torn.positions.len() as u32;
                torn.positions.extend(corner.map(|c: usize| corners[c]));
                torn.triangles.push([first, first + 1, first + 2]);
            }
        }
    }
    let mended = torn.stitched().expect("a torn mesh is mended");
    assert_eq!(mended.taken_apart, 4);
    let mut sizes: Vec<_> = mended.mesh.pieces().iter().map(|(p, _)| (p.triangles.len(), p.positions.len())).collect();
    sizes.sort_unstable();
    assert_eq!(sizes, [(32, 25), (64, 45)]);
    assert_eq!(Topology::build(&mended.mesh).non_manifold_edges, 0);
}

#[test]
fn faces_that_share_an_edge_in_threes_are_taken_apart() {
    // Three square sheets that meet along one line, like the pages of a
    // book: no surface as it is, three surfaces once taken apart.
    let mut book = TriMesh::default();
    let spine = [Vec3::new(0.0, 0.0, 0.0), Vec3::new(0.0, 0.0, 1.0)];
    book.positions.extend(spine);
    for turn in [0.0f64, 2.0, 4.0] {
        let out = Vec3::new(turn.cos(), turn.sin(), 0.0);
        let first = book.positions.len() as u32;
        book.positions.extend([spine[0] + out, spine[1] + out]);
        book.triangles.extend([[0, first, first + 1], [0, first + 1, 1]]);
    }
    assert_eq!(book.pieces().len(), 1);
    let mended = book.stitched().expect("three sheets on a line are taken apart");
    assert_eq!((mended.welded, mended.taken_apart), (0, 1));
    let (apart, triangle_was) = (mended.mesh, mended.triangle_was);
    assert_eq!(apart.pieces().len(), 3);
    assert_eq!(apart.positions.len(), 12);
    assert_eq!(triangle_was.len(), 6);
    // Two sheets that meet along a line stay one surface.
    let mut fold = book.clone();
    fold.triangles.truncate(4);
    fold.positions.truncate(6);
    assert!(fold.stitched().is_none());
}

#[test]
fn two_sheets_that_cross_stay_two_sheets() {
    // Two square sheets through one another along a line: four faces round
    // each edge of that line, which are two sheets, not four half sheets.
    let mut cross = TriMesh::default();
    let spine = [Vec3::new(0.0, 0.0, 0.0), Vec3::new(0.0, 0.0, 1.0)];
    cross.positions.extend(spine);
    let wings = [Vec3::X, Vec3::Y, -Vec3::X, -Vec3::Y];
    for (k, out) in wings.into_iter().enumerate() {
        let first = cross.positions.len() as u32;
        cross.positions.extend([spine[0] + out, spine[1] + out]);
        // Each sheet runs one way through the line: its two halves turn
        // round it in opposite senses.
        cross.triangles.extend(if k < 2 {
            [[0, first, first + 1], [0, first + 1, 1]]
        } else {
            [[0, first + 1, first], [0, 1, first + 1]]
        });
    }
    let mended = cross.stitched().expect("four faces round an edge are sorted out");
    assert_eq!(mended.mesh.pieces().len(), 2);
    assert_eq!((mended.welded, mended.taken_apart), (0, 1));
    // Each sheet is whole: six vertices, and no border along the line.
    assert_eq!(mended.mesh.positions.len(), 12);
    for (sheet, _) in mended.mesh.pieces() {
        assert_eq!((sheet.positions.len(), sheet.triangles.len()), (6, 4));
    }
}

#[test]
fn a_flap_folded_onto_another_is_two_sheets() {
    // Two closed wedges whose knife edges meet along one line, their tops
    // in one plane: four faces round each edge of that line, the two tops
    // going straight on from one another, and the two undersides nearly
    // so. Each wedge is a sheet that folds back round the line onto
    // itself; joining the tops would join the wedges round both ends of
    // the line and leave its four faces on the same two vertices (#161:
    // windmill's main piece, not meshed).
    let mut wedges = TriMesh::default();
    let spine = [Vec3::new(0.0, 0.0, 0.0), Vec3::new(0.0, 1.0, 0.0)];
    wedges.positions.extend(spine);
    for side in [-1.0, 1.0] {
        let first = wedges.positions.len() as u32;
        let section = [Vec3::new(side, 0.0, 0.0), Vec3::new(side, 0.0, -0.3)];
        for y in [0.0, 1.0] {
            wedges.positions.extend(section.map(|p| p + Vec3::new(0.0, y, 0.0)));
        }
        // The cross section at either end, the knife edge first, and the
        // sides between them, outwards whichever side the wedge is on.
        let ([a0, b0, c0], [a1, b1, c1]) = ([0, first, first + 1], [1, first + 2, first + 3]);
        let mut triangles = vec![[a0, c0, b0], [a1, b1, c1]];
        for ((p0, q0), (p1, q1)) in [((a0, b0), (a1, b1)), ((b0, c0), (b1, c1)), ((c0, a0), (c1, a1))] {
            triangles.extend([[p0, q0, q1], [p0, q1, p1]]);
        }
        if side < 0.0 {
            triangles.iter_mut().for_each(|tri| tri.swap(1, 2));
        }
        wedges.triangles.extend(triangles);
    }
    assert_eq!(Topology::build(&wedges).non_manifold_edges, 2);
    let mended = wedges.stitched().expect("four faces round an edge are sorted out");
    assert_eq!((mended.welded, mended.taken_apart), (0, 1));
    assert_eq!(Topology::build(&mended.mesh).non_manifold_edges, 0);
    let pieces = mended.mesh.pieces();
    assert_eq!(pieces.len(), 2);
    for (wedge, _) in &pieces {
        assert_eq!((wedge.positions.len(), wedge.triangles.len()), (6, 8));
        assert!(Topology::build(wedge).is_closed());
    }
    // And the work mesh made of them is a surface the field can be laid on.
    let request = preprocess::Request { triangles: 2000, ..Default::default() };
    let work = preprocess::create(Kind::Isotropic).preprocess(&wedges, &request).unwrap();
    assert_eq!(Topology::build(&work.mesh).non_manifold_edges, 0);
}
