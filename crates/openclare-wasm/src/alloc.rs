//! The allocator of the module built with threads. The standard library's,
//! on wasm with atomics, takes one lock for the whole memory, spun on while
//! another thread holds it: with four threads that allocate, most of their
//! time went to waiting. Here small blocks come from a cache of the thread
//! that asks: freed blocks are kept by size, in lists of the thread that
//! frees them, and fresh ones are cut from large pieces taken under the lock
//! a few at a time. A list grown long gives half its blocks to a list shared
//! by all threads, which a thread takes from before cutting new ones: what a
//! thread frees of another's blocks is not kept from the others. Large
//! blocks go to the standard library's allocator as before.

use std::alloc::{GlobalAlloc, Layout, System};
use std::ptr::null_mut;
use std::sync::Mutex;

/// The sizes of the small blocks: 16 bytes to 4 KiB, by powers of two.
const CLASSES: usize = 9;
const SMALLEST: usize = 16;
/// How much is cut into blocks at a time.
const PIECE: usize = 64 << 10;
/// How many free blocks a thread keeps of one size before giving half away.
const KEPT: usize = 512;

/// A free block: the next in its list is written in it.
struct Free {
    next: *mut Free,
}

#[derive(Clone, Copy)]
struct List {
    head: *mut Free,
    count: usize,
}

impl List {
    const EMPTY: List = List { head: null_mut(), count: 0 };

    unsafe fn push(&mut self, block: *mut u8) {
        let free = block.cast::<Free>();
        unsafe { (*free).next = self.head };
        self.head = free;
        self.count += 1;
    }

    unsafe fn pop(&mut self) -> *mut u8 {
        let free = self.head;
        if free.is_null() {
            return null_mut();
        }
        self.head = unsafe { (*free).next };
        self.count -= 1;
        free.cast()
    }
}

/// The blocks of each size every thread may take, given away by the others.
/// Nothing is allocated while it is held.
struct Shared([List; CLASSES]);

// SAFETY: the blocks are plain memory, owned by whoever holds the list.
unsafe impl Send for Shared {}

static SHARED: Mutex<Shared> = Mutex::new(Shared([List::EMPTY; CLASSES]));

#[thread_local]
static mut CACHE: [List; CLASSES] = [List::EMPTY; CLASSES];

fn class_of(layout: &Layout) -> Option<usize> {
    let size = layout.size().max(layout.align()).max(SMALLEST);
    let class = size.next_power_of_two().trailing_zeros() as usize - SMALLEST.trailing_zeros() as usize;
    (class < CLASSES).then_some(class)
}

const fn size_of_class(class: usize) -> usize {
    SMALLEST << class
}

pub struct Cached;

unsafe impl GlobalAlloc for Cached {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let Some(class) = class_of(&layout) else { return unsafe { System.alloc(layout) } };
        // SAFETY: the cache is this thread's own.
        let cache = unsafe { &mut *(&raw mut CACHE) };
        let block = unsafe { cache[class].pop() };
        if !block.is_null() {
            return block;
        }
        // Blocks given away by a thread, else a fresh piece cut into blocks.
        if let Ok(mut shared) = SHARED.lock() {
            for _ in 0..KEPT {
                let block = unsafe { shared.0[class].pop() };
                if block.is_null() {
                    break;
                }
                unsafe { cache[class].push(block) };
            }
        }
        let block = unsafe { cache[class].pop() };
        if !block.is_null() {
            return block;
        }
        let size = size_of_class(class);
        let piece = unsafe { System.alloc(Layout::from_size_align_unchecked(PIECE, size.min(PIECE))) };
        if piece.is_null() {
            return null_mut();
        }
        for k in (1..PIECE / size).rev() {
            unsafe { cache[class].push(piece.add(k * size)) };
        }
        piece
    }

    unsafe fn dealloc(&self, block: *mut u8, layout: Layout) {
        let Some(class) = class_of(&layout) else { return unsafe { System.dealloc(block, layout) } };
        // SAFETY: the cache is this thread's own.
        let cache = unsafe { &mut *(&raw mut CACHE) };
        unsafe { cache[class].push(block) };
        if cache[class].count >= 2 * KEPT
            && let Ok(mut shared) = SHARED.lock()
        {
            for _ in 0..KEPT {
                unsafe { shared.0[class].push(cache[class].pop()) };
            }
        }
    }
}
