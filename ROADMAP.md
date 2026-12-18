# Roadmap

*[Version française](ROADMAP.fr.md)*

The experimental features, and what is left to do. The stable features are in
[Features](docs/FEATURES.md); the tickets are the
[issues](https://github.com/marcgardent/openclare/issues), cited by their number.

Rewritten on 31 October 2026 from the features as they are, brought up to date on 18 December 2026. The rule since 8 October 2026
stands: what improves the mesh comes before side features.

## 1. Experimental features

Curiosities of very uneven maturity: they run and can be tried, but they may change. In the
add-on they carry the icon of a flask, and *Experimental Features*, in its preferences, hides
them all. Each says what it lacks.

### The add-on: remeshing

The panel *openclare* of the Properties editor, on the tab of the modifiers, above the stack: the
blocks *Input*, *Remesh* and *Output*, then the button.

| Name | What it is | What it lacks |
|---|---|---|
| **Density from shape** | *Density from Shape* | reads the shape with the sizes (#253) |
| **Thin parts** | *Quads Around Thin Parts* | the bound on size has known limits (#38); parts thinner than a quad at low budgets (#18) |
| **Curvature** | *Follow Curvature* | noisy scans and terrains (#21, #33) |
| **Fewer poles** | *Fewer Irregular Vertices* | a reach between 3.2 and 3.7 folds a quad on the male body (#72) |
| **Volume fit** | *Volume Fit* | the volume after subdivision is not kept; `--fitter limit-surface` keeps it, not yet in the add-on (#448) |
| **Simulation triangles** | *Output: Triangles*, for *Simulation* | a few triangles cut through another one on 3 models of 12 ([TRIANGLES.md](docs/TRIANGLES.md)) |
| **N-gons** | *Output: N-gons* | flat parts as faces of many sides, creased all round; measured on six mechanical shapes and a half cylinder, three levels of subdivision; not with curves, poles or a symmetry for the parts that take no quads |
| **SubD cage** | *Output: SubD Cage* | a prototype chain (`openclare-slices`): a cage for a Subdivision Surface, its loops along the rings planes cut across the shape, creased where a ring turns a corner, delivered with its modifier; follows no hard edge, curve, pole, symmetry or material; a closed curve (a torus, a handle) gets poles where its height tops out; fingers come out spiky and the faces lose their detail |
| **Material borders** | *Carry*: *Materials*, a line of edges between two | mostly let go on a real model (#47) |
| **Live patches** | *Live Patches*, under the button: the patches the curves close, filled with quads as they are drawn, and *Make Mesh* | broken on many shapes in practice ([PATCHES.md](docs/PATCHES.md)) |
| **Poles** | The poles of the last result, kept and drawn on it (a pole of the mesh as its own edges, one moved or added by hand as a circle with a spoke per edge); those touched imposed on the next remesh; the *Poles* block on a result | not yet measured on the bench nor tried by artists; the poles the engine added or removed to balance those placed by hand are not shown (#450) |
| **Poles tool** | The *Poles* tool, on the result: drag, add (3, 5), pin (P), remove (X), *Free All*, *Clear* | the same (#450) |

### The add-on: reflection check

The panel *Reflection Check* of the Properties editor, on the tab of the mesh, for an object under a Catmull-Clark *Subdivision Surface*, in Edit Mode.

| Name | What it is | What it lacks |
|---|---|---|
| **Cage faults** | The faults of the cage, worst first, one angle each: n-gons off their plane, triangles and n-gons that pinch, poles on a curved zone, corner quads that fold or are thin; *Show the N Worst*, the tolerances, a row selects its face or vertex | new on 16 November 2026, not yet tried on a hand-made car body; the angles are measured on the cage, not on the subdivided surface |
| **Faults overlay** | The overlay of the N worst in the 3D viewport, one colour per kind | the same; not drawn while the cage is being edited, until it has been still for 0.2 s; a cage of more than about 25 000 faces is checked on demand, with *Check*; nothing is read while a move, a slide or another modal operator runs, only once it has ended; out of X-ray a fault is hidden by the cage alone (its faces hidden in Edit Mode left out), not by another object nor by what a modifier adds, the other half of a Mirror say |
| **Repair in place** | *Repair in Place*: vertices moved to flatten the n-gons and straighten the folded and thin corner quads, every vertex, edge and face kept; creases proposed on edges folding by *Sharp From* (30°) or more, set only with *Apply the Proposed Creases*; no vertex moved beyond *Bound* (10 % of its shortest edge); each repair kept only if the score gets better; the selected faces, or the whole cage; one undo step; the score before and after per kind, and what is left with its reason | new on 16 November 2026, not yet tried on a hand-made car body; "repaired" means by the check, whose angles are measured on the cage, not on the subdivided surface; an n-gon or a pole on a curved zone is listed, not repaired |

### Platforms

| Name | What it is | What it lacks |
|---|---|---|
| **macOS** | The add-on on macOS | built and tested as a library, never run in Blender; signed ad hoc, not notarized (#110) |

### The command line

`openclare remesh` and the other commands ([USAGE.md](USAGE.md)).

| Name | What it is | What it lacks |
|---|---|---|
| **Shipped presets** | The presets shipped, `organic`, `animation`, `hard-surface` (`presets`) | measured on 22 models, not tuned |
| **Quads per turn** | `--quads-a-turn` | as *Quads per Turn* |
| **Alignment** | `--alignment` | as *Follow Curvature* (#21, #33) |
| **Fewer poles** | `--singularity-reach`, `--singularity-tolerance` | as *Fewer Irregular Vertices* (#72) |
| **Volume fit** | `--volume-fit` | as *Volume Fit* (#448) |
| **Limit surface fit** | `--fitter limit-surface` | off by default, on the command line only; creases not taken into account (#448) |
| **Thin parts** | `--quads-around` | as *Quads Around Thin Parts* (#38, #18) |
| **Quad sizes** | `--largest`, `--smallest`, `--most-quads`, `analyse` | as *Ask For: Sizes* (#253) |
| **Edge length** | `--edge-length` | older than sizes, not on the bench |
| **Group borders** | `--groups`: a line of edges between two | as *Materials* (#47) |
| **Curves** | `--curves` | as the curves (#196, #44) |
| **Poles** | `--poles`, `--poles-out` | as the poles of the add-on (#450) |
| **N-gons** | `--faces ngons`, `--creases-out` | as *Output: N-gons* |
| **SubD cage** | `--chain slices` | as *Output: SubD Cage* |
| **Sharp work edges** | `--edge-angle` | sharp edges of the work mesh, off by default, not yet the add-on's |
| **Triangles** | `--method triangles` | as *Output: Triangles*, for *Simulation* (#449) |
| **Other chains** | `--method integer-grid`, `--method instant-meshes` | other chains, kept for comparison (#9) |
| **Slow quality** | `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | a research track, on the command line only (#138, #144) |
| **Closing bound** | `--closing-work` | a bound on the work of closing the loops, in millions of states |
| **Run inspection** | `--skip-pieces-under`, `--no-close-loops` | tools to look into a run |
| **Merged poles** | `--merge-singularities` | a 3 and a 5 merged across a strip of no width, off by default; measured on 13 models, fewer arcs held open and no mesh broken |
| **Multires baseline** | `detail`, `level`: what a subdivision level misses of its source, and a level placed on its source | the measure and the projection of the Multires of openclare PRO ([USAGE.md](USAGE.md)) |
| **Reflection repair** | `repair`: the reflection repair of a cage in place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | as *Repair in Place* |
| **Reflection check** | `measure`: the reflection check, `--creases` | as *Reflection Check*; an OBJ carries no crease: without `--creases`, only borders are sharp |
| **Stages** | `field`, `parametrize`, `tmesh`, `quantize`, `preprocess` | stages of the chain one at a time: their options follow the chain |
| **Recording** | `--record`, `--record-still`, `openclare-view` (Rerun) | a version of Rerun behind, stages not shown (#35) |

### Libraries

| Name | What it is | What it lacks |
|---|---|---|
| **Rust library** | The Rust library, `openclare` | version 0: its interface changes from one version to the next |
| **Blender files** | The Rust library `blendfile`: the mesh objects of a Blender file read and written, without Blender | new on 17 December 2026, version 0 |

## 2. Experimental to stable

Each line is done when its feature meets the rule of [FEATURES.md](docs/FEATURES.md): tested,
true on the bench or on a known case, no issue *high* or *medium* left open against it. In this
order:

| Order | Features | Done when | Issues |
|---|---|---|---|
| 1 | *Density from Shape*; `--largest`, `--smallest`, `analyse` | the sizes proposed come from the user or from a measured rule, not a constant; the fingers of a body keep the quads round them that *Quads Around Thin Parts* asks | #253 |
| 2 | The curves in the sizes and the budget; `--curves` | the sizes and the budget count the curves; a curve drawn where quads can follow it is kept, every time | #196, #44 |
| 3 | *Quads Around Thin Parts*; `--quads-around` | the thin parts of the bench keep their volume at the three budgets without the bound on size going wrong | #38, #18 |
| 4 | The poles of the project and the *Poles* tool; `--poles`, `--poles-out` | measured on the bench, tried by artists, their remarks settled; the poles the engine adds or removes shown | #450 |
| 5 | *Follow Curvature*, *Fewer Irregular Vertices*, *Volume Fit*; the presets shipped | defaults tuned on the corpus; no reach folds a quad; the volume kept after subdivision | #21, #33, #72, #448 |
| 6 | *Output: Triangles*, for *Simulation*; `--method triangles` | no triangle cuts through another on the models of [TRIANGLES.md](docs/TRIANGLES.md) | #449 |
| 7 | *Materials*, the lines between them; `--groups` | the borders between materials kept on a real model, the author's car first | #47 |
| 8 | The add-on on macOS | run in Blender, notarized | #110 |

The other experimental features are tools to look into the chain (`field`, `tmesh`,
`quantize`, Rerun and the like) or research tracks (`--quality slow`): they stay experimental,
and change as the chain does.

## 3. Limits of the chain

What bounds every feature (listed in [FEATURES.md](docs/FEATURES.md#limits-of-the-chain)).
Real models look like these inputs more often than like a clean sculpt.

| Order | Track | Done when | Issues |
|---|---|---|---|
| 1 | **Small pieces** | every piece of the bench through the main chain, none empty | #34 |
| 2 | **What a mesh still loses of the shape**: deep pockets, details finer than the work mesh | the Hausdorff distance of the ogre at 3000 quads under 10 per mille | #36, #48 |
| 3 | **Dense sculpts** | a sculpt of millions of triangles remeshed in a time an artist waits for | #45 |
| 4 | **Robustness**: slivers, inversions, a bound on time | no input of the bench, or made to break it, gives an invalid mesh or runs past a stated limit | #10, #27, #194 |
| 5 | **Structure**: narrow strips, base complex | fewer patches and irregular vertices at the three budgets | #5, #20 |

## 4. New features

Each to be specified and validated when its turn comes.

| Feature | What it is | Issues |
|---|---|---|
| **Quad Shape menu** | a sphere, cylinder or disc made of quads with their ideal poles | #159 |
| **Improving a mesh from a dry run** | a run marked, the best of several kept, a part run again where it went wrong | #40 |
| **Clean triangles for 3D printing** | the same chain with six-fold stars instead of crosses | #70 |

## 5. Research

The papers, the Lean proofs and the experiments behind the quantization are on the
[research page](site/content/research.md) and in their issues (label *research-note*). What
they find comes into the chain through section 2 or 3, measured on the bench first.

## What is not planned

- The patch chain for hard surfaces (QuadWild): walls in the T-mesh do the job (#30).
- An exact integer-grid map and extraction: the direct route from the T-mesh replaced it (#1).
- Embedding the Rerun viewer in what is distributed: it stays a tool for those who work on the
  chain.
- Baking the sculpt onto the result (normal map, height, ambient occlusion): it is part of the
  pipeline of the PRO edition, with the UVs and the export.
