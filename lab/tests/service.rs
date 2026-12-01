//! One service, several clients (SPEC.md, §8.6), by the binary itself on a
//! folder of the test. No process of the desktop is moved, no remote is
//! reached, no systemd is asked: the test starts its own service.

use std::io::{BufRead, BufReader, Write};
use std::os::unix::net::UnixStream;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};

use nix::sys::signal::{Signal, kill};
use nix::unistd::Pid;
use serde_json::{Value, json};

const JOBS: &str = r#"
[[job]]
name = "quick"
category = "build"
command = "echo quick"
[[job]]
name = "slow"
category = "build"
command = "echo slow; sleep 2"
[[job]]
name = "long"
category = "build"
command = "echo long; sleep 60"
[[job]]
name = "broken"
category = "build"
command = "exit 3"
[[batch]]
name = "grid"
category = "build"
command = "echo {n}; test {n} != 2 || test -e {repo}/lab/target/go || sleep 60"
threads = 1
[batch.axes]
n = [1, 2, 3]
"#;

/// A folder of its own, short: a socket's path holds 108 bytes.
struct Lab {
    folder: PathBuf,
    service: Option<Child>,
}

impl Lab {
    fn new() -> Lab {
        static COUNT: AtomicU32 = AtomicU32::new(0);
        let count = COUNT.fetch_add(1, Ordering::SeqCst);
        let folder = std::env::temp_dir().join(format!("lab-{}-{count}", std::process::id()));
        let _ = std::fs::remove_dir_all(&folder);
        std::fs::create_dir_all(folder.join("data")).unwrap();
        std::fs::create_dir_all(folder.join("run")).unwrap();
        std::fs::write(folder.join("jobs.toml"), JOBS).unwrap();
        let settings = format!(
            "remote = \"{}\"\nmachine = \"test\"\nthreads = 1\nstop_grace_seconds = 1\nmachine_label = \"test\"\n\
             [calm]\npin_desktop = false\njob_cpus = \"0\"\n",
            folder.join("no-remote").display()
        );
        std::fs::write(folder.join("data").join("settings.toml"), settings).unwrap();
        let mut lab = Lab { folder, service: None };
        lab.serve();
        lab
    }

    fn command(&self, arguments: &[&str]) -> Command {
        let mut command = Command::new(env!("CARGO_BIN_EXE_lab"));
        command
            .current_dir("/")
            .env("XDG_RUNTIME_DIR", self.folder.join("run"))
            .env("OPENCLARE_LAB_NO_PIN", "1")
            .env_remove("DBUS_SESSION_BUS_ADDRESS")
            .env_remove("DISPLAY")
            .env_remove("WAYLAND_DISPLAY")
            .arg("--data")
            .arg(self.folder.join("data"))
            .arg("--catalogue")
            .arg(self.folder.join("jobs.toml"))
            .args(arguments)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        command
    }

    /// A client: it finds no systemd-run.
    fn client(&self, arguments: &[&str]) -> Command {
        let mut command = self.command(arguments);
        command.env("PATH", "/nonexistent");
        command
    }

    fn lab(&self, arguments: &[&str]) -> Output {
        self.client(arguments).output().unwrap()
    }

    /// `lab run`, on this repository as a local folder.
    fn run(&self, arguments: &[&str]) -> Child {
        let repository = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_string_lossy().into_owned();
        let mut all = vec!["run"];
        all.extend(arguments);
        all.extend(["--ref", &repository]);
        self.client(&all).spawn().unwrap()
    }

    fn serve(&mut self) {
        let log = std::fs::File::options().create(true).append(true).open(self.folder.join("serve.log")).unwrap();
        let mut command = self.command(&["serve"]);
        command.stdout(log.try_clone().unwrap()).stderr(log);
        self.service = Some(command.spawn().unwrap());
        self.until("the service answers", || self.greet().is_some());
    }

    /// SIGKILL: the service dies without a word.
    fn kill_service(&mut self) {
        let mut service = self.service.take().unwrap();
        service.kill().unwrap();
        service.wait().unwrap();
    }

    fn greet(&self) -> Option<Talk> {
        let stream = UnixStream::connect(self.folder.join("data").join("lab.sock")).ok()?;
        let mut talk = Talk { reader: BufReader::new(stream.try_clone().ok()?), stream };
        talk.ask(json!({"Hello": {"protocol": 1}})).get("Welcome")?;
        Some(talk)
    }

    fn snapshot(&self) -> Value {
        self.greet().unwrap().ask(json!("Snapshot"))["Snapshot"].clone()
    }

    /// The records written: (job, kind of status).
    fn records(&self) -> Vec<(String, String)> {
        let text = std::fs::read_to_string(self.folder.join("data").join("runs.jsonl")).unwrap_or_default();
        text.lines()
            .map(|line| {
                let run: Value = serde_json::from_str(line).unwrap();
                (run["job"].as_str().unwrap().to_string(), run["status"]["kind"].as_str().unwrap().to_string())
            })
            .collect()
    }

    fn running(&self, job: &str) -> bool {
        self.snapshot()["current"]["job"] == job
    }

    fn until(&self, what: &str, test: impl Fn() -> bool) {
        let begun = Instant::now();
        while !test() {
            if begun.elapsed() > Duration::from_secs(30) {
                let log = std::fs::read_to_string(self.folder.join("serve.log")).unwrap_or_default();
                panic!("{what}: not within 30 s\n{log}");
            }
            std::thread::sleep(Duration::from_millis(50));
        }
    }
}

impl Drop for Lab {
    fn drop(&mut self) {
        // What still runs is stopped first: nothing outlives the test.
        if let Some(mut talk) = self.greet() {
            talk.ask(json!({"Stop": {"submission": null, "then": "cancel-the-rest"}}));
            let begun = Instant::now();
            while !self.snapshot()["current"].is_null() && begun.elapsed() < Duration::from_secs(5) {
                std::thread::sleep(Duration::from_millis(50));
            }
        }
        if let Some(mut service) = self.service.take() {
            let _ = service.kill();
            let _ = service.wait();
        }
        if !std::thread::panicking() {
            let _ = std::fs::remove_dir_all(&self.folder);
        }
    }
}

struct Talk {
    reader: BufReader<UnixStream>,
    stream: UnixStream,
}

impl Talk {
    fn ask(&mut self, request: Value) -> Value {
        self.stream.write_all(format!("{request}\n").as_bytes()).unwrap();
        let mut line = String::new();
        self.reader.read_line(&mut line).unwrap();
        serde_json::from_str(&line).unwrap_or(Value::Null)
    }
}

fn said(output: &Output) -> String {
    format!("{}{}", String::from_utf8_lossy(&output.stdout), String::from_utf8_lossy(&output.stderr))
}

fn interrupt(child: &Child, signal: Signal) {
    kill(Pid::from_raw(child.id() as i32), signal).unwrap();
}

#[test]
fn two_clients_run_one_after_the_other_and_each_gets_its_own_end() {
    let lab = Lab::new();
    let first = lab.run(&["slow"]);
    lab.until("slow runs", || lab.running("slow"));
    let second = lab.run(&["broken"]);
    lab.until("broken waits", || lab.snapshot()["items"].as_array().unwrap().len() == 2);
    let listed = said(&lab.lab(&["queue"]));
    assert!(listed.contains("slow on") && listed.contains("running"), "{listed}");
    assert!(listed.contains("broken on") && listed.contains("waiting"), "{listed}");
    let (first, second) = (first.wait_with_output().unwrap(), second.wait_with_output().unwrap());
    assert!(first.status.success(), "{}", said(&first));
    assert!(said(&first).contains("slow\n"), "its log is followed: {}", said(&first));
    assert_eq!(second.status.code(), Some(3), "{}", said(&second));
    assert!(said(&second).contains("waiting: 1 before it"), "{}", said(&second));
    let records = lab.records();
    assert_eq!(records, [("slow".to_string(), "ok".to_string()), ("broken".to_string(), "failed".to_string())]);
}

#[test]
fn a_client_killed_leaves_its_run_and_ctrl_c_stops_its_own_alone() {
    let lab = Lab::new();
    let mut killed = lab.run(&["slow"]);
    lab.until("slow runs", || lab.running("slow"));
    killed.kill().unwrap();
    killed.wait().unwrap();
    // Queued behind: interrupted while it waits, it alone is cancelled.
    let waiting = lab.run(&["long"]);
    let after = lab.run(&["quick"]);
    lab.until("both wait", || lab.snapshot()["items"].as_array().unwrap().len() == 3);
    interrupt(&waiting, Signal::SIGINT);
    let waiting = waiting.wait_with_output().unwrap();
    assert!(!waiting.status.success());
    assert!(after.wait_with_output().unwrap().status.success());
    let jobs: Vec<(String, String)> = lab.records();
    assert_eq!(jobs, [("slow".to_string(), "ok".to_string()), ("quick".to_string(), "ok".to_string())]);
    // Interrupted while it runs: stopped, recorded.
    let running = lab.run(&["long"]);
    lab.until("long runs", || lab.running("long"));
    interrupt(&running, Signal::SIGINT);
    assert!(!running.wait_with_output().unwrap().status.success());
    assert_eq!(lab.records().last().unwrap(), &("long".to_string(), "stopped".to_string()));
}

#[test]
fn an_edit_made_on_what_changed_is_refused() {
    let lab = Lab::new();
    let _running = lab.run(&["long"]);
    lab.until("long runs", || lab.running("long"));
    assert!(lab.lab(&["run", "quick", "--detach", "--ref", "/"]).status.success());
    let item = lab.snapshot()["items"][1].clone();
    let edit = |target: &str| json!({"Edit": {"key": item["key"], "revision": item["revision"], "target": target, "parameters": {}}});
    let mut one = lab.greet().unwrap();
    let mut other = lab.greet().unwrap();
    assert!(one.ask(edit("/one")).get("Done").is_some());
    assert!(other.ask(edit("/other")).get("Stale").is_some());
    assert_eq!(lab.snapshot()["items"][1]["target"], "/one");
    // And the settings: what they were when read decides.
    let before = lab.snapshot()["settings"].clone();
    let mut changed = before.clone();
    changed["threads"] = json!(2);
    let set = json!({"Set": {"before": before, "after": changed}});
    assert!(one.ask(set.clone()).get("Done").is_some());
    assert!(other.ask(set).get("Stale").is_some());
    assert!(lab.lab(&["stop"]).status.success());
}

#[test]
fn a_submission_paused_holds_no_other() {
    let lab = Lab::new();
    let repository = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
    let item =
        |name: &str| json!({"name": name, "target": repository, "parameters": {}, "forced": false, "batch": null});
    let asked = json!({"Submit": {"origin": "window", "items": [item("broken"), item("quick")], "threads": 1,
        "comment": "", "papers": [], "on_failure": "pause-and-ask", "catalogue": null}});
    let answer = lab.greet().unwrap().ask(asked);
    let submission = answer["Submitted"]["submission"].as_u64().unwrap();
    lab.until("it is paused", || !lab.snapshot()["submissions"][0]["paused"].is_null());
    assert!(lab.run(&["slow"]).wait_with_output().unwrap().status.success());
    assert_eq!(lab.records().len(), 2, "quick still waits");
    assert!(lab.lab(&["resume", &submission.to_string()]).status.success());
    lab.until("quick ran", || lab.records().len() == 3);
}

#[test]
fn a_batch_survives_the_death_of_the_service() {
    let mut lab = Lab::new();
    let mut client = lab.run(&["grid"]);
    std::thread::sleep(Duration::from_secs(1));
    if client.try_wait().unwrap().is_some() {
        panic!("{}", said(&client.wait_with_output().unwrap()));
    }
    // The first cell ended, the second sleeps.
    lab.until("the first cell ended", || lab.records().len() == 1 && lab.running("grid"));
    lab.until("the second cell is in state.json", || {
        std::fs::read_to_string(lab.folder.join("data").join("state.json")).is_ok_and(|text| text.contains("-grid-2"))
    });
    lab.kill_service();
    let output = client.wait_with_output().unwrap();
    assert!(!output.status.success());
    assert!(said(&output).contains("goes on"), "{}", said(&output));
    lab.serve();
    let snapshot = lab.snapshot();
    let orphans = snapshot["orphans"].as_array().unwrap();
    assert_eq!(orphans.len(), 1, "{snapshot}");
    assert!(said(&lab.lab(&["queue"])).contains("still runs"));
    let group = orphans[0]["group"].as_i64().unwrap() as i32;
    assert!(nix::sys::signal::killpg(Pid::from_raw(group), None).is_ok(), "its processes live");
    assert!(lab.lab(&["orphan", "kill"]).status.success());
    lab.until("it is killed and recorded", || lab.records().len() == 2);
    // Paused until Marc says; then the cells left run, and the first is not run again.
    let waiting = lab.snapshot();
    let left = waiting["items"][0]["batch"]["cells"].as_array().unwrap();
    assert_eq!(left.len(), 2, "{left:?}");
    let submission = waiting["submissions"][0]["id"].as_u64().unwrap();
    let go = Path::new(env!("CARGO_MANIFEST_DIR")).join("target").join("go");
    std::fs::write(&go, "").unwrap();
    assert!(lab.lab(&["resume", &submission.to_string()]).status.success());
    lab.until("the two cells ran", || lab.records().len() == 4);
    let _ = std::fs::remove_file(&go);
    let kinds: Vec<String> = lab.records().into_iter().map(|(_, kind)| kind).collect();
    assert_eq!(kinds, ["ok", "stopped", "ok", "ok"]);
}

#[test]
fn one_service_a_folder_and_one_protocol() {
    let lab = Lab::new();
    let second = lab.lab(&["serve"]);
    assert_eq!(second.status.code(), Some(75), "{}", said(&second));
    let stream = UnixStream::connect(lab.folder.join("data").join("lab.sock")).unwrap();
    let mut talk = Talk { reader: BufReader::new(stream.try_clone().unwrap()), stream };
    assert!(talk.ask(json!({"Hello": {"protocol": 999}})).get("Error").is_some());
    let mode = std::fs::metadata(lab.folder.join("data").join("lab.sock")).unwrap();
    assert_eq!(std::os::unix::fs::PermissionsExt::mode(&mode.permissions()) & 0o777, 0o600);
    // A client that leaves in the middle of a message does not hurt the service.
    let mut half = UnixStream::connect(lab.folder.join("data").join("lab.sock")).unwrap();
    half.write_all(b"{\"Hello\":").unwrap();
    drop(half);
    assert!(lab.greet().is_some());
}

#[test]
fn a_record_edited_while_others_are_written_loses_none() {
    let lab = Lab::new();
    assert!(lab.run(&["quick"]).wait_with_output().unwrap().status.success());
    let text = std::fs::read_to_string(lab.folder.join("data").join("runs.jsonl")).unwrap();
    let run: Value = serde_json::from_str(text.lines().next().unwrap()).unwrap();
    std::thread::scope(|scope| {
        scope.spawn(|| {
            let mut talk = lab.greet().unwrap();
            for index in 0..30 {
                let mut typed = run.clone();
                typed["id"] = json!(format!("typed-{index}"));
                assert!(talk.ask(json!({"AddRecord": {"run": typed}})).get("Done").is_some());
            }
        });
        scope.spawn(|| {
            let mut talk = lab.greet().unwrap();
            let mut before = Value::Null;
            for index in 0..30 {
                let mut edited = run.clone();
                edited["edited"] = json!(format!("2026-12-01T10:00:{index:02}+01:00"));
                let answer = talk.ask(json!({"EditRecord": {"run": edited, "before": before}}));
                assert!(answer.get("Done").is_some(), "{answer}");
                before = edited["edited"].clone();
            }
        });
    });
    assert_eq!(lab.records().len(), 31);
}
