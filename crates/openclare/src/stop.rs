//! A host's wish that a computation be dropped.
//!
//! Some computations have no stages to be told of, as the chain has
//! ([`crate::Recorder::begin`]), and take minutes on a big mesh: a host that
//! no longer wants what they make sets a [`Stop`]. They look at it as they
//! go, in every long loop, and end soon with [`crate::Error::Cancelled`].
//! Unlike a [`crate::hurry::Hurry`], nothing is made.

use std::fmt;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use crate::error::{Error, Result};

/// Shared between the host and every thread of a computation: clones are
/// the same token. The default one is never set.
#[derive(Clone, Default)]
pub struct Stop(Option<Arc<AtomicBool>>);

impl Stop {
    /// A token that can be set.
    pub fn new() -> Self {
        Self(Some(Arc::new(AtomicBool::new(false))))
    }

    /// From now on, what is computed is no longer wanted.
    pub fn set(&self) {
        if let Some(flag) = &self.0 {
            flag.store(true, Ordering::Relaxed);
        }
    }

    pub fn is_set(&self) -> bool {
        self.0.as_ref().is_some_and(|flag| flag.load(Ordering::Relaxed))
    }

    /// An error once it is set: what was computed until then is incomplete.
    pub fn check(&self) -> Result<()> {
        if self.is_set() { Err(Error::Cancelled) } else { Ok(()) }
    }
}

impl fmt::Debug for Stop {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Stop({})", if self.is_set() { "set" } else { "not set" })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clones_share_the_wish_and_the_default_never_has_it() {
        let stop = Stop::new();
        let clone = stop.clone();
        assert!(clone.check().is_ok());
        stop.set();
        assert!(matches!(clone.check(), Err(Error::Cancelled)));
        let never = Stop::default();
        never.set();
        assert!(never.check().is_ok());
    }
}
