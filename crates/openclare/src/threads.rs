//! The threads the engine computes on.
//!
//! By default, as many as the machine has: the parallel maps run on the
//! shared pool of rayon, and the pieces of a mesh, the tries made ahead, the
//! baked texels and the atlases on threads of their own. A host can set a
//! [limit](set_limit) instead, which then holds for every computation: all
//! the work of the engine goes to a pool of that many threads, while the
//! thread that asked for it waits. So no more than that many threads are at
//! work at once for one computation, at the price of the tries made ahead
//! (see [`crate::remesher`]), which need a thread of their own. What comes
//! out is the same whatever the limit.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

/// The stack of a thread of a limited pool: that of a main thread, as the
/// pieces of a mesh may run on it, one stolen inside another.
const STACK: usize = 8 << 20;

/// 0 for none.
static LIMIT: AtomicUsize = AtomicUsize::new(0);

/// The pool of the limit last used.
static POOL: Mutex<Option<Arc<rayon::ThreadPool>>> = Mutex::new(None);

/// The threads the system reports.
fn available() -> usize {
    std::thread::available_parallelism().map_or(1, |count| count.get())
}

/// Bounds the threads of the work begun from now on to `threads`, and no
/// more than the machine has; 0 takes the bound away.
pub fn set_limit(threads: usize) {
    LIMIT.store(threads.min(available()), Ordering::Relaxed);
}

/// The limit set by the host, `None` when there is none.
pub(crate) fn limit() -> Option<usize> {
    Some(LIMIT.load(Ordering::Relaxed)).filter(|&limit| limit > 0)
}

/// How many threads the work may be shared between: the limit of the host,
/// else what `OPENCLARE_THREADS` says, else as many as the machine has.
pub(crate) fn count() -> usize {
    let asked = || std::env::var("OPENCLARE_THREADS").ok().and_then(|text| text.parse::<usize>().ok());
    limit().or_else(asked).unwrap_or_else(available).max(1)
}

/// How many threads a parallel map runs on.
pub(crate) fn width() -> usize {
    limit().unwrap_or_else(rayon::current_num_threads).max(1)
}

/// The pool of the limit set, `None` when there is none, or when no pool can
/// be made (the shared one is then used).
pub(crate) fn pool() -> Option<Arc<rayon::ThreadPool>> {
    let limit = limit()?;
    let mut kept = POOL.lock().unwrap_or_else(PoisonError::into_inner);
    if kept.as_ref().is_none_or(|pool| pool.current_num_threads() != limit) {
        // The one before ends once the work under way on it has.
        let builder = rayon::ThreadPoolBuilder::new().num_threads(limit).stack_size(STACK);
        *kept = builder.thread_name(|index| format!("openclare-{index}")).build().ok().map(Arc::new);
    }
    kept.clone()
}

/// `work`, with its parallel maps on the threads allowed. Every use of rayon
/// by the engine goes through this, or through [`pool`]: with a limit, what
/// does not would run on the shared pool, past it.
pub fn pooled<R: Send>(work: impl FnOnce() -> R + Send) -> R {
    // From a thread of a pool, the maps already stay on that pool.
    if rayon::current_thread_index().is_some() {
        return work();
    }
    match pool() {
        Some(pool) => pool.install(work),
        None => work(),
    }
}
