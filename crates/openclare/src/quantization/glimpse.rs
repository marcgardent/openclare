//! A look, from another thread, at the lengths a search is working on.
//!
//! The ways and the other draws are searched a few at a time, each on a
//! core of its own, and a batch can take half a minute: what is better is
//! only known once it ends. A host that shows the run meanwhile asks the
//! search under way for its lengths as they are; the search copies them at
//! its next move and goes on. Nothing it finds depends on being looked at.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

/// Shared between the search and whoever looks at it: clones are the same
/// window. The default one is never looked through, and costs nothing.
#[derive(Clone, Default)]
pub(crate) struct Glimpse(Option<Arc<Window>>);

#[derive(Default)]
struct Window {
    asked: AtomicBool,
    lengths: Mutex<Option<Vec<i64>>>,
}

impl Glimpse {
    /// A window that can be looked through.
    pub(crate) fn new() -> Self {
        Self(Some(Arc::default()))
    }

    /// Asks the search for its lengths at its next move.
    pub(crate) fn ask(&self) {
        if let Some(window) = &self.0 {
            window.asked.store(true, Ordering::Relaxed);
        }
    }

    /// Called by the search after each move: `x` copied if it was asked for.
    pub(crate) fn offer(&self, x: &[i64]) {
        let Some(window) = &self.0 else { return };
        if window.asked.swap(false, Ordering::Relaxed) {
            *window.lengths.lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(x.to_vec());
        }
    }

    /// The lengths copied since last asked, if any.
    pub(crate) fn take(&self) -> Option<Vec<i64>> {
        let window = self.0.as_ref()?;
        window.lengths.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).take()
    }
}

/// A window is how a search is watched, not what it finds: two efforts
/// that differ only by it are the same.
impl PartialEq for Glimpse {
    fn eq(&self, _: &Self) -> bool {
        true
    }
}

impl std::fmt::Debug for Glimpse {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(if self.0.is_some() { "Glimpse(open)" } else { "Glimpse(none)" })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_lengths_are_copied_once_asked_and_only_then() {
        let glimpse = Glimpse::new();
        glimpse.offer(&[1, 2]);
        assert_eq!(glimpse.take(), None);
        glimpse.ask();
        glimpse.clone().offer(&[3, 4]);
        glimpse.offer(&[5, 6]);
        assert_eq!(glimpse.take(), Some(vec![3, 4]));
        assert_eq!(glimpse.take(), None);
        let never = Glimpse::default();
        never.ask();
        never.offer(&[1]);
        assert_eq!(never.take(), None);
    }
}
