# Use cases

What openclare is used for, noted as each one comes up: who needs it, what it asks of the tool,
what serves it, and where that stands. The Community edition is the retopology tool; the PRO
edition is the pipeline built on it, from the remesh to the export.
A French version is in [USE_CASES.fr.md](USE_CASES.fr.md).

**State:** *done* is in the add-on of `main`, *experimental* when [FEATURES.md](FEATURES.md) says so; *review* is in a pull request; *planned* has a ticket.

## Retopology

| Use | Who | What it asks | What serves it | Edition | State |
|---|---|---|---|---|---|
| A sculpt made into a mesh to animate | character artists | quads, few irregular vertices, loops round eyes, mouth and joints | the remesh; loops drawn on the model with the tools of the loops (draw, ring round a limb, move, push, smooth, delete), the quads along them shown, each loop locked (never let go of: hard edges give way to it) or free, listed as the outliner lists collections: each one hidden in the viewport, taken out of the remesh to try without it, or mirrored across X, Y, Z ([LOOP_EDITING.md](LOOP_EDITING.md)) | Community | done; the loops experimental, cutting and picking them under way |
| A mechanical part made into clean quads | hard-surface modellers | its hard edges kept as lines of edges | Hard Edges, Marked Sharp | Community | done |
| A mesh ready for subdivision | modellers | the hard edges to stay sharp under a Subdivision Surface | crease weights on the hard edges, and on the edges along a loop as the loop says | Community | withdrawn on 2026-12-06: retopology makes the low poly, which is not subdivided; crease weights stay for N-gons and for the PRO Multires |
| A mesh that keeps the shape once subdivided | modellers, character artists | the subdivided mesh, not the quad mesh, to keep the volume and lie on the shape | `--fitter limit-surface`: the limit surface of the subdivision fitted to the shape | Community | experimental, command line only (#39) |
| Loops kept through a sculpt | character artists, sculptors | loops drawn early that stay where they were drawn while the model is sculpted further | each point of a loop anchored on the triangle it lies on ([DRAW_ON_MESH.md](DRAW_ON_MESH.md), G0): it follows a sculpt that keeps the faces, its handles turning with them | Community | done (G0); a change of the faces (Dyntopo, Edit Mode) not yet (G5) |
| A layout of loops that holds together | character artists, retopology artists | loops that end on other loops and cross them to stay so when one is moved, as the patch borders of a layout | pins (GP3.1, [DOM.md](DOM.md)): a point dragged and dropped on a point or a loop in the Pin mode of the Loops tool, or a lasso there or after P in its keyboard mode, pins points together, two or more of different loops: points, a point and a loop (a point put on the loop there), two loops at their crossing; two ends are merged instead; Alt+click puts a point on a loop, E from a point inside a loop starts a new loop pinned to it; kept through edits, a sculpt and the anchoring again ; F joins two points (closes a loop, or completes one loop to the other and pins); crossings with no pin shown as soft pins, made hard by a lasso; Draw Loop pins a stroke at its crossings, and its ends on the loops they start or stop on | Community | done (G1 bis) |
| Seams where the artist wants them | texture artists | the UVs cut along chosen lines | loops marked Seam: the edges along them marked as seams | Community | done |
| A scan or an AI-generated mesh made usable | scanning, generation | a clean, closed surface of quads from a noisy one | the remesh, which mends torn borders and edges of more than two faces | Community | done |
| More detail where it matters | all | smaller quads on the face, the hands | painted density; Density from Shape, sizes analysed and shown | Community | done; Density from Shape experimental (#253) |
| A lighter mesh that subdivides the same | hard-surface modellers | fewer faces on the flat parts, nothing lost under a Subdivision Surface | Output: N-gons: flat parts as faces of many sides, creased all round | Community | done, experimental |
| A cage whose reflections stay clean once subdivided | hard-surface modellers (a car body, a product shot) | where the cage will make a reflection pinch or wobble under a Subdivision Surface, the worst first | Reflection Check, in Edit Mode under a Catmull-Clark Subdivision Surface: the faults listed and drawn, one angle each, measured on the cage and not on the subdivided surface; `measure` gives the same score | Community | done, experimental (#328) |
| A hand-made cage cleaned up for its reflections, topology kept | hard-surface modellers (a car body) | n-gons flattened, folded and thin corner quads straightened, creases proposed where an edge is already sharp; what needs a change of topology listed, not hidden | Repair in Place, in the Reflection Check panel (selected faces, or the whole cage, one undo step); `openclare repair`: each repair kept only if the score of the check gets better, no vertex moved beyond a share of its shortest edge; "repaired" is by the check, measured on the cage and not on the subdivided surface | Community | done, experimental (#329) |
| Round parts with a chosen number of sides | modellers, character artists | a pipe, a limb, a column: so many quads round it, whatever its radius | Quads per Turn, with sizes asked for | Community | done, experimental |
| Settings tried quickly on a dense sculpt | all | a look at the quads within seconds, not minutes, while sizes, loops and poles are tried | Draft: the remesh with its loops left as they come, helices and all; Remesh to Quads shows that draft first, then the refined mesh once the loops are closed, Esc keeping the draft; both stay in the object remeshed, whose modifier "openclare Show" (Modifiers panel, pinned last) shows Source, Draft or Refined, Apply making the one shown its mesh; no object is added, and the tools that draw on the object read its own shape. Live (beside Draft) makes the draft again by itself a moment after the object, its settings, its loops or its poles stop changing, a change stopping the draft under way; the engine keeps the source it prepared (cleaned, brought down), so that a draft after a change of loops or poles on a sculpt of 2 million triangles takes seconds, not a minute. The draft does not try again where its map folds or lets go of a line: it keeps its first layout, or hands over to the other chain at once, and a head whose map folds whatever is tried gets its draft in half a minute, not ten | Community | review |
| The size of the quads chosen by eye | all | see a quad on the model at its real size before remeshing, rather than guess a length or a number | the eyedropper beside Largest | Community | review, experimental |
| A mesh to paint vertex colours on | texture artists, game artists | vertices spread evenly, so the paint has the same resolution everywhere rather than blotches where the sculpt is coarse and waste where it is dense | the remesh with quads of one size (Adaptive Size at 0), or Output: Triangles, For: Simulation, for even triangles | Community | done |
| Poles where the artist wants them | character artists | a pole moved off a joint or the face, pinned, the others placed round it | the poles of the last result kept on the object, drawn and edited on the result, those touched given to the next remesh; the tool to move them | Community | done, experimental (#249) |
| A symmetric model | character artists | the same quads on both sides | Symmetry | Community | done |
| Materials kept apart | all | each quad of the material under it, a line of edges between two | Materials | Community | done |
| Primitives with the right poles | modellers | a quad sphere, cylinder or disc | Quad Shape menu | Community | planned (#159) |

## Triangles

| Use | Who | What it asks | What serves it | Edition | State |
|---|---|---|---|---|---|
| Simulation (cloth, soft body) | animators, VFX | triangles of one size, close to equilateral | Output: Triangles, For: Simulation, openclare's triangles | Community | done, experimental (#226); compared: [TRIANGLES.md](TRIANGLES.md) |
| 3D printing | makers | a closed, clean surface of triangles, true to the source | Output: Triangles, For: Shape, Blender's Decimate (Collapse), the most faithful; crossings reported | Community | done; compared: [TRIANGLES.md](TRIANGLES.md) |
| Collision meshes | game developers | a light surface of triangles, true to the shape | Output: Triangles, For: Shape, Blender's Decimate (Collapse) | Community | done; compared: [TRIANGLES.md](TRIANGLES.md) |

## Pipeline

| Use | Who | What it asks | What serves it | Edition | State |
|---|---|---|---|---|---|
| A game-ready asset in one go | game artists | quads, UVs, baked maps, levels of detail, export | the pipeline built on the remesh | PRO | planned |
| A sculpt carried over to Multires | sculptors | the remesh as the base of a Multires stack rebuilt from the source | Multires from the source; its baseline, Blender's Shrinkwrap level by level, measured by `openclare detail` (lab batch `multires-baseline`); the engine's guarded projection of a level, `openclare level` and `engine.project_level` (lab batch `multires-projection`); Add Level and Remove Level in the PRO add-on, on the Community's extension points (crease weights needed, a warning before Remesh Again), a click timed by the lab batch `multires-click`; each level measured over each cage face and advised (done, one more level, denser here), the engine's `cage_face` and `previous_missing` (lab batch `multires-advice`), the report and the map in the PRO panel; Refine the Cage, the measure turned into painted density and more quads, the cage remeshed and its levels back (lab batch `multires-refine`) | PRO | under way; baseline, projection, Add/Remove Level, the advice and the map in main, Refine the Cage in review |
| Many objects at once | studios | a collection remeshed in one run | batch remesh | PRO | planned |

## Outside Blender

| Use | Who | What it asks | What serves it | Edition | State |
|---|---|---|---|---|---|
| The engine in another program | developers | a library with a stable interface | the C library and its header, in each release | open source | done |
| Scripted or batch remeshing | pipelines, research | a command line | `openclare remesh` and the other commands ([USAGE.md](../USAGE.md)) | open source | done |
| Trying the remesh with nothing to install | anyone who comes across openclare | drop a model on a page, get the quads, the model staying on the machine | openclare LITE, the page `try.html`: the engine in WebAssembly ([WEB_REMESH.md](WEB_REMESH.md)) | open source | done; online with the opening of the page |
| A Blender file remeshed without Blender | who has the file and not the software, or not this machine | the mesh objects of a `.blend`, where they stand, remeshed in the browser | openclare LITE and `crates/openclare-blend`: one object or all, with the Mirror modifiers they begin with | open source | done; other modifiers, shape keys and linked files are not read |
