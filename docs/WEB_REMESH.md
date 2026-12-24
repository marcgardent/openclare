# openclare LITE, the remesh in the browser: requirements

*[Version française](WEB_REMESH.fr.md)*

`try.html` is a page of the site on which anyone remeshes a model with nothing to install. Blade and the workflow of the module cite section 8; the numbers 5 to 7 are not used.

## 1. The visit

- **V1** A model is dropped anywhere on the page, chosen, or the sample, a knot the page makes; of a `.blend`, one object is picked, or all of them.
- **V2** Three things are set: the number of vertices, half those of the source at first and with no upper bound; the kind, *Organic* or *Hard surface*; the adaptive size, from 0 to 100 %, which starts at that of the kind.
- **V3** *Stop* ends a run at once, and past a minute the page offers to ask for fewer vertices, and goes on.
- **V4** The view shows the source, the remesh or both, and the faces, vertices, poles and pieces are counted.
- **V5** A result made in part by the fallback method, or with pieces missing, says so.
- **V6** The result is downloaded as `<name>-quads.obj`, with the name of the object after `<name>` when one was picked, and another remesh needs no file given again.
- **V7** A link, another model or the closing of the tab asks before a run or a result not downloaded is lost; another model is refused while a run goes on.
- **V8** *About* gives the limits of LITE, the source and the licences.
- **V9** The page is in English and in French, and is used by keyboard and by finger.

## 2. Requirements

- **R1** The model never leaves the browser: nothing is uploaded, stored or measured, the Content-Security-Policy of the page refuses other hosts, and a test fails on any request that goes elsewhere or carries data.
- **R2** The page reads `.blend` of Blender 2.5 and later, `.obj` and `.stl`, and refuses any other format; a panel says what is read of each.
  - Of a `.blend`, it reads the mesh objects where they stand in the scene, with the Mirror modifiers they begin with, and says how many other modifiers and linked objects it leaves out.
  - Of a `.stl`, binary or text, it welds the vertices.
  - It reads no material, UV, normal or shape key, and refuses big-endian Blender files.
- **R3** The page writes an OBJ, in the units and the place of the input, Y up from a `.blend`.
- **R4** A Worker reads the file and computes, so that the page never freezes; *Stop* and any crash end the Worker, and the file is kept.
- **R5** The page shows the stage, the piece as "piece 3 of 12" and the time elapsed, and no percentage, which the engine cannot give.
- **R6** The page warns above 200,000 triangles or 10,000 vertices asked for, and refuses a model above 1,500,000 triangles or 150 MB, before the run.
- **R7** The engine is loaded with the first file, not before.
- **R8** Each failure of this table has its sentence, says what to do, and leaves the page usable.

| Case | What the page says |
|---|---|
| No WebAssembly or Worker | the add-on, or a recent browser |
| No WebGL | the remesh works, without the view |
| Engine not loaded | check the connection, try again |
| Unknown format | the formats read |
| File empty, gone or unreadable | that, with the cause if there is one |
| No faces, or an invalid mesh | that, with the cause the engine gives |
| Too large for R6 | the limit, and to lighten the model or take the add-on |
| Number of vertices that is not one | the least that can be asked for |
| Numerical failure | try another number of vertices, with the cause |
| Out of memory | close tabs, a lighter model, or the add-on |
| Crash of the engine | a text to copy into an issue, without the model |

- **R9** The page works in the current Chrome, Edge, Firefox and Safari on a computer; a phone gets the whole page, and a warning that memory may run short.
- **R10** The engine is built from the commit published; the page gives its version, its source and the licences of what it is made of.

## 3. Limits of the browser

- **L1** WebAssembly of 32 bits addresses 4 GiB at most, and a browser may allow less, phones much less.
- **L2** Threads need shared memory, hence a page served with the headers of T1.
- **L3** GitHub Pages lets no site set these headers, so LITE computes on one thread.
- **L4** The slow quality is not in the module, for its solver is written in C++.
- **L5** The closing of the loops of each piece is bounded by a number of states, `CLOSING_WORK`; nothing bounds the time of the other stages.

## 4. Out of scope

Guide and sharp curves, imposed poles, painted density, symmetry, quad sizes, N-gons, triangles, UV, bake, Multires, slow quality, GPU, glTF and FBX, accounts, saving, sharing, offline use, an API for other sites.

## 8. Threads

A second module, `openclare_wasm_threads.wasm`, runs the threads of the engine in Workers of the host, for Blade.

- **T1** The page is *cross-origin isolated*, by the headers `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp`.
- **T2** Where shared memory is missing, the host takes the module of one thread, whose interface is the same.
- **T3** `scripts/wasm-threads.sh` builds the module with the stable compiler, `RUSTC_BOOTSTRAP=1` letting it compile the standard library again with atomics by `-Z build-std`.
- **T4** The host makes the memory by `new WebAssembly.Memory({ initial: 256, maximum: 65536, shared: true })` and gives it to the module as `env.memory`.
- **T5** The host adds three functions to the imports of the module of one thread: `openclare_spawn(job, stack, tls)`, then `openclare_tls_size()` and `openclare_tls_align()`, which return the exports `__tls_size` and `__tls_align`.
- **T6** The host calls `openclare_threads(count)` once, before any run; it returns the number of threads, and calls `openclare_spawn` for each.
- **T7** For each `openclare_spawn`, the host starts a Worker given `{ module, memory, job, stack, tls }`, which does in this order:
  1. instantiate the module on that memory;
  2. set `__stack_pointer.value = stack`;
  3. call `__wasm_init_tls(tls)`;
  4. call `openclare_thread(job)`, which does not return.
- **T8** In a browser, the engine runs in a Worker, for the main thread may not wait on shared memory.
- **T9** That Worker is left idle after `openclare_threads`, by an `await`, for the Workers it starts may begin only then.
- **T10** The run then goes as with one thread, and its instance and its Workers are ended with it.
- **T11** Small blocks of memory come from a cache of each thread, `crates/openclare-wasm/src/alloc.rs`: the allocator of the standard library has one lock, and makes four threads slower than one.
- **T12** On the torus of the tests, the module writes the same file, byte for byte, as the module of one thread.

`crates/openclare-wasm/node/engine.mjs` and `thread.mjs` are a host that follows T4 to T10.
