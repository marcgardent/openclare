//! The remesh in WebAssembly, for a page that runs it in a Worker
//! (docs/WEB_REMESH.md).
//!
//! The interface is a handful of functions over the memory of the module,
//! with no binding generated. A host, in order:
//!
//! 1. `openclare_input(length)` gives where to write the OBJ file;
//! 2. `openclare_remesh(quads, preset)` reads it, remeshes, and gives a
//!    status (see [`Status`]); the presets are numbered as in [`PRESETS`];
//! 3. `openclare_output` and `openclare_output_length` give the OBJ of the
//!    result, `openclare_text` and `openclare_text_length` the report as a
//!    JSON object, or the sentence that says what failed.
//!
//! The module imports two functions, under `env`: `openclare_stage(text,
//! length)`, told each stage as it begins, and `openclare_panic(text,
//! length)`, told what a panic says before the module traps. After a trap,
//! or to stop a run, the host drops the instance and makes another.
//!
//! What a pointer gives holds until the next call of `openclare_input` or
//! `openclare_remesh`; the memory may have grown meanwhile, so a host reads
//! its buffer anew after each call.

use std::fmt::Write;

use openclare::mesh::obj;
use openclare::recorder::Shape;
use openclare::{Error, Guides, Recorder, RemeshConfig, Result, Target};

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
            Error::Numerical(_) | Error::Cancelled => Status::Numerical,
        };
        Self::failed(status, error)
    }
}

/// Remeshes the OBJ file `file`, its stages told to `stage`.
pub fn remesh(file: Vec<u8>, quads: u32, preset: u32, stage: impl FnMut(&str)) -> Outcome {
    let Some(preset) = PRESETS.get(preset as usize) else {
        return Outcome::failed(Status::InvalidSettings, format!("unknown preset {preset}"));
    };
    match remeshed(file, quads as usize, preset, stage) {
        Ok((obj, text)) => Outcome { status: Status::Done, obj, text },
        Err(error) => Outcome::of(error),
    }
}

fn remeshed(file: Vec<u8>, quads: usize, preset: &str, stage: impl FnMut(&str)) -> Result<(Vec<u8>, String)> {
    let config = RemeshConfig::preset(preset, Target::QuadCount(quads))?;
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

/// What the host calls. The exports exist in the wasm module only.
#[cfg(target_family = "wasm")]
mod exports {
    use std::cell::RefCell;

    use super::{Outcome, remesh};

    #[link(wasm_import_module = "env")]
    unsafe extern "C" {
        fn openclare_stage(text: *const u8, length: usize);
        fn openclare_panic(text: *const u8, length: usize);
    }

    thread_local! {
        static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
        static OUTCOME: RefCell<Outcome> =
            const { RefCell::new(Outcome::empty()) };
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

    /// Remeshes what was written there, and gives the number of a [`Status`].
    #[unsafe(no_mangle)]
    pub extern "C" fn openclare_remesh(quads: u32, preset: u32) -> u32 {
        std::panic::set_hook(Box::new(|panic| {
            let text = panic.to_string();
            // SAFETY: the host reads the text before it returns.
            unsafe { openclare_panic(text.as_ptr(), text.len()) }
        }));
        OUTCOME.set(Outcome::empty());
        // SAFETY: the host reads the text before it returns.
        let stage = |text: &str| unsafe { openclare_stage(text.as_ptr(), text.len()) };
        let outcome = remesh(INPUT.take(), quads, preset, stage);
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
            remesh(file(&primitives::torus(1.0, 0.4, 48, 24)), 500, 0, |stage| stages.push(stage.to_string()));
        assert_eq!(outcome.status, Status::Done, "{}", outcome.text);
        let mesh = obj::parse_obj_poly(&outcome.obj[..]).unwrap();
        assert!(mesh.faces.iter().all(|face| face.len() == 4));
        assert!(outcome.text.contains(&format!("\"faces\": {}", mesh.faces.len())), "{}", outcome.text);
        assert!(stages.iter().any(|stage| stage.contains("quantization")), "{stages:?}");
    }

    #[test]
    fn each_failure_has_its_status() {
        let cube = || file(&primitives::cube(4));
        let status = |file: Vec<u8>, quads, preset| remesh(file, quads, preset, |_| {}).status;
        assert_eq!(status(b"v 0 0 0\nf 1 2 3\n".to_vec(), 500, 0), Status::Unreadable);
        assert_eq!(status(vec![0xff, 0xfe, 0x00], 500, 0), Status::Unreadable);
        assert_eq!(status(b"v 0 0 0\n".to_vec(), 500, 0), Status::InvalidMesh);
        assert_eq!(status(b"v 0 0 0\nv 1 0 0\nv nan 1 0\nf 1 2 3\n".to_vec(), 500, 0), Status::InvalidMesh);
        assert_eq!(status(cube(), 500, 9), Status::InvalidSettings);
        assert_eq!(status(cube(), 0, 0), Status::InvalidSettings);
    }
}
