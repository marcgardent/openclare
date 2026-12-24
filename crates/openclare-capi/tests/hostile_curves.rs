//! Curves no artist drew, handed to the C interface as a host may read them
//! from a file made by someone else: numbers that are not finite, points far
//! from the mesh, lines of a billion quads. Each is refused in words, or
//! laid as well as it can be, at once.

use std::ffi::CStr;
use std::ptr::{null, null_mut};

use openclare::mesh::primitives;
use openclare_capi::*;

/// A ball of radius 1 as flat arrays.
fn ball() -> (Vec<f32>, Vec<u32>) {
    let mesh = primitives::icosphere(3);
    let positions = mesh.positions.iter().flat_map(|p| [p.x as f32, p.y as f32, p.z as f32]).collect();
    (positions, mesh.triangles.iter().flatten().copied().collect())
}

/// `count` points round a cap of the ball, which is a patch.
fn circle(count: usize) -> Vec<[f32; 3]> {
    let angle = |k: usize| std::f32::consts::TAU * k as f32 / count as f32;
    (0..count).map(|k| [0.6 * angle(k).cos(), 0.6 * angle(k).sin(), 0.8]).collect()
}

/// What the patches of one closed curve through `points` are refused for,
/// for quads of `size`; empty if they are not.
fn refused(points: &[[f32; 3]], size: f64) -> String {
    let (positions, triangles) = ball();
    let (sizes, flags) = ([points.len() as u32], [OPENCLARE_CURVE_CLOSED]);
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
        let patches = openclare_patcher_fill(patcher, points.as_ptr().cast(), sizes.as_ptr(), flags.as_ptr(), 1, size);
        let said = CStr::from_ptr(openclare_patches_error(patches)).to_str().unwrap().to_string();
        assert_eq!(openclare_patches_ok(patches) == 1, said.is_empty());
        openclare_patches_free(patches);
        openclare_patcher_free(patcher);
        said
    }
}

#[test]
fn patches_of_curves_no_one_drew_are_refused() {
    let sound = circle(60);
    assert_eq!(refused(&sound, 0.1), "");
    for (value, why) in
        [(f32::NAN, "not a number"), (f32::INFINITY, "not a number"), (3e38, "too far"), (-1e9, "too far")]
    {
        let mut points = sound.clone();
        points[7][1] = value;
        let said = refused(&points, 0.1);
        assert!(said.contains("curve 1") && said.contains(why), "{value}: {said}");
    }
}

#[test]
fn patches_out_of_all_proportion_are_refused() {
    // To and fro across the ball, a hundred thousand times.
    let across: Vec<[f32; 3]> = (0..100_000).map(|k| [if k % 2 == 0 { 1.0 } else { -1.0 }, 0.0, 0.0]).collect();
    assert!(refused(&across, 0.1).contains("too long"));
    // Quads far too small, down to some that no count holds.
    for size in [1e-6, 1e-12, 1e-300] {
        assert!(refused(&circle(60), size).contains("too many"), "{size}");
    }
    assert!(refused(&circle(60), 2e-4).contains("too many"));
    // A star of twenty thousand chords, which all cross in one place.
    let star: Vec<[f32; 3]> = (0..20_000).map(|k| [(k as f32).cos(), (k as f32).sin(), 0.0]).collect();
    assert!(!refused(&star, 0.1).is_empty());
}

#[test]
fn a_curve_of_numbers_that_are_not_is_not_laid() {
    let (positions, triangles) = ball();
    let (points, handles) = ([1.0, 0.0, 0.0, 0.0, 1.0, 0.0], [0.1f64; 6]);
    unsafe {
        let surface = openclare_surface(
            positions.as_ptr(),
            positions.len() / 3,
            triangles.as_ptr(),
            triangles.len() / 3,
            null(),
            0,
        );
        let laid = |points: &[f64; 6], lefts: &[f64; 6], rights: &[f64; 6], step: f64| {
            let laid =
                openclare_surface_lay(surface, points.as_ptr(), lefts.as_ptr(), rights.as_ptr(), null(), 2, 0, step);
            let count = openclare_laid_point_count(laid);
            let mut line = vec![0.0; 3 * count];
            openclare_laid_copy_points(laid, line.as_mut_ptr());
            openclare_laid_free(laid);
            assert!(line.iter().all(|value| value.is_finite()));
            count
        };
        assert!(laid(&points, &handles, &handles, 0.05) > 8);
        for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let with = |array: &[f64; 6]| {
                let mut array = *array;
                array[4] = value;
                array
            };
            assert_eq!(laid(&with(&points), &handles, &handles, 0.05), 0);
            assert_eq!(laid(&points, &with(&handles), &handles, 0.05), 0);
            assert_eq!(laid(&points, &handles, &with(&handles), 0.05), 0);
            let (bad, mut out) = ([value, 0.0, 0.0], [7.0; 3]);
            let good = [0.0, 0.0, 1.0];
            assert_eq!(openclare_surface_exp(surface, bad.as_ptr(), good.as_ptr(), out.as_mut_ptr()), 0);
            assert_eq!(openclare_surface_exp(surface, good.as_ptr(), bad.as_ptr(), out.as_mut_ptr()), 0);
            assert_eq!(openclare_surface_log(surface, bad.as_ptr(), good.as_ptr(), out.as_mut_ptr()), 0);
            assert_eq!(openclare_surface_log(surface, good.as_ptr(), bad.as_ptr(), out.as_mut_ptr()), 0);
            assert_eq!(out, [7.0; 3]);
            let (mut segment, mut s) = (9, 7.0);
            let found = openclare_surface_along(
                surface,
                points.as_ptr(),
                handles.as_ptr(),
                handles.as_ptr(),
                null(),
                2,
                0,
                bad.as_ptr(),
                0.05,
                &mut segment,
                &mut s,
            );
            assert_eq!((found, segment, s), (0, 9, 7.0));
        }
        assert_eq!(laid(&points, &handles, &handles, f64::NAN), 0);
        // Handles that would go round the ball a billion times: drawn in,
        // and the curve laid in a moment.
        for length in [1e3, 1e9, 1e300] {
            let long = [0.0, length, 0.0, length, 0.0, 0.0];
            laid(&points, &long, &long, 0.05);
            let mut end = [0.0; 3];
            assert_eq!(openclare_surface_exp(surface, points.as_ptr(), long.as_ptr(), end.as_mut_ptr()), 1);
            assert!((end.iter().map(|x| x * x).sum::<f64>().sqrt() - 1.0).abs() < 0.1, "{end:?}");
        }
        openclare_surface_free(surface);
    }
}

#[test]
fn a_remesh_along_curves_no_one_drew_is_refused() {
    let (positions, triangles) = ball();
    for (value, why) in [(f32::NAN, "not a number"), (f32::NEG_INFINITY, "not a number"), (1e9, "too far")] {
        let mut points = circle(60);
        points[7][2] = value;
        let (sizes, flags) = ([points.len() as u32], [OPENCLARE_CURVE_CLOSED]);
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
                points.as_ptr().cast(),
                sizes.as_ptr(),
                flags.as_ptr(),
                1,
                null(),
                null(),
                0,
                c"organic".as_ptr(),
                c"quads = 200\n".as_ptr(),
                None,
                null_mut(),
            );
            let said = CStr::from_ptr(openclare_result_error(result)).to_str().unwrap();
            assert!(said.contains("curve 1") && said.contains(why), "{value}: {said}");
            openclare_result_free(result);
        }
    }
}
