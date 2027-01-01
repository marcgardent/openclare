//! The C interface, called the way a host calls it.

use std::ffi::{CStr, CString, c_char, c_void};
use std::ptr::{null, null_mut};

use openclare::math::{Rng, Vec3};
use openclare::mesh::primitives;
use openclare_capi::*;

/// A ball as flat arrays: positions, and its triangles as vertex indices.
fn ball() -> (Vec<f32>, Vec<u32>) {
    let mesh = primitives::icosphere(4);
    let positions = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles = mesh.triangles.iter().flatten().copied().collect();
    (positions, triangles)
}

fn text(pointer: *const c_char) -> String {
    unsafe { CStr::from_ptr(pointer) }.to_str().unwrap().to_string()
}

/// The faces of a result: how many corners each has, and their vertices.
fn faces_of(result: *const OpenclareResult) -> (Vec<u32>, Vec<u32>) {
    unsafe {
        let mut sizes = vec![0u32; openclare_result_face_count(result)];
        let mut corners = vec![0u32; openclare_result_corner_count(result)];
        openclare_result_copy_faces(result, sizes.as_mut_ptr(), corners.as_mut_ptr());
        (sizes, corners)
    }
}

#[test]
fn a_mesh_goes_in_as_arrays_and_quads_come_out() {
    let (positions, triangles) = ball();
    let settings = CString::new("quads = 600\n").unwrap();
    unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        assert_eq!(text(openclare_result_error(result)), "");

        let vertices = openclare_result_vertex_count(result);
        let (sizes, corners) = faces_of(result);
        assert!((sizes.len() as f64 - 600.0).abs() < 60.0, "{} faces", sizes.len());
        assert!(sizes.iter().all(|&size| size == 4));
        assert_eq!(corners.len(), 4 * sizes.len());
        assert!(corners.iter().all(|&v| (v as usize) < vertices));

        let mut out = vec![0f32; 3 * vertices];
        openclare_result_copy_positions(result, out.as_mut_ptr());
        // A ball of radius 1, give or take what fitting does.
        for point in out.chunks_exact(3) {
            let radius = (point[0] * point[0] + point[1] * point[1] + point[2] * point[2]).sqrt();
            assert!((radius - 1.0).abs() < 0.03, "radius {radius}");
        }

        let report = text(openclare_result_report(result));
        assert!(
            report.contains("quads_asked = 600\n") && report.contains(&format!("quads = {}\n", sizes.len())),
            "{report}"
        );
        openclare_result_free(result);
    }
}

#[test]
fn triangles_may_be_given_by_their_corners_as_blender_keeps_them() {
    let (positions, triangles) = ball();
    // Corners in an order of their own: the triangles then name corners.
    let corner_vertices: Vec<u32> = triangles.iter().rev().copied().collect();
    let last = corner_vertices.len() as u32 - 1;
    let by_corner: Vec<u32> = (0..triangles.len() as u32).map(|k| last - k).collect();
    unsafe {
        let direct = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            null(),
            c"quads = 300".as_ptr(),
            None,
            null_mut(),
        );
        let through = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            by_corner.as_ptr(),
            by_corner.len() / 3,
            corner_vertices.as_ptr(),
            corner_vertices.len(),
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            null(),
            c"quads = 300".as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!((openclare_result_ok(direct), openclare_result_ok(through)), (1, 1));
        assert_eq!(faces_of(direct), faces_of(through));
        openclare_result_free(direct);
        openclare_result_free(through);
    }
}

#[test]
fn what_goes_wrong_is_said_not_thrown() {
    let (positions, triangles) = ball();
    let attempt = |triangles: &[u32], preset: &CStr, settings: &CStr| unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            preset.as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        let outcome = (openclare_result_ok(result), text(openclare_result_error(result)));
        assert_eq!(openclare_result_vertex_count(result), 0);
        openclare_result_free(result);
        outcome
    };
    let (ok, error) = attempt(&triangles, c"no-such-preset", c"");
    assert_eq!(ok, 0);
    assert!(error.contains("no-such-preset"), "{error}");

    let (ok, error) = attempt(&triangles, c"organic", c"sharpness = 3");
    assert_eq!(ok, 0);
    assert!(error.contains("sharpness"), "{error}");

    let mut beyond = triangles.clone();
    beyond[0] = 1_000_000;
    let (ok, error) = attempt(&beyond, c"organic", c"quads = 100");
    assert_eq!(ok, 0);
    assert!(error.contains("1000000"), "{error}");

    let (ok, _) = attempt(&[], c"organic", c"quads = 100");
    assert_eq!(ok, 0);
}

/// Notes each stage in the list `user` points to; stops at "layout" if the
/// list starts with the word "stop".
unsafe extern "C" fn note(stage: *const c_char, user: *mut c_void) -> i32 {
    let stages = unsafe { &mut *user.cast::<Vec<String>>() };
    let name = text(stage);
    let stop = stages.first().is_some_and(|first| first == "stop") && name == "layout";
    stages.push(name);
    stop as i32
}

#[test]
fn a_host_follows_the_stages_and_can_stop_the_run() {
    let (positions, triangles) = ball();
    let run = |stages: &mut Vec<String>| unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            null(),
            c"quads = 300".as_ptr(),
            Some(note),
            (stages as *mut Vec<String>).cast(),
        );
        let outcome = (openclare_result_ok(result), text(openclare_result_error(result)));
        openclare_result_free(result);
        outcome
    };
    let mut stages = Vec::new();
    assert_eq!(run(&mut stages).0, 1);
    assert_eq!(stages.first().map(String::as_str), Some("preprocessing"));
    assert_eq!(stages.last().map(String::as_str), Some("fitting"));
    assert!(stages.len() >= 8, "{stages:?}");
    assert!(stages.iter().all(|stage| !stage.contains(" = ")), "counts told unwatched: {stages:?}");

    let mut stages = vec!["stop".to_string()];
    let (ok, error) = run(&mut stages);
    assert_eq!((ok, error.as_str()), (0, "stopped on request"));
    assert_eq!(stages.last().map(String::as_str), Some("layout"));
}

#[test]
fn a_result_carries_its_texture_coordinates_and_its_hard_edges() {
    let cube = primitives::cube(8);
    let positions: Vec<f32> = cube.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = cube.triangles.iter().flatten().copied().collect();
    unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"hard-surface".as_ptr(),
            c"quads = 600".as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        let (vertices, corners) = (openclare_result_vertex_count(result), openclare_result_corner_count(result));

        let mut grid = vec![-1f32; 2 * corners];
        let mut atlas = vec![-1f32; 2 * corners];
        assert_eq!(openclare_result_copy_uv(result, OPENCLARE_UV_GRID, grid.as_mut_ptr()), 1);
        assert_eq!(openclare_result_copy_uv(result, OPENCLARE_UV_ATLAS, atlas.as_mut_ptr()), 1);
        assert_eq!(openclare_result_copy_uv(result, 7, atlas.as_mut_ptr()), 0);
        assert!(grid.iter().all(|&c| c >= 0.0 && c == c.round()));
        assert!(atlas.iter().all(|&c| (0.0..=1.0).contains(&c)));

        let mut seams = vec![u32::MAX; 2 * openclare_result_seam_count(result)];
        openclare_result_copy_seams(result, seams.as_mut_ptr());
        assert!(!seams.is_empty() && seams.iter().all(|&v| (v as usize) < vertices));

        // The twelve edges of the cube.
        let mut hard = vec![u32::MAX; 2 * openclare_result_hard_edge_count(result)];
        openclare_result_copy_hard_edges(result, hard.as_mut_ptr());
        assert!(hard.len() >= 2 * 12 && hard.iter().all(|&v| (v as usize) < vertices), "{} numbers", hard.len());
        // Creases: the same twelve edges, at full weight.
        let count = openclare_result_crease_count(result);
        let (mut creased, mut weights) = (vec![u32::MAX; 2 * count], vec![-1f32; count]);
        openclare_result_copy_creases(result, creased.as_mut_ptr(), weights.as_mut_ptr());
        assert_eq!(2 * count, hard.len());
        assert!(creased.iter().all(|&v| (v as usize) < vertices) && weights.iter().all(|&w| w == 1.0));
        openclare_result_free(result);

        assert_eq!(openclare_result_crease_count(null()), 0);
        assert_eq!(openclare_result_seam_count(null()), 0);
        assert_eq!(openclare_result_hard_edge_count(null()), 0);
        assert_eq!(openclare_result_copy_uv(null(), OPENCLARE_UV_GRID, grid.as_mut_ptr()), 0);
    }
}

#[test]
fn guide_curves_go_in_as_flat_arrays() {
    let (positions, triangles) = ball();
    // A circle of latitude and a short open line, one after the other.
    let radius = (1.0f32 - 0.09).sqrt();
    let mut points: Vec<f32> = (0..32)
        .flat_map(|k| {
            let turn = std::f32::consts::TAU * k as f32 / 32.0;
            [radius * turn.cos(), radius * turn.sin(), 0.3]
        })
        .collect();
    points.extend([0.0, 0.3, -0.954, 0.0, -0.3, -0.954]);
    let (sizes, closed) = ([32u32, 2], [1u8, 0]);
    unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            points.as_ptr(),
            sizes.as_ptr(),
            closed.as_ptr(),
            2,
            null(),
            null(),
            0,
            null(),
            c"quads = 600".as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        let report = text(openclare_result_report(result));
        let edges: usize = report
            .lines()
            .find_map(|line| line.strip_prefix("guide_edges = "))
            .and_then(|count| count.parse().ok())
            .unwrap();
        assert!(edges >= 14, "{report}");
        // The loop is there: vertices on the circle of latitude.
        let mut out = vec![0f32; 3 * openclare_result_vertex_count(result)];
        openclare_result_copy_positions(result, out.as_mut_ptr());
        let on_the_circle = out.chunks_exact(3).filter(|p| (p[2] - 0.3).abs() < 5e-3).count();
        assert!(on_the_circle >= 12, "{on_the_circle} vertices on the circle");
        assert_eq!(openclare_result_hard_edge_count(result), 0);
        openclare_result_free(result);

        // The same with the circle drawn as sharp: its edges are hard edges.
        let flags = [OPENCLARE_CURVE_CLOSED | OPENCLARE_CURVE_SHARP, 0];
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            points.as_ptr(),
            sizes.as_ptr(),
            flags.as_ptr(),
            2,
            null(),
            null(),
            0,
            null(),
            c"quads = 600".as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        let report = text(openclare_result_report(result));
        let count = |key: &str| -> usize {
            report.lines().find_map(|line| line.strip_prefix(key)).and_then(|count| count.parse().ok()).unwrap()
        };
        assert!(count("sharp_curve_edges = ") >= 12, "{report}");
        assert!(count("guide_edges = ") + count("sharp_curve_edges = ") == edges, "{report}");
        assert_eq!(openclare_result_hard_edge_count(result), count("sharp_curve_edges = "));
        // Each edge along a curve says which: the circle (0) at the height
        // of 0.3, the short line (1) across the bottom.
        let along = openclare_result_curve_edge_count(result);
        assert_eq!(along, edges);
        let (mut vertices, mut curves) = (vec![u32::MAX; 2 * along], vec![u32::MAX; along]);
        openclare_result_copy_curve_edges(result, vertices.as_mut_ptr(), curves.as_mut_ptr());
        let mut out = vec![0.0f32; 3 * openclare_result_vertex_count(result)];
        openclare_result_copy_positions(result, out.as_mut_ptr());
        for (edge, &curve) in vertices.chunks_exact(2).zip(&curves) {
            for &v in edge {
                let z = out[3 * v as usize + 2];
                match curve {
                    0 => assert!((z - 0.3).abs() < 5e-3, "{z}"),
                    1 => assert!(z < -0.9, "{z}"),
                    _ => panic!("curve {curve}"),
                }
            }
        }
        assert!(curves.contains(&0) && curves.contains(&1), "{curves:?}");
        assert_eq!(openclare_result_curve_edge_count(null()), 0);
        openclare_result_free(result);
    }
}

#[test]
fn a_null_result_is_harmless() {
    unsafe {
        assert_eq!(openclare_result_ok(null()), 0);
        assert_eq!(openclare_result_vertex_count(null()), 0);
        assert_eq!(openclare_result_face_count(null()), 0);
        assert_eq!(text(openclare_result_error(null())), "no result");
        openclare_result_copy_positions(null(), null_mut());
        openclare_result_free(null_mut());
    }
    assert_eq!(text(openclare_version()), env!("CARGO_PKG_VERSION"));
}

#[test]
fn a_shape_is_analysed_once_and_asked_as_often_as_wanted() {
    let (positions, triangles) = ball();
    let vertices = positions.len() / 3;
    let settings = CString::new("adaptivity = 0\n").unwrap();
    unsafe {
        let analysis = openclare_analyse(
            positions.as_ptr(),
            vertices,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            settings.as_ptr(),
            null(),
        );
        assert_eq!(openclare_analysis_ok(analysis), 1, "{}", text(openclare_analysis_error(analysis)));
        assert_eq!(text(openclare_analysis_error(analysis)), "");

        // A ball of radius 1 with quads of one size: its area over theirs.
        let (mut quads, mut below) = (0.0, 0.0);
        assert_eq!(openclare_analysis_count(analysis, 0.2, 0.2, &mut quads, &mut below), 1);
        let area = 4.0 * std::f64::consts::PI;
        assert!((quads / (area / 0.04) - 1.0).abs() < 0.03, "{quads} quads");
        assert!((0.0..=1.0).contains(&below));
        let (mut largest, mut smallest) = (0.0, 0.0);
        assert_eq!(openclare_analysis_proposal_for(analysis, 1000.0, &mut largest, &mut smallest), 1);
        assert!(largest > 0.0 && smallest > 0.0 && smallest <= largest, "{smallest} to {largest}");
        assert_eq!(openclare_analysis_count(analysis, largest, smallest, &mut quads, &mut below), 1);
        assert!((quads / 1000.0 - 1.0).abs() < 0.05, "{quads} quads for 1000");
        let mut least = 0.0;
        assert_eq!(openclare_analysis_smallest(analysis, largest, &mut least), 1);
        assert!((least - smallest).abs() <= 1e-12 * largest, "{least} for {smallest}");
        assert_eq!(openclare_analysis_smallest(analysis, 0.0, &mut least), 0);
        assert_eq!(openclare_analysis_proposal_for(analysis, f64::NAN, &mut largest, &mut smallest), 0);
        // A ball has no thin part, and so all of them are served.
        let (mut share, mut served) = (9.0, 9.0);
        assert_eq!(openclare_analysis_thin(analysis, largest, smallest, &mut share, &mut served), 1);
        assert!(share == 0.0 && served == 1.0, "{share} thin, {served} served");
        assert_eq!(openclare_analysis_thin(analysis, largest, 2.0 * largest, &mut share, &mut served), 0);

        // At each vertex: the size, and whether it is coarser than asked.
        let (mut sizes, mut coarser) = (vec![0f32; vertices], vec![9u8; vertices]);
        assert_eq!(openclare_analysis_vertices(analysis, 0.2, 0.2, sizes.as_mut_ptr(), coarser.as_mut_ptr()), 1);
        assert!(sizes.iter().all(|&size| (size - 0.2).abs() < 1e-5), "{:?}", &sizes[..4]);
        assert!(coarser.iter().all(|&flag| flag <= 1));
        // For a number of quads: those of one size, their area over the
        // number, with no curvature asked to count.
        let mut for_count = vec![0f32; vertices];
        assert_eq!(openclare_analysis_vertices_for(analysis, 1000.0, for_count.as_mut_ptr()), 1);
        let edge = (area / 1000.0).sqrt() as f32;
        assert!(for_count.iter().all(|&size| (size / edge - 1.0).abs() < 0.03), "{:?} for {edge}", &for_count[..4]);
        assert_eq!(openclare_analysis_vertices_for(analysis, 0.0, for_count.as_mut_ptr()), 0);

        // Bounds that are not bounds are refused, and said by the return.
        assert_eq!(openclare_analysis_count(analysis, 0.1, 0.2, &mut quads, &mut below), 0);
        assert_eq!(openclare_analysis_vertices(analysis, 0.2, 0.0, sizes.as_mut_ptr(), coarser.as_mut_ptr()), 0);
        openclare_analysis_free(analysis);

        // A shape that cannot be analysed is said so.
        let none = openclare_analyse(positions.as_ptr(), vertices, triangles.as_ptr(), 0, null(), null(), null());
        assert_eq!(openclare_analysis_ok(none), 0);
        assert!(!text(openclare_analysis_error(none)).is_empty());
        assert_eq!(openclare_analysis_count(none, 0.2, 0.2, &mut quads, &mut below), 0);
        openclare_analysis_free(none);
        openclare_analysis_free(null_mut());
    }
}

#[test]
fn the_hard_edges_a_remesh_would_follow_are_found_without_remeshing() {
    // A cube of six quads, given as Blender gives it: each triangle by its
    // corners, and the vertex of each corner.
    let cube = primitives::cube_quads(1);
    let positions: Vec<f32> = cube.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let corners: Vec<u32> = cube.faces.iter().flatten().copied().collect();
    let triangles: Vec<u32> =
        (0..cube.faces.len() as u32).flat_map(|f| [4 * f, 4 * f + 1, 4 * f + 2, 4 * f, 4 * f + 2, 4 * f + 3]).collect();
    let settings = CString::new("quads = 3000\n").unwrap();
    unsafe {
        let found = openclare_hard_edges(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            corners.as_ptr(),
            corners.len(),
            null(),
            c"organic".as_ptr(),
            settings.as_ptr(),
        );
        assert_eq!(openclare_hard_edges_ok(found), 1, "{}", text(openclare_hard_edges_error(found)));
        assert_eq!(text(openclare_hard_edges_error(found)), "");
        assert_eq!((openclare_hard_edges_kept_count(found), openclare_hard_edges_left_out_count(found)), (12, 0));
        let mut kept = vec![0u32; 24];
        openclare_hard_edges_copy_kept(found, kept.as_mut_ptr());
        let mut edges: Vec<(u32, u32)> =
            kept.chunks_exact(2).map(|edge| (edge[0].min(edge[1]), edge[0].max(edge[1]))).collect();
        edges.sort_unstable();
        edges.dedup();
        assert_eq!(edges.len(), 12);
        assert!(edges.iter().all(|&(a, b)| b < 8 && a != b));
        openclare_hard_edges_copy_left_out(found, null_mut());
        openclare_hard_edges_free(found);

        // Hard edges turned off: nothing either way.
        let off = CString::new("quads = 3000\nedge_angle = none\n").unwrap();
        let found = openclare_hard_edges(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            corners.as_ptr(),
            corners.len(),
            null(),
            c"organic".as_ptr(),
            off.as_ptr(),
        );
        assert_eq!(openclare_hard_edges_ok(found), 1);
        assert_eq!((openclare_hard_edges_kept_count(found), openclare_hard_edges_left_out_count(found)), (0, 0));
        openclare_hard_edges_free(found);

        // What goes wrong is said.
        let found = openclare_hard_edges(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            corners.as_ptr(),
            corners.len(),
            null(),
            c"no such preset".as_ptr(),
            null(),
        );
        assert_eq!(openclare_hard_edges_ok(found), 0);
        assert!(text(openclare_hard_edges_error(found)).contains("no such preset"));
        assert_eq!(openclare_hard_edges_kept_count(found), 0);
        openclare_hard_edges_free(found);
        assert_eq!(openclare_hard_edges_ok(null()), 0);
        assert_eq!(openclare_hard_edges_kept_count(null()), 0);
        openclare_hard_edges_free(null_mut());
    }
}

/// The edges a handle gives, kept then left out, two vertices each.
unsafe fn edges_of(found: *mut OpenclareHardEdges) -> (Vec<u32>, Vec<u32>) {
    unsafe {
        assert_eq!(openclare_hard_edges_ok(found), 1, "{}", text(openclare_hard_edges_error(found)));
        let mut kept = vec![0u32; 2 * openclare_hard_edges_kept_count(found)];
        let mut left_out = vec![0u32; 2 * openclare_hard_edges_left_out_count(found)];
        openclare_hard_edges_copy_kept(found, kept.as_mut_ptr());
        openclare_hard_edges_copy_left_out(found, left_out.as_mut_ptr());
        openclare_hard_edges_free(found);
        (kept, left_out)
    }
}

#[test]
fn a_finder_gives_the_hard_edges_found_afresh_whatever_the_settings_and_their_order() {
    // Two pieces: a cube, and a small ball apart whose vertices are moved in
    // and out at random, a grain of edges sharper than the angle.
    let mut mesh = primitives::cube(2);
    let apart = primitives::icosphere(3);
    let mut random = Rng::new(5);
    let offset = mesh.positions.len() as u32;
    mesh.positions.extend(
        apart.positions.iter().map(|p| *p * 0.5 * (1.0 + 0.05 * (random.next_f64() - 0.5)) + Vec3::new(3.0, 0.0, 0.0)),
    );
    mesh.triangles.extend(apart.triangles.iter().map(|t| t.map(|v| v + offset)));
    let positions: Vec<f32> = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = mesh.triangles.iter().flatten().copied().collect();
    let density: Vec<f32> = (0..mesh.positions.len()).map(|v| (v % 3) as f32 / 2.0).collect();
    let all = [
        ("quads = 3000\n", false),
        ("quads = 30\n", false),
        ("quads = 3000\nedge_angle = 60\n", false),
        ("quads = 3000\n", true),
        ("quads = 3000\nedge_angle = none\n", false),
        ("quads = 3000\n", false),
        ("quads = 3000\n", true),
    ];
    unsafe {
        let finder = openclare_hard_edge_finder(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
        );
        assert_eq!(openclare_hard_edge_finder_ok(finder), 1);
        assert_eq!(text(openclare_hard_edge_finder_error(finder)), "");
        let mut grain = 0;
        for (settings, painted) in all {
            let lines = CString::new(settings).unwrap();
            let painted = if painted { density.as_ptr() } else { null() };
            let afresh = edges_of(openclare_hard_edges(
                positions.as_ptr(),
                positions.len() / 3,
                triangles.as_ptr(),
                triangles.len() / 3,
                null(),
                0,
                painted,
                c"organic".as_ptr(),
                lines.as_ptr(),
            ));
            let found = edges_of(openclare_hard_edge_finder_find(finder, painted, c"organic".as_ptr(), lines.as_ptr()));
            assert_eq!(found, afresh, "{settings}");
            grain += found.1.len();
        }
        assert!(grain > 0, "no edge left out: the grain is not looked at");
        // What goes wrong is said, and the finder is still good after.
        let found = openclare_hard_edge_finder_find(finder, null(), c"no such preset".as_ptr(), null());
        assert_eq!(openclare_hard_edges_ok(found), 0);
        assert!(text(openclare_hard_edges_error(found)).contains("no such preset"));
        openclare_hard_edges_free(found);
        assert!(!edges_of(openclare_hard_edge_finder_find(finder, null(), c"organic".as_ptr(), null())).0.is_empty());
        openclare_hard_edge_finder_free(finder);

        // A mesh that cannot be read is said so, and finds nothing.
        let broken = [7u32, 0, 1];
        let finder = openclare_hard_edge_finder(positions.as_ptr(), 3, broken.as_ptr(), 1, null(), 0);
        assert_eq!(openclare_hard_edge_finder_ok(finder), 0);
        assert!(text(openclare_hard_edge_finder_error(finder)).contains("vertex 7"));
        let found = openclare_hard_edge_finder_find(finder, null(), null(), null());
        assert_eq!(openclare_hard_edges_ok(found), 0);
        openclare_hard_edges_free(found);
        openclare_hard_edge_finder_free(finder);
        assert_eq!(openclare_hard_edge_finder_ok(null()), 0);
        let found = openclare_hard_edge_finder_find(null_mut(), null(), null(), null());
        assert_eq!(openclare_hard_edges_ok(found), 0);
        openclare_hard_edges_free(found);
        openclare_hard_edge_finder_free(null_mut());
    }
}

#[test]
fn edges_given_are_followed_and_kept_hard_whatever_their_angle() {
    // A smooth torus: no edge sharper than any angle. Its outer equator is a
    // closed loop of its edges, given as the edges a modeller marked sharp.
    let (nu, nv) = (48u32, 24u32);
    let mesh = primitives::torus(1.0, 0.4, nu, nv);
    let positions: Vec<f32> = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = mesh.triangles.iter().flatten().copied().collect();
    let equator: Vec<u32> = (0..nu).flat_map(|i| [i * nv, ((i + 1) % nu) * nv]).collect();
    let settings = CString::new("quads = 800\nedge_angle = none\n").unwrap();
    let hard_edges = |edges: &[u32]| unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            if edges.is_empty() { null() } else { edges.as_ptr() },
            edges.len() / 2,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        let mut hard = vec![u32::MAX; 2 * openclare_result_hard_edge_count(result)];
        openclare_result_copy_hard_edges(result, hard.as_mut_ptr());
        let mut points = vec![0f32; 3 * openclare_result_vertex_count(result)];
        openclare_result_copy_positions(result, points.as_mut_ptr());
        openclare_result_free(result);
        hard.iter()
            .map(|&v| Vec3::new(points[3 * v as usize] as f64, 0.0, points[3 * v as usize + 2] as f64))
            .collect::<Vec<_>>()
    };
    assert!(hard_edges(&[]).is_empty(), "a smooth torus has no hard edge");
    let along = hard_edges(&equator);
    // Round the whole loop, and on it: z = 0 at the outer radius 1.4.
    assert!(along.len() >= 2 * 20, "{} ends of hard edges", along.len());
    assert!(along.iter().all(|p| p.z.abs() < 1e-3), "a hard edge off the equator");

    // An edge that is none is refused, not followed.
    let wrong = [0u32, positions.len() as u32];
    unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            wrong.as_ptr(),
            1,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 0);
        assert!(text(openclare_result_error(result)).contains("is not an edge"));
        openclare_result_free(result);
    }
}

#[test]
fn poles_placed_come_back_where_they_were_placed() {
    let (positions, triangles) = ball();
    let settings = CString::new("quads = 1500\n").unwrap();
    // The corners of a cube turned a little: not where the poles go unasked.
    let poles: Vec<f32> = (0..8)
        .flat_map(|k| {
            let p = Vec3::new([-1.0, 1.0][k & 1], [-1.0, 1.0][(k >> 1) & 1], [-1.0, 1.0][k >> 2]).normalize();
            [(p.x * 0.8 - p.y * 0.6) as f32, (p.x * 0.6 + p.y * 0.8) as f32, p.z as f32]
        })
        .collect();
    let valences = [3u8; 8];
    unsafe {
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            poles.as_ptr(),
            valences.as_ptr(),
            8,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        assert!(text(openclare_result_report(result)).contains("poles_imposed = 8\n"));
        let count = openclare_result_pole_count(result);
        assert_eq!(count, 8);
        let (mut found, mut weights, mut points) = (vec![0u32; count], vec![0f32; 3 * count], vec![0f32; 3 * count]);
        let (mut valence, mut imposed) = (vec![0u8; count], vec![0i32; count]);
        openclare_result_copy_poles(
            result,
            found.as_mut_ptr(),
            weights.as_mut_ptr(),
            points.as_mut_ptr(),
            valence.as_mut_ptr(),
            imposed.as_mut_ptr(),
        );
        // On the ball: its triangles are flat, a little inside the sphere.
        assert!(
            points
                .chunks_exact(3)
                .all(|p| (Vec3::new(p[0] as f64, p[1] as f64, p[2] as f64).length() - 1.0).abs() < 0.01)
        );
        assert!(found.iter().all(|&t| (t as usize) < triangles.len() / 3));
        assert!(weights.chunks_exact(3).all(|w| (w.iter().sum::<f32>() - 1.0).abs() < 1e-4));
        assert_eq!(valence, vec![3; 8]);
        imposed.sort();
        assert_eq!(imposed, (0..8).collect::<Vec<i32>>());
        openclare_result_free(result);

        // A valence the engine cannot make is refused.
        let wrong = [4u8; 8];
        let result = openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            poles.as_ptr(),
            wrong.as_ptr(),
            8,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            null_mut(),
        );
        assert_eq!(openclare_result_ok(result), 0);
        assert!(text(openclare_result_error(result)).contains("valence 4"));
        openclare_result_free(result);
    }
}

/// A unit cube of six quads, as Blender keeps its polygons: the number of
/// corners of each face and the vertex of each corner; vertex `v` at
/// (v & 1, v >> 1 & 1, v >> 2).
fn cube() -> (Vec<f32>, Vec<u32>, Vec<u32>) {
    let positions = (0..8u32).flat_map(|v| [(v & 1) as f32, ((v >> 1) & 1) as f32, (v >> 2) as f32]).collect();
    let corners = vec![0, 2, 3, 1, 4, 5, 7, 6, 0, 1, 5, 4, 2, 6, 7, 3, 0, 4, 6, 2, 1, 3, 7, 5];
    (positions, vec![4; 6], corners)
}

/// A torus of `nu` by `nv` quads whose rows close `shift` columns on, as
/// flat arrays: with a shift, the loops round its tube are helices.
fn twisted_torus(nu: u32, nv: u32, shift: u32) -> (Vec<f32>, Vec<u32>, Vec<u32>) {
    let torus = primitives::torus_quads(1.0, 0.4, nu, nv);
    let positions = torus.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let index = |i: u32, j: u32| (i % nu) * nv + (j % nv);
    let mut corners = Vec::new();
    for i in 0..nu {
        for j in 0..nv {
            let (up_i, up_j) = if j + 1 == nv { (i + shift, 0) } else { (i, j + 1) };
            corners.extend([index(i, j), index(i + 1, j), index(up_i + 1, up_j), index(up_i, up_j)]);
        }
    }
    (positions, vec![4; (nu * nv) as usize], corners)
}

#[test]
fn the_edges_on_helices_come_through_flat_arrays() {
    let helices = |(positions, sizes, corners): &(Vec<f32>, Vec<u32>, Vec<u32>), capacity: usize| {
        let mut edges = vec![u32::MAX; 2 * capacity];
        let found = unsafe {
            openclare_helix_edges(
                positions.as_ptr(),
                positions.len() / 3,
                sizes.as_ptr(),
                sizes.len(),
                corners.as_ptr(),
                corners.len(),
                if capacity == 0 { null_mut() } else { edges.as_mut_ptr() },
                capacity,
            )
        };
        (found, edges)
    };
    // Rings only: none.
    assert_eq!(helices(&twisted_torus(24, 12, 0), 8).0, 0);
    // A helix round the tube: its 24 * 12 edges, half of those of the mesh.
    let twisted = twisted_torus(24, 12, 1);
    let (found, edges) = helices(&twisted, 24 * 12);
    assert_eq!(found, 24 * 12);
    assert!(edges.iter().all(|&v| v < 24 * 12), "every edge written, between vertices of the mesh");
    // Room for fewer: as many written, all counted.
    let (found, edges) = helices(&twisted, 5);
    assert_eq!(found, 24 * 12);
    assert!(edges.iter().all(|&v| v < 24 * 12));
    assert_eq!(helices(&twisted, 0).0, 24 * 12);
    // Wrong arrays: -1.
    let (positions, sizes, mut corners) = twisted;
    corners.pop();
    assert_eq!(helices(&(positions, sizes, corners), 4).0, -1);
}

/// The faults of a check, as the arrays a host gets: kind, element, index,
/// sides, count and value of each, and the parts of each.
#[allow(clippy::type_complexity)]
fn faults_of(reflection: *const OpenclareReflection) -> Vec<(u8, u8, u32, u32, u32, f64, Vec<(u8, u32)>)> {
    unsafe {
        let n = openclare_reflection_fault_count(reflection);
        let (mut kinds, mut elements, mut indices) = (vec![0u8; n], vec![0u8; n], vec![0u32; n]);
        let (mut sides, mut counts, mut values) = (vec![0u32; n], vec![0u32; n], vec![0f64; n]);
        openclare_reflection_copy_faults(
            reflection,
            kinds.as_mut_ptr(),
            elements.as_mut_ptr(),
            indices.as_mut_ptr(),
            sides.as_mut_ptr(),
            counts.as_mut_ptr(),
            values.as_mut_ptr(),
        );
        let parts = openclare_reflection_part_count(reflection);
        let (mut offsets, mut part_kinds, mut part_indices) = (vec![0u32; n + 1], vec![0u8; parts], vec![0u32; parts]);
        openclare_reflection_copy_parts(
            reflection,
            offsets.as_mut_ptr(),
            part_kinds.as_mut_ptr(),
            part_indices.as_mut_ptr(),
        );
        assert_eq!(offsets[n] as usize, parts);
        (0..n)
            .map(|i| {
                let own =
                    (offsets[i] as usize..offsets[i + 1] as usize).map(|p| (part_kinds[p], part_indices[p])).collect();
                (kinds[i], elements[i], indices[i], sides[i], counts[i], values[i], own)
            })
            .collect()
    }
}

#[test]
fn a_cage_is_checked_for_its_reflections_through_flat_arrays() {
    let (positions, sizes, corners) = cube();
    let corner = (1.0f64 / 3f64.sqrt()).acos().to_degrees();
    unsafe {
        // No crease: each corner is a pole of three faces at right angles,
        // acos(1 / √3) from their mean.
        let bare = openclare_reflection_check(
            positions.as_ptr(),
            8,
            sizes.as_ptr(),
            6,
            corners.as_ptr(),
            24,
            null(),
            null(),
            0,
            -1.0,
            -1.0,
            -1.0,
        );
        assert_eq!(openclare_reflection_ok(bare), 1, "{}", text(openclare_reflection_error(bare)));
        assert_eq!(openclare_reflection_pole_count(bare), 8);
        let faults = faults_of(bare);
        assert_eq!(faults.len(), 8);
        let mut seen: Vec<u32> = faults.iter().map(|f| f.2).collect();
        seen.sort();
        assert_eq!(seen, (0..8).collect::<Vec<_>>());
        for (kind, element, _, sides, count, value, parts) in &faults {
            assert_eq!((*kind, *element, *sides, *count), (OPENCLARE_FAULT_CURVED_POLE, 1, 3, 3));
            assert!((value - corner).abs() < 1e-5, "{value}");
            assert!(parts.is_empty());
        }
        // Drawn at the vertex, facing out along the diagonal, as wide as an
        // edge is long.
        let (mut centres, mut normals, mut radius) = (vec![0f32; 24], vec![0f32; 24], vec![0f32; 8]);
        openclare_reflection_copy_frames(
            bare,
            centres.as_mut_ptr(),
            normals.as_mut_ptr(),
            null_mut(),
            radius.as_mut_ptr(),
        );
        let v = faults[0].2;
        assert_eq!(&centres[0..3], &[(v & 1) as f32, ((v >> 1) & 1) as f32, (v >> 2) as f32]);
        assert!(normals[0..3].iter().all(|n| (n.abs() - 1.0 / 3f32.sqrt()).abs() < 1e-6), "{:?}", &normals[0..3]);
        assert!((radius[0] - 1.0).abs() < 1e-6);
        openclare_reflection_free(bare);

        // Creased all round: every corner is on three creases, not looked at.
        let edges: Vec<u32> = vec![0, 1, 2, 3, 4, 5, 6, 7, 0, 2, 1, 3, 4, 6, 5, 7, 0, 4, 1, 5, 2, 6, 3, 7];
        let weights = vec![1.0f32; 12];
        let creased = openclare_reflection_check(
            positions.as_ptr(),
            8,
            sizes.as_ptr(),
            6,
            corners.as_ptr(),
            24,
            edges.as_ptr(),
            weights.as_ptr(),
            12,
            0.002,
            1.0,
            0.15,
        );
        assert_eq!(openclare_reflection_ok(creased), 1);
        assert_eq!((openclare_reflection_fault_count(creased), openclare_reflection_pole_count(creased)), (0, 0));
        openclare_reflection_free(creased);
    }
}

#[test]
fn a_triangle_on_a_cube_corner_pinches_and_says_which_edges() {
    // The unit cube with its corner (1, 1, 1) cut off by a triangle through
    // the middles of its three edges: the triangle faces (1, 1, 1) / √3, the
    // pentagons round it an axis each, acos(1 / √3) from it.
    let mut positions: Vec<f32> =
        (0..7u32).flat_map(|v| [(v & 1) as f32, ((v >> 1) & 1) as f32, (v >> 2) as f32]).collect();
    positions.extend([0.5, 1.0, 1.0, 1.0, 0.5, 1.0, 1.0, 1.0, 0.5]);
    let faces: Vec<Vec<u32>> = vec![
        vec![0, 2, 3, 1],
        vec![0, 1, 5, 4],
        vec![0, 4, 6, 2],
        vec![4, 5, 8, 7, 6],
        vec![2, 6, 7, 9, 3],
        vec![1, 3, 9, 8, 5],
        vec![7, 8, 9],
    ];
    let sizes: Vec<u32> = faces.iter().map(|f| f.len() as u32).collect();
    let corners: Vec<u32> = faces.concat();
    unsafe {
        let reflection = openclare_reflection_check(
            positions.as_ptr(),
            10,
            sizes.as_ptr(),
            sizes.len(),
            corners.as_ptr(),
            corners.len(),
            null(),
            null(),
            0,
            -1.0,
            -1.0,
            -1.0,
        );
        assert_eq!(openclare_reflection_ok(reflection), 1);
        let faults = faults_of(reflection);
        let triangle = faults.iter().find(|f| f.0 == OPENCLARE_FAULT_PINCH && f.2 == 6).expect("the triangle pinches");
        let corner = (1.0f64 / 3f64.sqrt()).acos().to_degrees();
        assert_eq!((triangle.1, triangle.3, triangle.4), (0, 3, 3));
        assert!((triangle.5 - corner).abs() < 1e-5, "{}", triangle.5);
        // All three edges, then all three corners.
        assert_eq!(triangle.6, [(1, 0), (1, 1), (1, 2), (0, 0), (0, 1), (0, 2)]);
        // The pentagons meet everything round them at right angles: first
        // in the ranking.
        assert!(faults[..3].iter().all(|f| f.0 == OPENCLARE_FAULT_PINCH && f.3 == 5 && (f.5 - 90.0).abs() < 1e-5));
        openclare_reflection_free(reflection);

        // What is wrong is said, not thrown.
        let wrong = openclare_reflection_check(
            positions.as_ptr(),
            10,
            sizes.as_ptr(),
            sizes.len(),
            corners.as_ptr(),
            corners.len() - 1,
            null(),
            null(),
            0,
            -1.0,
            -1.0,
            -1.0,
        );
        assert_eq!(openclare_reflection_ok(wrong), 0);
        assert!(
            text(openclare_reflection_error(wrong)).contains("corners"),
            "{}",
            text(openclare_reflection_error(wrong))
        );
        assert_eq!(openclare_reflection_fault_count(wrong), 0);
        openclare_reflection_free(wrong);
        assert_eq!(openclare_reflection_ok(null()), 0);
        openclare_reflection_free(null_mut());
    }
}

/// A flat grid of 4 by 4 quads, vertex (i, j) at index 5 j + i, with one
/// more vertex on the edge from (1, 0) to (1, 1), raised by `h`: the two
/// quads either side are pentagons, flat but for it. As Blender keeps it.
fn raised_grid(h: f32) -> (Vec<f32>, Vec<u32>, Vec<u32>) {
    let mut positions: Vec<f32> = (0..25).flat_map(|v| [(v % 5) as f32, (v / 5) as f32, 0.0]).collect();
    positions.extend([1.0, 0.5, h]);
    let (mut sizes, mut corners) = (Vec::new(), Vec::new());
    for j in 0..4 {
        for i in 0..4 {
            let v = 5 * j + i;
            let mut face = vec![v, v + 1, v + 6, v + 5];
            // The edge from (1, 0) to (1, 1) is walked by the first two
            // quads, from 1 to 6 and from 6 to 1.
            if (i, j) == (0, 0) {
                face.insert(2, 25);
            }
            if (i, j) == (1, 0) {
                face.insert(4, 25);
            }
            sizes.push(face.len() as u32);
            corners.extend(face);
        }
    }
    (positions, sizes, corners)
}

/// The repair of a cage given as flat arrays, with `within` faces only if
/// not empty, a bound and default settings otherwise.
fn repair_of(positions: &[f32], sizes: &[u32], corners: &[u32], within: &[u32], bound: f64) -> *mut OpenclareRepair {
    unsafe {
        openclare_reflection_repair(
            positions.as_ptr(),
            positions.len() / 3,
            sizes.as_ptr(),
            sizes.len(),
            corners.as_ptr(),
            corners.len(),
            null(),
            null(),
            0,
            if within.is_empty() { null() } else { within.as_ptr() },
            within.len(),
            -1.0,
            -1.0,
            -1.0,
            bound,
            -1.0,
        )
    }
}

/// The reasons of the faults left, with their kinds.
fn left_of(repair: *const OpenclareRepair) -> Vec<(u8, u8)> {
    unsafe {
        let n = openclare_repair_left_count(repair);
        let (mut kinds, mut reasons) = (vec![0u8; n], vec![0u8; n]);
        openclare_repair_copy_left(
            repair,
            kinds.as_mut_ptr(),
            null_mut(),
            null_mut(),
            null_mut(),
            null_mut(),
            reasons.as_mut_ptr(),
        );
        kinds.into_iter().zip(reasons).collect()
    }
}

#[test]
fn a_cage_is_repaired_in_place_through_flat_arrays() {
    let h = 0.04f32;
    let (positions, sizes, corners) = raised_grid(h);
    unsafe {
        let repair = repair_of(&positions, &sizes, &corners, &[], -1.0);
        assert_eq!(openclare_repair_ok(repair), 1, "{}", text(openclare_repair_error(repair)));
        // The raised vertex alone is brought back into the plane of the
        // others, straight down by h; every other vertex is as given.
        assert_eq!((openclare_repair_vertex_count(repair), openclare_repair_moved_count(repair)), (26, 1));
        let mut share = 0.0;
        assert_eq!(openclare_repair_largest_displacement(repair, &mut share), h as f64);
        let edge = (0.25 + (h as f64).powi(2)).sqrt();
        assert!((share - h as f64 / edge).abs() < 1e-9, "{share}");
        let mut out = vec![0f32; 3 * 26];
        openclare_repair_copy_positions(repair, out.as_mut_ptr());
        assert_eq!(&out[..75], &positions[..75]);
        assert_eq!(&out[75..], &[1.0, 0.5, 0.0]);
        // Before, the two pentagons off their plane; after, nothing.
        let (mut counts, mut worst) = ([0u32; 6], [0f64; 6]);
        openclare_repair_copy_score(
            repair,
            OPENCLARE_REPAIR_BEFORE,
            counts.as_mut_ptr(),
            worst.as_mut_ptr(),
            null_mut(),
        );
        assert_eq!(counts[OPENCLARE_FAULT_NOT_FLAT as usize], 2);
        assert!(worst[OPENCLARE_FAULT_NOT_FLAT as usize] > 0.0);
        openclare_repair_copy_score(
            repair,
            OPENCLARE_REPAIR_AFTER,
            counts.as_mut_ptr(),
            worst.as_mut_ptr(),
            null_mut(),
        );
        assert_eq!(counts, [0; 6]);
        assert!(worst.iter().all(|w| w.is_nan()));
        assert_eq!((openclare_repair_left_count(repair), openclare_repair_crease_count(repair)), (0, 0));
        let mut passes = 0;
        assert_eq!(openclare_repair_repair_count(repair, &mut passes), 1);
        assert_eq!(passes, 2);
        openclare_repair_free(repair);

        // A bound of 0.04 of the shortest edge refuses it: the vertex needs
        // h / √(1/4 + h²) = 0.080 alone, and the plane of each pentagon
        // 0.048 (see the core's tests).
        let refused = repair_of(&positions, &sizes, &corners, &[], 0.04);
        assert_eq!(openclare_repair_moved_count(refused), 0);
        let not_flat: Vec<u8> =
            left_of(refused).into_iter().filter(|&(k, _)| k == OPENCLARE_FAULT_NOT_FLAT).map(|(_, r)| r).collect();
        assert_eq!(not_flat, [OPENCLARE_REASON_TOO_FAR; 2]);
        openclare_repair_free(refused);

        // Only the quads asked for: the pentagons are left, outside.
        let quads: Vec<u32> = (2..16).collect();
        let outside = repair_of(&positions, &sizes, &corners, &quads, -1.0);
        assert_eq!(openclare_repair_moved_count(outside), 0);
        let left = left_of(outside);
        assert!(!left.is_empty() && left.iter().all(|&(_, r)| r == OPENCLARE_REASON_OUTSIDE_SELECTION), "{left:?}");
        openclare_repair_free(outside);

        // What is wrong is said, not thrown.
        let wrong = repair_of(&positions, &sizes, &corners, &[16], -1.0);
        assert_eq!(openclare_repair_ok(wrong), 0);
        assert!(text(openclare_repair_error(wrong)).contains("face 16"), "{}", text(openclare_repair_error(wrong)));
        assert_eq!(openclare_repair_vertex_count(wrong), 0);
        openclare_repair_free(wrong);
        assert_eq!(openclare_repair_ok(null()), 0);
        openclare_repair_free(null_mut());
    }
}

#[test]
fn the_edges_of_a_cube_are_proposed_as_creases() {
    // Each corner of a cube is a pole of three faces at right angles; each
    // of its twelve edges a fold of 90 degrees, beyond 30: all proposed, and
    // with them no corner is looked at and nothing is left.
    let (positions, sizes, corners) = cube();
    unsafe {
        let repair = repair_of(&positions, &sizes, &corners, &[], -1.0);
        assert_eq!(openclare_repair_ok(repair), 1);
        assert_eq!(openclare_repair_moved_count(repair), 0);
        let n = openclare_repair_crease_count(repair);
        assert_eq!(n, 12);
        let (mut edges, mut folds) = (vec![0u32; 2 * n], vec![0f64; n]);
        let (mut kinds, mut cured) = (vec![0u8; n], vec![0u8; n]);
        openclare_repair_copy_creases(
            repair,
            edges.as_mut_ptr(),
            folds.as_mut_ptr(),
            kinds.as_mut_ptr(),
            null_mut(),
            null_mut(),
            null_mut(),
            cured.as_mut_ptr(),
        );
        assert!(folds.iter().all(|f| (f - 90.0).abs() < 1e-9), "{folds:?}");
        assert!(kinds.iter().all(|&k| k == OPENCLARE_FAULT_CURVED_POLE) && cured.iter().all(|&c| c == 1));
        // Two corners whose numbers differ by one bit make an edge.
        assert!(edges.chunks(2).all(|e| (e[0] ^ e[1]).count_ones() == 1), "{edges:?}");
        let mut counts = [0u32; 6];
        let poles =
            openclare_repair_copy_score(repair, OPENCLARE_REPAIR_BEFORE, counts.as_mut_ptr(), null_mut(), null_mut());
        assert_eq!((poles, counts[OPENCLARE_FAULT_CURVED_POLE as usize]), (8, 8));
        let poles = openclare_repair_copy_score(
            repair,
            OPENCLARE_REPAIR_WITH_CREASES,
            counts.as_mut_ptr(),
            null_mut(),
            null_mut(),
        );
        assert_eq!((poles, counts), (0, [0; 6]));
        assert_eq!(left_of(repair), [(OPENCLARE_FAULT_CURVED_POLE, OPENCLARE_REASON_PROPOSED_CREASE); 8]);
        openclare_repair_free(repair);
    }
}

#[test]
fn a_level_goes_in_as_arrays_and_comes_back_on_its_source() {
    // The cube grid shrunk inside a ball, as quads: every vertex goes out
    // to the ball and is moved.
    let (source, source_triangles) = ball();
    let level = primitives::cube_quads(4);
    let positions: Vec<f32> =
        level.positions.iter().flat_map(|p| (0.5 * p.normalize()).to_array()).map(|c| c as f32).collect();
    let quads: Vec<u32> = level.faces.iter().flatten().copied().collect();
    let settings = CString::new("reach = 4\nsamples = 0\n").unwrap();
    unsafe {
        let placed = openclare_project_level(
            positions.as_ptr(),
            positions.len() / 3,
            quads.as_ptr(),
            quads.len() / 4,
            null(),
            null(),
            0,
            null(),
            0,
            null(),
            source.as_ptr(),
            source.len() / 3,
            source_triangles.as_ptr(),
            source_triangles.len() / 3,
            settings.as_ptr(),
        );
        assert_eq!(openclare_level_ok(placed), 1, "{}", text(openclare_level_error(placed)));
        let report = text(openclare_level_report(placed));
        assert!(report.contains(&format!("moved = {}", positions.len() / 3)), "{report}");
        let mut out = vec![0f32; positions.len()];
        let mut status = vec![9u8; positions.len() / 3];
        openclare_level_copy_positions(placed, out.as_mut_ptr());
        openclare_level_copy_status(placed, status.as_mut_ptr());
        assert!(status.iter().all(|&s| s == 0));
        for p in out.chunks_exact(3) {
            let r = Vec3::new(p[0] as f64, p[1] as f64, p[2] as f64).length();
            assert!((r - 1.0).abs() < 0.02, "{r}");
        }
        openclare_level_free(placed);

        // What is wrong comes back as an error.
        let bad = CString::new("speed = 3").unwrap();
        let refused = openclare_project_level(
            positions.as_ptr(),
            positions.len() / 3,
            quads.as_ptr(),
            quads.len() / 4,
            null(),
            null(),
            0,
            null(),
            0,
            null(),
            source.as_ptr(),
            source.len() / 3,
            source_triangles.as_ptr(),
            source_triangles.len() / 3,
            bad.as_ptr(),
        );
        assert_eq!(openclare_level_ok(refused), 0);
        assert!(text(openclare_level_error(refused)).contains("speed"));
        openclare_level_free(refused);
    }
}

#[test]
fn a_level_measured_over_its_cage_faces_says_which_want_more_quads() {
    // The cube grid shrunk inside a ball, each face its own cage face; the
    // target 0, so that every face is above it.
    let (source, source_triangles) = ball();
    let level = primitives::cube_quads(4);
    let positions: Vec<f32> =
        level.positions.iter().flat_map(|p| (0.5 * p.normalize()).to_array()).map(|c| c as f32).collect();
    let quads: Vec<u32> = level.faces.iter().flatten().copied().collect();
    let faces = quads.len() / 4;
    let cage_face: Vec<u32> = (0..faces as u32).collect();
    let settings = CString::new("reach = 4\ntarget = 0\nsamples = 20000\n").unwrap();
    let place = |previous: *const f32| unsafe {
        openclare_project_level(
            positions.as_ptr(),
            positions.len() / 3,
            quads.as_ptr(),
            faces,
            null(),
            null(),
            0,
            cage_face.as_ptr(),
            faces,
            previous,
            source.as_ptr(),
            source.len() / 3,
            source_triangles.as_ptr(),
            source_triangles.len() / 3,
            settings.as_ptr(),
        )
    };
    unsafe {
        // The first level: nothing below to compare with, every face gains.
        let first = place(null());
        assert_eq!(openclare_level_ok(first), 1, "{}", text(openclare_level_error(first)));
        let mut missing = vec![-1f32; faces];
        let mut verdict = vec![9u8; faces];
        openclare_level_copy_missing(first, missing.as_mut_ptr());
        openclare_level_copy_verdict(first, verdict.as_mut_ptr());
        assert!(missing.iter().all(|&m| m >= 0.0) && missing.iter().any(|&m| m > 0.0), "{missing:?}");
        assert!(verdict.iter().all(|&v| v == 1), "{verdict:?}");
        let report = text(openclare_level_report(first));
        assert!(report.contains("advice = more") && report.contains("denser_faces = 0"), "{report}");
        openclare_level_free(first);

        // The same level again, as if a level had gained nothing over the
        // one below: the faces that miss more than the level as a whole
        // want more quads, the others another level.
        let again = place(missing.as_ptr());
        let report = text(openclare_level_report(again));
        let p99: f32 = report
            .lines()
            .find_map(|line| line.strip_prefix("missing_p99 = "))
            .and_then(|value| value.parse().ok())
            .unwrap();
        openclare_level_copy_verdict(again, verdict.as_mut_ptr());
        for (&m, &v) in missing.iter().zip(&verdict) {
            let wanted = if m == 0.0 {
                0
            } else if m > p99 {
                2
            } else {
                1
            };
            assert!(v == wanted || (m - p99).abs() < 1e-6, "{m} {v} {p99}");
        }
        assert!(verdict.contains(&2) && verdict.contains(&1), "{verdict:?}");
        // Some faces still gain: one more level, the others counted.
        assert!(report.contains("advice = more") && !report.contains("denser_faces = 0"), "{report}");
        openclare_level_free(again);
    }
}

#[test]
fn a_surface_lays_a_curve_over_the_edge_of_a_cube() {
    let mesh = openclare::mesh::primitives::cube(2);
    let positions: Vec<f32> = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = mesh.triangles.iter().flatten().copied().collect();
    unsafe {
        let surface = openclare_surface(
            positions.as_ptr(),
            mesh.positions.len(),
            triangles.as_ptr(),
            mesh.triangles.len(),
            std::ptr::null(),
            0,
        );
        assert_eq!(openclare_surface_ok(surface), 1, "{}", text(openclare_surface_error(surface)));
        // A handle from the top, half a unit toward the edge 0.3 away: 0.2 down the side.
        let (point, tangent, mut end) = ([0.7, 0.2, 1.0], [0.5, 0.0, 0.0], [0.0; 3]);
        assert_eq!(openclare_surface_exp(surface, point.as_ptr(), tangent.as_ptr(), end.as_mut_ptr()), 1);
        assert!((end[0] - 1.0).abs() < 1e-6 && (end[1] - 0.2).abs() < 1e-6 && (end[2] - 0.8).abs() < 1e-6, "{end:?}");
        let mut back = [0.0; 3];
        assert_eq!(openclare_surface_log(surface, point.as_ptr(), end.as_ptr(), back.as_mut_ptr()), 1);
        assert!((back[0] - 0.5).abs() < 1e-6 && back[1].abs() < 1e-6 && back[2].abs() < 1e-6, "{back:?}");

        let points = [0.2, 0.0, 1.0, 1.0, 0.0, 0.2];
        let lefts = [-0.3, 0.0, 0.0, 0.0, 0.0, 0.3];
        let rights = [0.3, 0.0, 0.0, 0.0, 0.0, -0.3];
        let laid = openclare_surface_lay(
            surface,
            points.as_ptr(),
            lefts.as_ptr(),
            rights.as_ptr(),
            std::ptr::null(),
            2,
            0,
            0.05,
        );
        let count = openclare_laid_point_count(laid);
        assert!(count > 20, "{count}");
        assert_eq!(openclare_laid_torn_count(laid), 0);
        let mut line = vec![0.0; 3 * count];
        openclare_laid_copy_points(laid, line.as_mut_ptr());
        for p in line.chunks(3) {
            // On the top or on the side x = 1, nowhere inside.
            assert!((p[2] - 1.0).abs() < 1e-9 || (p[0] - 1.0).abs() < 1e-9, "{p:?}");
        }
        assert_eq!(&line[..3], &points[..3]);
        assert_eq!(&line[3 * count - 3..], &points[3..]);
        // A T pin's end: a place of the line found back by along, and put
        // there again by at; the ends of the segment at 0 and 1.
        let middle = &line[3 * (count / 2)..3 * (count / 2) + 3];
        let (mut segment, mut s) = (9_usize, -1.0);
        let along = openclare_surface_along(
            surface,
            points.as_ptr(),
            lefts.as_ptr(),
            rights.as_ptr(),
            std::ptr::null(),
            2,
            0,
            middle.as_ptr(),
            0.05,
            &mut segment,
            &mut s,
        );
        assert_eq!((along, segment), (1, 0));
        assert!(0.2 < s && s < 0.8, "{s}");
        let mut place = [0.0; 3];
        for (at, expected) in [(s, middle), (0.0, &points[..3]), (1.0, &points[3..])] {
            let done = openclare_surface_at(
                surface,
                points.as_ptr(),
                lefts.as_ptr(),
                rights.as_ptr(),
                std::ptr::null(),
                2,
                0,
                0,
                at,
                0.05,
                place.as_mut_ptr(),
            );
            assert_eq!(done, 1);
            let gap = place.iter().zip(expected).map(|(a, b)| (a - b).powi(2)).sum::<f64>().sqrt();
            assert!(gap < 1e-6, "{at}: {place:?} for {expected:?}");
        }
        // No segment past the last of an open curve.
        let none = openclare_surface_at(
            surface,
            points.as_ptr(),
            lefts.as_ptr(),
            rights.as_ptr(),
            std::ptr::null(),
            2,
            0,
            1,
            0.5,
            0.05,
            place.as_mut_ptr(),
        );
        assert_eq!(none, 0);
        openclare_laid_free(laid);
        openclare_laid_free(std::ptr::null_mut());

        let none =
            openclare_surface(positions.as_ptr(), mesh.positions.len(), triangles.as_ptr(), 0, std::ptr::null(), 0);
        assert_eq!(openclare_surface_ok(none), 0);
        assert_eq!(openclare_surface_exp(none, point.as_ptr(), tangent.as_ptr(), end.as_mut_ptr()), 0);
        openclare_surface_free(none);
        openclare_surface_free(surface);
    }
}

#[test]
fn three_rings_round_a_cube_come_back_as_eight_patches_of_quads() {
    let mesh = primitives::cube(8);
    let positions: Vec<f32> = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = mesh.triangles.iter().flatten().copied().collect();
    // Each ring runs round the cube across its middle, straight from corner
    // to corner of its square, a point every 0.05.
    let mut points = Vec::new();
    for axis in 0..3 {
        let square = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
        for k in 0..4 {
            let (a, b) = (square[k], square[(k + 1) % 4]);
            for step in 0..40 {
                let t = step as f64 / 40.0;
                let mut p = [0.0f32; 3];
                p[(axis + 1) % 3] = (a.0 + (b.0 - a.0) * t) as f32;
                p[(axis + 2) % 3] = (a.1 + (b.1 - a.1) * t) as f32;
                points.extend_from_slice(&p);
            }
        }
    }
    let sizes = [160u32; 3];
    let flags = [OPENCLARE_CURVE_CLOSED; 3];
    unsafe {
        let patcher = openclare_patcher(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
        );
        assert_eq!(openclare_patcher_ok(patcher), 1);
        let patches = openclare_patcher_fill(patcher, points.as_ptr(), sizes.as_ptr(), flags.as_ptr(), 3, 0.5);
        assert_eq!(openclare_patches_ok(patches), 1, "{}", text(openclare_patches_error(patches)));
        assert_eq!(openclare_patches_patch_count(patches), 8);
        assert_eq!((openclare_patches_vertex_count(patches), openclare_patches_quad_count(patches)), (98, 96));
        let mut states = [9u8; 8];
        let mut sides = [0u32; 8];
        let mut border_counts = [0u32; 8];
        assert_eq!(openclare_patches_border_count(patches), 8, "one border for each three-sided disk");
        let mut border_sizes = [0u32; 8];
        let mut border = vec![0f32; 3 * openclare_patches_border_point_count(patches)];
        openclare_patches_copy_patches(
            patches,
            states.as_mut_ptr(),
            sides.as_mut_ptr(),
            border_counts.as_mut_ptr(),
            border_sizes.as_mut_ptr(),
            border.as_mut_ptr(),
        );
        assert_eq!((states, sides, border_counts), ([OPENCLARE_PATCH_FILLED; 8], [3; 8], [1; 8]));
        assert_eq!(border_sizes.iter().sum::<u32>() as usize * 3, border.len());
        let mut quads = vec![0u32; 4 * 96];
        let mut quad_patches = vec![u32::MAX; 96];
        openclare_patches_copy_mesh(patches, null_mut(), quads.as_mut_ptr(), quad_patches.as_mut_ptr());
        assert!(quads.iter().all(|&v| v < 98) && quad_patches.iter().all(|&p| p < 8));
        openclare_patches_free(patches);
        openclare_patcher_free(patcher);

        // A mesh that cannot be read is said so, and fills nothing.
        let broken = [7u32, 0, 1];
        let patcher = openclare_patcher(positions.as_ptr(), 3, broken.as_ptr(), 1, null(), 0);
        assert_eq!(openclare_patcher_ok(patcher), 0);
        let patches = openclare_patcher_fill(patcher, points.as_ptr(), sizes.as_ptr(), flags.as_ptr(), 3, 0.5);
        assert_eq!(openclare_patches_ok(patches), 0);
        assert!(text(openclare_patches_error(patches)).contains("vertex 7"));
        openclare_patches_free(patches);
        openclare_patcher_free(patcher);
        assert_eq!(openclare_patches_ok(openclare_patcher_fill(null(), null(), null(), null(), 0, 1.0)), 0);
    }
}

/// Keeps the path and the kind of every shape it is shown.
unsafe extern "C" fn keep_shape(
    path: *const c_char,
    kind: u32,
    _: *const f32,
    position_count: usize,
    _: *const u32,
    _: usize,
    _: *const u32,
    _: usize,
    _: *const f32,
    _: u32,
    user: *mut c_void,
) {
    let seen = unsafe { &mut *(user as *mut Vec<(String, u32, usize)>) };
    seen.push((text(path), kind, position_count));
}

#[test]
fn a_watched_run_shows_its_stages_and_a_hurried_one_still_gives_quads() {
    let (positions, triangles) = ball();
    let settings = CString::new("quads = 600\n").unwrap();
    let stages = CString::new("cross-field, singularities,tracing,layout,quantization").unwrap();
    let mut seen: Vec<(String, u32, usize)> = Vec::new();
    unsafe {
        let hurry = openclare_hurry_new();
        openclare_hurry_set(hurry);
        let result = openclare_remesh_watched(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"organic".as_ptr(),
            settings.as_ptr(),
            None,
            Some(keep_shape),
            stages.as_ptr(),
            hurry,
            null(),
            0,
            null(),
            0,
            &mut seen as *mut Vec<(String, u32, usize)> as *mut c_void,
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        assert!(text(openclare_result_report(result)).contains("hurried = 1"));
        assert!(openclare_result_face_count(result) > 0);
        openclare_result_free(result);
        openclare_hurry_free(hurry);
    }
    let has = |path: &str, kind: u32| seen.iter().any(|(seen, k, count)| seen == path && *k == kind && *count > 0);
    assert!(has("cross-field/crosses", OPENCLARE_SHAPE_LINES), "{seen:?}");
    assert!(has("tracing/grown-12", OPENCLARE_SHAPE_LINES), "{seen:?}");
    assert!(has("layout/patches", OPENCLARE_SHAPE_TRIANGLES), "{seen:?}");
    assert!(has("quantization/best-grid", OPENCLARE_SHAPE_POLYGONS), "{seen:?}");
    // Not asked for, and never the surface a stage draws on.
    assert!(seen.iter().all(|(path, _, _)| !path.ends_with("/surface") && !path.starts_with("map/")), "{seen:?}");
}

#[test]
fn a_watched_run_counts_what_each_stage_makes() {
    let (positions, triangles) = ball();
    let settings = CString::new("quads = 600\n").unwrap();
    let stages = CString::new("quantization").unwrap();
    let mut told: Vec<String> = Vec::new();
    unsafe {
        let result = openclare_remesh_watched(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            c"organic".as_ptr(),
            settings.as_ptr(),
            Some(note),
            Some(ignore_shape),
            stages.as_ptr(),
            null_mut(),
            null(),
            0,
            null(),
            0,
            (&mut told as *mut Vec<String>).cast(),
        );
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        openclare_result_free(result);
    }
    // Each count after the stage that made it, in the order of the chain.
    let at =
        |line: &str| told.iter().position(|said| said.starts_with(line)).unwrap_or_else(|| panic!("{line}: {told:?}"));
    let order = [
        "preprocessing",
        "tris = ",
        "singularities",
        "poles = ",
        "layout",
        "rects = ",
        // The plain search, then how many searches there are in all.
        "searches = 1",
        "quantization 1/",
        "searches at once = ",
        "lengths = ",
        "fitting",
        "quads = ",
    ];
    let places: Vec<usize> = order.iter().map(|line| at(line)).collect();
    assert!(places.windows(2).all(|pair| pair[0] < pair[1]), "{told:?}");
    let searches: Vec<usize> = told.iter().filter_map(|said| said.strip_prefix("searches = ")?.parse().ok()).collect();
    assert!(searches.windows(2).all(|pair| pair[0] < pair[1]), "{told:?}");
    // A host that does not watch the run is told its stages alone
    // (`a_host_follows_the_stages_and_can_stop_the_run`).
}

unsafe extern "C" fn ignore_shape(
    _: *const c_char,
    _: u32,
    _: *const f32,
    _: usize,
    _: *const u32,
    _: usize,
    _: *const u32,
    _: usize,
    _: *const f32,
    _: u32,
    _: *mut c_void,
) {
}

/// `remesh` with `settings` on a box four times as long as it is wide.
fn long_box_remeshed(settings: &CStr) -> *mut OpenclareResult {
    let mesh = primitives::blocks_quads(&[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3]], 8).triangulated();
    let positions: Vec<f32> = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    let triangles: Vec<u32> = mesh.triangles.iter().flatten().copied().collect();
    unsafe {
        openclare_remesh(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            null(),
            0,
            null(),
            null(),
            0,
            null(),
            settings.as_ptr(),
            None,
            null_mut(),
        )
    }
}

#[test]
fn the_chain_by_slices_is_asked_for_by_a_setting_and_gives_a_creased_cage() {
    unsafe {
        let result = long_box_remeshed(c"quads = 200\nchain = slices\n");
        assert_eq!(openclare_result_ok(result), 1, "{}", text(openclare_result_error(result)));
        let vertices = openclare_result_vertex_count(result);
        let (sizes, corners) = faces_of(result);
        assert!(!sizes.is_empty() && sizes.iter().all(|&size| size == 4));
        assert!(corners.iter().all(|&v| (v as usize) < vertices));
        // The corners of the square rings, creased along the box.
        let count = openclare_result_crease_count(result);
        let (mut creased, mut weights) = (vec![u32::MAX; 2 * count], vec![-1f32; count]);
        openclare_result_copy_creases(result, creased.as_mut_ptr(), weights.as_mut_ptr());
        assert!(count >= 8, "{count} creases");
        assert!(creased.iter().all(|&v| (v as usize) < vertices) && weights.iter().all(|&w| w > 0.0 && w <= 1.0));
        openclare_result_free(result);

        let result = long_box_remeshed(c"quads = 200\nchain = nothing\n");
        assert_eq!(openclare_result_ok(result), 0);
        assert!(text(openclare_result_error(result)).contains("no chain named 'nothing'"));
        openclare_result_free(result);
    }
}

#[test]
fn the_forms_of_a_mesh_come_out_with_where_they_land_on_it() {
    let (positions, triangles) = ball();
    unsafe {
        let forms = openclare_forms(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
            null(),
            0.3,
        );
        assert_eq!(openclare_forms_ok(forms), 1);
        assert_eq!(text(openclare_forms_error(forms)), "");
        let (vertices, faces) = (openclare_forms_vertex_count(forms), openclare_forms_triangle_count(forms));
        assert!(vertices > 3 && faces > 1);
        let mut at = vec![0.0f32; 3 * vertices];
        let mut on_source = vec![0.0f32; 3 * vertices];
        let mut made = vec![0u32; 3 * faces];
        openclare_forms_copy(forms, at.as_mut_ptr(), on_source.as_mut_ptr(), made.as_mut_ptr());
        assert!(made.iter().all(|&v| (v as usize) < vertices));
        assert!(on_source.iter().zip(&at).all(|(a, b)| (a - b).abs() < 0.2));
        // Either array may be left out.
        openclare_forms_copy(forms, null_mut(), null_mut(), null_mut());
        openclare_forms_free(forms);

        // What it cannot read is said, not thrown.
        let none =
            openclare_forms(positions.as_ptr(), positions.len() / 3, triangles.as_ptr(), 0, null(), 0, null(), 0.3);
        assert_eq!(openclare_forms_ok(none), 0);
        assert!(!text(openclare_forms_error(none)).is_empty());
        assert_eq!(openclare_forms_vertex_count(none), 0);
        openclare_forms_free(none);
        openclare_forms_free(null_mut());
        assert_eq!(openclare_forms_ok(null()), 0);
    }
}

#[test]
fn the_forms_are_given_up_on_request() {
    let (positions, triangles) = ball();
    let (positions, triangles) = (&positions[..], &triangles[..]);
    // The pointer to the stop, handed to the thread that sets it.
    struct Given(*mut OpenclareStop);
    unsafe impl Sync for Given {}
    impl Given {
        fn set(&self) {
            unsafe { openclare_stop_set(self.0) }
        }
    }
    unsafe {
        let made = |detail: f64, stop: *const OpenclareStop| {
            let (vertices, count) = (positions.len() / 3, triangles.len() / 3);
            openclare_forms_until(
                positions.as_ptr(),
                vertices,
                triangles.as_ptr(),
                count,
                null(),
                0,
                null(),
                detail,
                stop,
            )
        };
        // Not set, or none: the forms as without.
        let stop = Given(openclare_stop_new());
        for given in [null(), stop.0.cast_const()] {
            let forms = made(0.3, given);
            assert_eq!(openclare_forms_ok(forms), 1);
            openclare_forms_free(forms);
        }
        // Set while they are made, of a detail so small that they would take
        // hours and more memory than there is.
        let began = std::time::Instant::now();
        let forms = std::thread::scope(|scope| {
            scope.spawn(|| {
                std::thread::sleep(std::time::Duration::from_millis(300));
                stop.set();
            });
            made(0.001, stop.0)
        });
        assert_eq!(openclare_forms_ok(forms), 0);
        assert_eq!(text(openclare_forms_error(forms)), "stopped on request");
        assert_eq!(openclare_forms_vertex_count(forms), 0);
        openclare_forms_free(forms);
        assert!(began.elapsed().as_secs() < 30, "{:?}", began.elapsed());
        openclare_stop_free(stop.0);
        openclare_stop_free(null_mut());
        openclare_stop_set(null());
    }
}

/// The square from 0 to 1 at the height `z(x)`, as two triangles.
fn square_at(z: impl Fn(f32) -> f32) -> ([f32; 12], [u32; 6]) {
    let corner = |x: f32, y: f32| [x, y, z(x)];
    let positions = [corner(0.0, 0.0), corner(1.0, 0.0), corner(1.0, 1.0), corner(0.0, 1.0)].concat();
    (positions.try_into().unwrap(), [0, 1, 2, 0, 2, 3])
}

#[test]
fn heights_and_normals_are_baked_through_flat_arrays() {
    let (positions, triangles) = square_at(|_| 0.0);
    let up = [0.0f32, 0.0, 1.0];
    // Laid on the left half of the image, mirrored.
    let uvs: Vec<f32> = triangles
        .iter()
        .flat_map(|&v| [0.5 - 0.5 * positions[3 * v as usize], positions[3 * v as usize + 1]])
        .collect();
    // A slope from 0.1 to 0.4, shaded as it is.
    let (source, source_triangles) = square_at(|x| 0.1 + 0.3 * x);
    let length = 1.09f32.sqrt();
    let source_normals = [-0.3 / length, 0.0, 1.0 / length].repeat(6);
    let (vertex_normals, corner_normals) = (up.repeat(4), up.repeat(6));
    let bake = |tangents: *const f32, green_down: i32, samples: u32| unsafe {
        let baked = openclare_bake_normal(
            positions.as_ptr(),
            vertex_normals.as_ptr(),
            4,
            triangles.as_ptr(),
            uvs.as_ptr(),
            corner_normals.as_ptr(),
            tangents,
            2,
            source.as_ptr(),
            4,
            source_triangles.as_ptr(),
            source_normals.as_ptr(),
            2,
            8,
            4,
            0.5,
            1,
            green_down,
            samples,
        );
        assert_eq!(text(openclare_baked_error(baked)), "");
        assert_eq!(openclare_baked_ok(baked), 1);
        let report = text(openclare_baked_report(baked));
        assert!(report.starts_with("width = 8\nheight = 4\ncovered = 16\nastray = 0\nseconds = "), "{report}");
        let mut colours = vec![-1.0f32; 3 * 8 * 4];
        openclare_baked_copy(baked, colours.as_mut_ptr());
        openclare_baked_free(baked);
        colours
    };
    let are = |colours: &[f32], expected: [f32; 3]| {
        for (texel, colour) in colours.chunks_exact(3).enumerate() {
            // One texel past the face goes on, the rest is not a number.
            match texel % 8 {
                0..5 => assert!(colour.iter().zip(expected).all(|(a, b)| (a - b).abs() < 1e-5), "{texel}: {colour:?}"),
                _ => assert!(colour.iter().all(|part| part.is_nan()), "{texel}: {colour:?}"),
            }
        }
    };
    let (lean, blue) = (0.15 / length, 0.5 + 0.5 / length);
    // u grows against x: the slope, leaning back along x, leans along u.
    are(&bake(null(), 0, 1), [0.5 + lean, 0.5, blue]);
    // A plane reads the same however many times.
    are(&bake(null(), 0, 4), [0.5 + lean, 0.5, blue]);
    // Tangents given: along y, v then growing against x.
    let along_y = [0.0f32, 1.0, 0.0, 1.0].repeat(6);
    are(&bake(along_y.as_ptr(), 0, 1), [0.5, 0.5 + lean, blue]);
    are(&bake(along_y.as_ptr(), 1, 1), [0.5, 0.5 - lean, blue]);

    unsafe {
        let baked = openclare_bake_height(
            positions.as_ptr(),
            vertex_normals.as_ptr(),
            4,
            triangles.as_ptr(),
            uvs.as_ptr(),
            2,
            source.as_ptr(),
            4,
            source_triangles.as_ptr(),
            2,
            8,
            4,
            0.5,
            0,
        );
        assert_eq!(openclare_baked_ok(baked), 1);
        let report = text(openclare_baked_report(baked));
        assert!(report.contains("covered = 16\nastray = 0\nlow = 0.1375\nhigh = 0.3625\n"), "{report}");
        let mut heights = [0.0f32; 8 * 4];
        openclare_baked_copy(baked, heights.as_mut_ptr());
        assert!((heights[0] - 0.3625).abs() < 1e-6 && heights[4].is_nan());
        openclare_baked_free(baked);
    }
}

#[test]
fn a_bake_that_cannot_be_made_says_why() {
    let (positions, triangles) = square_at(|_| 0.0);
    let (normals, uvs) = ([0.0f32, 0.0, 1.0].repeat(6), [0.0f32; 12]);
    let bake = |triangles: &[u32], corner_normals: *const f32, width: u32, samples: u32| unsafe {
        let baked = openclare_bake_normal(
            positions.as_ptr(),
            normals.as_ptr(),
            4,
            triangles.as_ptr(),
            uvs.as_ptr(),
            corner_normals,
            null(),
            2,
            positions.as_ptr(),
            4,
            triangles.as_ptr(),
            normals.as_ptr(),
            2,
            width,
            4,
            0.5,
            0,
            0,
            samples,
        );
        assert_eq!(openclare_baked_ok(baked), 0);
        assert_eq!(text(openclare_baked_report(baked)), "");
        let error = text(openclare_baked_error(baked));
        openclare_baked_free(baked);
        error
    };
    assert_eq!(bake(&triangles, null(), 4, 1), "the normals of the corners are missing");
    assert_eq!(bake(&[0, 1, 2, 0, 2, 4], normals.as_ptr(), 4, 1), "a triangle names vertex 4, of 4 vertices");
    assert!(bake(&triangles, normals.as_ptr(), 0, 1).contains("a texture of no size"));
}
