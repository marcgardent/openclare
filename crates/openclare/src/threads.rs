//! The threads the engine computes on.
//!
//! By default, as many as the machine has: the parallel maps run on the
//! shared pool of rayon, and the pieces of a mesh, the tries made ahead, the
//! baked texels and the atlases on threads of their own. A host can set a
//! [limit](set_limit) instead, which then holds for every computation: the
//! parallel work of the engine goes to a pool of that many threads, while the
//! thread that asked for it waits. The tries made ahead (see
//! [`crate::remesher`]) need threads of their own: the pool is that much
//! smaller while they are made. So no more than the limit are at work at once
//! for one computation. What comes out is the same whatever the limit.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

/// The stack of a thread of a limited pool: that of a main thread, as the
/// pieces of a mesh may run on it, one stolen inside another.
const STACK: usize = 8 << 20;

/// 0 for none.
static LIMIT: AtomicUsize = AtomicUsize::new(0);

/// The threads of the limit that work beside the pool, not on it.
static BESIDE: AtomicUsize = AtomicUsize::new(0);

/// The pools made for the limit set, by their sizes.
static POOLS: Mutex<Vec<Arc<rayon::ThreadPool>>> = Mutex::new(Vec::new());

/// The threads the system reports.
fn available() -> usize {
    std::thread::available_parallelism().map_or(1, |count| count.get())
}

/// Bounds the threads of the work begun from now on to `threads`, and no
/// more than the machine has; 0 takes the bound away.
pub fn set_limit(threads: usize) {
    let threads = threads.min(available());
    if LIMIT.swap(threads, Ordering::Relaxed) != threads {
        // Those of the limit before end once the work under way on them has.
        POOLS.lock().unwrap_or_else(PoisonError::into_inner).clear();
    }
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

/// The size of the pool of `limit`.
fn size(limit: usize) -> usize {
    limit.saturating_sub(BESIDE.load(Ordering::Relaxed)).max(1)
}

/// How many threads a parallel map runs on.
pub(crate) fn width() -> usize {
    limit().map_or_else(rayon::current_num_threads, size).max(1)
}

/// Threads of the limit kept for work beside the pool, while this is held.
pub(crate) struct Beside(usize);

impl Beside {
    pub(crate) fn new(threads: usize) -> Self {
        BESIDE.fetch_add(threads, Ordering::Relaxed);
        Self(threads)
    }
}

impl Drop for Beside {
    fn drop(&mut self) {
        BESIDE.fetch_sub(self.0, Ordering::Relaxed);
    }
}

/// The pool of the limit set, `None` when there is none, or when no pool can
/// be made (the shared one is then used).
pub(crate) fn pool() -> Option<Arc<rayon::ThreadPool>> {
    let size = size(limit()?);
    let mut pools = POOLS.lock().unwrap_or_else(PoisonError::into_inner);
    if let Some(pool) = pools.iter().find(|pool| pool.current_num_threads() == size) {
        return Some(Arc::clone(pool));
    }
    let builder = rayon::ThreadPoolBuilder::new().num_threads(size).stack_size(STACK);
    let pool = builder.thread_name(|index| format!("openclare-{index}")).build().ok().map(Arc::new)?;
    pools.push(Arc::clone(&pool));
    Some(pool)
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
