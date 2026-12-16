# Figures of the closing of edge loops

Renders of the male body that compare openclare with and without the closing of edge loops,
the hand-made mesh and QuadriFlow: what each shows, how to make it again, and the numbers
measured on it. The website shows `male-overview.png` on its home page.

| File | What it is | Made by |
|---|---|---|
| `male-overview.png` | the male body at 10,590 quads asked for, four meshes, edge loops coloured by kind | `make_figures.sh` |
| `male-wrist.png` | close-up of the left wrist and hand (the body's left, +X), same four meshes | `make_figures.sh` |
| `male-eye.png` | close-up of the right eye (the body's right, −X), same four meshes | `make_figures.sh` |
| `male-*.fr.png` | the three renders with French labels and legend | `make_figures.sh` (`compose.py --lang fr`) |

## The renders

Four meshes of the male body of Blender's Essentials library (CC0), all drawn with the same
orthographic camera per view:

- (a) openclare without closing: `openclare remesh <source> a.obj --preset organic --quads 10590 --no-close-loops`
- (b) openclare with closing (the default): `openclare remesh <source> b.obj --preset organic --quads 10590`
- (c) the hand-made base mesh, `bench/reference/handmade/human_male.obj`
- (d) QuadriFlow, Blender's `bpy.ops.object.quadriflow_remesh` with the parameters of
  `bench/quadriflow.py` (`use_mesh_symmetry=False`, no sharp or border preservation,
  `mode="FACES"`, `target_faces=10590`, seed 0), run by `quadriflow_scaled.py` on the source
  scaled by 100 about the origin and scaled back. Without the scaling Blender refuses the
  source: it reports any edge whose ends are within 1e-4 in every coordinate as "not manifold",
  and the 1.35-million-triangle sculpt, 1.7 units tall, has such edges (bench/quadriflow.py
  stops with "cancelled" for this reason). QuadriFlow does not depend on the scale.

Edge loops are sorted as `openclare measure` sorts them: `loops.py` is a line-by-line
port of `Connectivity::edge_loops` in `crates/openclare/src/metrics.rs`, and gives exactly the
counts and shares of `openclare measure --json` on all four meshes (checked: same
`loops_closed`, `loops_spiral`, `loops_open`, and shares equal to 1e-15). Colours: closed loops
dark blue (#0B3C8C), spiral loops vermillion (#D55E00, Okabe–Ito) twice as wide with a dark rim,
so that they stand out from closed loops in greyscale too, loops that stop at an irregular vertex
grey. The 20 triangles of the hand-made mesh are on no loop and drawn grey. The surface is light
grey, shaded by a fixed light baked into vertex colours; Blender's Workbench renders it flat, so
the colours in the images are exactly these. The numbers under each panel are those of the whole
mesh, whatever the view.

### Numbers of each panel

Measured by `openclare measure <source> <mesh> --target 10590 --json` (engine of v0.7.0, e13fadb);
the numbers are in `../experiments/results/figures.json`. Distances are per mille of the diagonal
of the source's bounding box.

| | (a) no closing | (b) closing | (c) hand-made | (d) QuadriFlow |
|---|---|---|---|---|
| faces (quads) | 10,625 (10,625) | 10,484 (10,484) | 10,590 (10,570 + 20 triangles) | 8,844 (8,844) |
| valid | yes | yes | no (triangles) | no (3 inverted faces) |
| irregular vertices | 254 | 254 | 476 | 224 |
| edges on spiral loops | **23.4%** (21 loops) | **1.46%** (11 loops) | **2.55%** (3 loops) | **35.7%** (43 loops) |
| edges on closed loops | 17.2% (172 loops) | 36.5% (303 loops) | 31.6% (321 loops) | 2.7% (31 loops) |
| mean distance to the source, ‰ | 0.184 | 0.190 | 0.172 | 1.356 |
| Hausdorff distance, ‰ | 4.78 | 4.74 | 6.47 | 31.3 |
| mean corner deviation, degrees | 4.33 | 4.29 | 9.24 | 8.79 |

Note on the wrist close-up: closing leaves spiral loops on the thumb and the back of the hand
where the mesh without closing had closed ones.

## Making them again

```sh
blender -b --factory-startup bench/scenes/human_male.blend --python-exit-code 1 \
    --python bench/blender_run.py -- --out bench/out/human_male --no-remesh
                       # bench/out/human_male/source.obj, as the bench gives it to every remesher
docs/research/closing-loops/figures/make_figures.sh
```

`make_figures.sh` builds the engine (`cargo build --release`), makes the four meshes into
`target/figures/` (or `$WORK`; meshes already there are reused), measures them, renders twelve
panels (`render_loops.py`, Blender 5.2.2, Workbench, in the background) and puts them together
(`compose.py`, Python with Pillow; Latin Modern Roman for the labels), once with English labels and
once with French ones (`--lang fr`, into `male-*.fr.png`). The source used for these
figures had MD5 `f1fe33002b731d1d41846daed6c59f5e` (1,354,880 triangles); `SOURCE=<path>` picks
another copy.

Files: `loops.py` (the loop classification, also `python3 loops.py <mesh.obj> [--edges out.txt]`
for the kind of every edge), `render_loops.py` (one panel), `compose.py` (four panels, labels and
legend), `quadriflow_scaled.py` (QuadriFlow on the scaled source), `make_figures.sh` (all of it).
