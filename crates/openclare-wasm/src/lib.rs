//! The remesh in WebAssembly, for a page that runs it in a Worker
//! (docs/WEB_REMESH.md).
//!
//! The interface is a handful of functions over the memory of the module,
//! with no binding generated. A host, in order:
//!
//! 1. `openclare_input(length)` gives where to write the OBJ file;
//! 2. `openclare_remesh(quads, preset, adaptivity)` reads it, remeshes, and
//!    gives a status (see [`Status`]); the presets are numbered as in
//!    [`PRESETS`], the adaptivity goes from 0 to 1, NaN for the preset's own;
//! 3. `openclare_output` and `openclare_output_length` give the OBJ of the
//!    result, `openclare_text` and `openclare_text_length` the report as a
//!    JSON object, or the sentence that says what failed.
//!
//! A Blender file is read by the same module: `openclare_blend`, after
//! `openclare_input`, gives a status and, as the text, the objects of the file;
//! `openclare_blend_mesh(index)` then gives one of them, or all of them, as an
//! OBJ (the output), which a host hands back to `openclare_input`.
//!
//! The module imports two functions, under `env`: `openclare_stage(text,
//! length)`, told each stage as it begins, and `openclare_panic(text,
//! length)`, told what a panic says before the module traps. After a trap,
//! or to stop a run, the host drops the instance and makes another.
//!
//! What a pointer gives holds until the next call of `openclare_input` or
//! `openclare_remesh`; the memory may have grown meanwhile, so a host reads
//! its buffer anew after each call.

#![cfg_attr(all(target_family = "wasm", target_feature = "atomics"), feature(thread_local))]

use std::fmt::Write;

use openclare::math::Vec3;
use openclare::mesh::obj;
use openclare::recorder::Shape;
use openclare::{Error, Guides, Recorder, RemeshConfig, Result, Target};
use openclare_blend::Blend;

/// Most states the closing of the loops of a piece scans in the module
/// (`RemeshConfig::closing_work`): Pablo, Blade's parrot, at 1857 quads,
/// takes 25 s on one native thread with it and 360 s without, its spiral
/// loop edges 10.4 % instead of 4.6 % (11.6 % with no loop closed).
pub const CLOSING_WORK: u64 = 300_000_000;

/// The presets of the page, by their number.
pub const PRESETS: [&str; 2] = ["organic", "hard-surface"];

/// How a run ended.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u32)]
pub enum Status {
    Done = 0,
    /// The file could not be read.
    Unreadable = 1,
    /// The mesh it holds cannot be worked on, or is empty.
    InvalidMesh = 2,
    /// The number of quads or the preset.
    InvalidSettings = 3,
    /// A step of the computation did not complete.
    Numerical = 4,
}

/// What a run leaves behind.
#[derive(Debug)]
pub struct Outcome {
    pub status: Status,
    /// The OBJ of the result, empty if there is none.
    pub obj: Vec<u8>,
    /// The report, or what failed.
    pub text: String,
}

impl Outcome {
    #[cfg(target_family = "wasm")]
    const fn empty() -> Self {
        Self { status: Status::Done, obj: Vec::new(), text: String::new() }
    }

    fn failed(status: Status, text: impl ToString) -> Self {
        Self { status, obj: Vec::new(), text: text.to_string() }
    }

    fn of(error: Error) -> Self {
        let status = match error {
            Error::Parse { .. } | Error::Io(_) => Status::Unreadable,
            Error::InvalidMesh(_) => Status::InvalidMesh,
            Error::InvalidParams(_) => Status::InvalidSettings,
            // No curve is given here: a curve let go cannot happen, but is a step
            // that did not complete if it ever does.
            Error::Numerical(_) | Error::Cancelled | Error::CurveLetGo { .. } => Status::Numerical,
        };
        Self::failed(status, error)
    }
}

/// Remeshes the OBJ file `file`, its stages told to `stage`; `adaptivity` is
/// that of the preset unless given.
pub fn remesh(file: Vec<u8>, quads: u32, preset: u32, adaptivity: Option<f64>, stage: impl FnMut(&str)) -> Outcome {
    let Some(preset) = PRESETS.get(preset as usize) else {
        return Outcome::failed(Status::InvalidSettings, format!("unknown preset {preset}"));
    };
    match remeshed(file, quads as usize, preset, adaptivity, stage) {
        Ok((obj, text)) => Outcome { status: Status::Done, obj, text },
        Err(error) => Outcome::of(error),
    }
}

fn remeshed(
    file: Vec<u8>,
    quads: usize,
    preset: &str,
    adaptivity: Option<f64>,
    stage: impl FnMut(&str),
) -> Result<(Vec<u8>, String)> {
    let mut config = RemeshConfig::preset(preset, Target::QuadCount(quads))?;
    // On one thread of a page, the closing of the loops is bounded: past it,
    // the loops closed within it, or the plain lengths (more spirals).
    config.closing_work = CLOSING_WORK * rayon::current_num_threads() as u64;
    if let Some(adaptivity) = adaptivity {
        config.adaptivity = adaptivity;
        config.validate()?;
    }
    let input = obj::parse_obj(&file[..])?;
    // The text of a large file weighs as much as the mesh: not kept.
    drop(file);
    input.validate()?;

    let (mesh, report) = config.remesh_recorded(&input, &Guides::default(), &mut Stages(stage))?;

    let mut text = String::new();
    let _ = write!(
        text,
        "{{\"triangles\": {}, \"vertices\": {}, \"faces\": {}, \"poles\": {}, \"pieces\": {}, \
         \"pieces_fell_back\": {}, \"pieces_failed\": {}, \"fell_back\": {}}}",
        input.triangles.len(),
        mesh.positions.len(),
        mesh.faces.len(),
        report.poles.len(),
        report.pieces,
        report.pieces_fell_back,
        report.pieces_failed,
        report.fell_back,
    );
    let mut obj = Vec::new();
    obj::write_obj(&mut obj, &mesh.positions, mesh.faces.iter().map(Vec::as_slice))?;
    Ok((obj, text))
}

/// The index that stands for all the objects of a Blender file.
pub const ALL: u32 = u32::MAX;

/// The objects of a Blender file, and what is said of them: a JSON object.
pub fn objects(blend: &Blend) -> String {
    let objects: Vec<String> = blend
        .objects()
        .iter()
        .map(|object| {
            format!(
                "{{\"name\": {}, \"vertices\": {}, \"faces\": {}, \"triangles\": {}, \"modifiers\": {}}}",
                quoted(&object.name),
                object.vertices,
                object.faces,
                object.triangles,
                object.modifiers
            )
        })
        .collect();
    format!("{{\"linked\": {}, \"objects\": [{}]}}", blend.linked(), objects.join(", "))
}

/// A text as JSON has it.
fn quoted(text: &str) -> String {
    let mut quoted = String::from("\"");
    for character in text.chars() {
        match character {
            '"' | '\\' => quoted.extend(['\\', character]),
            '\0'..='\x1f' => {
                let _ = write!(quoted, "\\u{:04x}", character as u32);
            }
            _ => quoted.push(character),
        }
    }
    quoted + "\""
}

/// An object of a Blender file, or [`ALL`] of them, as an OBJ: Y up, as
/// Blender writes an OBJ, for it to come back to its place.
pub fn blend_mesh(blend: &Blend, index: u32) -> Outcome {
    let chosen = match index {
        ALL => blend.objects(),
        _ => blend.objects().get(index as usize).map_or(&[][..], std::slice::from_ref),
    };
    let mut positions = Vec::new();
    let mut faces: Vec<Vec<u32>> = Vec::new();
    for object in chosen {
        let mesh = match blend.mesh(object) {
            Ok(mesh) => mesh,
            Err(error) => return Outcome::failed(Status::Unreadable, format!("{}: {error}", object.name)),
        };
        let first = positions.len() as u32;
        positions.extend(mesh.positions.iter().map(|&[x, y, z]| Vec3::new(x, z, -y)));
        faces.extend(mesh.faces.into_iter().map(|face| face.into_iter().map(|vertex| vertex + first).collect()));
    }
    let mut obj = Vec::new();
    match obj::write_obj(&mut obj, &positions, faces.iter().map(Vec::as_slice)) {
        Ok(()) => Outcome { status: Status::Done, obj, text: String::new() },
        Err(error) => Outcome::of(error),
    }
}

/// Follows a run by the names of its stages, and keeps nothing.
struct Stages<F>(F);

impl<F: FnMut(&str)> Recorder for Stages<F> {
    fn is_listening(&self) -> bool {
        false
    }

    fn record(&mut self, _: &str, _: Shape<'_>) {}

    fn begin(&mut self, stage: &str) -> Result<()> {
        (self.0)(stage);
        Ok(())
    }
}

#[cfg(all(target_family = "wasm", target_feature = "atomics"))]
mod alloc;

#[cfg(all(target_family = "wasm", target_feature = "atomics"))]
#[global_allocator]
static ALLOCATOR: alloc::Cached = alloc::Cached;

/// The threads of the module built with atomics (`openclare_wasm_threads.wasm`,
/// docs/WEB_REMESH.md): rayon's, each run by a Worker of the host on the same
/// memory. The host calls `openclare_threads(count)` once, before any run;
/// for each thread the module asks it, through `openclare_spawn(job, stack,
/// tls)`, for a Worker that instantiates the module on the same memory, sets
/// its `__stack_pointer` to `stack`, calls `__wasm_init_tls(tls)`, then
/// `openclare_thread(job)`, which does not return.
#[cfg(all(target_family = "wasm", target_feature = "atomics"))]
mod threads {
    use std::alloc::{Layout, alloc};

    #[link(wasm_import_module = "env")]
    unsafe extern "C" {
        fn openclare_spawn(job: usize, stack: usize, tls: usize);
        /// The size and the alignment of the thread-local block, which the
        /// host reads from the exports `__tls_size` and `__tls_align`.
        fn openclare_tls_size() -> usize;
        fn openclare_tls_align() -> usize;
    }

    /// The stack of each thread: wasm has no guard page, a stack overrun
    /// writes over the heap, so it is ample.
    const STACK: usize = 4 << 20;

    /// Starts `count` threads for rayon, once: the number of its threads.
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_threads(count: u32) -> u32 {
        let _ = rayon::ThreadPoolBuilder::new()
            .num_threads(count.max(1) as usize)
            .spawn_handler(|thread| {
                // SAFETY: sizes are those of the module, never zero for the
                // stack; what is allocated lives as long as the thread, which
                // lives as long as the instance.
                unsafe {
                    let stack = alloc(Layout::from_size_align(STACK, 16).expect("a stack layout"));
                    let tls_layout = Layout::from_size_align(openclare_tls_size().max(1), openclare_tls_align().max(1))
                        .expect("the layout of the thread-local block");
                    let tls = alloc(tls_layout);
                    if stack.is_null() || tls.is_null() {
                        return Err(std::io::Error::other("no memory for a thread"));
                    }
                    let job = Box::into_raw(Box::new(thread));
                    openclare_spawn(job as usize, stack as usize + STACK, tls as usize);
                }
                Ok(())
            })
            .build_global();
        rayon::current_num_threads() as u32
    }

    /// Runs a thread of rayon in a Worker of the host: does not return.
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_thread(job: usize) {
        // SAFETY: `job` is a thread given once to `openclare_spawn` above.
        let thread = unsafe { Box::from_raw(job as *mut rayon::ThreadBuilder) };
        thread.run();
    }
}

/// What the host calls. The exports exist in the wasm module only.
#[cfg(target_family = "wasm")]
mod exports {
    use std::cell::RefCell;

    use openclare_blend::Blend;

    use super::{Outcome, Status, blend_mesh, objects, remesh};

    #[link(wasm_import_module = "env")]
    unsafe extern "C" {
        fn openclare_stage(text: *const u8, length: usize);
        fn openclare_panic(text: *const u8, length: usize);
    }

    thread_local! {
        static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
        static OUTCOME: RefCell<Outcome> =
            const { RefCell::new(Outcome::empty()) };
        static BLEND: RefCell<Option<Blend>> = const { RefCell::new(None) };
    }

    /// Where to write a file of `length` bytes. Drops the run before.
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_input(length: usize) -> *mut u8 {
        OUTCOME.set(Outcome::empty());
        INPUT.with_borrow_mut(|input| {
            *input = Vec::new();
            input.resize(length, 0);
            input.as_mut_ptr()
        })
    }

    fn tell_panics() {
        std::panic::set_hook(Box::new(|panic| {
            let text = panic.to_string();
            // SAFETY: the host reads the text before it returns.
            unsafe { openclare_panic(text.as_ptr(), text.len()) }
        }));
    }

    /// Reads what was written there as a Blender file: the objects, as the text.
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_blend() -> u32 {
        tell_panics();
        let (blend, outcome) = match Blend::open(INPUT.take()) {
            Ok(blend) => {
                let text = objects(&blend);
                (Some(blend), Outcome { text, ..Outcome::empty() })
            }
            Err(error) => (None, Outcome::failed(Status::Unreadable, error)),
        };
        let status = outcome.status as u32;
        BLEND.set(blend);
        OUTCOME.set(outcome);
        status
    }

    /// The OBJ of an object of that Blender file, or of all.
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_blend_mesh(index: u32) -> u32 {
        let outcome = BLEND.with_borrow(|blend| match blend {
            Some(blend) => blend_mesh(blend, index),
            None => Outcome::failed(Status::InvalidSettings, "no Blender file was read"),
        });
        let status = outcome.status as u32;
        OUTCOME.set(outcome);
        status
    }

    /// Remeshes what was written there, and gives the number of a [`Status`].
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_remesh(quads: u32, preset: u32, adaptivity: f64) -> u32 {
        tell_panics();
        BLEND.set(None);
        OUTCOME.set(Outcome::empty());
        // SAFETY: the host reads the text before it returns.
        let stage = |text: &str| unsafe { openclare_stage(text.as_ptr(), text.len()) };
        let outcome = remesh(INPUT.take(), quads, preset, (!adaptivity.is_nan()).then_some(adaptivity), stage);
        let status = outcome.status as u32;
        OUTCOME.set(outcome);
        status
    }

    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_output() -> *const u8 {
        OUTCOME.with_borrow(|outcome| outcome.obj.as_ptr())
    }

    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_output_length() -> usize {
        OUTCOME.with_borrow(|outcome| outcome.obj.len())
    }

    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_text() -> *const u8 {
        OUTCOME.with_borrow(|outcome| outcome.text.as_ptr())
    }

    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_text_length() -> usize {
        OUTCOME.with_borrow(|outcome| outcome.text.len())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use openclare::mesh::primitives;

    fn file(mesh: &openclare::TriMesh) -> Vec<u8> {
        let mut text = Vec::new();
        obj::write_obj(&mut text, &mesh.positions, mesh.triangles.iter().map(|t| t.as_slice())).unwrap();
        text
    }

    #[test]
    fn a_torus_comes_out_in_quads_with_its_stages_told() {
        let mut stages = Vec::new();
        let outcome =
            remesh(file(&primitives::torus(1.0, 0.4, 48, 24)), 500, 0, None, |stage| stages.push(stage.to_string()));
        assert_eq!(outcome.status, Status::Done, "{}", outcome.text);
        let mesh = obj::parse_obj_poly(&outcome.obj[..]).unwrap();
        assert!(mesh.faces.iter().all(|face| face.len() == 4));
        assert!(outcome.text.contains(&format!("\"faces\": {}", mesh.faces.len())), "{}", outcome.text);
        assert!(stages.iter().any(|stage| stage.contains("quantization")), "{stages:?}");
    }

    #[test]
    fn a_blender_file_comes_out_as_an_obj() {
        let file = include_bytes!("../../openclare-blend/tests/data/scene-5.2.blend");
        let blend = Blend::open(file.to_vec()).unwrap();
        let text = objects(&blend);
        assert!(text.contains("\"name\": \"XYZ é\", \"vertices\": 8, \"faces\": 7, \"triangles\": 12"), "{text}");
        let one = obj::parse_obj_poly(&blend_mesh(&blend, 0).obj[..]).unwrap();
        assert_eq!((one.positions.len(), one.faces.len()), (8, 7));
        // Y up: the height of the scene is the y of the OBJ.
        let height = blend.mesh(&blend.objects()[0]).unwrap().positions[3][2];
        assert_eq!(one.positions[3].y, height);
        let all = obj::parse_obj_poly(&blend_mesh(&blend, ALL).obj[..]).unwrap();
        assert_eq!((all.positions.len(), all.faces.len()), (64, 56));
        assert_eq!(quoted("a\"b\\c\n"), "\"a\\\"b\\\\c\\u000a\"");
    }

    /// An egg bends at its tips: the more the quads adapt, the smaller they are
    /// there beside those of its middle.
    #[test]
    fn the_adaptivity_is_heard() {
        let mut egg = primitives::icosphere(4);
        egg.positions.iter_mut().for_each(|p| p.x *= 3.0);
        let tips_to_middle = |adaptivity| {
            let outcome = remesh(file(&egg), 800, 0, Some(adaptivity), |_| {});
            assert_eq!(outcome.status, Status::Done, "{}", outcome.text);
            let mesh = obj::parse_obj_poly(&outcome.obj[..]).unwrap();
            // The mean area of the faces whose centre is at `x`, in absolute value.
            let area = |x: std::ops::Range<f64>| {
                let areas: Vec<f64> = mesh
                    .faces
                    .iter()
                    .map(|face| face.iter().map(|&v| mesh.positions[v as usize]).collect::<Vec<_>>())
                    .filter(|corners| {
                        x.contains(&(corners.iter().map(|p| p.x).sum::<f64>() / corners.len() as f64).abs())
                    })
                    .map(|p| (p[2] - p[0]).cross(p[3] - p[1]).length() / 2.0)
                    .collect();
                assert!(!areas.is_empty());
                areas.iter().sum::<f64>() / areas.len() as f64
            };
            area(2.5..9.0) / area(0.0..1.0)
        };
        let (even, adapted) = (tips_to_middle(0.0), tips_to_middle(1.0));
        assert!(adapted < even, "{even} without, {adapted} with");
        assert_eq!(remesh(file(&egg), 800, 0, Some(1.5), |_| {}).status, Status::InvalidSettings);
    }

    #[test]
    fn each_failure_has_its_status() {
        let cube = || file(&primitives::cube(4));
        let status = |file: Vec<u8>, quads, preset| remesh(file, quads, preset, None, |_| {}).status;
        assert_eq!(status(b"v 0 0 0\nf 1 2 3\n".to_vec(), 500, 0), Status::Unreadable);
        assert_eq!(status(vec![0xff, 0xfe, 0x00], 500, 0), Status::Unreadable);
        assert_eq!(status(b"v 0 0 0\n".to_vec(), 500, 0), Status::InvalidMesh);
        assert_eq!(status(b"v 0 0 0\nv 1 0 0\nv nan 1 0\nf 1 2 3\n".to_vec(), 500, 0), Status::InvalidMesh);
        assert_eq!(status(cube(), 500, 9), Status::InvalidSettings);
        assert_eq!(status(cube(), 0, 0), Status::InvalidSettings);
    }
}
