//! A host's wish that a run end soon with what it has found so far.
//!
//! A run spends most of its time improving an answer it already has: the
//! quantization closes the loops round the parts of the shape after it has
//! whole lengths for every arc. A host that cannot wait any longer sets a
//! [`Hurry`]; the searches that improve stop at their next step, the best
//! lengths found so far are kept, and the rest of the chain runs as for a
//! draft (no tries again). That is not cancelling: the run still ends with a
//! mesh.

use std::fmt;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

/// Shared between the host and every thread of a run: clones are the same
/// token. The default one is never set.
#[derive(Clone, Default)]
pub struct Hurry(Option<Arc<AtomicBool>>);

impl Hurry {
    /// A token that can be set.
    pub fn new() -> Self {
        Self(Some(Arc::new(AtomicBool::new(false))))
    }

    /// From now on, the run ends as soon as it has a mesh to give.
    pub fn set(&self) {
        if let Some(flag) = &self.0 {
            flag.store(true, Ordering::Relaxed);
        }
    }

    pub fn is_set(&self) -> bool {
        self.0.as_ref().is_some_and(|flag| flag.load(Ordering::Relaxed))
    }
}

/// A token is how a run is driven, not what it is asked for: two settings
/// that differ only by it are the same settings.
impl PartialEq for Hurry {
    fn eq(&self, _: &Self) -> bool {
        true
    }
}

impl fmt::Debug for Hurry {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Hurry({})", if self.is_set() { "set" } else { "not set" })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clones_share_the_wish_and_the_default_never_has_it() {
        let hurry = Hurry::new();
        let clone = hurry.clone();
        assert!(!clone.is_set());
        hurry.set();
        assert!(clone.is_set());
        let never = Hurry::default();
        never.set();
        assert!(!never.is_set());
    }
}
