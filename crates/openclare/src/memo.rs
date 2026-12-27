//! What was made last, kept for whoever asks for the same again.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

/// How many more than one each [`Memo`] keeps, for the [`Room`]s held.
static MORE: AtomicUsize = AtomicUsize::new(0);

/// The last things made of a kind, by what tells one from another. One only,
/// as they are large, unless [`Room`] is made for more.
pub(crate) struct Memo<K, V>(Mutex<Vec<(K, Arc<V>)>>);

impl<K: PartialEq, V> Memo<K, V> {
    pub(crate) const fn new() -> Self {
        Self(Mutex::new(Vec::new()))
    }

    fn kept(&self) -> MutexGuard<'_, Vec<(K, Arc<V>)>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub(crate) fn get(&self, key: &K) -> Option<Arc<V>> {
        self.find(|known| known == key)
    }

    /// The first kept with a key as `wanted`.
    pub(crate) fn find(&self, wanted: impl Fn(&K) -> bool) -> Option<Arc<V>> {
        self.kept().iter().find(|(key, _)| wanted(key)).map(|(_, made)| Arc::clone(made))
    }

    /// The oldest go, for one more to be made: two are not held at once
    /// longer than need be.
    pub(crate) fn make_way(&self) {
        let mut kept = self.kept();
        let most = MORE.load(Ordering::Relaxed);
        let over = kept.len().saturating_sub(most);
        kept.drain(..over);
    }

    pub(crate) fn keep(&self, key: K, made: Arc<V>) {
        self.make_way();
        self.kept().push((key, made));
    }

    /// Those there is no more room for go, the last made first: the oldest
    /// is of the work mesh a run begins with, as the next run on the shape
    /// will.
    pub(crate) fn shrink(&self) {
        let most = 1 + MORE.load(Ordering::Relaxed);
        self.kept().truncate(most);
    }
}

/// Room for `0` more in every [`Memo`] while it is held: for tries of a run
/// made side by side on as many work meshes, which would otherwise take from
/// one another what they come back to. To be held once the run has made what
/// it begins with, which takes the place of what is of another shape; whoever
/// holds one shrinks the memos after it.
pub(crate) struct Room(usize);

impl Room {
    pub(crate) fn for_more(count: usize) -> Self {
        MORE.fetch_add(count, Ordering::Relaxed);
        Self(count)
    }
}

impl Drop for Room {
    fn drop(&mut self) {
        MORE.fetch_sub(self.0, Ordering::Relaxed);
    }
}
