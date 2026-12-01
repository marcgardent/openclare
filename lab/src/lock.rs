//! One lab at a time (SPEC.md, §8.6): the process that writes holds an
//! exclusive `flock` on `<lab>/service.lock`, and the one that moves
//! processes between processors holds another, one per machine and user. The
//! kernel drops both when the process ends, however it ends; the file stays
//! and says who held it last.

use std::fs::{File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::time::Duration;

use nix::errno::Errno;
use nix::fcntl::{Flock, FlockArg};

use crate::home::Places;

/// A reader of `holder` holds the lock for an instant: a start tries again.
const TRIES: u32 = 5;
const PAUSE: Duration = Duration::from_millis(40);

/// The locks of this process, held as long as this lives.
pub struct Held {
    _folder: Flock<File>,
    _processors: Option<Flock<File>>,
}

/// The lock of a data folder.
pub fn folder_lock(places: &Places) -> PathBuf {
    places.data.join("service.lock")
}

/// The lock of the machine's processors, whatever the data folder.
pub fn processors_lock() -> PathBuf {
    match std::env::var_os("XDG_RUNTIME_DIR").map(PathBuf::from).filter(|folder| folder.is_dir()) {
        Some(folder) => folder.join("openclare-lab.lock"),
        None => std::env::temp_dir().join(format!("openclare-lab-{}.lock", nix::unistd::getuid())),
    }
}

/// Takes the folder, and the processors too when `computes`; the error says
/// which process holds what.
pub fn take(places: &Places, what: &str, computes: bool) -> Result<Held, String> {
    std::fs::create_dir_all(&places.data).map_err(|error| format!("{}: {error}", places.data.display()))?;
    let folder = lock(&folder_lock(places), what)
        .map_err(|refused| refused.text(&format!("the folder {}", places.data.display())))?;
    let processors = if computes {
        Some(lock(&processors_lock(), what).map_err(|refused| refused.text("the job processors of this machine"))?)
    } else {
        None
    };
    Ok(Held { _folder: folder, _processors: processors })
}

/// Who holds the folder now, if anyone.
pub fn holder(places: &Places) -> Option<String> {
    let path = folder_lock(places);
    let file = File::open(&path).ok()?;
    match Flock::lock(file, FlockArg::LockSharedNonblock) {
        Ok(_) => None,
        Err(_) => Some(said(&path)),
    }
}

#[derive(Debug)]
enum Refused {
    Held(String),
    Broken(String),
}

impl Refused {
    fn text(self, thing: &str) -> String {
        match self {
            Refused::Held(by) => format!("another lab holds {thing}: {by}. Nothing was done."),
            Refused::Broken(error) => error,
        }
    }
}

/// Locks `path` and writes this process in it, the file kept on release.
fn lock(path: &Path, what: &str) -> Result<Flock<File>, Refused> {
    let broken = |error: &dyn std::fmt::Display| Refused::Broken(format!("{}: {error}", path.display()));
    let mut file = OpenOptions::new()
        .create(true)
        .truncate(false)
        .read(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .map_err(|error| broken(&error))?;
    let mut tries = 0;
    let mut held = loop {
        match Flock::lock(file, FlockArg::LockExclusiveNonblock) {
            Ok(held) => break held,
            Err((again, Errno::EWOULDBLOCK)) if tries < TRIES => {
                file = again;
                tries += 1;
                std::thread::sleep(PAUSE);
            }
            Err((_, Errno::EWOULDBLOCK)) => return Err(Refused::Held(said(path))),
            Err((_, error)) => return Err(broken(&error)),
        }
    };
    let text =
        format!("{what}, process {}, since {}\n", std::process::id(), chrono::Local::now().format("%Y-%m-%d %H:%M:%S"));
    held.set_len(0)
        .and_then(|_| held.seek(SeekFrom::Start(0)))
        .and_then(|_| held.write_all(text.as_bytes()))
        .map_err(|error| broken(&error))?;
    Ok(held)
}

/// What the holder wrote in the file.
fn said(path: &Path) -> String {
    let mut text = String::new();
    let _ = File::open(path).and_then(|mut file| file.read_to_string(&mut text));
    match text.trim() {
        "" => "a process that has not said its name yet".to_string(),
        text => text.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn places(name: &str) -> Places {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("target").join("test-data").join(name);
        let _ = std::fs::remove_dir_all(&data);
        Places { home: None, data, catalogue: None }
    }

    #[test]
    fn a_folder_is_held_by_one_lab_and_free_after_it() {
        let places = places("lock-folder");
        assert_eq!(holder(&places), None);
        let held = take(&places, "first", false).unwrap();
        assert!(holder(&places).unwrap().starts_with("first, process "));
        let refused = take(&places, "second", false).err().unwrap();
        assert!(refused.contains("first, process "), "{refused}");
        drop(held);
        assert_eq!(holder(&places), None);
        take(&places, "second", false).unwrap();
    }

    #[test]
    fn a_folder_that_cannot_be_locked_is_an_error_not_a_holder() {
        let places = places("lock-broken");
        std::fs::create_dir_all(folder_lock(&places)).unwrap();
        let refused = take(&places, "first", false).err().unwrap();
        assert!(!refused.contains("another lab"), "{refused}");
    }
}
