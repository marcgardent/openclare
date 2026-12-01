# Remeshing in the browser: specification

*[Version française](WEB_REMESH.fr.md)*

**State:** validated on 30 November 2026, D1 to D11 as recommended; milestone 1
(`crates/openclare-wasm`) merged, milestones 2 and 3 (`site/try`) written together. On 1 December 2026 Marc put delivery first: the
batch `wasm-native` is no longer waited for, and D5 stands as recommended. The same day
Marc asked for an application rather than a page of the site, in the manner of Blade; what follows is superseded by
it where they differ: **(a)** full window and dark, the 3D view on the left, the settings in a column on the right, a
*Source / Both / Remesh* switch over the view; **(b)** a file dropped anywhere is loaded; **(c)** the space bar turns the
model about its vertical axis; **(d)** what is asked for is a number of vertices, half those of the source unless one says
otherwise, with no upper bound (D1, D4: a warning above 10,000, the refusal above 1,500,000 triangles stays); **(e)** STL is
read by the page and handed to the engine as OBJ (R2); **(f)** the sample is a knot made by the page (D9); **(g)** `try.html`
has a design of its own, not `style.css`; **(h)** the page reads `.blend` (Blender 2.5 and later) as well as `.obj` and `.stl`,
and says in a panel what it reads of each: `crates/openclare-blend` gives the mesh objects, one or all, where they stand,
without the modifiers, shape keys and linked files, which the page tells; big-endian files are refused; **(i)** an *About* sheet tells the limits of the browser version. Marc has ruled threads out (D5);
**(j)** a third setting, the adaptive size, from 0 to 100 % (D1), which starts at that of the kind of model; **(k)** the page is named *openclare LITE*; **(l)** a computation that runs, or a
result not downloaded, is not lost without a word: a link or another model asks, the tab has the browser ask. Section 1 is the
study that came before it.

A page of the website where anyone tries the remesh without installing anything: drop a model,
say how many quads, get the quad mesh. The remesh only.

## 1. What was checked

On `main` at `4797369`, rustc 1.100.0, target `wasm32-unknown-unknown`, with a throwaway probe
that is not in the repository.

**It compiles.** `cargo build --release --target wasm32-unknown-unknown -p openclare` succeeds
without a change, faer and rayon included.

**It does not run as it is, for one reason found:** `std::time::Instant::now` panics there
("time not implemented on this platform"), at the first stage. With the clock replaced in a
copy of the core, every run below but one reached its end. The rest, as read in the code or seen running:

| What | In wasm32 |
|---|---|
| Clock (`Instant`) | panics: to be replaced. The remesh only reports times, and decides nothing on them, outside the slow quality |
| Threads (`thread::scope`, rayon) | pieces are meshed one after the other (`available_parallelism` fails, so 1); rayon runs on the calling thread |
| Files, environment | debugging switches and OBJ by path only; `parse_obj` and `write_obj` take any stream |
| Exact solver (HiGHS, C++) | not in the core: the slow quality is left out |
| Panics | abort: the instance is lost; `catch_unwind` of the C interface catches nothing |
| 32-bit `usize` | no failure seen on the models below; not audited |

**Measured** with the organic preset, one thread, Node 24; the memory is the size of the wasm
memory at the end, which never shrinks, so the peak, OBJ text included:

| Model | Triangles | Quads asked | Faces, wasm | Faces, native | Memory |
|---|---|---|---|---|---|
| cube | 3,072 | 1,000 | 1,014 | 1,014 | 39 MiB |
| suzanne (3 pieces) | 15,744 | 3,000 | 2,980 | 2,980 | 61 MiB |
| camera (42 pieces) | 34,600 | 3,000 | 3,139 | 3,139 | 41 MiB |
| spot | 100,250 | 3,000 | 2,952 | 2,952 | 79 MiB |
| spot | 100,250 | 10,000 | 9,974 | not run | 199 MiB |
| ogre | 199,764 | 3,000 | 2,957 | not run | 288 MiB |
| ogre | 199,764 | 20,000 | not ended (below) | not run | 317 MiB at least |
| human_male | 1,354,880 | 3,000 | 2,970 | not run | 868 MiB |
| ogre_hp | 4,686,394 | 3,000 | 2,999 | not run | 3,303 MiB |

- **`ogre` at 20,000 quads did not end**: stopped in its quantization by the 50-minute bound of the probe, on a loaded
  machine, its process holding 1.2 GB. The bound is not a measure of time. Nor was the native
  engine run on it: this may well not be wasm's doing. At 3,000 quads it goes through.
- None of the runs that ended fell back to the other chain. The files are not identical to the byte
  between wasm and native (floating point); the counts are.
- The probe is 2.5 MB, 732 kB in gzip, 555 kB in Brotli. SIMD changes the size by under 1%.
- In Chrome 145 (headless), in a Worker, on a page with no isolation header: `spot` went to its
  end, 2,952 faces, 79 MiB. `SharedArrayBuffer` is not defined there.
- The memory follows the input, some 0.7 kB a triangle on the two large ones. The quads asked for
  count as well, through the quantization: `ogre` takes 116 MiB up to it and 288 MiB after.

**Documented by others, not tried here:**

- wasm32 addresses 4 GiB at most; a browser may allow less, phones much less.
- Threads need `SharedArrayBuffer`, so the COOP and COEP headers. GitHub Pages does not let a
  site set them ([discussion 13309](https://github.com/orgs/community/discussions/13309), still
  asked for in October 2026); our site is served without them (checked). A service worker can add
  them (`coi-serviceworker`, MIT), at the cost of a reload on the first visit, and not in
  Firefox's private windows.
- Threaded wasm needs nightly Rust and a standard library rebuilt; the threaded build was **not**
  compiled (`rust-src` is not installed on nightly).
- wasm64 would lift the 4 GiB, but Safari does not ship it.

**Unknown:** the time. None is given here, for none was measured by lab. What the code says is
that the closest-point searches run on the whole input, on one thread; what the probe shows is
that the quads asked for, through the quantization, weigh more than the triangles. This is the
main risk of the project, and milestone 1 measures it before the page is written.

**Found since, in milestone 1.** A search of the quantization can go on with no end in sight in the
native engine too: the body of `bench/reference/handmade/human_male.obj` at 3,000 quads, stopped
after 8 minutes on a loaded machine (a bound, not a time), in `Network::negative_walk`. So the
risk is the engine's rather than wasm's, and *Stop* is not enough for a page: see #27.

Nothing existed before: no wasm code, issue or pull request. Reused: the site's design, its
three.js and its viewer, already served without a CDN.

## 2. The visit

1. **Drop** a file, or choose one, or take the sample. The model shows in 3D, with its triangles
   and pieces counted.
2. **Set** the number of quads (default 3,000, from 100 to 10,000) and the kind of model:
   *Organic* or *Hard surface*, the shipped presets.
3. **Remesh.** The stage under way and the time elapsed show; *Stop* ends it at once. Nothing bounds the time of the
   engine (#27): past a minute the page offers fewer quads, and goes on.
4. **Look** at the quads drawn as quads, over the model or alone, with the faces, poles and
   pieces counted. A result made by the fallback chain, or with pieces missing, says so.
5. **Download** `<name>-quads.obj`. Change a setting and remesh without dropping the file again.
   Under the download, one line: the Blender add-on does the rest.

English and French, as every page. Usable by keyboard, light and dark.

## 3. Requirements

- **R1. The model never leaves the browser.** No upload, no storage, no analytics. The page's
  Content-Security-Policy (`default-src 'self'`, the engine allowed besides, in a meta tag, Pages setting no header) refuses requests to other hosts, the page says
  in one sentence that the model stays on the machine, and a test fails on any request made after
  the engine is loaded.
- **R2. Formats in:** OBJ and STL (binary and text; its vertices welded). Faces with more than
  three sides are triangulated. Materials, UVs and normals are ignored. Other formats are
  refused by name.
- **R3. Format out:** OBJ, in the units and place of the input. glTF and STL have no quads.
- **R4. A Worker** reads the file, computes, and hands the result over: the page never freezes.
  *Stop*, and any crash, end the Worker and start a clean one; the file is kept, so the visitor
  can try again.
- **R5. Progress:** the name of the stage, "piece 3 of 12", the time elapsed. No percentage: the
  engine has none to give.
- **R6. A limit on the input**, told before the computation starts and counted from the file: a
  warning above 200,000 triangles, a refusal above 1,500,000 triangles or 150 MB. The refusal
  says what to do: Decimate in Blender, or the add-on. Figures to be set again by milestone 1.
- **R7. Nothing is loaded before it is needed:** the engine on the first file or on the sample.
- **R8. Every failure has its sentence**, in words of the visitor, with what to do, and the page
  stays usable:

| Case | What the page says |
|---|---|
| No WebAssembly or Worker | this browser cannot run it; the add-on |
| No WebGL | the remesh and the download work, without the view |
| Unknown format | the formats read |
| File that cannot be read | the line and the cause, as the engine gives them |
| Empty, or invalid mesh | the engine's cause |
| Too large (R6) | the size, the limit, what to do |
| Numerical failure | try another number of quads, or report it |
| Out of memory | close tabs, a lighter model, or the add-on |
| Crash of the engine | what was asked (no model), to copy into an issue |

- **R9. Browsers:** the current Chrome, Edge, Firefox and Safari on a computer. A phone gets the
  page and a word that it may run short of memory.
- **R10. The same engine** as the add-on of the commit, with its version on the page and a link to
  its source (GPL).

## 4. How it is made

- `crates/openclare-wasm`: a thin crate, its own small binary interface (give bytes, run, read
  the result, a call at each stage), no dependency but the core.
- `[profile.wasm]` of the workspace: the release without its line numbers.
- In the core, one thing only: a clock which reads zero on `wasm32-unknown-unknown`.
- STL reading is in that crate, not in the core.
- The page: plain JavaScript modules, no framework, no bundler, no CDN, the three.js of the site.
- `pages.yml` builds the wasm from the commit and `site/build.py` places it. Until milestone 4
  the page is built only with an option of `build.py`, for `main` is published at each push.
- Design: "Plan d'atelier", `style.css` as it is; teal for the action, vermillion for the poles
  and the failures.

## 5. Out of scope

Loops and guide curves, imposed poles, painted density, symmetry, sizes, N-gons, triangles, UV,
bake, Multires, slow quality, threads, GPU, glTF/FBX/.blend, accounts, saving, sharing, offline
use, an API for other sites.

## 6. Milestones

Each is one pull request, reviewed before the next.

1. **The engine in wasm.** Crate, clock, CI build, a test in Node (the models of the corpus go
   through, counts as native), and a batch of lab: wasm against native, 10,000 to 1,400,000
   triangles, 1,000 to 20,000 quads. *Delivered:* a wasm file and the figures; R6 and D4 are
   settled on them, or the project is stopped.
   In Node the figures of the lab also say the memory at its peak and the seconds of each stage.
2. **Remesh without 3D.** OBJ in, settings, Worker, stages, *Stop*, errors, OBJ out, EN and FR,
   R1's test. *Delivered:* the whole visit on a local build.
3. **3D, STL, sample.** The model and the quads seen. *Delivered:* the page as visitors will have
   it, local.
4. **Opening.** Tests in Chrome, Firefox and Safari (R9), the option removed, the link in the
   navigation, the home page and the README. *Delivered:* the page online, on Marc's merge.

## 7. Decisions for Marc

| # | Question | Recommended |
|---|---|---|
| D1 | Settings shown | the number of quads, and Organic or Hard surface; nothing else |
| D2 | Formats in | OBJ and STL; GLB later if asked for |
| D3 | Format out | OBJ only |
| D4 | Limits | at most 10,000 quads; warning at 200,000 triangles, refusal at 1,500,000; set again after milestone 1. The 4.7 million model did go through, at 3.3 of 4 GiB: too close |
| D5 | Threads | none: one thread, no special header; taken up again if milestone 1 is too slow |
| D6 | Hosting | the present site, GitHub Pages, under `try.html` |
| D7 | The wasm served | built from `main` at each publication, rather than from the latest release |
| D8 | R1 as a requirement | yes, with CSP and test |
| D9 | Sample model | *Spot* (free of use, 100,000 triangles, checked here), as a lighter version if milestone 1 asks for it |
| D10 | Interface of the crate | by hand, no wasm-bindgen |
| D11 | Place on the site | a *Try it* button in the navigation and on the home page, at milestone 4 |
