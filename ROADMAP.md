# Roadmap

*[Version française](ROADMAP.fr.md)*

The experimental features, and what is left to do. The stable features are in
[Features](docs/FEATURES.md); the tickets are the
[issues](https://github.com/marcgardent/openclare/issues), cited by their number.

## 1. Experimental features

Curiosities of very uneven maturity: they run and can be tried, but they may change. In the
add-on they carry the icon of a flask, and *Experimental Features*, in its preferences, hides
them all. Each says what it lacks.

### The add-on: remeshing

The panel *openclare* of the Properties editor, on the tab of the modifiers, above the stack: the
blocks *Input*, *Remesh* and *Output*, then the button.

| Name | What it is | What it lacks |
|---|---|---|
| **Density from shape** | *Density from Shape*: a density painted from the shape, smaller quads where it calls for them | reads the shape with the sizes (#253) |
| **Thin parts** | *Quads Around Thin Parts*: the fewest quads round a finger or the tip of an ear, for it to keep its volume | the bound on size has known limits (#38); parts thinner than a quad at low budgets (#18) |
| **Curvature** | *Follow Curvature*: how strongly the edges follow the directions in which the shape bends, against how smoothly they flow | seems to work, needs thorough tests; on a symmetric shape the result is not quite a mirror without *Symmetry*; noisy scans and terrains (#21, #33) |
| **Fewer poles** | *Fewer Irregular Vertices*: irregular vertices close to one of the opposite kind cancelled with it, for meshes meant to deform | a reach between 3.2 and 3.7 folds a quad on the male body (#72) |
| **Volume fit** | *Volume Fit*: the vertices moved off the surface at the end, for the mesh to keep the volume of the shape | the volume after subdivision is not kept; `--fitter limit-surface` keeps it, not yet in the add-on (#448) |
| **Simulation triangles** | *Output: Triangles*, for *Simulation*: triangles of even size and shape, for simulation, 3D printing and collision | a few triangles cut through another one on 3 models of 12 ([TRIANGLES.md](docs/TRIANGLES.md)) |
| **N-gons** | *Output: N-gons*: the flat parts as faces of many sides, for fewer faces that subdivide the same | flat parts as faces of many sides, creased all round; measured on six mechanical shapes and a half cylinder, three levels of subdivision; not with curves, poles or a symmetry for the parts that take no quads |
| **SubD cage** | *Output: SubD Cage*: a low cage for a Subdivision Surface, delivered with its modifier | a prototype chain (`openclare-slices`): a cage for a Subdivision Surface, its loops along the rings planes cut across the shape, creased where a ring turns a corner, delivered with its modifier; follows no hard edge, curve, pole, symmetry or material; a closed curve (a torus, a handle) gets poles where its height tops out; fingers come out spiky and the faces lose their detail |
| **Material borders** | *Carry*: *Materials*, a line of edges between two | mostly let go on a real model (#47) |
| **Live patches** | *Live Patches*, under the button: the patches the curves close, filled with quads as they are drawn, and *Make Mesh* | large patches do not work; broken on many shapes in practice ([PATCHES.md](docs/PATCHES.md)) |
| **Poles** | The poles of the last result, kept and drawn on it (a pole of the mesh as its own edges, one moved or added by hand as a circle with a spoke per edge); those touched imposed on the next remesh; the *Poles* block on a result | not yet measured on the bench nor tried by artists; the poles the engine added or removed to balance those placed by hand are not shown (#450) |
| **Poles tool** | The *Poles* tool, on the result: drag, add (3, 5), pin (P), remove (X), *Free All*, *Clear* | dragging the poles tried by Marc; needs stress tests; the poles the engine adds or removes are not shown (#450) |

### The add-on: reflection check

The panel *Reflection Check* of the Properties editor, on the tab of the mesh, for an object under a Catmull-Clark *Subdivision Surface*, in Edit Mode.

| Name | What it is | What it lacks |
|---|---|---|
| **Cage faults** | The faults of the cage, worst first, one angle each: n-gons off their plane, triangles and n-gons that pinch, poles on a curved zone, corner quads that fold or are thin; *Show the N Worst*, the tolerances, a row selects its face or vertex | new on 16 November 2026, not yet tried on a hand-made car body; the angles are measured on the cage, not on the subdivided surface |
| **Faults overlay** | The overlay of the N worst in the 3D viewport, one colour per kind | the same; not drawn while the cage is being edited, until it has been still for 0.2 s; a cage of more than about 25 000 faces is checked on demand, with *Check*; nothing is read while a move, a slide or another modal operator runs, only once it has ended; out of X-ray a fault is hidden by the cage alone (its faces hidden in Edit Mode left out), not by another object nor by what a modifier adds, the other half of a Mirror say |
| **Repair in place** | *Repair in Place*: vertices moved to flatten the n-gons and straighten the folded and thin corner quads, every vertex, edge and face kept; creases proposed on edges folding by *Sharp From* (30°) or more, set only with *Apply the Proposed Creases*; no vertex moved beyond *Bound* (10 % of its shortest edge); each repair kept only if the score gets better; the selected faces, or the whole cage; one undo step; the score before and after per kind, and what is left with its reason | does not work, as Marc found it; new on 16 November 2026, not yet tried on a hand-made car body; "repaired" means by the check, whose angles are measured on the cage, not on the subdivided surface; an n-gon or a pole on a curved zone is listed, not repaired |

### Platforms

| Name | What it is | What it lacks |
|---|---|---|
| **macOS** | The add-on on macOS | built and tested as a library, never run in Blender; signed ad hoc, not notarized (#110) |

### The command line

`openclare remesh` and the other commands ([USAGE.md](USAGE.md)).

| Name | What it is | What it lacks |
|---|---|---|
| **Shipped presets** | The presets shipped, `organic`, `animation`, `hard-surface` (`presets`) | measured on 22 models, not tuned |
| **Quads per turn** | `--quads-a-turn`: the quads that go round a cylinder, whatever its radius | as *Quads per Turn* |
| **Alignment** | `--alignment`: the pull of the edges towards the directions of curvature | as *Follow Curvature* (#21, #33) |
| **Fewer poles** | `--singularity-reach`, `--singularity-tolerance`: opposite irregular vertices closer than a reach cancelled, and what that may cost | as *Fewer Irregular Vertices* (#72) |
| **Volume fit** | `--volume-fit`: how far the vertices leave the surface to keep the volume | as *Volume Fit* (#448) |
| **Limit surface fit** | `--fitter limit-surface`: the volume kept against the surface a Catmull-Clark subdivision of the mesh converges to | off by default, on the command line only; creases not taken into account (#448) |
| **Thin parts** | `--quads-around`: the fewest quads round a thin part | as *Quads Around Thin Parts* (#38, #18) |
| **Quad sizes** | `--largest`, `--smallest`, `--most-quads`: the sizes of the quads instead of their number; `analyse` proposes them | as *Ask For: Sizes* (#253) |
| **Edge length** | `--edge-length`: a length of edge instead of a number of quads | older than sizes, not on the bench |
| **Group borders** | `--groups`: a line of edges between two | as *Materials* (#47) |
| **Curves** | `--curves`: lines for the quad mesh to have edges along, read from a file | as the curves (#196, #44) |
| **Poles** | `--poles`, `--poles-out`: poles placed by hand, read from a file, and the poles of the result written | as the poles of the add-on (#450) |
| **N-gons** | `--faces ngons`, `--creases-out`: the flat parts as faces of many sides, and the creases to set on them | as *Output: N-gons* |
| **SubD cage** | `--chain slices`: the prototype chain of *Output: SubD Cage* | as *Output: SubD Cage* |
| **Sharp work edges** | `--edge-angle`: the sharp edges of the work mesh | sharp edges of the work mesh, off by default, not yet the add-on's |
| **Triangles** | `--method triangles`: even triangles instead of quads | as *Output: Triangles*, for *Simulation* (#449) |
| **Other chains** | `--method integer-grid`, `--method instant-meshes`: other remeshing chains | other chains, kept for comparison (#9) |
| **Slow quality** | `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | a research track, on the command line only (#138, #144) |
| **Closing bound** | `--closing-work`: the most work the closing of the loops of a piece may do | a bound on the work of closing the loops, in millions of states |
| **Run inspection** | `--skip-pieces-under`, `--no-close-loops`: the small pieces left out, the loops left as they come | tools to look into a run |
| **Merged poles** | `--merge-singularities`: a 3 and a 5 merged instead of held one quad apart | a 3 and a 5 merged across a strip of no width, off by default; measured on 13 models, fewer arcs held open and no mesh broken |
| **Multires baseline** | `detail`, `level`: what a subdivision level misses of its source, and a level placed on its source | the measure and the projection of the Multires of openclare PRO ([USAGE.md](USAGE.md)) |
| **Reflection repair** | `repair`: the reflection repair of a cage in place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | as *Repair in Place* |
| **Reflection check** | `measure`: the reflection check, `--creases` | as *Reflection Check*; an OBJ carries no crease: without `--creases`, only borders are sharp |
| **Stages** | `field`, `parametrize`, `tmesh`, `quantize`, `preprocess`: the stages of the chain run one at a time | stages of the chain one at a time: their options follow the chain |
| **Recording** | `--record`, `--record-still`, `openclare-view`: what each stage makes recorded, to open in the Rerun viewer | a version of Rerun behind, stages not shown (#35) |

### Libraries

| Name | What it is | What it lacks |
|---|---|---|
| **Rust library** | The Rust library `openclare`: the engine, for a program in Rust | version 0: its interface changes from one version to the next |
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
