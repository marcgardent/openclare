//! A folder held by a lab that does not answer (SPEC.md, §8.6): every client
//! refuses, and nothing is written. The processes started here reach no job,
//! and find no systemd-run to start a service with.

use std::path::{Path, PathBuf};
use std::process::{Command, Output};

use nix::fcntl::{Flock, FlockArg};

fn folder(name: &str) -> PathBuf {
    let folder = Path::new(env!("CARGO_TARGET_TMPDIR")).join(name);
    let _ = std::fs::remove_dir_all(&folder);
    std::fs::create_dir_all(folder.join("run")).unwrap();
    std::fs::write(folder.join("jobs.toml"), "").unwrap();
    folder
}

fn lab(folder: &Path, arguments: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_lab"))
        .current_dir("/")
        .env("XDG_RUNTIME_DIR", folder.join("run"))
        .env("PATH", "/nonexistent")
        .env("OPENCLARE_LAB_NO_PIN", "1")
        .env_remove("DBUS_SESSION_BUS_ADDRESS")
        .env_remove("DISPLAY")
        .env_remove("WAYLAND_DISPLAY")
        .arg("--data")
        .arg(folder.join("data"))
        .arg("--catalogue")
        .arg(folder.join("jobs.toml"))
        .args(arguments)
        .output()
        .unwrap()
}

fn hold(path: &Path) -> Flock<std::fs::File> {
    std::fs::create_dir_all(path.parent().unwrap()).unwrap();
    std::fs::write(path, "the test, process 1\n").unwrap();
    Flock::lock(std::fs::File::open(path).unwrap(), FlockArg::LockExclusiveNonblock).map_err(|(_, e)| e).unwrap()
}

fn text(output: &Output) -> String {
    String::from_utf8_lossy(&output.stderr).into_owned()
}

#[test]
fn every_command_that_writes_refuses_a_folder_held() {
    let folder = folder("lock-held");
    let _held = hold(&folder.join("data").join("service.lock"));
    // A state with a job waiting, as another lab leaves it.
    let state = folder.join("data").join("state.json");
    std::fs::write(&state, "{\"waiting\":true}").unwrap();
    for arguments in
        [&["serve"][..], &["run", "nothing"], &["report", "nothing"], &["fetch"], &["push"], &["stop"], &[]]
    {
        // The window is there only with its feature.
        if arguments.is_empty() && !cfg!(feature = "window") {
            continue;
        }
        let output = lab(&folder, arguments);
        assert_eq!(output.status.code(), Some(75), "{arguments:?}: {}", text(&output));
        assert!(text(&output).contains("the test, process 1"), "{arguments:?}: {}", text(&output));
    }
    assert_eq!(std::fs::read_to_string(&state).unwrap(), "{\"waiting\":true}");
    let mut left: Vec<String> = std::fs::read_dir(folder.join("data"))
        .unwrap()
        .map(|entry| entry.unwrap().file_name().into_string().unwrap())
        .collect();
    left.sort();
    assert_eq!(left, ["service.lock", "state.json"]);
}

#[test]
fn the_processors_are_held_across_folders() {
    let folder = folder("lock-processors");
    let _held = hold(&folder.join("run").join("openclare-lab.lock"));
    let output = lab(&folder, &["serve"]);
    assert_eq!(output.status.code(), Some(75), "{}", text(&output));
    assert!(text(&output).contains("job processors"), "{}", text(&output));
}

#[test]
fn status_reads_a_folder_held_and_a_client_says_when_no_service_can_start() {
    let folder = folder("lock-status");
    let held = hold(&folder.join("data").join("service.lock"));
    let output = lab(&folder, &["status"]);
    let said = String::from_utf8_lossy(&output.stdout).into_owned();
    assert!(output.status.success(), "{}", text(&output));
    assert!(said.contains("held by   the test, process 1"), "{said}");
    drop(held);
    let said = String::from_utf8_lossy(&lab(&folder, &["status"]).stdout).into_owned();
    assert!(said.contains("service   none"), "{said}");
    let output = lab(&folder, &["run", "nothing"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(text(&output).contains("lab serve"), "{}", text(&output));
}
