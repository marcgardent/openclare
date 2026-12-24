# lab: requirements

`<lab>` is `~/.openclare-lab`, the one folder of everything lab keeps on a machine. The use of lab is in [README.md](README.md).

## 1. Purpose

- **LAB-01** Every bench, test suite, Lean build and experiment of openclare is launched from lab, which records its commit, machine, load, time and result.
- **LAB-02** A machine runs its own jobs only; the records of all the machines meet in git, by LAB-22.
- **LAB-03** lab does not schedule recurrent jobs, and does not read the results of a run: the scripts and the reports of LAB-68 do.

## 2. Name and place

- **LAB-04** lab is a Cargo workspace of its own in `lab/`, so that the builds of the engine do not see it.
- **LAB-05** lab works from its own mirror of the repository, `<lab>/repo.git`, and needs no clone.
- **LAB-06** The first use creates the mirror from the clone lab is started in, if any, else from the `remote` setting.
- **LAB-07** The mirror is fetched before each queue and on request.
- **LAB-08** A job runs on a reference: a tag, a branch, a pull request written `pull/<n>`, or a hash.
- **LAB-09** Each commit run has one detached checkout, `<lab>/checkouts/<short hash>/`, reused by every run on it.
- **LAB-10** A folder given by hand can stand for the reference, for an experiment not committed; its record says `local`.
- **LAB-11** The catalogue shown is `lab/jobs.toml` at `main` of the mirror, or the file given with `--catalogue`.
- **LAB-12** A job is rendered from the `lab/jobs.toml` of the commit it runs on, or from the catalogue shown when that commit does not have the job.

## 3. Files

| File | Written by | Content |
|---|---|---|
| `lab/jobs.toml`, tracked | hand | the catalogue |
| `lab/runs.jsonl`, tracked | lab, on request | the published history |
| `<lab>/runs.jsonl` | lab | the live memory of this machine |
| `<lab>/refused.jsonl` | lab | the records refused by LAB-20 |
| `<lab>/machines/<machine>.jsonl` | lab | the memory of each other machine, as last fetched |
| `<lab>/logs/<run id>.log` | the job | its standard output and error |
| `<lab>/out/<run id>/` | the job | the files of a job of a batch, `{out}` |
| `<lab>/cache/<dependency>/<key>/` | a dependency | what it made |
| `<lab>/reports/<batch>/<time>/` | a report | its records, its log and its table |
| `<lab>/state.json` | lab | the queue and what runs, to recover them |
| `<lab>/settings.toml` | lab or hand | the settings of section 12 |
| `<lab>/repo.git/`, `<lab>/checkouts/` | git, the jobs | the mirror and its checkouts, with what was built in them |
| `<lab>/service.lock`, `<lab>/lab.sock` | the service | its lock and its socket |

- **LAB-13** `--data <folder>` uses another folder than `<lab>`.

## 4. Storage

- **LAB-14** The history is JSON Lines, one run per line, sorted by start.
- **LAB-15** The live memory stays outside every checkout, so that recording a run never makes a checkout dirty.
- **LAB-16** A file is rewritten beside, then renamed; the last five versions of the live memory are kept.
- **LAB-17** Two lines with the same run id count as one, the one edited last.
- **LAB-18** `lab/runs.jsonl` merges by union, so that two branches that add runs do not conflict.
- **LAB-19** No record names a path of the machine: the root of the checkout is written `{repo}`, the home folder `~`.
- **LAB-20** A record that still names a home folder or `/tmp` goes to `refused.jsonl` and is never copied into the repository.
- **LAB-21** The environment recorded is the variables lab set, never the inherited ones.

## 4b. One memory per machine, met in git

- **LAB-22** Each machine pushes its memory to its own branch, `lab/runs-<machine>`, which holds `runs.jsonl` alone and shares no history with `main`.
- **LAB-23** Only that machine writes to that branch, and only by fast-forward.
- **LAB-24** A push sends the union of the branch and the live memory, so that a memory wiped on the machine loses nothing.
- **LAB-25** The `push` setting pushes on request, after every run, or never.
- **LAB-26** At each opening and after each fetch, lab shows the union of the memories of all the machines.
- **LAB-27** A record of another machine edited here joins the memory of this one, and reaches the others by LAB-17.
- **LAB-28** *Copy history to the repo* writes that union to `lab/runs.jsonl` of a clone, to commit with the pull request that cites the runs.
- **LAB-29** Tags, branches and summaries are read from the mirror, never from a work tree.

## 5. Data model

The fields are in `src/model.rs` and `src/catalogue.rs`.

- **LAB-30** Every run has a record, whatever its end: `Ok`, `Failed`, `Stopped`, `Interrupted` or `TimedOut`.
- **LAB-31** `seconds` is the time of the command alone, the prepare excluded; for `TimedOut`, the time until lab ended it.
- **LAB-32** The record keeps the command as run, its parameters, reference, commit, threads, processors, memory cap, timeout, machine, load, outputs with size and SHA-256, and the versions of Blender, rustc, Python and Lean in the checkout.
- **LAB-33** A file over 1 GiB is recorded without its SHA-256.
- **LAB-34** A commit is recorded dirty when tracked files other than `lab/runs.jsonl` differ from it.
- **LAB-35** Only the comment and the papers of a record can be edited afterwards.
- **LAB-36** A record written before a field existed still reads, and is written back unchanged.
- **LAB-37** A record says whether its time counts, `timing_valid` of LAB-83, and why not.

## 6. The catalogue

- **LAB-38** `lab/jobs.toml` is edited by hand and holds `[[job]]`, `[[batch]]`, `[[dependency]]` and `[[sequence]]` tables; its header describes the fields.
- **LAB-39** The placeholders of a command are `{threads}`, `{repo}`, `{commit}`, `{ref}` and the job's own parameters; `${...}` is left to the shell.
- **LAB-40** An unknown placeholder, a path of one machine, or `threads` other than 1 or `"setting"` is a problem shown with the catalogue, not a failure at run time.
- **LAB-41** `checkout` is the reference of the job, `main` when absent; `"ask"` leaves it to the item of the queue.
- **LAB-42** A sequence is an ordered list of jobs and batches; `campaign.py` queues a whole one on one reference.

## 6b. Batches

- **LAB-43** A job is one computation: one command, one time, one log, one record. A batch is a grid of jobs, one per cell.
- **LAB-44** A computation whose steps read each other's results stays one job.
- **LAB-45** Each axis is a placeholder with its values; the grid is their product, in the order written, the last axis varying fastest.
- **LAB-46** The axis compared is written last, so that its values run side by side under the same load.
- **LAB-47** A value of an axis may set parameters of the batch for its cells only.
- **LAB-48** The axis `ref` is the reference each cell runs on.
- **LAB-49** Every cell is rendered from the catalogue the batch was taken from, so that a comparison of commits runs the same command on each.
- **LAB-50** `{out}` is an empty folder made for the job; every file in it is recorded.
- **LAB-51** The record keeps `{out}` and the dependencies unrendered, so that two runs of one cell have the same command.
- **LAB-52** A job of a batch is ended at its timeout, 30 minutes unless the batch or the launch says otherwise; a `[[job]]` has a timeout only if it sets one.
- **LAB-53** A failed or timed-out job is a failed cell, and the batch goes on.
- **LAB-54** Each job is recorded when it ends, so that a batch that dies loses only the jobs under way.
- **LAB-55** A launch runs in this order: the versions of the tools, the dependencies, the prepares, then the jobs.

### R2. Dependencies

- **LAB-56** A dependency is a computation whose result several jobs use, such as the engine of a commit; it is made once per key and kept in the cache.
- **LAB-57** The key covers the dependency's command, the git objects under its `key` paths at the commit, the local changes to them in a folder given by hand, and the versions of its `tools`.
- **LAB-58** A `key` path that names nothing at the commit fails the dependency.
- **LAB-59** `{<name>}` in the command of a batch that `needs` it is the path of the file it `provides`.
- **LAB-60** A failed dependency fails the cells that need it, without running them.
- **LAB-61** Nothing empties the cache but a hand.

### R3. The grid, reruns and the queue

- **LAB-62** A batch is one item of the queue, whole or restricted to the cells chosen.
- **LAB-63** A cell already done is skipped: its last `Ok` record has the same command, environment, directory, commit, tools and dependencies.
- **LAB-64** When the timing of the batch matters, a cell is done only if its time counts.
- **LAB-65** *Again*, or `--again`, runs the cells already done.
- **LAB-66** A batch whose jobs read files that neither their command, their commit nor their dependencies name sets `skip_done = false`, and always runs.
- **LAB-67** The estimate of a cell is the median time of its `Ok` runs with the same command and commit, else the same command, else the same values of the axes.

### R4. Reports

- **LAB-68** The `report` of a batch makes its table from the last record of each cell and the files its jobs left, and computes nothing again.
- **LAB-69** lab writes those records to the file `{records}`, a cell never run included, with the absolute paths of their files.
- **LAB-70** A launch of a batch that has a report ends with it; `lab report` and the Report button make it again.
- **LAB-71** A report is ended after 10 minutes.

## 7. Rules lab enforces

### 7.1 Threads

- **LAB-72** Every job runs on one CPU: lab sets `OPENCLARE_THREADS`, `RAYON_NUM_THREADS`, `RUST_TEST_THREADS`, `CARGO_BUILD_JOBS`, `HIGHS_THREADS` and `{threads}` to 1, and the job's own `environment` overrides them.
- **LAB-73** The parallelism is across the jobs of a batch: the thread setting is how many run side by side, at most one per core of the job processors.
- **LAB-74** Above the comfort limit, 6 by default, lab warns that the machine will be slow to use, and blocks nothing.
- **LAB-75** The items of the queue run one at a time.

### 7.2 Timing that matters

- **LAB-76** `timing_matters = true` marks a job whose time is a measurement; the time of any other job is an order of magnitude.
- **LAB-77** With job processors, a time is refused for two reasons only: something foreign ran on them while the command was measured, beyond the thresholds of LAB-116, or the run was started by LAB-82.
- **LAB-78** The work of lab is never foreign: its jobs, its prepares, its compilations, its dependencies and its own commands.
- **LAB-79** Load on the other processors, or before the command starts, is accepted.
- **LAB-80** The samples taken before the command, its prepare included, do not count; a command too short to have a sample of its own is judged on the last one before it.
- **LAB-81** A job starts at once, whatever the load; with the `wait` setting, a job whose timing matters waits for free job processors, and the items after it wait with it.
- **LAB-82** *Start anyway*, or `--force`, starts a job that waits; its time does not count.
- **LAB-83** `timing_valid` is the verdict of LAB-77, given to every run; a time is reported only when it is true.
- **LAB-84** On a machine without job processors, the time is refused as well when the machine was not calm, by LAB-116, before the start.
- **LAB-85** The stopwatch ⏱ marks a job whose timing matters wherever it is shown; its time is plain when it counts, muted when its load was not measured, struck through when it is refused, the reason on hover.
- **LAB-86** The time a paper cites is that of one job alone on its core, with the hardware; for a stage, the sum of those times, never the wall time of the pool.

### 7.3 Prepare before the job

- **LAB-87** The prepare runs before the command, in the same checkout; its time and status are recorded apart.
- **LAB-88** A prepare runs once per checkout of the mirror, which names it in `.lab-prepared`, and once per queue in a folder given by hand.
- **LAB-89** A failed prepare fails the jobs of its checkout, without running them.
- **LAB-90** A job that uses the engine's binary builds it in its prepare or needs the dependency that does: `cargo test --release` does not rebuild it.

### 7.4 Memory cap

- **LAB-91** `memory_limit_gb` caps the address space of each process of the job, as `ulimit -v` does.

### 7.5 One CPU per job, the jobs side by side

- **LAB-92** The job processors are every core but the first, kept for the desktop, unless `job_cpus` gives others.
- **LAB-93** Each job is pinned to one physical core, its twin processor included, and shares it with no other job; its record says which.
- **LAB-94** A prepare or a dependency is not measured: it takes all the job processors, one at a time, before the jobs.
- **LAB-95** While something runs, lab pins the desktop to the other processors, and gives it every processor back once nothing runs; `pin_desktop = false` leaves it alone.
- **LAB-96** A desktop left pinned by a service that died is freed at the next start.
- **LAB-97** What lab may not move itself, the window manager and the system's services, it moves with `sudo -n`, never asking for a password.
- **LAB-98** Without the four sudo rules below, the top bar names what stayed on the job processors.

For the desktop on processors `0,4` of a machine of 8, in `/etc/sudoers.d/openclare-lab`, written with `visudo`:

```
<user> ALL=(root) NOPASSWD: /usr/bin/taskset -apc 0\,4 *, /usr/bin/taskset -apc 0-7 *, /usr/bin/systemctl set-property --runtime system.slice AllowedCPUs\=0\,4, /usr/bin/systemctl set-property --runtime system.slice AllowedCPUs\=
```

## 8. The runner

### 8.1 Starting a run

- **LAB-99** A command runs under `bash -c`, in a process group of its own, without standard input, its output written straight to its log, so that the log goes on if lab dies.
- **LAB-100** A reference the mirror does not know runs on `main`; the queue, the messages and the log say so, and the record names `main`.
- **LAB-101** When the log of a job stays quiet for 30 seconds, lab adds a line to it: how long it has run and the processes under way.

### 8.2 The end of a run

- **LAB-102** The outputs recorded are the files of the job's `outputs` globs and the tracked files the run changed.
- **LAB-103** Processes of the group that outlive the command are named in the log and ended.

### 8.3 Stop

- **LAB-104** Stop sends SIGTERM to the process group, then SIGKILL after the delay of the settings, 10 seconds by default.
- **LAB-105** Stopping a batch records `Stopped` for the jobs under way, and nothing for those not started.

### 8.4 Failure

- **LAB-106** After a stop or a failure, the rest of the submission is paused until an answer, goes on, or is cancelled, by one setting for each case.

### 8.5 Closing the window, crash

- **LAB-107** Closing the window or the terminal stops nothing.
- **LAB-108** The jobs of a service that dies go on; the next service finds them by process and start time.
- **LAB-109** Those already ended are recorded `Interrupted`; those alive hold the queue until someone says to wait for them or to end them.
- **LAB-110** After a crash, every submission comes back paused, a batch with the cells it had not ended.

### 8.6 One service, two interfaces

- **LAB-111** One process, `lab serve`, owns the folder: queue, runner, monitor, mirror, cache, records and settings. The window and the command line ask it, and write nothing in the folder themselves.
- **LAB-112** The service holds a lock on the folder and another on the processors of the machine; whoever finds them held says by whom and exits with 75.
- **LAB-113** The service answers on a Unix socket open to its user alone, one JSON message per line, and refuses another protocol number.
- **LAB-114** Each `lab run` and each press of Run is a submission; they run in their order of arrival, and stop, pause or fail apart from each other.
- **LAB-115** An edit made on a state that has changed since is refused, and the client shows the new state.

The first client that needs the service starts it with `systemd-run --user`. It exits after 10 minutes without work or client.

## 9. Monitoring and the calm indicator

- **LAB-116** The machine is calm when, over the last 60 seconds, the foreign CPU stays under 5 % in mean and 25 % in every sample.
- **LAB-117** With job processors, the foreign CPU is measured on them alone, in percent of them.
- **LAB-118** Without job processors, load1 must also be under 1.0, except while a run of lab is under way and for 5 minutes after it.
- **LAB-119** The indicator informs: with job processors, the verdict of a time is that of LAB-77, not the colour of the indicator.
- **LAB-120** The foreign CPU is everything but lab: the service, what it starts, and all their descendants, however short their life. The window of lab, a process apart, counts as foreign, and LAB-95 keeps it off the job processors.
- **LAB-121** The monitor samples CPU, load, memory, GPU and processes every 2 seconds, by /proc and `nvidia-smi`, and keeps 10 minutes.
- **LAB-122** The load of the GPU is shown, and refuses no time.

| Indicator | When |
|---|---|
| grey | the first 60 seconds are not over |
| green | calm, nothing of lab runs |
| amber | calm but for a run of lab |
| red | something foreign is over the thresholds |

## 10. Progress estimation

- **LAB-123** The estimate of a job is the median time of its `Ok` runs with the same command and commit, else the same command, else all its runs, those of section 13 included.
- **LAB-124** An estimate says how many runs it stands on and under which load.
- **LAB-125** The queue shows the running total and the time it should end, and counts apart the items without an estimate.

## 10b. Versions: on a tag or off-tag

- **LAB-126** A run is classed by the one commit it records.
- **LAB-127** It is on a tag when that commit is the tag's, off-tag when it is only reachable from the remote, orphan when it is not.
- **LAB-128** Only a run on a tag can back a paper.
- **LAB-129** An orphan run stops being one once its commit is pushed.

## 11. Screens

| Screen | Holds |
|---|---|
| Top bar | the last fetch, the records not pushed, the indicator, CPU and load1, the state of the desktop, the thread setting |
| State | the last run of each job, on any commit or on one tag, of every machine or of one; the jobs never run, sent to the queue in one click |
| Queue | the catalogue, the items with their parameters, reference, estimate and end, the comment and paper of the runs, the run under way with its log |
| Batches | the grid of a batch, each cell with its state, its mean time, its last run and its log; the dependencies it needs; the selection to run again; its report |
| History | every run, sorted and filtered; its detail; its comment and papers edited; a past run typed by hand |
| Catalogue | the jobs and their commands as they would run, read only |
| Machine | the load by thread, the heaviest processes, the thresholds, the job processors, the checkouts |

- **LAB-130** State opens first.
- **LAB-131** The runs shown are exported as Markdown or CSV; the Markdown gives the hardware, the load, how many times count, and the tags and machines it mixes.
- **LAB-132** *Clean* removes the checkouts off any tag with what was built in them; nothing removes one on its own.

## 12. Settings

- **LAB-133** A setting absent from `settings.toml` takes its default, and an unknown one is refused.

| Setting | Default |
|---|---|
| `remote` | `marcgardent/openclare` |
| `machine` | the hostname |
| `push`: `ask`, `auto` or `never` | `ask` |
| `threads`, `comfort_threads` | 4, 6 |
| `sample_seconds`, held between 1 and 5 | 2 |
| `stop_grace_seconds` | 10 |
| `on_stop`, `on_failure`: `pause-and-ask`, `continue` or `cancel-the-rest` | `pause-and-ask` |
| `machine_label`, the hardware line of the exports | `i7-7700K 4c/8t 2017, 62 GB` |
| `calm.window_seconds` | 60 |
| `calm.foreign_cpu_mean_max`, `calm.foreign_cpu_peak_max` | 5, 25 |
| `calm.load1_max`, `calm.load1_ignored_minutes` | 1.0, 5 |
| `calm.job_cpus` | empty: every core but the first |
| `calm.pin_desktop`, `calm.wait` | true, false |

## 13. The repository's results in the history

- **LAB-134** lab shows as a run each summary a job names in `summary`, read at `main` of the mirror, and never copies it into its memory.
- **LAB-135** Its commit is the one the summary records, else the one that brought the file into git; its date is that of the commit.
- **LAB-136** Its time never counts, since its load was not measured; a summary without a duration shows "no time".

## 14. Technical choices

- **LAB-137** lab runs on Linux only.
- **LAB-138** The service and the command line build without the window and its libraries, with `--no-default-features`.
- **LAB-139** `make lab-install` installs lab in the home folder only, and `make lab-uninstall` removes it.
- **LAB-140** Everything a night needs works without a window: `run`, `report`, `fetch`, `push`, `status`, `queue`, `log`, `stop`, `pause`, `resume` and `orphan`.
- **LAB-141** `lab run` exits with the status of its job; on a batch, with 0 only when every job is ok. Ctrl-C stops its submission, `--detach` returns at once.
- **LAB-142** CI builds and tests lab when `lab/` changes.
