# openclare LITE: remeshing in the browser

*[Version française](WEB_REMESH.fr.md)*

A page, `try.html`, on which anyone tries the remesh with nothing to install: drop a model, say
how many vertices, take the mesh of quads. The remesh only.

**State:** milestones 1 to 3 are merged; milestone 4, the opening, puts the page online. The
decisions behind it are in section 6, the study that came first in section 7, the module with threads for Blade in section 8.

## 1. The visit

The page is an application, full window and dark: the 3D view on the left, the settings in a
column on the right, a status bar under both.

1. **Give a model**: dropped anywhere, chosen, or the sample, a knot made by the page. It shows in
   3D, its vertices, faces and triangles counted. Of a `.blend` one picks an object, or all of them.
2. **Set** three things: the number of vertices, half those of the source unless one says
   otherwise, with no upper bound; the kind of model, *Organic* or *Hard surface*, the shipped
   presets; the adaptive size, from 0 to 100 %, which starts at that of the kind.
3. **Remesh.** The stage under way and the time elapsed are in the status bar, whose press shows
   the whole log; *Stop* ends it at once. Nothing bounds the time of the engine (#27): past a
   minute the page offers to ask for fewer vertices, and goes on.
4. **Look** at the source, the remesh or both, by a switch over the view. The faces, vertices,
   poles and pieces are counted; a result made in part by the fallback chain, or with pieces
   missing, says so. The space bar turns the model about its vertical axis.
5. **Download** `<name>-quads.obj`. Change a setting and remesh without giving the file again.

A computation that runs, or a result not downloaded, is not lost without a word: a link or another
model asks, closing the tab has the browser ask. *About* tells the limits of the browser version,
and links the source and the licences. English and French; usable by keyboard and by finger.

## 2. Requirements

- **R1. The model never leaves the browser.** No upload, no storage, no analytics. The page's
  Content-Security-Policy (a meta tag, Pages setting no header) refuses requests to other hosts,
  and a test fails on any request made after the engine is loaded.
- **R2. Formats in:** `.blend` (Blender 2.5 and later), `.obj`, `.stl` (binary and text, its
  vertices welded). A panel says what is read of each. Of a Blender file: the mesh objects where
  they stand in the scene, with the Mirror modifiers they begin with; without the other modifiers,
  the shape keys and the linked files, which the page tells; big-endian files are refused.
  Materials, UVs and normals are ignored. Other formats are refused by name.
- **R3. Format out:** OBJ, in the units and place of the input; Y up from a `.blend`.
- **R4. A Worker** reads the file, computes, and hands the result over: the page never freezes.
  *Stop*, and any crash, end the Worker; the file is kept, so the visitor can try again.
- **R5. Progress:** the name of the stage, "piece 3 of 12", the time elapsed. No percentage: the
  engine has none to give.
- **R6. A limit on the input**, told before the computation: a warning above 200,000 triangles or
  10,000 vertices asked for, a refusal above 1,500,000 triangles or 150 MB, with what to do.
- **R7. Nothing is loaded before it is needed:** the engine, on the first file.
- **R8. Every failure has its sentence**, in words of the visitor, with what to do, and the page
  stays usable:

| Case | What the page says |
|---|---|
| No WebAssembly or Worker | this browser cannot run it; the add-on |
| No WebGL | the remesh and the download work, without the view |
| Engine not loaded | check the connection, try again |
| Unknown format | the formats read |
| File empty, gone, or that cannot be read | that, with the line and the cause where there are some |
| No faces, or an invalid mesh | that, with the engine's cause |
| Too large (R6) | the limit, what to do |
| Number of vertices that is not one | the least that can be asked for |
| Numerical failure | try another number of vertices, with the engine's cause |
| Out of memory | close tabs, a lighter model, or the add-on |
| Crash of the engine | what was asked (no model), to copy into an issue |

- **R9. Browsers:** the current Chrome, Edge, Firefox and Safari on a computer. A phone gets the
  whole page and a word that it may run short of memory.
- **R10. The same engine** as the add-on of the commit, with its version on the page, a link to
  its source (GPL), and the licences of what is compiled into it.

## 3. How it is made

- `crates/openclare-wasm`: a thin crate, its own small binary interface (give bytes, run, read
  the result, a call at each stage).
- `crates/blendfile`: reads Blender files without Blender, by the layout they tell of
  themselves; whatever they say is checked.
- In the core, one thing only: a clock which reads zero on `wasm32-unknown-unknown`.
- `[profile.wasm]` of the workspace: the release without its line numbers.
- `site/try`: plain JavaScript modules, no framework, no bundler, no CDN, the three.js of the site.
  OBJ and STL are read by the page, and the engine is handed an OBJ.
- `scripts/wasm_licences.py`: the licences of the crates compiled in, from `Cargo.lock`, and the
  notices of the Rust standard library.
- `site/try_page.py <module>`, after `site/build.py --try`, writes the page, in a folder named after what it holds, so
  that a browser never mixes two versions; `pages.yml` builds the module from the commit.
- Tests: `crates/openclare-wasm/node/test.mjs` (the module against the native engine),
  `site/test_try.mjs` (the page in Chrome and Edge, on a computer and on a phone's screen) and
  `site/test_try_firefox.mjs` (Firefox).

## 4. Out of scope

Guide and sharp curves, imposed poles, painted density, symmetry, quad sizes, N-gons, triangles,
UV, bake, Multires, slow quality, GPU, glTF and FBX, accounts, saving, sharing, offline
use, an API for other sites.

## 5. Milestones

1. **The engine in wasm** (done): crate, clock, CI build, a test in Node against the native engine.
   The batch `wasm-native` of lab, its figures, is no longer waited for since 1 December 2026,
   when Marc put delivery first.
2. **Remesh without 3D** (done): OBJ, settings, Worker, stages, *Stop*, errors, R1's test.
3. **3D, STL, sample** (done), then Blender files, About, and what is asked before a loss.
4. **Opening**: the licences, the trials in the browsers (R9), `--remesh` in `pages.yml`, a *Try it*
   button in the navigation, on the home page and in the README. Merging it puts the page online.

Tried on 1 December 2026: Chrome 145 (33 tests) and Firefox 161 (5 tests) whole, the closing of a
tab included; phone and tablet screens emulated in Chrome; WebKitGTK 2.52, which shares its engine
with Safari, the sample only. Not tried: Safari itself, a true phone. Edge runs the Chrome tests in
the CI.

## 6. Decisions by Marc

On 30 November 2026 as recommended, some changed on 1 December, when Marc asked for an application
rather than a page of the site, in the manner of Blade.

| # | Question | Decision |
|---|---|---|
| D1 | Settings shown | the number of vertices, Organic or Hard surface, the adaptive size |
| D2 | Formats in | OBJ, STL and `.blend`; GLB later if asked for |
| D3 | Format out | OBJ only |
| D4 | Limits | R6; no upper bound on what is asked for. The 4.7 million model did go through, at 3.3 of 4 GiB: too close |
| D5 | Threads | none for the page: one thread, no special header. On 4 December 2026, for Blade on Marc's own server: a second module with threads (section 8), the one-thread module kept beside it |
| D6 | Hosting | the present site, GitHub Pages, under `try.html` |
| D7 | The wasm served | built from `main` at each publication, rather than from the latest release |
| D8 | R1 as a requirement | yes, with CSP and test |
| D9 | Sample model | a knot made by the page |
| D10 | Interface of the crate | by hand, no wasm-bindgen |
| D11 | Place on the site | a *Try it* button in the navigation and on the home page, at milestone 4 |
| D12 | Name and looks | *openclare LITE*, with a design of its own, not `style.css` |

## 7. The study that came first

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
  compiled (`rust-src` is not installed on nightly). It has been since, by the stable compiler: section 8.
- wasm64 would lift the 4 GiB, but Safari does not ship it.

**Unknown:** the time. None is given here, for none was measured by lab. What the code says is
that the closest-point searches run on the whole input, on one thread; what the probe shows is
that the quads asked for, through the quantization, weigh more than the triangles. This is the
main risk of the project.

**Found since, in milestone 1.** A search of the quantization can go on with no end in sight in the
native engine too: the body of `bench/reference/handmade/human_male.obj` at 3,000 quads, stopped
after 8 minutes on a loaded machine (a bound, not a time), in `Network::negative_walk`. So the
risk is the engine's rather than wasm's, and *Stop* is not enough for a page: see #27.

## 8. Threads (for Blade)

A second module, `openclare_wasm_threads.wasm`, runs rayon's threads in Workers of the host, on one
shared memory. It needs a page that is *cross-origin isolated* (`crossOriginIsolated`: the headers
`Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp`),
which GitHub Pages cannot send; elsewhere, and where shared memory is missing (some iPads), the host
takes the module of one thread, which stays as it was.

**Built by** `scripts/wasm-threads.sh`: the standard library compiled again with the atomics of
wasm (`-Z build-std`), by the stable compiler with `RUSTC_BOOTSTRAP=1`, no nightly; the memory is
imported and shared, and the module exports `__stack_pointer`, `__wasm_init_tls`, `__tls_size`
and `__tls_align` besides its own. Small blocks come from a cache of each thread
(`crates/openclare-wasm/src/alloc.rs`): the standard library's allocator takes one lock spun on
for the whole memory, and with four threads it made the run slower than with one.

**The protocol**, with no wasm-bindgen (D10), as `crates/openclare-wasm/node/engine.mjs` and
`thread.mjs` do it:

1. The host makes a shared memory (`new WebAssembly.Memory({ initial: 256, maximum: 65536, shared:
   true })`) and instantiates the module with it as `env.memory`, and the imports of the module of
   one thread, plus three: `openclare_spawn(job, stack, tls)`, `openclare_tls_size()` and
   `openclare_tls_align()` (the values of the exports `__tls_size` and `__tls_align`).
2. It calls `openclare_threads(count)` once, before any run: the number of threads made. For each,
   the module calls `openclare_spawn`, and the host starts a Worker given `{ module, memory, job,
   stack, tls }`, which instantiates the module on that memory, sets `__stack_pointer.value =
   stack`, calls `__wasm_init_tls(tls)`, then `openclare_thread(job)`, which does not return.
3. Then the run as with one thread: `openclare_input`, `openclare_remesh`, the outputs. The
   instance and its Workers are ended with it; nothing outlives a run.

In a browser, the engine runs in a Worker (a wait on shared memory is refused on the main thread),
and a Worker started from it may only begin once it is idle: the host gives the threads time to
start before the run, as an `await` after `openclare_threads`.

**What it gives.** The closing of the loops is bounded by 300 million states a thread
(`CLOSING_WORK`): with more threads, more loops close in the same time. Pablo, Blade's parrot (10
pieces), at 1857 quads, under Node 22 on the i7-7700K (4 cores, 2017) at load 3 to 4: one thread
28 s and 12.9 % of the loop edges in spirals; four threads 22 s and 9.0 %, at 172 MiB. On a
torus, the module with one or three threads writes the file of the module without threads, byte
for byte (`test.mjs`).
