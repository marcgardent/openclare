//! A ring as a closed chain of cubic Bézier segments, and its corners.
//!
//! The level set of a sculpt is a long, noisy polyline. A few cubic Bézier
//! segments follow it within a tolerance (Schneider, "An Algorithm for
//! Automatically Fitting Digitized Curves", Graphics Gems, 1990): what an
//! artist would have drawn. Where the ring turns sharply, over a short
//! stretch rather than evenly, it has a corner: the segments meet there with
//! a break in their tangents, and the cage gets a crease through it.

use openclare::math::Vec3;

/// One cubic Bézier segment.
#[derive(Clone, Copy, Debug)]
pub struct Cubic(pub [Vec3; 4]);

impl Cubic {
    pub fn at(&self, t: f64) -> Vec3 {
        let [p0, p1, p2, p3] = self.0;
        let s = 1.0 - t;
        p0 * (s * s * s) + p1 * (3.0 * s * s * t) + p2 * (3.0 * s * t * t) + p3 * (t * t * t)
    }
}

/// A closed chain of segments, each starting where the one before ends.
#[derive(Clone, Debug, Default)]
pub struct Chain {
    pub cubics: Vec<Cubic>,
    /// For each segment, the angle in degrees by which the chain breaks at
    /// its start: 0 where it goes on smoothly, more at a corner.
    pub breaks: Vec<f64>,
}

/// A point taken on a chain, and the break of the chain there (0 away
/// from a corner).
#[derive(Clone, Copy, Debug)]
pub struct Sample {
    pub position: Vec3,
    pub corner: f64,
}

/// Tuning of the fit.
#[derive(Clone, Debug)]
pub struct FitSettings {
    /// Size of the features looked at, as a length: the edges of the cage.
    pub scale: f64,
    /// Farthest the chain may run from the ring, as a share of `scale`.
    pub tolerance: f64,
    /// A ring that turns by more than this many degrees over half of
    /// `scale` has a corner there, if it turns that much over a quarter of
    /// it too (a small circle turns evenly; a corner all at once).
    pub corner: f64,
}

impl Default for FitSettings {
    fn default() -> Self {
        Self { scale: 1.0, tolerance: 0.05, corner: 40.0 }
    }
}

/// The chain of Bézier segments that follows the closed polyline `ring`.
pub fn fit(ring: &[Vec3], settings: &FitSettings) -> Chain {
    let points = resample(ring, settings.scale / 8.0, 24, 2048);
    let n = points.len();
    if n < 4 {
        return Chain::default();
    }
    let spacing = perimeter(&points) / n as f64;
    let window = ((0.5 * settings.scale / spacing).round() as usize).clamp(2, n / 4);
    let half = (window / 2).max(1);
    let at = |i: isize| points[i.rem_euclid(n as isize) as usize];
    let turn = |i: usize, w: usize| {
        let i = i as isize;
        let w = w as isize;
        let before = (at(i) - at(i - w)).normalize_or_zero();
        let after = (at(i + w) - at(i)).normalize_or_zero();
        before.dot(after).clamp(-1.0, 1.0).acos().to_degrees()
    };
    let wide: Vec<f64> = (0..n).map(|i| turn(i, window)).collect();
    let mut corners: Vec<(usize, f64)> = (0..n)
        .filter(|&i| {
            wide[i] >= settings.corner
                && turn(i, half) >= 0.7 * wide[i]
                && (1..=window).all(|d| wide[(i + d) % n] < wide[i] && wide[(i + n - d) % n] <= wide[i])
        })
        .map(|i| (i, wide[i]))
        .collect();
    // A smooth ring is cut in four, the joints keeping their tangents.
    let smooth = corners.is_empty();
    let joints: Vec<usize> =
        if smooth { (0..4).map(|k| k * n / 4).collect() } else { corners.iter().map(|c| c.0).collect() };
    corners.sort_by_key(|c| c.0);

    let tangent = |i: usize, forward: bool| {
        let i = i as isize;
        let w = window as isize;
        if smooth {
            (at(i + w) - at(i - w)).normalize_or_zero()
        } else if forward {
            (at(i + w) - at(i)).normalize_or_zero()
        } else {
            (at(i) - at(i - w)).normalize_or_zero()
        }
    };
    let tolerance = settings.tolerance * settings.scale;
    let mut chain = Chain::default();
    for (k, &start) in joints.iter().enumerate() {
        let end = joints[(k + 1) % joints.len()];
        let span = if end > start { end - start } else { end + n - start };
        let stretch: Vec<Vec3> = (0..=span).map(|d| points[(start + d) % n]).collect();
        let first = chain.cubics.len();
        fit_span(&stretch, tangent(start, true), -tangent(end, false), tolerance, &mut chain.cubics);
        let corner = if smooth { 0.0 } else { wide[start] };
        chain.breaks.push(corner);
        chain.breaks.extend(std::iter::repeat_n(0.0, chain.cubics.len() - first - 1));
    }
    chain
}

/// `count` points on `chain`, evenly spread along it, with one on each of
/// its corners. The spans between corners share the points by their
/// lengths.
pub fn sample(chain: &Chain, count: usize) -> Vec<Sample> {
    const STEPS: usize = 16;
    // The chain as a fine polyline: points, where each lies along it, and
    // the corners.
    let mut dense = Vec::new();
    let mut corners = Vec::new();
    for (cubic, &angle) in chain.cubics.iter().zip(&chain.breaks) {
        if angle > 0.0 {
            corners.push((dense.len(), angle));
        }
        dense.extend((0..STEPS).map(|s| cubic.at(s as f64 / STEPS as f64)));
    }
    let n = dense.len();
    if n == 0 || count == 0 {
        return Vec::new();
    }
    let mut along = vec![0.0; n + 1];
    for i in 0..n {
        along[i + 1] = along[i] + (dense[(i + 1) % n] - dense[i]).length();
    }
    let total = along[n];
    // Too many corners for the points: the sharpest are kept.
    if corners.len() * 2 > count {
        corners.sort_by(|a, b| b.1.total_cmp(&a.1));
        corners.truncate(count / 2);
        corners.sort_by_key(|c| c.0);
    }
    let point_at = |s: f64| {
        let s = s.rem_euclid(total);
        let i = along.partition_point(|&a| a <= s).clamp(1, n) - 1;
        let t = if along[i + 1] > along[i] { (s - along[i]) / (along[i + 1] - along[i]) } else { 0.0 };
        dense[i] + (dense[(i + 1) % n] - dense[i]) * t
    };
    if corners.is_empty() {
        return (0..count)
            .map(|k| Sample { position: point_at(total * k as f64 / count as f64), corner: 0.0 })
            .collect();
    }
    // Points for each span between corners, by largest remainder, one at
    // least.
    let spans: Vec<(f64, f64)> = (0..corners.len())
        .map(|k| {
            let start = along[corners[k].0];
            let end = along[corners[(k + 1) % corners.len()].0];
            (start, if end > start { end - start } else { end + total - start })
        })
        .collect();
    let mut share: Vec<usize> =
        spans.iter().map(|&(_, length)| ((length / total * count as f64) as usize).max(1)).collect();
    while share.iter().sum::<usize>() > count {
        let k = (0..share.len()).filter(|&k| share[k] > 1).max_by_key(|&k| share[k]).unwrap();
        share[k] -= 1;
    }
    while share.iter().sum::<usize>() < count {
        let k = (0..share.len())
            .max_by(|&a, &b| {
                let lack = |k: usize| spans[k].1 / total * count as f64 - share[k] as f64;
                lack(a).total_cmp(&lack(b))
            })
            .unwrap();
        share[k] += 1;
    }
    let mut out = Vec::with_capacity(count);
    for (k, &(start, length)) in spans.iter().enumerate() {
        for j in 0..share[k] {
            let corner = if j == 0 { corners[k].1 } else { 0.0 };
            out.push(Sample { position: point_at(start + length * j as f64 / share[k] as f64), corner });
        }
    }
    out
}

/// A dense polyline of the chain, for showing it.
pub fn polyline(chain: &Chain, steps: usize) -> Vec<Vec3> {
    chain.cubics.iter().flat_map(|c| (0..steps).map(move |s| c.at(s as f64 / steps as f64))).collect()
}

fn perimeter(points: &[Vec3]) -> f64 {
    let n = points.len();
    (0..n).map(|i| (points[(i + 1) % n] - points[i]).length()).sum()
}

/// The closed polyline `ring` resampled at even steps of about `step`,
/// with between `least` and `most` points.
pub fn resample(ring: &[Vec3], step: f64, least: usize, most: usize) -> Vec<Vec3> {
    let n = ring.len();
    let total = perimeter(ring);
    if n < 2 || total.is_nan() || total <= 0.0 {
        return ring.to_vec();
    }
    let count = ((total / step.max(f64::MIN_POSITIVE)).round() as usize).clamp(least, most);
    let mut along = vec![0.0; n + 1];
    for i in 0..n {
        along[i + 1] = along[i] + (ring[(i + 1) % n] - ring[i]).length();
    }
    let mut out = Vec::with_capacity(count);
    let mut i = 0;
    for k in 0..count {
        let s = total * k as f64 / count as f64;
        while i + 1 < n && along[i + 1] <= s {
            i += 1;
        }
        let t = if along[i + 1] > along[i] { (s - along[i]) / (along[i + 1] - along[i]) } else { 0.0 };
        out.push(ring[i] + (ring[(i + 1) % n] - ring[i]) * t);
    }
    out
}

/// Fits `points` (an open run, ends included) with cubic segments, within
/// `tolerance`, the first leaving along `start` and the last arriving
/// against `end` (both pointing into the run), pushed onto `out`.
fn fit_span(points: &[Vec3], start: Vec3, end: Vec3, tolerance: f64, out: &mut Vec<Cubic>) {
    let m = points.len();
    let (p0, p3) = (points[0], points[m - 1]);
    if m <= 2 {
        let third = (p3 - p0) / 3.0;
        out.push(Cubic([p0, p0 + third, p3 - third, p3]));
        return;
    }
    let mut lengths = vec![0.0; m];
    for i in 1..m {
        lengths[i] = lengths[i - 1] + (points[i] - points[i - 1]).length();
    }
    let total = lengths[m - 1].max(f64::MIN_POSITIVE);
    let u: Vec<f64> = lengths.iter().map(|l| l / total).collect();
    let cubic = least_squares(points, &u, start, end);
    let (worst, error) = (1..m - 1)
        .map(|i| (i, (cubic.at(u[i]) - points[i]).length()))
        .fold((m / 2, 0.0), |a, b| if b.1 > a.1 { b } else { a });
    if error <= tolerance || m < 8 {
        out.push(cubic);
        return;
    }
    let middle = (points[(worst + 1).min(m - 1)] - points[worst.saturating_sub(1)]).normalize_or_zero();
    fit_span(&points[..=worst], start, -middle, tolerance, out);
    fit_span(&points[worst..], middle, end, tolerance, out);
}

/// The cubic from `points[0]` to their last, leaving along `start` and
/// arriving against `end`, whose handle lengths fit the points at the
/// parameters `u` best (Schneider's least squares).
fn least_squares(points: &[Vec3], u: &[f64], start: Vec3, end: Vec3) -> Cubic {
    let m = points.len();
    let (p0, p3) = (points[0], points[m - 1]);
    let (mut c00, mut c01, mut c11, mut x0, mut x1) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for i in 0..m {
        let t = u[i];
        let s = 1.0 - t;
        let (b0, b1, b2, b3) = (s * s * s, 3.0 * s * s * t, 3.0 * s * t * t, t * t * t);
        let a1 = start * b1;
        let a2 = end * b2;
        c00 += a1.dot(a1);
        c01 += a1.dot(a2);
        c11 += a2.dot(a2);
        let rest = points[i] - (p0 * (b0 + b1) + p3 * (b2 + b3));
        x0 += a1.dot(rest);
        x1 += a2.dot(rest);
    }
    let det = c00 * c11 - c01 * c01;
    let chord = (p3 - p0).length();
    let (mut alpha1, mut alpha2) = if det.abs() > 1e-12 * (c00 * c11).max(f64::MIN_POSITIVE) {
        ((x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det)
    } else {
        (0.0, 0.0)
    };
    let fair = |alpha: f64| alpha > 1e-6 * chord && alpha <= 2.0 * chord;
    if !fair(alpha1) || !fair(alpha2) {
        alpha1 = chord / 3.0;
        alpha2 = chord / 3.0;
    }
    Cubic([p0, p0 + start * alpha1, p3 + end * alpha2, p3])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn square(points_per_side: usize) -> Vec<Vec3> {
        let corners = [
            Vec3::new(-1.0, -1.0, 0.0),
            Vec3::new(1.0, -1.0, 0.0),
            Vec3::new(1.0, 1.0, 0.0),
            Vec3::new(-1.0, 1.0, 0.0),
        ];
        (0..4)
            .flat_map(|k| {
                let (a, b) = (corners[k], corners[(k + 1) % 4]);
                (0..points_per_side).map(move |i| a + (b - a) * (i as f64 / points_per_side as f64))
            })
            .collect()
    }

    /// A square has four corners, at right angles; a circle none.
    #[test]
    fn corners_of_a_square_and_none_on_a_circle() {
        let settings = FitSettings { scale: 0.5, ..FitSettings::default() };
        let chain = fit(&square(50), &settings);
        let corners: Vec<f64> = chain.breaks.iter().copied().filter(|&b| b > 0.0).collect();
        assert_eq!(corners.len(), 4, "{:?}", chain.breaks);
        assert!(corners.iter().all(|&b| (b - 90.0).abs() < 15.0), "{corners:?}");
        let samples = sample(&chain, 12);
        assert_eq!(samples.len(), 12);
        for s in samples.iter().filter(|s| s.corner > 0.0) {
            assert!((s.position.x.abs() - 1.0).abs() < 0.02 && (s.position.y.abs() - 1.0).abs() < 0.02, "{s:?}");
        }

        let circle: Vec<Vec3> = (0..200)
            .map(|i| {
                let a = std::f64::consts::TAU * i as f64 / 200.0;
                Vec3::new(a.cos(), a.sin(), 0.0)
            })
            .collect();
        // Even a circle a little wider than the scale.
        let chain = fit(&circle, &FitSettings { scale: 1.5, ..FitSettings::default() });
        assert!(chain.breaks.iter().all(|&b| b == 0.0), "{:?}", chain.breaks);
        for s in sample(&chain, 8) {
            assert!((s.position.length() - 1.0).abs() < 0.02, "{s:?}");
        }
    }
}
