# Contributing

## Building

```bash
cargo build --release
```

The Blender add-on, for the system it is built on (`dist/openclare-<version>-<system>.zip`):

```bash
make addon
```

For Windows, from Linux, with the Rust target `x86_64-pc-windows-gnu` and MinGW-w64 installed:

```bash
make addon-windows
```

The engine built that way can be tested under Wine:

```bash
make test-windows WINE=/path/to/wine64
```

`make help` lists every target.

## Testing

```bash
cargo test
```

The add-on, in a Blender without interface (it needs `blender` on the `PATH`):

```bash
make addon-test
```

The loops following a real stroke of Sculpt Mode, in a Blender window drawn in a screen of its own (it needs
`xvfb-run`):

```bash
make addon-test-sculpt
```

The engine in WebAssembly, built, then run in Node (18.3 or later) against the native engine (it needs the
Rust target `wasm32-unknown-unknown`):

```bash
cargo build --release && cargo build --profile wasm -p openclare-wasm --target wasm32-unknown-unknown
node --test crates/openclare-wasm/node/test.mjs
```

The page of the website that runs it: built by its own script, visited in a headless
Chrome (Node 22 or later), or opened by hand at `http://localhost:8000/try.html`:

```bash
python3 site/build.py --try
python3 site/try_page.py target/wasm32-unknown-unknown/wasm/openclare_wasm.wasm
node --test site/test_try.mjs
python3 -m http.server --directory site/_build
```

The tests check invariants rather than frozen values: the Poincaré-Hopf theorem on the
singularities of the field, the Euler characteristic kept, a closed manifold mesh, vertices on the
surface, corners and hard edges found exactly, determinism. Where a test bounds a quality measure,
the comment says what was measured and when: the bound says when the engine got clearly worse,
not that it is good.

Tests are themselves put to the proof by breaking the engine on purpose, one small change at a
time, and counting the changes no test notices (ticket DT-058 says what is still unchecked). A new
test is worth its place when it notices a change the others let through.

## The video scenes

A scene of `video_scenes/` is at once a test, from the mouse to the mesh, and a vertical video (1080x1920)
that shows one idea:

```bash
make video-scene SCENE=draw_a_loop
```

Blender runs in a hidden screen, in a profile made for the run, on a copy of `assets/demo.blend`. Real events move the
mouse and click the buttons. It needs `blender`, `xvfb-run`, `ffmpeg`, numpy and Pillow, and takes two to four
minutes.

- **It passes**: `dist/scenes/<scene>.mp4` is the video, and `dist/scenes/<scene>.txt` the notes for its editor: a
  voice script for the add-on Text Strip Voice (Import Script), one line per thing that happens, its exact times and
  what is done in the comment above. Nothing is written in the picture.
- **It fails**: the exit code is 1, and neither file is there. The log of Blender and the screen as it was recorded
  stay in `dist/scenes/work/<scene>`.

The script holds no times, as the voices follow one another: each line starts with a pause, worked out from an
estimate of how long the lines before it take to say. The times to trust are those of the comments.

To write a scene, add `video_scenes/<scene>.py` with a generator `play(stage)`; `run.py` finds it by that.
`draw_a_loop.py` is the one to start from.

- `stage` (`stage.py`) has the hand: `move`, `click`, `drag` and `key`, each called with `yield from`; `button` finds
  a button by the command it runs, and `pixel` a point of the scene. `camera` moves the view, `hold` waits, and `wait`
  records a computation and plays it faster.
- `stage.note(said, details)` opens a note: a few words to say, then what is seen and done, for the editor. A video
  lasts 20 to 40 seconds.
- `expect(holds, said)` is the test. Check the mesh, not only that nothing failed, with a tolerance that comes from a
  measure; and show in the scene that the check can fail, as `draw_a_loop` does by remeshing without the curve.
- `head.py` has what the scenes on the head share, and `follow.py` measures whether a line of edges follows a curve
  (`make video-scene-test` tests it, without Blender).
- Look at the video before sharing it: no check says that it is clear.

## The bench

What each change does to the meshes is measured on a corpus of models against QuadriFlow and
AutoRemesher: [bench/README.md](bench/README.md) says how to run it, how a tool is
added (one function and one line in `bench/run.py`) and how a model is. The shortcuts:

| Command | What it does |
|---|---|
| `make quick MODELS=ogre,camera` | one run of the add-on per model, next to what the bench stored, in a few minutes |
| `python3 bench/run.py` | the full bench at one budget (`--target`, `--models`, `--tools`) |
| `make remeasure` | the meshes of the results measured again, without remeshing: after a change to the measures |
| `make scores` | the marks from 0 to 100 of every remesher on every model ([SCORES.md](bench/results/SCORES.md)) |
| `make pages` | one page of pictures and marks per model ([docs/models](docs/models/README.md)) |
| `make dashboard` | the pictures and the chart at the top of the README (`docs/images/dashboard`) |
| `make autoremesher` | installs AutoRemesher into `~/.local/bin` |

Rebuild before measuring: `cargo test` does not rebuild `target/release/openclare`, and the add-on
loads the engine from `blender/openclare/lib`, which `make addon` writes.

## Layout of the code

| Module | What it does |
|---|---|
| `mesh` | containers (`TriMesh`, `PolyMesh`), connectivity, OBJ, subdivision, test primitives |
| `geometry` | normals, areas, detection of feature edges |
| `hierarchy` | multi-resolution graph, to solve from coarse to fine |
| `field` | orientation field (4-RoSy), position field (4-PoSy), constraints, singularities |
| `extract` | from the field or the integer map to the graph of quads, then to faces |
| `sizing` | the size of the quads: what the shape calls for, read for a number of quads or between a largest and a smallest |
| `relax` | relaxation stage: final placement, quads drawn towards rectangles, on the surface and on hard edges |
| `spatial` | BVH, for projecting onto the source surface and casting rays through it |
| `pipeline` | the whole Instant Meshes chain |
| `remesher` | the interface the chains share, the factory that makes them by name, the `quad-layout` and `integer-grid` chains, and the analysis of a shape |
| `preprocess` | preprocessing stage: cleaning, decimation, isotropic remeshing, curvature, guide curves laid into the mesh |
| `crossfield` | cross field stage: one cross per face, alignment on curvature, singularities |
| `singularity` | simplification stage: cancelling the pairs of singularities that are not needed |
| `parametrization` | parametrization stage: cut graph, seamless (u, v) map |
| `tmesh` | layout stage: traces from the singularities, rectangular patches |
| `quantization` | quantization stage: whole lengths, connectivity of the quad mesh |
| `meshing` | meshing stage: one grid of quads per rectangle, vertices read off the map |
| `linalg` | sparse linear algebra (a wrapper round the `faer` library) |
| `config` | the one configuration of a run, presets, saving and reading back |
| `curvature` | curvatures and principal directions |
| `metrics` | quality measures of a quad mesh against its source |
| `fitting` | fitting stage: the vertices leave the surface for the mesh to keep the volume |
| `clock` | the clock of the stages, which stands still in WebAssembly |
| `creases` | crease weight per edge, for subdivision to keep the hard edges and folds of the source |
| `uv` | two layers of texture coordinates unfolded from the quad mesh: the grid and the atlas |
| `bake` | a detailed surface read onto the texture of a plainer one: its heights, or its normals as a normal map ([docs/NORMAL_MAP.md](docs/NORMAL_MAP.md)) |
| `tangents` | the tangents of a surface with texture coordinates, by MikkTSpace |
| `thickness` | thickness of the shape under each vertex, measured by rays through its inside |
| `recorder` | the `Recorder` interface through which the stages show their work, and `Silent`, which listens to nothing |
| crate `openclare-capi` | C interface of the engine: a shared library, for Blender and other hosts |
| crate `openclare-wasm` | the remesh in WebAssembly, for the page of the website that runs it, openclare LITE ([docs/WEB_REMESH.md](docs/WEB_REMESH.md)) |
| crate `blendfile` | the meshes of a Blender file, read without Blender, for that page; in [its own repository](https://github.com/marcgardent/blendfile), taken by a tag `v<version>`, under MIT OR Apache-2.0 |
| crate `openclare-cli` | the command line |
| `blender/openclare` | the Blender add-on, in Python, over the C interface |

The specification is in [ALGORITHM.md](ALGORITHM.md); what is
left to do, in [ROADMAP.md](ROADMAP.md). The chain the project started from is
Instant Meshes, written from its paper (ALGORITHM.md, section 1).

## How work is done here

- **Everything in the repository is in English**: code, comments, documents, commit messages,
  tickets.
- **The core library takes no heavy dependency.** A heavy one (Rerun, say) goes into a crate
  apart, behind an interface the core knows.
- **Tickets** are the GitHub issues, cited by their number (`#262`; an older `DT-nnn` is
  the issue whose title starts with it), with a label `severity: high`, `medium` or `low`. Every shortcut, approximation, fallback or
  thing left undone gets one; findings and measures go into its comments; a ticket done is
  closed, not deleted.
- **One change at a time**, on a branch, merged once reviewed, with what was measured in its
  description.

## Supported Blender versions

openclare supports **LTS + head**: every LTS release that Blender still maintains, from 4.5 on, and the latest
stable release. On 2026-12-23, that is 4.5 LTS, 5.2 LTS and 5.3. The releases in between, such as 5.0 and 5.1,
are not supported: the add-on may run there, but nothing is tested or fixed for them.

`blender_version_min` in `blender/openclare/blender_manifest.toml` is the oldest supported LTS. When Blender
ends an LTS or publishes a release, this section and that minimum follow.

## Versions and releases

```bash
make version INCREMENT=FIX
```

raises the last number of the version in the sources (`MINOR` or `MAJOR` raise the others): in
`Cargo.toml`, `Cargo.lock` and the manifest of the add-on. It is done on the branch of a change,
and committed with it: every change of the add-on raises it, so that Blender sees a new version.

The major number says how mature openclare is: 0.x is alpha, 1.x is beta, 2.x is final, with no suffix needed.

`make version INCREMENT=BETA` makes a beta, `1.0.0-beta`, then the next ones, `1.0.0-beta.2`; the version it is a
beta of comes next (`MAJOR`, `MINOR` or `FIX`, all three `1.0.0`). Blender takes that spelling, Semantic
Versioning's, and offers any version of the repository that is not the one installed.

**A file saved with any 1.x version stays readable in every later 1.x version**, betas included, what is experimental
included. What the add-on keeps in a `.blend` file (the properties registered on objects, meshes and scenes, the custom
properties, the face attribute `.openclare_face`) and the names of the settings, which the presets of the users write,
therefore change under these rules:

- a property is added with a default that means what files without it meant; none is renamed, removed or given another
  meaning without moving what files hold as they are opened (`blender/openclare/remesh/legacy.py`, `migrate_overlays` in
  `blender/openclare/bridge/__init__.py`);
- the items of an enumeration are kept as numbers: a new one goes last, or all have their number written;
- Blender 5 and later no longer show as a custom property what an add-on no longer registers: it is read through
  `blender/openclare/base/old_properties.py`;
- `blender/test_saved_files.py` opens the files of `blender/saved`, each saved by the version it is named after, and finds
  in them all they held. A version that keeps something new adds its file; none is ever written again.

There is no number of format in the files: none means that of 1.0. The first change that cannot be told from the data
itself adds one.

A release is built on GitHub, on demand only, by `.github/workflows/release.yml`: once the change
is merged, run the workflow `release` on `main` from the Actions tab with *release* ticked, or

```bash
make release        # gh workflow run release.yml --ref main -f release=true
```

It builds, for linux-x64 (against glibc 2.28, as Blender itself), windows-x64 (MSVC), macos-arm64
and macos-x64 (macOS 11, signed ad hoc, not notarized):

- `openclare-<version>-<platform>.zip`, the add-on, whose manifest names that system;
- `openclare-capi-<version>-<platform>.tar.gz`, the library for C: `lib/`, `include/openclare.h`,
  `LICENSE` and a `README.md` on linking it.

Each library first passes the C test (`crates/openclare-capi/tests/c/smoke.c`, `make capi-test`
here) on its own system, and the header is compared with `src/lib.rs` through cbindgen. The eight
archives and their `SHA256SUMS` then make a **draft** release `v<version>` of the commit; a version
already released stops the run. Read the draft on GitHub and publish it by hand: Zenodo archives
every published release with a DOI, and the tag is made then. A beta is published without ticking
*Set as a pre-release*: the extension repository takes the latest release, and GitHub never calls a
pre-release the latest, so Blender would not offer it. Run without *release*, the workflow
only keeps the archives with the run, from any branch.

## Licence

Contributions are under the licence of the project, GPL-3.0-or-later ([LICENSE](LICENSE)). The 3D
models by the author of the project are under CC BY-SA 4.0; those by others keep their own
licence, all listed in [CREDITS.md](CREDITS.md).
