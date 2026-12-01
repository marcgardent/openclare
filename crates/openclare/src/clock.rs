//! The clock the stages are timed by.
//!
//! It is the one of the system, except on `wasm32-unknown-unknown`, which
//! has none and where reading it panics: the clock there never advances, and
//! the times reported are zero. Nothing but the reports reads it, outside
//! the slow quality, which wasm does not have.

#[cfg(not(all(target_family = "wasm", target_os = "unknown")))]
pub(crate) use std::time::Instant;

#[cfg(all(target_family = "wasm", target_os = "unknown"))]
pub(crate) use still::Instant;

#[cfg(all(target_family = "wasm", target_os = "unknown"))]
mod still {
    use std::time::Duration;

    #[derive(Clone, Copy, Debug)]
    pub(crate) struct Instant;

    impl Instant {
        pub(crate) fn now() -> Self {
            Self
        }

        pub(crate) fn elapsed(&self) -> Duration {
            Duration::ZERO
        }
    }
}
