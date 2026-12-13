//! Directions of the stacks of planes.

use openclare::math::Vec3;

/// `count` unit directions spread evenly over the upper half sphere, by a
/// Fibonacci spiral. A direction and its opposite give the same planes, so
/// half the sphere is enough. Pseudo-random rather than random: the spread
/// has no holes nor clumps, and every run gets the same directions.
pub fn fibonacci_hemisphere(count: usize) -> Vec<Vec3> {
    let golden = std::f64::consts::PI * (3.0 - 5f64.sqrt());
    (0..count)
        .map(|i| {
            let i = i as f64 + 0.5;
            let z = 1.0 - i / count as f64;
            let r = (1.0 - z * z).max(0.0).sqrt();
            let phi = i * golden;
            Vec3::new(r * phi.cos(), r * phi.sin(), z)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unit_and_upper() {
        for d in fibonacci_hemisphere(64) {
            assert!((d.length() - 1.0).abs() < 1e-12);
            assert!(d.z > 0.0);
        }
    }

    /// Every direction of the half sphere is within a few degrees of one of
    /// them (a direction and its opposite counted as one).
    #[test]
    fn covers_the_half_sphere() {
        let ds = fibonacci_hemisphere(64);
        let probes = fibonacci_hemisphere(5000);
        let worst = probes
            .iter()
            .map(|p| ds.iter().map(|d| p.dot(*d).abs()).fold(0.0, f64::max).min(1.0).acos().to_degrees())
            .fold(0.0, f64::max);
        assert!(worst < 15.0, "a direction {worst:.1}° away from all 64");
    }
}
